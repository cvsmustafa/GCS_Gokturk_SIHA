"""
ui/main_window.py
------------------
Ana pencere — sadece widget'ları oluşturur ve timer'ları bağlar.
İş mantığı YOK. Her şey controller/service katmanında.
"""

import sys
import time
import threading

import cv2
from PyQt5.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout,
    QLabel, QSplitter, QPushButton, QGroupBox, QVBoxLayout, QTabWidget
)
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QImage, QPixmap

from core.system_state import SystemState
from services.telemetry_engine import TelemetryEngine
from services.competition_client import CompetitionClient
from services.video_engine import VideoEngine
from services.recorder import DataRecorder
from controllers.mission_controller import MissionController
from controllers.telemetry_controller import TelemetryController

from ui.panels.flight_panel import FlightPanel
from ui.panels.command_panel import CommandPanel
from ui.panels.mission_panel import MissionPanel
from ui.panels.radar_panel import RadarPanel
from ui.panels.server_panel import ServerPanel
from ui.panels.widgets.led_indicator import LedIndicator

# map_view ve visualizer_3d — mevcut dosyalardan
try:
    from map_view import MapView
    HAS_MAP = True
except ImportError:
    HAS_MAP = False

try:
    from visualizer_3d import DroneVisualizer
    HAS_3D = True
except ImportError:
    HAS_3D = False

from core.config import UI_FAST_TIMER_MS, UI_SLOW_TIMER_MS

STYLE = """
QMainWindow, QWidget { background-color: #050a12; color: #e0e0e0;
    font-family: 'Segoe UI', sans-serif; }

QGroupBox {
    background-color: #0c1421;
    border: 1px solid #1c2b42;
    border-radius: 8px;
    margin-top: 14px;
    font-weight: bold;
    color: #00e5ff;
    padding: 8px;
}
QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 4px; }

QLabel#ValBox {
    background-color: #141e2d;
    border: 1px solid #1c2b42;
    border-radius: 4px;
    color: #00ff00;
    font-family: 'Consolas';
    font-size: 14px;
    padding: 4px;
}

QPushButton {
    background-color: #141e2d;
    border: 1px solid #1c2b42;
    border-radius: 4px;
    padding: 8px;
    font-weight: bold;
    color: #e0e0e0;
}
QPushButton:hover { background-color: #1c2b42; border-color: #00e5ff; }
QPushButton#ModeBtn {
    background: #1a237e; color: white; font-size: 11px; padding: 4px;
}
QPushButton#ModeBtn:hover { background: #3949ab; }

QProgressBar {
    border: 1px solid #1c2b42; border-radius: 4px;
    background: #050a12; text-align: center;
}
QProgressBar::chunk {
    background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
        stop:0 #00838f, stop:1 #00e5ff);
}

QTreeWidget { background: #0c1421; border: none; color: #00ff00;
    alternate-background-color: #141e2d; }
QHeaderView::section { background: #1c2b42; color: #888; padding: 3px; border: none; }

QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {
    background: #141e2d; border: 1px solid #1c2b42;
    border-radius: 4px; color: #e0e0e0; padding: 3px;
}

QSplitter::handle { background: #1c2b42; }
"""


