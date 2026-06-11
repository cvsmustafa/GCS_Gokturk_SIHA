"""
ui/panels/server_panel.py
--------------------------
İki bölüm:
  1. MAVLink Bağlantısı  — mod, port/IP seç → BAĞLAN
  2. Yarışma Sunucusu    — kullanıcı adı/şifre → GİRİŞ
  3. İletişim Logu
"""

import datetime
import threading
from PyQt5.QtWidgets import (
    QGroupBox, QVBoxLayout, QHBoxLayout,
    QLabel, QLineEdit, QPushButton, QTextEdit, QComboBox, QSpinBox
)
from PyQt5.QtCore import pyqtSignal, QObject
from typing import Callable, Optional

from services.competition_client import CompetitionClient
from services.telemetry_engine import TelemetryEngine
from ui.panels.widgets.led_indicator import LedIndicator
from core.config import MAVLINK_PORT, MAVLINK_HOST, SERVER_BASE_URL


# Qt sinyali için yardımcı sınıf (thread'den UI güncelleme)
class _Signals(QObject):
    mav_connected    = pyqtSignal()
    mav_disconnected = pyqtSignal()
    log_msg          = pyqtSignal(str, str)


class ServerPanel(QGroupBox):

    def __init__(
        self,
        telem:  TelemetryEngine,
        comp:   CompetitionClient,
        log_cb: Optional[Callable] = None,
    ):
        super().__init__("BAĞLANTI & İLETİŞİM")
        self.telem  = telem
        self.comp   = comp
        self.log_cb = log_cb
        self._default_url = SERVER_BASE_URL

        self._sig = _Signals()
        self._sig.mav_connected.connect(self._on_mav_connected)
        self._sig.mav_disconnected.connect(self._on_mav_disconnected)
        self._sig.log_msg.connect(self.add_log)

        # TelemetryEngine callback'lerini bağla
        self.telem.on_connect    = lambda: self._sig.mav_connected.emit()
        self.telem.on_disconnect = lambda: self._sig.mav_disconnected.emit()

        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(6)

        # ── MAVLink BAĞLANTI ──────────────────────────────────
        mav_group = QGroupBox("MAVLink")
        mav_group.setStyleSheet(
            "QGroupBox { font-size:11px; color:#00e5ff; "
            "border:1px solid #1c2b42; border-radius:6px; margin-top:10px; padding:6px; }"
        )
        ml = QVBoxLayout(mav_group)
        ml.setSpacing(4)

        # Mod seçici
        mode_row = QHBoxLayout()
        mode_row.addWidget(QLabel("Mod:"))
        self.cmb_mode = QComboBox()
        self.cmb_mode.addItems(["server", "client", "udp"])
        self.cmb_mode.setFixedWidth(80)
        self.cmb_mode.currentTextChanged.connect(self._on_mode_change)
        mode_row.addWidget(self.cmb_mode)
        mode_row.addStretch()
        ml.addLayout(mode_row)

        # Port
        port_row = QHBoxLayout()
        port_row.addWidget(QLabel("Port:"))
        self.spin_port = QSpinBox()
        self.spin_port.setRange(1024, 65535)
        self.spin_port.setValue(MAVLINK_PORT)
        self.spin_port.setFixedWidth(80)
        port_row.addWidget(self.spin_port)
        port_row.addStretch()
        ml.addLayout(port_row)

        # IP (sadece client/udp modunda)
        self.ip_row = QHBoxLayout()
        self.ip_row.addWidget(QLabel("IP:"))
        self.txt_ip = QLineEdit(MAVLINK_HOST)
        self.txt_ip.setFixedWidth(130)
        self.txt_ip.setPlaceholderText("192.168.1.x")
        self.ip_row.addWidget(self.txt_ip)
        self.ip_row.addStretch()
        ml.addLayout(self.ip_row)

        # Bağlan butonu + LED
        mav_btn_row = QHBoxLayout()
        self.btn_mav = QPushButton("✈ MAVLink BAĞLAN")
        self.btn_mav.setStyleSheet(
            "background:#1565C0; color:white; font-weight:bold; "
            "padding:7px; border-radius:4px;"
        )
        self.btn_mav.clicked.connect(self._connect_mavlink)

        self.btn_mav_disconnect = QPushButton("Kes")
        self.btn_mav_disconnect.setFixedWidth(45)
        self.btn_mav_disconnect.setStyleSheet(
            "background:#424242; color:#aaa; padding:7px; border-radius:4px;"
        )
        self.btn_mav_disconnect.clicked.connect(self._disconnect_mavlink)
        self.btn_mav_disconnect.setEnabled(False)

        self.led_mav = LedIndicator("MAV")
        mav_btn_row.addWidget(self.btn_mav)
        mav_btn_row.addWidget(self.btn_mav_disconnect)
        mav_btn_row.addSpacing(6)
        mav_btn_row.addWidget(self.led_mav)
        ml.addLayout(mav_btn_row)

        # Durum etiketi
        self.lbl_mav_status = QLabel("Bağlı değil")
        self.lbl_mav_status.setStyleSheet("color:#888; font-size:10px;")
        ml.addWidget(self.lbl_mav_status)

        layout.addWidget(mav_group)

        # ── SUNUCU GİRİŞİ ─────────────────────────────────────
        srv_group = QGroupBox("Yarışma Sunucusu")
        srv_group.setStyleSheet(
            "QGroupBox { font-size:11px; color:#00e5ff; "
            "border:1px solid #1c2b42; border-radius:6px; margin-top:10px; padding:6px; }"
        )
        sl = QVBoxLayout(srv_group)
        sl.setSpacing(4)

        # Sunucu URL
        url_row = QHBoxLayout()
        url_row.addWidget(QLabel("URL:"))
        self.txt_url = QLineEdit(SERVER_BASE_URL)
        self.txt_url.setPlaceholderText("http://192.168.x.x:5000")
        self.txt_url.setMinimumWidth(200)
        self.txt_url.editingFinished.connect(self._update_server_url)
        url_row.addWidget(self.txt_url)
        sl.addLayout(url_row)

        login_row = QHBoxLayout()
        self.txt_user = QLineEdit()
        self.txt_user.setPlaceholderText("Kullanıcı adı")
        self.txt_user.setFixedWidth(110)

        self.txt_pass = QLineEdit()
        self.txt_pass.setPlaceholderText("Şifre")
        self.txt_pass.setEchoMode(QLineEdit.Password)
        self.txt_pass.setFixedWidth(90)

        self.btn_login = QPushButton("GİRİŞ")
        self.btn_login.setStyleSheet(
            "background:#006064; color:white; font-weight:bold; "
            "padding:7px 10px; border-radius:4px;"
        )
        self.btn_login.clicked.connect(self._login)

        self.led_server = LedIndicator("SRV")
        login_row.addWidget(self.txt_user)
        login_row.addWidget(self.txt_pass)
        login_row.addWidget(self.btn_login)
        login_row.addSpacing(6)
        login_row.addWidget(self.led_server)
        sl.addLayout(login_row)

        layout.addWidget(srv_group)

        # ── LOG ───────────────────────────────────────────────
        self.log_box = QTextEdit()
        self.log_box.setReadOnly(True)
        self.log_box.setMinimumHeight(140)
        self.log_box.setStyleSheet(
            "QTextEdit {"
            "  background:#000; color:#00ff00; "
            "  font-family:'Courier New',monospace; font-size:10px; "
            "  border:1px solid #1c2b42;"
            "}"
        )
        btn_clear = QPushButton("Logu Temizle")
        btn_clear.setFixedHeight(22)
        btn_clear.setStyleSheet("font-size:10px;")
        btn_clear.clicked.connect(self.log_box.clear)

        layout.addWidget(self.log_box)
        layout.addWidget(btn_clear)

        # Başlangıçta IP satırını gizle (server modunda IP gerekmez)
        self._on_mode_change("server")

    # ── MAVLink bağlantı ─────────────────────────────────────

    def _on_mode_change(self, mode: str):
        """server modunda IP satırı gereksiz — gizle."""
        show_ip = mode in ("client", "udp")
        for i in range(self.ip_row.count()):
            w = self.ip_row.itemAt(i).widget()
            if w:
                w.setVisible(show_ip)

    def _connect_mavlink(self):
        mode = self.cmb_mode.currentText()
        port = self.spin_port.value()
        host = self.txt_ip.text().strip() or MAVLINK_HOST

        self.btn_mav.setEnabled(False)
        self.btn_mav.setText("Bağlanıyor...")
        self.lbl_mav_status.setText(
            f"{'Dinleniyor' if mode == 'server' else 'Bağlanıyor'}: "
            f"{host if mode != 'server' else '0.0.0.0'}:{port}"
        )
        self.add_log(f"MAVLink {mode} → port {port}", "INFO")

        def _run():
            ok = self.telem.start(port=port, mode=mode, host=host)
            if not ok:
                self._sig.log_msg.emit("MAVLink bağlantısı başarısız!", "ERROR")
                self._sig.mav_disconnected.emit()

        threading.Thread(target=_run, daemon=True).start()

    def _disconnect_mavlink(self):
        self.telem.stop()
        self._on_mav_disconnected()
        self.add_log("MAVLink bağlantısı kesildi", "INFO")

    def _on_mav_connected(self):
        """TelemetryEngine on_connect callback'inden sinyal ile çağrılır."""
        self.led_mav.set_state(True)
        self.btn_mav.setText("✈ BAĞLANDI")
        self.btn_mav.setStyleSheet(
            "background:#1b5e20; color:white; font-weight:bold; "
            "padding:7px; border-radius:4px;"
        )
        self.btn_mav.setEnabled(False)
        self.btn_mav_disconnect.setEnabled(True)
        self.lbl_mav_status.setStyleSheet("color:#00ff00; font-size:10px;")
        self.lbl_mav_status.setText("Bağlantı başarılı — heartbeat alındı")
        self.add_log("MAVLink bağlantısı kuruldu", "RECV")

    def _on_mav_disconnected(self):
        self.led_mav.set_state(False)
        self.btn_mav.setText("✈ MAVLink BAĞLAN")
        self.btn_mav.setStyleSheet(
            "background:#1565C0; color:white; font-weight:bold; "
            "padding:7px; border-radius:4px;"
        )
        self.btn_mav.setEnabled(True)
        self.btn_mav_disconnect.setEnabled(False)
        self.lbl_mav_status.setStyleSheet("color:#888; font-size:10px;")
        self.lbl_mav_status.setText("Bağlı değil")

    # ── Sunucu girişi ─────────────────────────────────────────

    def _update_server_url(self):
        """URL kutusu değişince CompetitionClient'ı güncelle."""
        url = self.txt_url.text().strip()
        if url:
            self.comp.base_url = url.rstrip("/")
            self.add_log(f"Sunucu URL güncellendi: {url}", "INFO")

    def _login(self):
        user = self.txt_user.text().strip()
        pwd  = self.txt_pass.text().strip()
        if not user or not pwd:
            self.add_log("Kullanıcı adı veya şifre boş!", "ERROR")
            return
        self.add_log(f"Sunucuya bağlanılıyor: {user}", "SEND")
        if self.comp.login(user, pwd):
            self.led_server.set_state(True)
            self.btn_login.setEnabled(False)
            self.txt_user.setEnabled(False)
            self.txt_pass.setEnabled(False)
            self.add_log(f"Sunucu girişi OK — Takım: {self.comp.team_number}", "RECV")
        else:
            self.led_server.set_state(False)
            self.add_log("Sunucu girişi başarısız!", "ERROR")

    # ── Log ───────────────────────────────────────────────────

    def add_log(self, message: str, msg_type: str = "INFO"):
        ts = datetime.datetime.now().strftime("%H:%M:%S")
        colors  = {"SEND": "#00e5ff", "RECV": "#00ff00", "INFO": "#ffeb3b", "ERROR": "#ff1744"}
        symbols = {"SEND": "↑", "RECV": "↓", "INFO": "i", "ERROR": "✗"}
        color  = colors.get(msg_type, "#fff")
        symbol = symbols.get(msg_type, "•")
        html = (
            f'<span style="color:{color};">'
            f'[{ts}] {symbol} {msg_type}: {message}'
            f'</span>'
        )
        self.log_box.append(html)
        self.log_box.verticalScrollBar().setValue(
            self.log_box.verticalScrollBar().maximum()
        )
        if self.log_cb:
            self.log_cb(message, msg_type)