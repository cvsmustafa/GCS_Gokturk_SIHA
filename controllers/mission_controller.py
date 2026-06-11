"""
controllers/mission_controller.py
----------------------------------
Lock ve kamikaze görev otomasyonunu yönetir.
UI'dan bağımsız — sadece SystemState okur/yazar ve CompetitionClient çağırır.
"""

import time
from typing import Callable, Optional

from core.config import LOCK_REQUIRED_SEC, KAMIKAZE_MIN_SEC
from core.system_state import SystemState, TelemetryData
from services.competition_client import CompetitionClient


class MissionController:

    def __init__(
        self,
        state: SystemState,
        comp: CompetitionClient,
        log_cb: Optional[Callable[[str, str], None]] = None,
    ):
        self.state = state
        self.comp  = comp
        self._log  = log_cb or (lambda msg, t: print(f"[MISSION/{t}] {msg}"))

        self._auto_lock     = True
        self._auto_kamikaze = True

        self._lock_start:    float = 0.0
        self._lock_reported: bool  = False

        self._kam_start:    float = 0.0
        self._kam_qr:       Optional[str] = None
        self._kam_reported: bool  = False
        self._kam_active:   bool  = False

    # ── Ayarlar ──────────────────────────────────────────────

    def set_auto_lock(self, val: bool):
        self._auto_lock = val
        self._log(f"Otomatik kilitlenme: {'AKTİF' if val else 'KAPALI'}", "INFO")

    def set_auto_kamikaze(self, val: bool):
        self._auto_kamikaze = val
        self._log(f"Otomatik kamikaze: {'AKTİF' if val else 'KAPALI'}", "INFO")

    def is_auto_lock(self)     -> bool: return self._auto_lock
    def is_auto_kamikaze(self) -> bool: return self._auto_kamikaze

    # ── Tick (slow_loop'tan 1 Hz çağrılır) ───────────────────

    def tick(self, telem: TelemetryData = None):
        if telem is None:
            telem = self.state.get_telemetry()
        self._tick_lock(telem)

    def _tick_lock(self, telem: TelemetryData):
        if telem.lock_active:
            if self._lock_start == 0.0:
                self._lock_start    = time.time()
                self._lock_reported = False
                self._log("Kilitlenme başladı — 4s bekleniyor...", "INFO")

            duration = time.time() - self._lock_start

            if self._auto_lock and duration >= LOCK_REQUIRED_SEC and not self._lock_reported:
                end_t = CompetitionClient.now_as_server_time()
                if self.comp.send_lock_report(end_t, is_autonomous=telem.is_autonomous):
                    self._lock_reported = True
                    self._log(f"✓ Kilitlenme bildirimi gönderildi ({duration:.1f}s)", "INFO")
                else:
                    self._log("✗ Kilitlenme bildirimi gönderilemedi!", "ERROR")
        else:
            if self._lock_start > 0:
                self._log("Kilitlenme sona erdi", "INFO")
            self._lock_start    = 0.0
            self._lock_reported = False

    # ── QR / Kamikaze ─────────────────────────────────────────

    def on_qr_detected(self, qr_text: str):
        """Video pipeline'dan QR okunduğunda çağrılır."""
        if not self._kam_active:
            self._kam_active    = True
            self._kam_start     = time.time()
            self._kam_qr        = qr_text
            self._kam_reported  = False
            self._log(f"Kamikaze başladı — QR: '{qr_text}'", "INFO")

        if qr_text != self._kam_qr:
            self._log(f"QR metni değişti: '{self._kam_qr}' → '{qr_text}'", "INFO")
            self._kam_qr       = qr_text
            self._kam_reported = False

        duration = time.time() - self._kam_start
        if self._auto_kamikaze and duration >= KAMIKAZE_MIN_SEC and not self._kam_reported:
            self._send_kamikaze_auto()

    def on_qr_lost(self):
        if self._kam_active:
            self._log("QR kaybedildi", "INFO")
        self._kam_active = False
        self._kam_start  = 0.0
        self._kam_qr     = None

    def send_kamikaze_manual(self, qr_text: str) -> bool:
        if not qr_text:
            self._log("Manuel kamikaze: QR metni boş!", "ERROR")
            return False
        t = CompetitionClient.now_as_server_time()
        ok = self.comp.send_kamikaze(qr_text, t, t)
        if ok:
            self._log(f"✓ Manuel kamikaze: '{qr_text}'", "INFO")
        else:
            self._log("✗ Manuel kamikaze gönderilemedi", "ERROR")
        return ok

    def _send_kamikaze_auto(self):
        t_start = _epoch_to_server_time(self._kam_start)
        t_end   = CompetitionClient.now_as_server_time()
        ok = self.comp.send_kamikaze(self._kam_qr, t_start, t_end)
        if ok:
            self._kam_reported = True
            self._log(f"✓ Kamikaze otomatik: '{self._kam_qr}'", "INFO")
        else:
            self._log("✗ Kamikaze otomatik gönderilemedi!", "ERROR")

    # ── Durum sorgu ───────────────────────────────────────────

    def get_lock_duration(self) -> float:
        return (time.time() - self._lock_start) if self._lock_start > 0 else 0.0

    def get_kamikaze_duration(self) -> float:
        return (time.time() - self._kam_start) if self._kam_active else 0.0

    def is_lock_reported(self) -> bool:
        return self._lock_reported

    def is_kamikaze_active(self) -> bool:
        return self._kam_active


def _epoch_to_server_time(epoch: float) -> dict:
    t  = time.gmtime(epoch)
    ms = int((epoch % 1) * 1000)
    return {"saat": t.tm_hour, "dakika": t.tm_min, "saniye": t.tm_sec, "milisaniye": ms}

    def toggle_auto_lock(self) -> bool:
        self._auto_lock = not self._auto_lock
        self._log(f"Otomatik kilitlenme: {'AKTİF' if self._auto_lock else 'KAPALI'}", "INFO")
        return self._auto_lock

    def toggle_auto_kamikaze(self) -> bool:
        self._auto_kamikaze = not self._auto_kamikaze
        self._log(f"Otomatik kamikaze: {'AKTİF' if self._auto_kamikaze else 'KAPALI'}", "INFO")
        return self._auto_kamikaze

    def is_kamikaze_reported(self) -> bool:
        return self._kam_reported