class MainWindow(QMainWindow):

    def __init__(
        self,
        state:  SystemState,
        telem:  TelemetryEngine,
        comp:   CompetitionClient,
        video:  VideoEngine,
        recorder: DataRecorder,
        mission_ctrl: MissionController,
        telem_ctrl:   TelemetryController,
    ):
        super().__init__()
        self.state        = state
        self.telem        = telem
        self.comp         = comp
        self.video        = video
        self.recorder     = recorder
        self.mission_ctrl = mission_ctrl
        self.telem_ctrl   = telem_ctrl

        self.setWindowTitle("GÖKTÜRK | SAVAŞAN İHA YER İSTASYONU 2025")
        self.showMaximized()
        self.setStyleSheet(STYLE)

        self._build_ui()
        self._start_timers()

    # ── UI YAPISI ─────────────────────────────────────────────

    def _build_ui(self):
        root = QWidget()
        self.setCentralWidget(root)
        root_layout = QVBoxLayout(root)
        root_layout.setSpacing(8)

        # HEADER
        root_layout.addLayout(self._build_header())

        # BODY: Sol (video+harita) | Orta (parametreler) | Sağ (komutlar)
        body = QHBoxLayout()
        body.setSpacing(10)
        body.addLayout(self._build_left_col(),   stretch=5)
        body.addLayout(self._build_mid_col(),    stretch=2)
        body.addLayout(self._build_right_col(),  stretch=2)
        root_layout.addLayout(body)

    def _build_header(self) -> QHBoxLayout:
        h = QHBoxLayout()
        title = QLabel("GÖKTÜRK KOMUTA MERKEZİ")
        title.setStyleSheet(
            "font-size:20px; font-weight:800; color:white; letter-spacing:2px;"
        )
        self.led_mav = LedIndicator("MAVLINK")
        self.lbl_clock = QLabel("00:00:00")
        self.lbl_clock.setStyleSheet("color:#00e5ff; font-weight:bold; font-size:16px;")

        h.addWidget(title)
        h.addStretch()
        h.addWidget(self.led_mav)
        h.addSpacing(20)
        h.addWidget(self.lbl_clock)
        return h

    def _build_left_col(self) -> QVBoxLayout:
        col = QVBoxLayout()

        # Görüntü / harita swap butonları
        ctrl_row = QHBoxLayout()
        btn_swap = QPushButton("⇅ Ekranları Değiştir")
        btn_swap.setFixedHeight(28)
        btn_swap.clicked.connect(self._swap_views)
        btn_full = QPushButton("⬜ Tam Ekran Video")
        btn_full.setFixedHeight(28)
        btn_full.clicked.connect(lambda: self._splitter.setSizes([1000, 0]))
        btn_rec = QPushButton("⏺ Kayıt Başlat")
        btn_rec.setFixedHeight(28)
        btn_rec.clicked.connect(self._toggle_recording)
        self._btn_rec = btn_rec
        ctrl_row.addWidget(btn_swap)
        ctrl_row.addWidget(btn_full)
        ctrl_row.addWidget(btn_rec)
        col.addLayout(ctrl_row)

        # Splitter: video üst, harita alt
        self._splitter = QSplitter(Qt.Vertical)

        self.lbl_video = QLabel("VİDEO BEKLENİYOR")
        self.lbl_video.setStyleSheet("background:black; border:2px solid #1c2b42;")
        self.lbl_video.setAlignment(Qt.AlignCenter)
        self.lbl_video.setMinimumSize(100, 100)
        self._splitter.addWidget(self.lbl_video)

        if HAS_MAP:
            self.map_view = MapView()
            self._splitter.addWidget(self.map_view)
        else:
            placeholder = QLabel("Harita: map_view.py bulunamadı")
            placeholder.setAlignment(Qt.AlignCenter)
            self._splitter.addWidget(placeholder)

        self._splitter.setSizes([700, 300])
        col.addWidget(self._splitter)
        return col

    def _build_mid_col(self) -> QVBoxLayout:
        col = QVBoxLayout()

        self.flight_panel = FlightPanel()
        col.addWidget(self.flight_panel)

        self.server_panel = ServerPanel(
            self.telem,
            self.comp,
        )
        col.addWidget(self.server_panel)

        col.addStretch()
        return col

    def _build_right_col(self) -> QVBoxLayout:
        col = QVBoxLayout()
        col.setSpacing(6)

        # 3D görselleştirici — üstte sabit kalır
        if HAS_3D:
            self.vis_3d = DroneVisualizer(stl_path="Fenrir.STL")
            self.vis_3d.setFixedHeight(220)
            col.addWidget(self.vis_3d)

        # Sekmeli panel yapısı
        tabs = QTabWidget()
        tabs.setStyleSheet("""
            QTabWidget::pane {
                border: 1px solid #1c2b42;
                background: #0c1421;
                border-radius: 4px;
            }
            QTabBar::tab {
                background: #0c1421;
                color: #888;
                padding: 6px 12px;
                border: 1px solid #1c2b42;
                border-bottom: none;
                font-size: 11px;
                font-weight: bold;
                min-width: 60px;
            }
            QTabBar::tab:selected {
                background: #1c2b42;
                color: #00e5ff;
                border-top: 2px solid #00e5ff;
            }
            QTabBar::tab:hover { color: #e0e0e0; }
        """)

        self.cmd_panel = CommandPanel(
            self.telem,
            log_cb=self.server_panel.add_log
        )
        tabs.addTab(self.cmd_panel, "KOMUT")

        self.mission_panel = MissionPanel(
            self.state,
            self.mission_ctrl,
            log_cb=self.server_panel.add_log
        )
        self.mission_panel.set_qr_fetch_callback(self._fetch_qr_coords)
        tabs.addTab(self.mission_panel, "GÖREV")

        self.radar_panel = RadarPanel()
        tabs.addTab(self.radar_panel, "RADAR")

        col.addWidget(tabs, stretch=1)
        return col

    # ── TIMER'LAR ─────────────────────────────────────────────

    def _start_timers(self):
        self._fast_timer = QTimer()
        self._fast_timer.timeout.connect(self._fast_tick)
        self._fast_timer.start(UI_FAST_TIMER_MS)

        self._slow_timer = QTimer()
        self._slow_timer.timeout.connect(self._slow_tick)
        self._slow_timer.start(UI_SLOW_TIMER_MS)

        self._hss_tick = 0

    def _fast_tick(self):
        """~30 FPS: UI güncelle."""
        self.lbl_clock.setText(time.strftime("%H:%M:%S"))

        # Telemetri parametreleri
        t = self.state.get_telemetry()
        self.flight_panel.refresh(t)

        # 3D görselleştirici
        if HAS_3D:
            self.vis_3d.update_pose(t.roll, t.pitch, t.yaw)

        # Video
        frame = self.video.get_frame()
        if frame is not None:
            self._show_frame(frame)
            if self.recorder.is_recording:
                self.recorder.write(frame, t)

        # Harita
        if HAS_MAP:
            rivals = self.state.get_rivals()
            self.map_view.update_positions(
                {"lat": t.lat, "lon": t.lon, "hdg": t.heading},
                rivals
            )

        # Görev paneli
        mission = self.state.get_mission()
        self.mission_panel.refresh(t, mission)

    def _slow_tick(self):
        """1 Hz: telemetri gönder + rakip güncelle."""
        # Önce telemetri al ve gönder
        self.telem_ctrl.tick()
        # Sonra görev kontrolü (güncel telem için)
        telem = self.state.get_telemetry()
        self.mission_ctrl.tick(telem)

        # Radar
        rivals = self.state.get_rivals()
        self.radar_panel.refresh(rivals)

        # HSS periyodik çekme (her 5 saniyede bir, arka planda)
        self._hss_tick += 1
        if self._hss_tick % 5 == 0 and self.comp.logged_in:
            threading.Thread(target=self._fetch_hss_bg, daemon=True).start()

        # HSS harita güncellemesi (her slow_tick'te ana thread'den)
        if HAS_MAP:
            self.map_view.update_hss_zones(self.state.get_hss())

        # Server LED
        self.server_panel.led_server.set_state(self.comp.logged_in)

        # Bağlantı durumu state güncelle
        self.state.set_mavlink_connected(self.telem.is_connected())
        self.state.set_server_connected(self.comp.logged_in)

    # ── YARDIMCILAR ───────────────────────────────────────────

    def _show_frame(self, frame):
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        h, w, ch = rgb.shape
        img = QImage(rgb.data, w, h, ch * w, QImage.Format_RGB888)
        self.lbl_video.setPixmap(
            QPixmap.fromImage(img).scaled(
                self.lbl_video.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation
            )
        )

    def _swap_views(self):
        if self._splitter.count() < 2:
            return
        sizes = self._splitter.sizes()
        w0 = self._splitter.widget(0)
        w1 = self._splitter.widget(1)
        w0.setParent(None)
        w1.setParent(None)
        self._splitter.addWidget(w1)
        self._splitter.addWidget(w0)
        self._splitter.setSizes(sizes)

    def _toggle_recording(self):
        if not self.recorder.is_recording:
            frame = self.video.get_latest_frame() if hasattr(self.video, 'get_latest_frame') else None
            h, w = (480, 640) if frame is None else frame.shape[:2]
            self.recorder.start(w, h)
            self._btn_rec.setText("⏹ Kaydı Durdur")
            self._btn_rec.setStyleSheet("background:#b71c1c; color:white; padding:4px;")
        else:
            self.recorder.stop()
            self._btn_rec.setText("⏺ Kayıt Başlat")
            self._btn_rec.setStyleSheet("")

    def _fetch_hss_bg(self):
        """Arka plan thread — sadece state'i günceller, harita ana thread'den çizilir."""
        hss = self.comp.get_hss_coordinates()
        if hss:
            zones = hss.get("hss_koordinat_bilgileri", [])
            self.state.update_hss(zones)

    def _fetch_qr_coords(self):
        data = self.comp.get_qr_coordinates()
        if data:
            lat = data.get("qrEnlem", 0)
            lon = data.get("qrBoylam", 0)
            self.mission_panel.update_qr_label(lat, lon)
            if HAS_MAP and (lat or lon):
                self.map_view.update_qr_marker(lat, lon)
            # HSS de çek
            hss = self.comp.get_hss_coordinates()
            if hss and HAS_MAP:
                zones = hss.get("hss_koordinat_bilgileri", [])
                self.state.update_hss(zones)
                self.map_view.update_hss_zones(zones)
        else:
            self.server_panel.add_log("QR koordinatı alınamadı", "ERROR")