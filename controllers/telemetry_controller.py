"""
controllers/telemetry_controller.py
-------------------------------------
1 Hz telemetri döngüsü:
  1. MAVLink'ten veri al → SystemState güncelle
  2. CompetitionClient kuyruğuna telemetri paketi ekle
  3. Rakip konumlarını state'e yaz

slow_timer tarafından tick() çağrılır.
"""

from typing import Optional, Callable

from core.system_state import SystemState
from services.telemetry_engine import TelemetryEngine
from services.competition_client import CompetitionClient


class TelemetryController:

    def __init__(
        self,
        state:  SystemState,
        telem:  TelemetryEngine,
        comp:   CompetitionClient,
        log_cb: Optional[Callable] = None
    ):
        self.state  = state
        self.telem  = telem
        self.comp   = comp
        self.log_cb = log_cb

        self._last_mode = ""

    def _log(self, msg: str, level: str = "INFO"):
        if self.log_cb:
            self.log_cb(msg, level)

    def tick(self):
        """slow_timer → her saniye çağrılır."""

        # 1. MAVLink snapshot al
        raw = self.telem.get_data()

        # 2. SystemState güncelle
        self.state.update_telemetry(raw)

        # 3. Modu logla (sadece değişince)
        mode = raw.get("flight_mode", "")
        if mode != self._last_mode:
            self._log(f"Mod: {mode} | Alt: {raw.get('alt', 0):.1f}m", "INFO")
            self._last_mode = mode

        # 4. Kilitlenme kutusunu hazırla
        telem_snap = self.state.get_telemetry()
        lock_box = None
        if telem_snap.lock_active:
            lock_box = {
                "cx": telem_snap.lock_target_x,
                "cy": telem_snap.lock_target_y,
                "w":  telem_snap.lock_target_w,
                "h":  telem_snap.lock_target_h,
            }

        # 5. Sunucuya telemetri gönder (kuyruk, bloklama yok)
        if self.comp.logged_in:
            telem_dict = {
                "lat":          telem_snap.lat,
                "lon":          telem_snap.lon,
                "alt":          telem_snap.alt,
                "pitch":        telem_snap.pitch,
                "heading":      telem_snap.heading,
                "roll":         telem_snap.roll,
                "groundspeed":  telem_snap.groundspeed,
                "battery_pct":  telem_snap.battery_pct,
                "is_autonomous":telem_snap.is_autonomous,
                "lock_active":  telem_snap.lock_active,
                "gps_hour":     telem_snap.gps_hour,
                "gps_min":      telem_snap.gps_min,
                "gps_sec":      telem_snap.gps_sec,
                "gps_ms":       telem_snap.gps_ms,
            }
            self.comp.enqueue_telemetry(telem_dict, lock_box)

        # 6. Rakip konumlarını state'e yaz
        self.state.update_rivals(self.comp.rival_uavs)