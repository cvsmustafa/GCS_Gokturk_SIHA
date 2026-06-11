"""
services/telemetry_engine.py
-----------------------------
MAVLink telemetri okuma + komut gönderme.

Esnek komut mimarisi:
  - Bilinen kısayollar: arm(), disarm(), set_mode(), takeoff(), rtl()
  - Genel komut: send_command(cmd_id, p1..p7)  — her MAVLink komutu gönderilebilir
  - Raw: send_raw(msg_type, **kwargs)           — ham MAVLink mesajı

Bağlantı modları:
  - "server": Script TCP sunucu açar, MissionPlanner client olarak bağlanır
  - "client": Script MP'nin TCP sunucusuna bağlanır
  - "udp"   : UDP üzerinden (SiK radyo, SITL)
"""

import math
import socket
import threading
import time
from typing import Optional, Callable, Dict, Any

from pymavlink import mavutil

from core.config import (
    MAVLINK_PORT, MAVLINK_MODE, MAVLINK_HOST,
    BATTERY_MIN_V, BATTERY_MAX_V
)


# ArduPlane uçuş modları — genişletilebilir
PLANE_MODES: Dict[str, int] = {
    "MANUAL":       0,
    "CIRCLE":       1,
    "STABILIZE":    2,
    "FBWA":         5,
    "FBWB":         6,
    "CRUISE":       7,
    "AUTOTUNE":     8,
    "AUTO":        10,
    "RTL":         11,
    "LOITER":      12,
    "ACRO":        15,
    "GUIDED":      15,
    "INITIALISING":16,
    "QSTABILIZE":  17,
    "QHOVER":      18,
    "QLOITER":     19,
    "QLAND":       20,
    "QRTL":        21,
}

# ArduCopter uçuş modları
COPTER_MODES: Dict[str, int] = {
    "STABILIZE":  0,
    "ACRO":       1,
    "ALT_HOLD":   2,
    "AUTO":       3,
    "GUIDED":     4,
    "LOITER":     5,
    "RTL":        6,
    "CIRCLE":     7,
    "LAND":       9,
    "OF_LOITER": 10,
    "POSHOLD":   16,
    "BRAKE":     17,
    "THROW":     18,
}


