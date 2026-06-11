"""
ui/panels/telemetry_panel.py
-----------------------------
Uçuş parametrelerini gösteren sol orta panel.
"""
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QGroupBox, QHBoxLayout, QLabel, QProgressBar, QVBoxLayout, QWidget,
)

from core.system_state import TelemetryData


class _ParamRow(QWidget):
    def __init__(self, title: str, unit: str = ""):
        super().__init__()
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 2, 0, 2)
        self._unit = unit

        lbl = QLabel(title)
        lbl.setStyleSheet("color:#888; font-size:11px; font-weight:bold;")

        self.val = QLabel(f"—{unit}")
        self.val.setObjectName("ValBox")
        self.val.setAlignment(Qt.AlignCenter)
        self.val.setFixedWidth(110)

        lay.addWidget(lbl)
        lay.addStretch()
        lay.addWidget(self.val)

    def set(self, text: str):
        self.val.setText(text)


class TelemetryPanel(QGroupBox):

    def __init__(self):
        super().__init__("UÇUŞ PARAMETRELERİ")
        lay = QVBoxLayout(self)

        self.p_roll  = _ParamRow("ROLL",    "°")
        self.p_pitch = _ParamRow("PITCH",   "°")
        self.p_yaw   = _ParamRow("YAW",     "°")
        self.p_hdg   = _ParamRow("HEADING", "°")
        self.p_alt   = _ParamRow("İRTİFA",  " m")
        self.p_gs    = _ParamRow("YER HIZI"," m/s")
        self.p_as    = _ParamRow("HAVA HIZI"," m/s")
        self.p_volt  = _ParamRow("BATARYA", " V")
        self.p_mode  = _ParamRow("MOD",     "")
        self.p_gps   = _ParamRow("GPS",     "")

        for p in [
            self.p_roll, self.p_pitch, self.p_yaw, self.p_hdg,
            self.p_alt, self.p_gs, self.p_as,
            self.p_volt, self.p_mode, self.p_gps,
        ]:
            lay.addWidget(p)

        lay.addSpacing(6)
        lay.addWidget(QLabel("BATARYA %"))
        self.bar_batt = QProgressBar()
        self.bar_batt.setMaximum(100)
        lay.addWidget(self.bar_batt)

    def update(self, t: TelemetryData, connected: bool):
        if not connected:
            self.p_mode.set("BAĞLANTI YOK")
            return

        self.p_roll.set(f"{t.roll:+.1f}°")
        self.p_pitch.set(f"{t.pitch:+.1f}°")
        self.p_yaw.set(f"{t.yaw:+.1f}°")
        self.p_hdg.set(f"{t.heading:.0f}°")
        self.p_alt.set(f"{t.alt:.1f} m")
        self.p_gs.set(f"{t.groundspeed:.1f} m/s")
        self.p_as.set(f"{t.airspeed:.1f} m/s")
        self.p_volt.set(f"{t.voltage:.2f} V")
        self.p_mode.set(f"{'✓ARM' if t.is_armed else 'DISARM'} {t.flight_mode}")
        self.p_gps.set(f"FIX:{t.gps_fix} SAT:{t.satellites}")
        self.bar_batt.setValue(t.battery_pct)
        # Renk kodlaması
        color = "#00ff00" if t.battery_pct > 30 else ("#ffaa00" if t.battery_pct > 15 else "#ff1744")
        self.bar_batt.setStyleSheet(
            f"QProgressBar::chunk {{ background: {color}; }}"
        )