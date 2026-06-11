"""
ui/panels/flight_panel.py
--------------------------
Uçuş parametreleri paneli: roll, pitch, yaw, irtifa, hız, batarya, mod.
"""

from PyQt5.QtWidgets import QGroupBox, QVBoxLayout, QLabel, QProgressBar
from PyQt5.QtCore import Qt

from ui.panels.widgets.param_box import ParamBox
from core.system_state import TelemetryData


class FlightPanel(QGroupBox):

    def __init__(self):
        super().__init__("UÇUŞ PARAMETRELERİ")

        layout = QVBoxLayout(self)

        self.p_roll  = ParamBox("ROLL",    "°")
        self.p_pitch = ParamBox("PITCH",   "°")
        self.p_yaw   = ParamBox("YAW",     "°")
        self.p_hdg   = ParamBox("YÖN",     "°")
        self.p_alt   = ParamBox("İRTİFA",  " m")
        self.p_spd   = ParamBox("HIZ",     " m/s")
        self.p_volt  = ParamBox("VOLTAJ",  " V")
        self.p_mode  = ParamBox("MOD",     "")

        for p in [
            self.p_roll, self.p_pitch, self.p_yaw, self.p_hdg,
            self.p_alt, self.p_spd, self.p_volt, self.p_mode
        ]:
            layout.addWidget(p)

        layout.addSpacing(6)
        layout.addWidget(QLabel("BATARYA %"))
        self.bar_batt = QProgressBar()
        self.bar_batt.setRange(0, 100)
        self.bar_batt.setFixedHeight(14)
        layout.addWidget(self.bar_batt)

    def refresh(self, t: TelemetryData):
        self.p_roll.set_value(t.roll)
        self.p_pitch.set_value(t.pitch)
        self.p_yaw.set_value(t.yaw)
        self.p_hdg.set_value(t.heading)
        self.p_alt.set_value(t.alt)
        self.p_spd.set_value(t.groundspeed)
        self.p_volt.set_value(t.voltage)
        self.p_mode.set_value(t.flight_mode)
        self.bar_batt.setValue(t.battery_pct)

        # Düşük batarya uyarısı
        self.p_volt.set_alert(t.battery_pct < 20)