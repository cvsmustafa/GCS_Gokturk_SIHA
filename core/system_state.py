"""
core/system_state.py
--------------------
Tek, thread-safe durum deposu.
Tüm katmanlar buradan okur/yazar — direkt çapraz bağımlılık yok.
"""
import threading
from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any


@dataclass
class TelemetryData:
    lat: float = 0.0
    lon: float = 0.0
    alt: float = 0.0
    roll: float = 0.0
    pitch: float = 0.0
    yaw: float = 0.0
    heading: float = 0.0
    groundspeed: float = 0.0
    airspeed: float = 0.0
    voltage: float = 0.0
    battery_pct: int = 0
    flight_mode: str = "N/A"
    is_armed: bool = False
    gps_fix: int = 0
    satellites: int = 0
    # GPS zamanı (UTC) — şartname için
    gps_day: int = 0
    gps_hour: int = 0
    gps_min: int = 0
    gps_sec: int = 0
    gps_ms: int = 0
    # Kilitlenme durumu
    lock_active: bool = False
    lock_target_x: int = 0
    lock_target_y: int = 0
    lock_target_w: int = 0
    lock_target_h: int = 0
    # Otonom mod
    is_autonomous: bool = False


@dataclass
class MissionState:
    # Kilitlenme
    lock_start_time: float = 0.0
    lock_reported: bool = False
    # Kamikaze
    kamikaze_active: bool = False
    kamikaze_start_time: float = 0.0
    kamikaze_qr_text: Optional[str] = None
    kamikaze_reported: bool = False
    # HSS (Hava Savunma Sistemi)
    hss_zones: List[Dict] = field(default_factory=list)
    # QR koordinatı
    qr_lat: float = 0.0
    qr_lon: float = 0.0


class SystemState:
    """
    Tüm uygulama durumunu tutan singleton benzeri sınıf.
    Lock ile thread-safe erişim sağlar.
    """
    def __init__(self):
        self._lock = threading.RLock()

        self.telemetry = TelemetryData()
        self.mission = MissionState()

        self.rivals: List[Dict] = []
        self.server_time: Optional[Dict] = None
        self.mavlink_connected: bool = False
        self.server_connected: bool = False

    # ── Telemetri ────────────────────────────────────────────

    def update_telemetry(self, data: Dict[str, Any]):
        """dict ile toplu güncelleme (telemetry_engine'den gelen ham veri)"""
        with self._lock:
            t = self.telemetry
            t.lat           = data.get("lat", t.lat)
            t.lon           = data.get("lon", t.lon)
            t.alt           = data.get("alt", t.alt)
            t.roll          = data.get("roll", t.roll)
            t.pitch         = data.get("pitch", t.pitch)
            t.yaw           = data.get("yaw", t.yaw)
            t.heading       = data.get("heading", t.heading)
            t.groundspeed   = data.get("groundspeed", t.groundspeed)
            t.airspeed      = data.get("airspeed", t.airspeed)
            t.voltage       = data.get("voltage", t.voltage)
            t.battery_pct   = data.get("battery_pct", t.battery_pct)
            t.flight_mode   = data.get("flight_mode", t.flight_mode)
            t.is_armed      = data.get("is_armed", t.is_armed)
            t.gps_fix       = data.get("gps_fix", t.gps_fix)
            t.satellites    = data.get("satellites", t.satellites)
            t.gps_day       = data.get("gps_day", t.gps_day)
            t.gps_hour      = data.get("gps_hour", t.gps_hour)
            t.gps_min       = data.get("gps_min", t.gps_min)
            t.gps_sec       = data.get("gps_sec", t.gps_sec)
            t.gps_ms        = data.get("gps_ms", t.gps_ms)
            t.is_autonomous = data.get("is_autonomous", t.is_autonomous)

    def get_telemetry(self) -> TelemetryData:
        with self._lock:
            # Shallow copy yeterli (dataclass primitif alanlar)
            import copy
            return copy.copy(self.telemetry)

    def set_lock_info(self, active: bool, cx=0, cy=0, w=0, h=0):
        with self._lock:
            self.telemetry.lock_active = active
            self.telemetry.lock_target_x = cx
            self.telemetry.lock_target_y = cy
            self.telemetry.lock_target_w = w
            self.telemetry.lock_target_h = h

    # ── Rakipler ─────────────────────────────────────────────

    def update_rivals(self, rivals: List[Dict]):
        with self._lock:
            self.rivals = list(rivals)

    def get_rivals(self) -> List[Dict]:
        with self._lock:
            return list(self.rivals)

    # ── Bağlantı durumu ──────────────────────────────────────

    def set_mavlink_connected(self, val: bool):
        with self._lock:
            self.mavlink_connected = val

    def set_server_connected(self, val: bool):
        with self._lock:
            self.server_connected = val

    def is_mavlink_ok(self) -> bool:
        with self._lock:
            return self.mavlink_connected

    def is_server_ok(self) -> bool:
        with self._lock:
            return self.server_connected

    # ── Görev durumu ─────────────────────────────────────────

    def get_mission(self) -> MissionState:
        with self._lock:
            import copy
            return copy.copy(self.mission)

    def update_mission(self, **kwargs):
        with self._lock:
            for k, v in kwargs.items():
                if hasattr(self.mission, k):
                    setattr(self.mission, k, v)

    def update_hss(self, zones: list):
        with self._lock:
            self.mission.hss_zones = list(zones)

    def get_hss(self) -> list:
        with self._lock:
            return list(self.mission.hss_zones)