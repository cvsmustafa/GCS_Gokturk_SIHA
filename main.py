"""
main.py
-------
GÖKTÜRK Yer İstasyonu — Entry Point

Kullanım:
  python main.py

Bağlantı modu değiştirmek için core/config.py'yi düzenleyin:
  MAVLINK_MODE = "server"  # Script dinler, MP bağlanır (varsayılan)
  MAVLINK_MODE = "client"  # Script MP'nin server'ına bağlanır
  MAVLINK_MODE = "udp"     # UDP (SiK radyo, SITL)
"""

import sys
from PyQt5.QtWidgets import QApplication

# from core.config import MAV_CONNECTION, VIDEO_PORT
from core.config import VIDEO_PORT
from core.system_state import SystemState
from services.telemetry_engine import TelemetryEngine
from services.competition_client import CompetitionClient
from services.video_engine import VideoEngine
from services.recorder import DataRecorder
from controllers.mission_controller import MissionController
from controllers.telemetry_controller import TelemetryController
from ui.main_window import MainWindow


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Göktürk GCS")

    # ── Çekirdek bileşenler ───────────────────────────────────
    state    = SystemState()
    comp     = CompetitionClient(log_cb=None)      # ServerPanel kendi log_cb'ini bağlar
    video    = VideoEngine()
    recorder = DataRecorder()

    # ── Telemetri engine — bağlantı panelden başlatılır ────────
    # Kullanıcı ServerPanel'deki MAVLink bağlan butonuna basar
    telem = TelemetryEngine(
        on_connect=lambda: state.set_mavlink_connected(True),
        on_disconnect=lambda: state.set_mavlink_connected(False),
    )

    # ── Video ─────────────────────────────────────────────────
    video.start(VIDEO_PORT)

    # ── Controllerlar ─────────────────────────────────────────
    telem_ctrl   = TelemetryController(state, telem, comp)
    mission_ctrl = MissionController(state, comp)

    # ── Ana pencere ───────────────────────────────────────────
    window = MainWindow(
        state        = state,
        telem        = telem,
        comp         = comp,
        video        = video,
        recorder     = recorder,
        mission_ctrl = mission_ctrl,
        telem_ctrl   = telem_ctrl,
    )

    # ServerPanel log callback'ini bağla
    comp.log_cb = window.server_panel.add_log
    mission_ctrl._log = window.server_panel.add_log
    telem_ctrl.log_cb = window.server_panel.add_log

    window.show()

    ret = app.exec_()

    # ── Temiz kapatma ─────────────────────────────────────────
    telem.stop()
    video.stop()
    comp.stop()
    if recorder.is_recording:
        recorder.stop()

    sys.exit(ret)


if __name__ == "__main__":
    main()