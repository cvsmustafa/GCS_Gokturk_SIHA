"""
services/competition_client.py
-------------------------------
TEKNOFEST Savaşan İHA yarışma sunucusu ile haberleşme.
Şartname: SIHA_Haberlesme_Dokumani_2025

API endpoint'leri:
  POST /api/giris
  GET  /api/sunucusaati
  POST /api/telemetri_gonder
  POST /api/kilitlenme_bilgisi
  POST /api/kamikaze_bilgisi
  GET  /api/qr_koordinati
  GET  /api/hss_koordinatlari
"""

import threading
import time
from queue import Empty, Queue
from typing import Callable, Dict, List, Optional

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from core.config import SERVER_BASE_URL, TEAM_NUMBER
from core.system_state import TelemetryData


class CompetitionClient:

    def __init__(
        self,
        base_url: str = SERVER_BASE_URL,
        log_cb: Optional[Callable[[str, str], None]] = None,
    ):
        self.base_url   = base_url.rstrip("/")
        self.session    = requests.Session()
        _retry = Retry(total=1, connect=1, read=1, backoff_factor=0.1)
        self.session.mount("http://", HTTPAdapter(max_retries=_retry))
        self.log_cb     = log_cb

        self.logged_in   = False
        self.team_number = TEAM_NUMBER

        # Sunucudan gelen canlı veriler
        self.rival_uavs:  List[Dict] = []
        self.server_time: Optional[Dict] = None

        # Telemetri kuyruğu (UI thread bloklanmaz)
        self._telem_queue: Queue = Queue(maxsize=5)
        self._running = True
        self._worker = threading.Thread(target=self._worker_loop, daemon=True)
        self._worker.start()

        # İstatistik
        self.stats = {"sent": 0, "recv": 0, "errors": 0}

    # ── Log ──────────────────────────────────────────────────

    def _log(self, msg: str, t: str = "INFO"):
        if self.log_cb:
            self.log_cb(msg, t)
        else:
            print(f"[COMP/{t}] {msg}")

    # ── Oturum açma ──────────────────────────────────────────

    def login(self, username: str, password: str) -> bool:
        """POST /api/giris"""
        try:
            self._log(f"Giriş deneniyor: {username}", "SEND")
            res = self.session.post(
                f"{self.base_url}/api/giris",
                json={"kadi": username, "sifre": password},
                timeout=5,
            )
            if res.status_code == 200:
                data = res.json()
                self.team_number = data.get("takim_numarasi", self.team_number)
                self.logged_in = True
                self._log(f"Giriş başarılı — takım #{self.team_number}", "RECV")
                return True
            self._log(f"Giriş başarısız — HTTP {res.status_code}", "ERROR")
            return False
        except Exception as e:
            self._log(f"Giriş hatası: {e}", "ERROR")
            return False

    # ── Sunucu saati ─────────────────────────────────────────

    def get_server_time(self) -> Optional[Dict]:
        """GET /api/sunucusaati"""
        try:
            res = self.session.get(f"{self.base_url}/api/sunucusaati", timeout=3)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    # ── Telemetri (kuyruklu, non-blocking) ───────────────────

    def enqueue_telemetry(self, telem, lock_target: Optional[Dict] = None):
        """
        UI/controller thread'den çağrılır — ASLA bloklamaz.
        telem: TelemetryData veya dict (her ikisi de kabul edilir)
        lock_target: {"cx": int, "cy": int, "w": int, "h": int} veya None
        """
        if not self.logged_in:
            return
        # dict gelirse TelemetryData'ya çevir
        if isinstance(telem, dict):
            from core.system_state import TelemetryData
            t = TelemetryData()
            for k, v in telem.items():
                if hasattr(t, k):
                    setattr(t, k, v)
            telem = t
        payload = self._build_telemetry_payload(telem, lock_target)
        if not self._telem_queue.full():
            self._telem_queue.put_nowait(payload)

    def _worker_loop(self):
        """Arka planda telemetri gönderir, cevaptan rakip konumlarını alır."""
        while self._running:
            try:
                payload = self._telem_queue.get(timeout=1)
                self._send_telemetry(payload)
            except Empty:
                continue
            except Exception as e:
                self._log(f"Worker hatası: {e}", "ERROR")

    def _send_telemetry(self, payload: Dict) -> bool:
        """POST /api/telemetri_gonder"""
        try:
            res = self.session.post(
                f"{self.base_url}/api/telemetri_gonder",
                json=payload,
                timeout=2,
            )
            self.stats["sent"] += 1
            if res.status_code == 200:
                data = res.json()
                self.stats["recv"] += 1
                self.server_time = data.get("sunucusaati")
                self.rival_uavs  = data.get("konumBilgileri", [])
                return True
            else:
                self._log(f"Telemetri HTTP {res.status_code}", "ERROR")
                self.stats["errors"] += 1
                return False
        except Exception as e:
            self._log(f"Telemetri hatası: {e}", "ERROR")
            self.stats["errors"] += 1
            return False

    def _build_telemetry_payload(
        self,
        t: TelemetryData,
        lock_target: Optional[Dict],
    ) -> Dict:
        """Şartnameye uygun telemetri paketi oluştur."""
        lock_active = 1 if (t.lock_active and lock_target) else 0
        cx = lock_target.get("cx", 0) if lock_target else 0
        cy = lock_target.get("cy", 0) if lock_target else 0
        w  = lock_target.get("w",  0) if lock_target else 0
        h  = lock_target.get("h",  0) if lock_target else 0

        return {
            "takim_numarasi": self.team_number,
            "iha_enlem":      round(t.lat, 7),
            "iha_boylam":     round(t.lon, 7),
            "iha_irtifa":     round(t.alt, 2),
            "iha_dikilme":    round(max(-90, min(90,  t.pitch)),  2),
            "iha_yonelme":    round(max(0,   min(360, t.heading)), 2),
            "iha_yatis":      round(max(-90, min(90,  t.roll)),   2),
            "iha_hiz":        round(abs(t.groundspeed), 2),
            "iha_batarya":    t.battery_pct,
            "iha_otonom":     1 if t.is_autonomous else 0,
            "iha_kilitlenme": lock_active,
            "hedef_merkez_X": cx,
            "hedef_merkez_Y": cy,
            "hedef_genislik": w,
            "hedef_yukseklik": h,
            "gps_saati": {
                "gun":        t.gps_day if t.gps_day > 0 else __import__("datetime").datetime.utcnow().day,
                "saat":       t.gps_hour,
                "dakika":     t.gps_min,
                "saniye":     t.gps_sec,
                "milisaniye": t.gps_ms,
            },
        }

    # ── Kilitlenme bildirimi ──────────────────────────────────

    def send_lock_report(self, end_time: Dict, is_autonomous: bool = True) -> bool:
        """
        POST /api/kilitlenme_bilgisi
        end_time: {"saat": h, "dakika": m, "saniye": s, "milisaniye": ms}
        """
        if not self.logged_in:
            return False
        payload = {
            "kilitlenmeBitisZamani": end_time,
            "otonom_kilitlenme": 1 if is_autonomous else 0,
        }
        try:
            self._log("Kilitlenme bildirimi gönderiliyor...", "SEND")
            res = self.session.post(
                f"{self.base_url}/api/kilitlenme_bilgisi",
                json=payload,
                timeout=3,
            )
            if res.status_code == 200:
                self._log("Kilitlenme bildirimi kabul edildi", "RECV")
                return True
            self._log(f"Kilitlenme bildirimi reddedildi: HTTP {res.status_code}", "ERROR")
            return False
        except Exception as e:
            self._log(f"Kilitlenme gönderim hatası: {e}", "ERROR")
            return False

    # ── Kamikaze bildirimi ────────────────────────────────────

    def send_kamikaze(
        self,
        qr_text: str,
        start_time: Dict,
        end_time: Dict,
    ) -> bool:
        """
        POST /api/kamikaze_bilgisi
        start/end_time: {"saat": h, "dakika": m, "saniye": s, "milisaniye": ms}
        """
        if not self.logged_in:
            return False
        payload = {
            "kamikazeBaslangicZamani": start_time,
            "kamikazeBitisZamani":     end_time,
            "qrMetni":                 qr_text,
        }
        try:
            self._log(f"Kamikaze bildirimi gönderiliyor: '{qr_text}'", "SEND")
            res = self.session.post(
                f"{self.base_url}/api/kamikaze_bilgisi",
                json=payload,
                timeout=3,
            )
            if res.status_code == 200:
                self._log(f"Kamikaze kabul edildi: '{qr_text}'", "RECV")
                return True
            self._log(f"Kamikaze reddedildi: HTTP {res.status_code}", "ERROR")
            return False
        except Exception as e:
            self._log(f"Kamikaze gönderim hatası: {e}", "ERROR")
            return False

    # ── QR koordinatı ─────────────────────────────────────────

    def get_qr_coordinates(self) -> Optional[Dict]:
        """GET /api/qr_koordinati → {"qrEnlem": float, "qrBoylam": float}"""
        if not self.logged_in:
            return None
        try:
            res = self.session.get(
                f"{self.base_url}/api/qr_koordinati",
                timeout=3,
            )
            if res.status_code == 200:
                data = res.json()
                self._log(f"QR koordinatı alındı: {data}", "RECV")
                return data
        except Exception as e:
            self._log(f"QR koordinatı hatası: {e}", "ERROR")
        return None

    # ── HSS koordinatları ─────────────────────────────────────

    def get_hss_coordinates(self) -> Optional[Dict]:
        """GET /api/hss_koordinatlari → {"sunucusaati": ..., "hss_koordinat_bilgileri": [...]}"""
        if not self.logged_in:
            return None
        try:
            res = self.session.get(
                f"{self.base_url}/api/hss_koordinatlari",
                timeout=3,
            )
            if res.status_code == 200:
                data = res.json()
                zones = data.get("hss_koordinat_bilgileri", [])
                self._log(f"{len(zones)} HSS bölgesi alındı", "RECV")
                return data
        except Exception as e:
            self._log(f"HSS koordinat hatası: {e}", "ERROR")
        return None

    # ── Yardımcılar ───────────────────────────────────────────

    @staticmethod
    def now_as_server_time() -> Dict:
        """Şu anki UTC zamanını şartname formatına çevir."""
        t = time.gmtime()
        ms = int((time.time() % 1) * 1000)
        return {
            "saat":       t.tm_hour,
            "dakika":     t.tm_min,
            "saniye":     t.tm_sec,
            "milisaniye": ms,
        }

    def stop(self):
        self._running = False