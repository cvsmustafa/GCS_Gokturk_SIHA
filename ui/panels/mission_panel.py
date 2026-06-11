"""
ui/panels/mission_panel.py
---------------------------
Kilitlenme ve Kamikaze görev paneli.
Sadece UI — iş mantığı MissionController'da.
"""

from PyQt5.QtWidgets import (
    QGroupBox, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QProgressBar, QLineEdit
)
from PyQt5.QtCore import Qt
from typing import Callable, Optional

from core.system_state import SystemState, TelemetryData, MissionState
from controllers.mission_controller import MissionController
from core.config import LOCK_REQUIRED_SEC


class MissionPanel(QGroupBox):

    def __init__(
        self,
        state:   SystemState,
        mission_ctrl: MissionController,
        log_cb:  Optional[Callable] = None
    ):
        super().__init__("GÖREV KONTROLÜ")
        self.state        = state
        self.mission_ctrl = mission_ctrl
        self.log_cb       = log_cb
        self._build_ui()

    def _log(self, msg: str, level: str = "INFO"):
        if self.log_cb:
            self.log_cb(msg, level)

    def _build_ui(self):
        layout = QVBoxLayout(self)

        # ── KİLİTLENME ────────────────────────────────────────
        lock_group = QGroupBox(f"OTOMATİK KİLİTLENME ({LOCK_REQUIRED_SEC}s)")
        ll = QVBoxLayout(lock_group)

        self.lbl_lock = QLabel("HEDEF TARANIYOR...")
        self.lbl_lock.setAlignment(Qt.AlignCenter)
        self.lbl_lock.setStyleSheet("color:#aaa; font-size:12px;")

        self.bar_lock = QProgressBar()
        self.bar_lock.setRange(0, int(LOCK_REQUIRED_SEC * 10))
        self.bar_lock.setFixedHeight(12)

        self.btn_auto_lock = QPushButton("OTOMATİK BİLDİRİM: KAPALI")
        self.btn_auto_lock.clicked.connect(self._toggle_lock)
        self.btn_auto_lock.setStyleSheet(
            "background:#141e2d; color:#aaa; padding:6px; border-radius:4px;"
        )

        ll.addWidget(self.lbl_lock)
        ll.addWidget(self.bar_lock)
        ll.addWidget(self.btn_auto_lock)
        layout.addWidget(lock_group)

        # ── KAMİKAZE ─────────────────────────────────────────
        kami_group = QGroupBox("KAMİKAZE GÖREVİ")
        kl = QVBoxLayout(kami_group)

        self.btn_auto_kami = QPushButton("OTOMATİK KAMİKAZE: AKTİF")
        self.btn_auto_kami.clicked.connect(self._toggle_kamikaze)
        self.btn_auto_kami.setStyleSheet(
            "background:#1b5e20; color:white; font-weight:bold; "
            "padding:6px; border-radius:4px;"
        )

        self.lbl_kami = QLabel("Bekleniyor...")
        self.lbl_kami.setAlignment(Qt.AlignCenter)
        self.lbl_kami.setStyleSheet("color:#aaa; font-size:11px;")

        # QR koordinat butonu
        self.btn_qr_coord = QPushButton("QR Koordinatını Al")
        self.btn_qr_coord.setStyleSheet(
            "background:#1a237e; color:white; padding:5px; border-radius:4px;"
        )
        self.btn_qr_coord.clicked.connect(self._get_qr_coords)

        self.lbl_qr_coords = QLabel("QR: —")
        self.lbl_qr_coords.setAlignment(Qt.AlignCenter)
        self.lbl_qr_coords.setStyleSheet("color:#ffa726; font-size:10px;")

        # Manuel test
        test_row = QHBoxLayout()
        self.txt_qr_manual = QLineEdit()
        self.txt_qr_manual.setPlaceholderText("Manuel QR metni (test)")
        self.txt_qr_manual.setStyleSheet(
            "background:#141e2d; color:white; padding:4px; font-size:10px;"
        )
        btn_manual = QPushButton("Gönder")
        btn_manual.setFixedWidth(60)
        btn_manual.setStyleSheet(
            "background:#4a148c; color:white; padding:4px; border-radius:4px;"
        )
        btn_manual.clicked.connect(self._manual_kamikaze)
        test_row.addWidget(self.txt_qr_manual)
        test_row.addWidget(btn_manual)

        kl.addWidget(self.btn_auto_kami)
        kl.addWidget(self.lbl_kami)
        kl.addWidget(self.btn_qr_coord)
        kl.addWidget(self.lbl_qr_coords)
        kl.addLayout(test_row)
        layout.addWidget(kami_group)

    # ── REFRESH ───────────────────────────────────────────────

    def refresh(self, telem: TelemetryData, mission: MissionState):
        # Kilitlenme — controller'dan süreyi al
        lock_dur = self.mission_ctrl.get_lock_duration()
        if telem.lock_active and lock_dur > 0:
            reported = self.mission_ctrl.is_lock_reported()
            if reported:
                self.lbl_lock.setText("✓ KİLİTLENME BİLDİRİLDİ")
                self.lbl_lock.setStyleSheet("color:#00ff00; font-weight:bold;")
            else:
                self.lbl_lock.setText(f"KİLİT: HEDEFTE! ({lock_dur:.1f}s)")
                self.lbl_lock.setStyleSheet("color:#ff1744; font-weight:bold;")
            self.bar_lock.setValue(int(lock_dur * 10))
        else:
            self.lbl_lock.setText("HEDEF TARANIYOR...")
            self.lbl_lock.setStyleSheet("color:#aaa;")
            self.bar_lock.setValue(0)

        # Kamikaze — controller'dan al
        if self.mission_ctrl.is_kamikaze_active():
            kami_dur = self.mission_ctrl.get_kamikaze_duration()
            qr = mission.kamikaze_qr_text or "?"
            if self.mission_ctrl.is_kamikaze_reported():
                self.lbl_kami.setText(f"✓ BİLDİRİLDİ: {qr}")
                self.lbl_kami.setStyleSheet("color:#00ff00; font-weight:bold;")
            else:
                self.lbl_kami.setText(f"DALIŞ: {qr} ({kami_dur:.1f}s)")
                self.lbl_kami.setStyleSheet("color:#ff1744; font-weight:bold;")
        else:
            self.lbl_kami.setText("Bekleniyor...")
            self.lbl_kami.setStyleSheet("color:#aaa;")

    # ── SLOTLAR ───────────────────────────────────────────────

    def _toggle_lock(self):
        val = self.mission_ctrl.toggle_auto_lock()
        if val:
            self.btn_auto_lock.setText("OTOMATİK BİLDİRİM: AKTİF")
            self.btn_auto_lock.setStyleSheet(
                "background:#1b5e20; color:white; padding:6px; border-radius:4px;"
            )
        else:
            self.btn_auto_lock.setText("OTOMATİK BİLDİRİM: KAPALI")
            self.btn_auto_lock.setStyleSheet(
                "background:#141e2d; color:#aaa; padding:6px; border-radius:4px;"
            )

    def _toggle_kamikaze(self):
        val = self.mission_ctrl.toggle_auto_kamikaze()
        if val:
            self.btn_auto_kami.setText("OTOMATİK KAMİKAZE: AKTİF")
            self.btn_auto_kami.setStyleSheet(
                "background:#1b5e20; color:white; font-weight:bold; "
                "padding:6px; border-radius:4px;"
            )
        else:
            self.btn_auto_kami.setText("OTOMATİK KAMİKAZE: KAPALI")
            self.btn_auto_kami.setStyleSheet(
                "background:#b71c1c; color:white; font-weight:bold; "
                "padding:6px; border-radius:4px;"
            )

    def _get_qr_coords(self):
        # comp'a erişim için signal/slot kullanmak lazım
        # Şimdilik parent'tan alıyoruz; main_window bağlar
        if self._qr_fetch_cb:
            self._qr_fetch_cb()

    def set_qr_fetch_callback(self, cb: Callable):
        """main_window buraya QR koordinat alma fonksiyonunu bağlar."""
        self._qr_fetch_cb = cb

    def update_qr_label(self, lat: float, lon: float):
        self.lbl_qr_coords.setText(f"QR: {lat:.6f}, {lon:.6f}")
        self.lbl_qr_coords.setStyleSheet("color:#00ff00; font-size:10px;")

    def _manual_kamikaze(self):
        text = self.txt_qr_manual.text().strip()
        if not text:
            self._log("Manuel kamikaze: QR metni boş!", "ERROR")
            return
        if self.mission_ctrl.send_kamikaze_manual(text):
            self.txt_qr_manual.clear()

    # default callback guard
    _qr_fetch_cb: Optional[Callable] = None