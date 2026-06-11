from PyQt5.QtWidgets import QLabel


class LedIndicator(QLabel):
    """● Renkli durum göstergesi."""

    def __init__(self, label: str = ""):
        super().__init__(f"● {label}")
        self._label = label
        self.set_state(False)

    def set_state(self, active: bool, color_on: str = "#00ff00", color_off: str = "#ff0000"):
        color = color_on if active else color_off
        self.setStyleSheet(f"color:{color}; font-weight:bold;")