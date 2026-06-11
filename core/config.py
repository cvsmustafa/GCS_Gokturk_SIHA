"""
core/config.py
--------------
Tüm ayarlar tek yerde. Yarışma günü buradan güncellenir.
Sadece gerçekten sabit olan değerler burada — bağlantı
adresleri gibi dinamik ayarlar UI panelinden yapılır.
"""

# ── Varsayılan bağlantı değerleri (server_panel için) ────────
MAVLINK_PORT   = 14550
MAVLINK_HOST   = "127.0.0.1"
MAVLINK_MODE   = "udp"        # "server" | "client" | "udp"

VIDEO_PORT     = 5600

SERVER_BASE_URL = "http://192.168.1.100:5000"

# ── Takım ────────────────────────────────────────────────────
TEAM_NUMBER    = 17

# ── UI döngü hızları ─────────────────────────────────────────
UI_FAST_TIMER_MS = 33          # ~30 FPS
UI_SLOW_TIMER_MS = 1000        # 1 Hz

# ── Batarya ──────────────────────────────────────────────────
BATTERY_MIN_V  = 14.0          # 4S boş
BATTERY_MAX_V  = 16.8          # 4S dolu

# ── Görev ────────────────────────────────────────────────────
LOCK_REQUIRED_SEC = 4.0        # Kilitlenme bildirimi için min. süre (saniye)
KAMIKAZE_MIN_SEC  = 2.0        # QR görünür kalma süresi (saniye)

# ── Kayıt ────────────────────────────────────────────────────
VIDEO_RECORD_FPS = 30
VIDEO_RECORD_DIR = "records"