"""
ui/panels/command_panel.py
---------------------------
İHA Komut Paneli.

Bilinen kısayollar + özel komut satırı:
  send_command(cmd_id, p1..p7) ile herhangi bir MAVLink komutu.
"""

from PyQt5.QtWidgets import (
    QGroupBox, QVBoxLayout, QHBoxLayout,
    QPushButton, QSpinBox, QLineEdit, QLabel,
    QDoubleSpinBox, QComboBox, QSizePolicy
)
from PyQt5.QtCore import Qt
from typing import Callable, Optional


class CommandPanel(QGroupBox):

    def __init__(self, telem_engine, log_cb: Optional[Callable] = None):
        super().__init__("İHA KOMUTLARI")
        self.telem  = telem_engine
        self.log_cb = log_cb
        self._build_ui()

    def _log(self, msg: str, level: str = "INFO"):
        if self.log_cb:
            self.log_cb(msg, level)

    def _build_ui(self):
        layout = QVBoxLayout(self)

        # ── ARM / DISARM ──────────────────────────────────────
        arm_row = QHBoxLayout()
        self.btn_arm    = self._btn("ARM",    "#1b5e20", self._arm)
        self.btn_disarm = self._btn("DISARM", "#b71c1c", self._disarm)
        arm_row.addWidget(self.btn_arm)
        arm_row.addWidget(self.btn_disarm)
        layout.addLayout(arm_row)

        # ── MOD SATIRLARI ─────────────────────────────────────
        modes1 = ["MANUAL", "FBWA", "FBWB", "STABILIZE"]
        modes2 = ["AUTO", "GUIDED", "LOITER", "CRUISE"]
        modes3 = ["RTL", "QHOVER", "QLOITER", "QLAND"]

        for modes in [modes1, modes2, modes3]:
            row = QHBoxLayout()
            for m in modes:
                b = QPushButton(m)
                b.setObjectName("ModeBtn")
                b.setFixedHeight(28)
                mode_name = m
                b.clicked.connect(lambda _, mn=mode_name: self._set_mode(mn))
                row.addWidget(b)
            layout.addLayout(row)

        # ── KALLIŞ ────────────────────────────────────────────
        to_row = QHBoxLayout()
        to_row.addWidget(QLabel("Kalkış irtifası:"))
        self.spin_takeoff_alt = QSpinBox()
        self.spin_takeoff_alt.setRange(5, 300)
        self.spin_takeoff_alt.setValue(50)
        self.spin_takeoff_alt.setSuffix(" m")
        self.btn_takeoff = self._btn("KALLIŞ", "#1a237e",
                                     lambda: self.telem.takeoff(self.spin_takeoff_alt.value()))
        to_row.addWidget(self.spin_takeoff_alt)
        to_row.addWidget(self.btn_takeoff)
        layout.addLayout(to_row)

        # ── HIZ ───────────────────────────────────────────────
        spd_row = QHBoxLayout()
        spd_row.addWidget(QLabel("Hız:"))
        self.spin_speed = QDoubleSpinBox()
        self.spin_speed.setRange(0, 50)
        self.spin_speed.setValue(15)
        self.spin_speed.setSuffix(" m/s")
        btn_spd = self._btn("AYARLA", "#1a237e",
                            lambda: self.telem.set_speed(self.spin_speed.value()))
        spd_row.addWidget(self.spin_speed)
        spd_row.addWidget(btn_spd)
        layout.addLayout(spd_row)

        # ── GOTO ─────────────────────────────────────────────
        goto_label = QLabel("GOTO (Lat, Lon, Alt)")
        goto_label.setStyleSheet("color:#888; font-size:11px;")
        layout.addWidget(goto_label)

        goto_row = QHBoxLayout()
        self.txt_goto_lat = QLineEdit(); self.txt_goto_lat.setPlaceholderText("Enlem")
        self.txt_goto_lon = QLineEdit(); self.txt_goto_lon.setPlaceholderText("Boylam")
        self.txt_goto_alt = QLineEdit(); self.txt_goto_alt.setPlaceholderText("İrtifa")
        self.txt_goto_alt.setText("50")
        btn_goto = self._btn("GİT", "#1a237e", self._goto)
        goto_row.addWidget(self.txt_goto_lat)
        goto_row.addWidget(self.txt_goto_lon)
        goto_row.addWidget(self.txt_goto_alt)
        goto_row.addWidget(btn_goto)
        layout.addLayout(goto_row)

        # ── ÖZEL KOMUT ────────────────────────────────────────
        custom_label = QLabel("Özel MAVLink Komutu")
        custom_label.setStyleSheet("color:#888; font-size:11px; margin-top:6px;")
        layout.addWidget(custom_label)

        cmd_row = QHBoxLayout()
        self.txt_cmd_id = QLineEdit()
        self.txt_cmd_id.setPlaceholderText("CMD ID (örn: 183)")
        self.txt_cmd_id.setFixedWidth(100)
        layout.addWidget(custom_label)

        param_row = QHBoxLayout()
        self.cmd_params = []
        for i in range(7):
            sp = QDoubleSpinBox()
            sp.setRange(-999999, 999999)
            sp.setValue(0)
            sp.setDecimals(2)
            sp.setFixedWidth(72)
            sp.setPrefix(f"p{i+1}:")
            self.cmd_params.append(sp)
            param_row.addWidget(sp)

        btn_custom = self._btn("GÖNDER", "#4a148c", self._send_custom)

        layout.addWidget(self.txt_cmd_id)
        layout.addLayout(param_row)
        layout.addWidget(btn_custom)

    # ── YARDIMCI ─────────────────────────────────────────────

    def _btn(self, text: str, color: str, slot) -> QPushButton:
        b = QPushButton(text)
        b.setStyleSheet(
            f"background:{color}; color:white; font-weight:bold; "
            "padding:6px; border-radius:4px;"
        )
        b.clicked.connect(slot)
        return b

    # ── SLOTLAR ───────────────────────────────────────────────

    def _arm(self):
        if self.telem.arm(True):
            self._log("ARM komutu gönderildi", "SEND")

    def _disarm(self):
        if self.telem.arm(False):
            self._log("DISARM komutu gönderildi", "SEND")

    def _set_mode(self, mode: str):
        if self.telem.set_mode(mode):
            self._log(f"Mod: {mode}", "SEND")

    def _goto(self):
        try:
            lat = float(self.txt_goto_lat.text())
            lon = float(self.txt_goto_lon.text())
            alt = float(self.txt_goto_alt.text())
            self.telem.goto(lat, lon, alt)
            self._log(f"GOTO {lat:.5f},{lon:.5f} @{alt}m", "SEND")
        except ValueError:
            self._log("GOTO: geçersiz koordinat", "ERROR")

    def _send_custom(self):
        try:
            cmd_id = int(self.txt_cmd_id.text())
            params = [sp.value() for sp in self.cmd_params]
            ok = self.telem.send_command(cmd_id, *params)
            if ok:
                self._log(
                    f"Özel komut gönderildi: {cmd_id} "
                    f"params={[round(p,2) for p in params]}", "SEND"
                )
        except ValueError:
            self._log("Özel komut: geçersiz CMD ID", "ERROR")