class TelemetryEngine:
    """
    MAVLink üzerinden:
      - Telemetri okur (arka plan thread)
      - Komut gönderir (hem kısayol hem genel API)
    """

    def __init__(
        self,
        on_connect: Optional[Callable] = None,
        on_disconnect: Optional[Callable] = None,
        on_data: Optional[Callable[[Dict], None]] = None,
    ):
        self.mav: Optional[mavutil.mavfile] = None
        self.running = False
        self._thread: Optional[threading.Thread] = None
        self._server_sock: Optional[socket.socket] = None

        # Callback'ler
        self.on_connect    = on_connect
        self.on_disconnect = on_disconnect
        self.on_data       = on_data     # her güncellenen veri dict ile çağrılır

        # Son telemetri snapshot
        self._data: Dict[str, Any] = {
            "heartbeat":    False,
            "lat":          0.0,
            "lon":          0.0,
            "alt":          0.0,
            "roll":         0.0,
            "pitch":        0.0,
            "yaw":          0.0,
            "heading":      0.0,
            "groundspeed":  0.0,
            "airspeed":     0.0,
            "voltage":      0.0,
            "battery_pct":  0,
            "flight_mode":  "N/A",
            "is_armed":     False,
            "gps_fix":      0,
            "satellites":   0,
            "gps_day":      0,
            "gps_hour":     0,
            "gps_min":      0,
            "gps_sec":      0,
            "gps_ms":       0,
            "is_autonomous": False,
        }
        self._data_lock = threading.Lock()
        self.last_heartbeat: float = 0.0

        # Mod haritası (araç tipine göre ayarlanır)
        self._mode_map = PLANE_MODES

    # ── Bağlantı ─────────────────────────────────────────────

    def start(
        self,
        port: int = MAVLINK_PORT,
        mode: str = MAVLINK_MODE,
        host: str = MAVLINK_HOST,
    ) -> bool:
        try:
            if mode == "server":
                return self._start_server(port)
            elif mode == "client":
                return self._start_client(host, port)
            elif mode == "udp":
                return self._start_udp(port)
            else:
                print(f"[TEL] Bilinmeyen mod: {mode}")
                return False
        except Exception as e:
            print(f"[TEL] Bağlantı hatası: {e}")
            return False

    def _start_server(self, port: int) -> bool:
        print(f"[TEL] TCP server açılıyor → 0.0.0.0:{port}")
        self._server_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._server_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._server_sock.bind(("0.0.0.0", port))
        self._server_sock.listen(1)
        self._server_sock.settimeout(60)
        print("[TEL] MissionPlanner bağlanması bekleniyor...")
        client_sock, addr = self._server_sock.accept()
        print(f"[TEL] Bağlandı: {addr[0]}:{addr[1]}")
        self.mav = mavutil.mavlink_connection(client_sock)
        return self._post_connect()

    def _start_client(self, host: str, port: int) -> bool:
        print(f"[TEL] TCP client → {host}:{port}")
        self.mav = mavutil.mavlink_connection(f"tcp:{host}:{port}")
        return self._post_connect()

    def _start_udp(self, port: int) -> bool:
        print(f"[TEL] UDP → 0.0.0.0:{port}")
        self.mav = mavutil.mavlink_connection(f"udpin:0.0.0.0:{port}")
        return self._post_connect()

    def _post_connect(self) -> bool:
        print("[TEL] Heartbeat bekleniyor...")
        self.mav.wait_heartbeat(timeout=15)
        print(f"[TEL] Heartbeat alındı — sys:{self.mav.target_system} comp:{self.mav.target_component}")
        # Araç tipine göre mod haritasını seç
        if self.mav.mav_type in (
            mavutil.mavlink.MAV_TYPE_FIXED_WING,
            mavutil.mavlink.MAV_TYPE_VTOL_DUOROTOR,
        ):
            self._mode_map = PLANE_MODES
        else:
            self._mode_map = COPTER_MODES

        self.running = True
        self._thread = threading.Thread(target=self._read_loop, daemon=True)
        self._thread.start()

        if self.on_connect:
            self.on_connect()
        return True

    def stop(self):
        self.running = False
        if self.mav:
            try:
                self.mav.close()
            except Exception:
                pass
            self.mav = None
        if self._server_sock:
            try:
                self._server_sock.close()
            except Exception:
                pass
            self._server_sock = None

    # ── Okuma döngüsü ────────────────────────────────────────

    def _read_loop(self):
        while self.running and self.mav:
            try:
                msg = self.mav.recv_msg()
                if msg is None:
                    continue
                updated = self._dispatch(msg)
                if updated and self.on_data:
                    self.on_data(self.get_data())
            except Exception as e:
                if self.running:
                    print(f"[TEL] Okuma hatası: {e}")
                    time.sleep(0.2)

        if self.on_disconnect:
            self.on_disconnect()

    def _dispatch(self, msg) -> bool:
        """Mesajı işle, True döndür = veri güncellendi."""
        tp = msg.get_type()

        if tp == "HEARTBEAT":
            self.last_heartbeat = time.time()
            with self._data_lock:
                self._data["heartbeat"]    = True
                self._data["is_armed"]     = bool(msg.base_mode & mavutil.mavlink.MAV_MODE_FLAG_SAFETY_ARMED)
                self._data["is_autonomous"]= bool(msg.base_mode & mavutil.mavlink.MAV_MODE_FLAG_AUTO_ENABLED)
                mode_int = msg.custom_mode
                rev = {v: k for k, v in self._mode_map.items()}
                self._data["flight_mode"]  = rev.get(mode_int, f"MODE_{mode_int}")
            return True

        elif tp == "ATTITUDE":
            with self._data_lock:
                self._data["roll"]  = math.degrees(msg.roll)
                self._data["pitch"] = math.degrees(msg.pitch)
                self._data["yaw"]   = math.degrees(msg.yaw)
            return True

        elif tp == "VFR_HUD":
            with self._data_lock:
                self._data["airspeed"]    = msg.airspeed
                self._data["groundspeed"] = msg.groundspeed
                self._data["heading"]     = msg.heading
                self._data["alt"]         = msg.alt
            return True

        elif tp == "GLOBAL_POSITION_INT":
            with self._data_lock:
                self._data["lat"] = msg.lat / 1e7
                self._data["lon"] = msg.lon / 1e7
                self._data["alt"] = msg.relative_alt / 1000.0
            return True

        elif tp == "GPS_RAW_INT":
            with self._data_lock:
                self._data["gps_fix"]    = msg.fix_type
                self._data["satellites"] = msg.satellites_visible
            return True

        elif tp == "SYSTEM_TIME":
            # GPS zamanı UTC — şartname gps_saati için
            t = time.gmtime(msg.time_unix_usec / 1e6)
            ms = (msg.time_unix_usec // 1000) % 1000
            with self._data_lock:
                self._data["gps_day"]  = t.tm_mday
                self._data["gps_hour"] = t.tm_hour
                self._data["gps_min"]  = t.tm_min
                self._data["gps_sec"]  = t.tm_sec
                self._data["gps_ms"]   = ms
            return True

        elif tp == "SYS_STATUS":
            v = msg.voltage_battery / 1000.0
            pct = int(max(0, min(100,
                (v - BATTERY_MIN_V) / max(BATTERY_MAX_V - BATTERY_MIN_V, 0.1) * 100
            )))
            with self._data_lock:
                self._data["voltage"]     = v
                self._data["battery_pct"] = pct
            return True

        return False

    # ── Veri okuma ───────────────────────────────────────────

    def get_data(self) -> Dict[str, Any]:
        with self._data_lock:
            return dict(self._data)

    def is_connected(self) -> bool:
        return self.running and (time.time() - self.last_heartbeat) < 3.0

    # ─────────────────────────────────────────────────────────
    # KOMUT API
    # ─────────────────────────────────────────────────────────

    def _require_mav(self) -> bool:
        if not self.mav:
            print("[TEL] Komut gönderilemedi: bağlantı yok")
            return False
        return True

    # ── Genel komut (her MAVLink CMD_LONG gönderilebilir) ────

    def send_command(
        self,
        command: int,
        p1: float = 0, p2: float = 0, p3: float = 0,
        p4: float = 0, p5: float = 0, p6: float = 0,
        p7: float = 0,
        confirmation: int = 0,
    ) -> bool:
        """
        Herhangi bir MAV_CMD_* komutunu gönder.
        Örnek:
            # DO_SET_SERVO — servo 9'u 1500 PWM'e ayarla
            telem.send_command(183, p1=9, p2=1500)

            # DO_REPEAT_SERVO
            telem.send_command(184, p1=9, p2=1900, p3=3, p4=0.5)

            # CONDITION_YAW — 45° dön
            telem.send_command(115, p1=45, p2=10, p3=1, p4=0)
        """
        if not self._require_mav():
            return False
        self.mav.mav.command_long_send(
            self.mav.target_system,
            self.mav.target_component,
            command, confirmation,
            p1, p2, p3, p4, p5, p6, p7,
        )
        print(f"[TEL] CMD_LONG → id={command} p=[{p1},{p2},{p3},{p4},{p5},{p6},{p7}]")
        return True

    # ── Raw MAVLink mesajı gönder ────────────────────────────

    def send_raw(self, msg_type: str, **kwargs) -> bool:
        """
        Ham MAVLink mesajı gönder.
        Örnek:
            telem.send_raw("set_position_target_local_ned",
                           time_boot_ms=0, coordinate_frame=1,
                           type_mask=0b0000111111000111,
                           x=10, y=5, z=-20, ...)
        """
        if not self._require_mav():
            return False
        try:
            send_fn = getattr(self.mav.mav, f"{msg_type}_send")
            send_fn(**kwargs)
            print(f"[TEL] RAW → {msg_type}")
            return True
        except AttributeError:
            print(f"[TEL] Bilinmeyen mesaj tipi: {msg_type}")
            return False
        except Exception as e:
            print(f"[TEL] Raw gönderim hatası: {e}")
            return False

    # ── Kısayollar ───────────────────────────────────────────

    def arm(self) -> bool:
        return self.send_command(
            mavutil.mavlink.MAV_CMD_COMPONENT_ARM_DISARM,
            p1=1, p2=0,
        )

    def disarm(self, force: bool = False) -> bool:
        return self.send_command(
            mavutil.mavlink.MAV_CMD_COMPONENT_ARM_DISARM,
            p1=0, p2=21196 if force else 0,
        )

    def set_mode(self, mode_name: str) -> bool:
        mode_int = self._mode_map.get(mode_name.upper())
        if mode_int is None:
            print(f"[TEL] Bilinmeyen mod: {mode_name}. Bilinen: {list(self._mode_map)}")
            return False
        return self.send_command(
            mavutil.mavlink.MAV_CMD_DO_SET_MODE,
            p1=mavutil.mavlink.MAV_MODE_FLAG_CUSTOM_MODE_ENABLED,
            p2=float(mode_int),
        )

    def takeoff(self, alt_m: float = 50.0) -> bool:
        return self.send_command(
            mavutil.mavlink.MAV_CMD_NAV_TAKEOFF,
            p7=alt_m,
        )

    def land(self) -> bool:
        return self.send_command(mavutil.mavlink.MAV_CMD_NAV_LAND)

    def rtl(self) -> bool:
        return self.send_command(mavutil.mavlink.MAV_CMD_NAV_RETURN_TO_LAUNCH)

    def set_guided_target(self, lat: float, lon: float, alt: float) -> bool:
        """GUIDED modda GPS hedef belirle."""
        return self.send_command(
            mavutil.mavlink.MAV_CMD_NAV_WAYPOINT,
            p5=lat, p6=lon, p7=alt,
        )

    def set_speed(self, speed_ms: float, speed_type: int = 0) -> bool:
        """
        Hız ayarla.
        speed_type: 0=airspeed, 1=groundspeed, 2=climb speed
        """
        return self.send_command(
            mavutil.mavlink.MAV_CMD_DO_CHANGE_SPEED,
            p1=float(speed_type), p2=speed_ms, p3=-1,
        )

    def set_altitude(self, alt_m: float) -> bool:
        """Loiter/guided modda irtifa değiştir."""
        return self.send_command(
            mavutil.mavlink.MAV_CMD_DO_CHANGE_ALTITUDE,
            p1=alt_m, p2=mavutil.mavlink.MAV_FRAME_GLOBAL_RELATIVE_ALT,
        )

    def do_set_roi(self, lat: float, lon: float, alt: float) -> bool:
        """Kamera ROI (Region of Interest) belirle."""
        return self.send_command(
            mavutil.mavlink.MAV_CMD_DO_SET_ROI_LOCATION,
            p5=lat, p6=lon, p7=alt,
        )

    def set_servo(self, channel: int, pwm: int) -> bool:
        """Servo kanalı PWM değeri ayarla (payload, kamera vs.)"""
        return self.send_command(
            mavutil.mavlink.MAV_CMD_DO_SET_SERVO,
            p1=float(channel), p2=float(pwm),
        )

    def trigger_camera(self) -> bool:
        """Kamera tetikle."""
        return self.send_command(mavutil.mavlink.MAV_CMD_DO_DIGICAM_CONTROL, p1=1)

    def reboot(self, hold_in_bootloader: bool = False) -> bool:
        """Araç yeniden başlat."""
        return self.send_command(
            mavutil.mavlink.MAV_CMD_PREFLIGHT_REBOOT_SHUTDOWN,
            p1=1, p2=1 if hold_in_bootloader else 0,
        )


    # ── arm() overload — hem arm() hem arm(True/False) çalışsın ──
    def arm(self, state: bool = True) -> bool:
        """arm(True) → ARM, arm(False) → DISARM. Geriye uyumlu."""
        if state:
            return self.send_command(
                mavutil.mavlink.MAV_CMD_COMPONENT_ARM_DISARM, p1=1, p2=0)
        else:
            return self.disarm()

    def goto(self, lat: float, lon: float, alt: float) -> bool:
        """GUIDED modda belirtilen GPS koordinatına git."""
        if not self._require_mav():
            return False
        self.mav.mav.mission_item_send(
            self.mav.target_system,
            self.mav.target_component,
            0,
            mavutil.mavlink.MAV_FRAME_GLOBAL_RELATIVE_ALT,
            mavutil.mavlink.MAV_CMD_NAV_WAYPOINT,
            2,   # current=2 → guided waypoint
            0,   # autocontinue
            0, 0, 0, 0,
            lat, lon, alt
        )
        print(f"[TEL] GOTO → lat={lat} lon={lon} alt={alt}m")
        return True