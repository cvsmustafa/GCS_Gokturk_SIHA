from PyQt5.QtWidgets import QWidget, QHBoxLayout, QLabel
from PyQt5.QtCore import Qt


class ParamBox(QWidget):
    """Başlık + değer çifti widget'ı."""

    def __init__(self, title: str, unit: str = ""):
        super().__init__()
        self._unit = unit
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 2, 0, 2)

        self._lbl_title = QLabel(title)
        self._lbl_title.setStyleSheet(
            "color:#888; font-size:11px; font-weight:bold;"
        )

        self._lbl_val = QLabel(f"0.0{unit}")
        self._lbl_val.setObjectName("ValBox")
        self._lbl_val.setAlignment(Qt.AlignCenter)
        self._lbl_val.setFixedWidth(110)

        layout.addWidget(self._lbl_title)
        layout.addStretch()
        layout.addWidget(self._lbl_val)

    def set_value(self, val):
        if isinstance(val, float):
            self._lbl_val.setText(f"{val:.1f}{self._unit}")
        else:
            self._lbl_val.setText(f"{val}{self._unit}")

    def set_alert(self, active: bool):
        if active:
            self._lbl_val.setStyleSheet(
                "background:#b71c1c; border-radius:4px; "
                "color:#fff; font-family:Consolas; font-size:14px; padding:4px;"
            )
        else:
            self._lbl_val.setStyleSheet("")