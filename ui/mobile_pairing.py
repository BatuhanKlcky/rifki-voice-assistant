"""
ui/mobile_pairing.py
--------------------
Modern Spatial Liquid Glass mobil eşleştirme penceresi: LAN + tunnel QR.
"""

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
)

from bridge.pairing import (
    ensure_bridge_token,
    lan_bridge_url,
    make_qr_pixmap,
    pair_uri,
    tunnel_manager,
)
from core.logger import get_logger
from ui.ui_3d import Badge3DPlaque, GlassDialogBase, Icon3DButton

log = get_logger("ui.mobile_pairing")


class MobilePairingWindow(GlassDialogBase):
    tunnel_ready = pyqtSignal(str)
    closed = pyqtSignal()

    def __init__(self, parent=None):
        # parent=None: masaüstü HUD'unun altında kalmasın / tıklama yutmasın
        super().__init__("Mobil Bağlantı", accent="#3DF0FF", parent=None)
        self.setModal(False)
        self.setAttribute(Qt.WA_DeleteOnClose, False)
        self.setAttribute(Qt.WA_ShowWithoutActivating, False)
        self.setFixedSize(412, 560)

        hint_card = QFrame()
        hint_card.setStyleSheet(
            "QFrame { background: rgba(6, 14, 24, 130); "
            "border: 1px solid rgba(255, 255, 255, 28); border-radius: 12px; }"
        )
        hl = QVBoxLayout(hint_card)
        hl.setContentsMargins(14, 10, 14, 10)
        hint = QLabel(
            "Telefon kamerasıyla veya RIFKI uygulamasında «QR tara» ile okutun. "
            "Bağlantı süresince bilgisayarınız açık kalmalıdır."
        )
        hint.setWordWrap(True)
        hint.setStyleSheet(
            "color: #C2D8E6; font-family: 'Segoe UI'; font-size: 12px; "
            "background: transparent; border: none;"
        )
        hl.addWidget(hint)
        self.content_layout.addWidget(hint_card)

        self.mode_badge = Badge3DPlaque(
            "Aynı Wi-Fi",
            accent="#3DFFB0",
            title_pt=9,
            show_led=True,
            align=Qt.AlignLeft,
            radius=13.0,
            depth=1.5,
            pad_x=14,
            pad_y=4,
        )
        self.content_layout.addWidget(self.mode_badge, alignment=Qt.AlignLeft)

        # Dış girintili cam yuva + içinde yüksek kontrastlı beyaz QR kartı
        qr_well = QFrame()
        qr_well.setStyleSheet(
            "QFrame { background: rgba(6, 14, 24, 145); "
            "border: 1px solid rgba(255, 255, 255, 36); border-radius: 16px; }"
        )
        wl = QVBoxLayout(qr_well)
        wl.setContentsMargins(16, 16, 16, 16)
        wl.setAlignment(Qt.AlignCenter)

        qr_card = QFrame()
        qr_card.setStyleSheet(
            "QFrame { background: #FFFFFF; border: none; border-radius: 14px; }"
        )
        ql = QVBoxLayout(qr_card)
        ql.setContentsMargins(10, 10, 10, 10)
        self.qr_label = QLabel()
        self.qr_label.setAlignment(Qt.AlignCenter)
        self.qr_label.setFixedSize(244, 244)
        self.qr_label.setStyleSheet("background: transparent; border: none;")
        ql.addWidget(self.qr_label)
        wl.addWidget(qr_card, alignment=Qt.AlignCenter)
        self.content_layout.addWidget(qr_well, stretch=1)

        self.status = QLabel("")
        self.status.setWordWrap(True)
        self.status.setAlignment(Qt.AlignCenter)
        self.status.setStyleSheet(
            "color: #9BB8CC; font-family: 'Segoe UI'; font-size: 11px; background: transparent;"
        )
        self.content_layout.addWidget(self.status)

        row = QHBoxLayout()
        row.setSpacing(10)
        self.btn_lan = Icon3DButton(
            "Aynı Wi-Fi", kind="wifi", accent="#3DFFB0", subtitle="Yerel ağ", primary=True
        )
        self.btn_lan.setMinimumHeight(48)
        self.btn_lan.clicked.connect(self.show_lan_qr)

        self.btn_remote = Icon3DButton(
            "Uzaktan", kind="globe", accent="#3DF0FF", subtitle="İnternet tüneli", primary=False
        )
        self.btn_remote.setMinimumHeight(48)
        self.btn_remote.clicked.connect(self.show_remote_qr)

        row.addWidget(self.btn_lan)
        row.addWidget(self.btn_remote)
        self.content_layout.addLayout(row)

        self.tunnel_ready.connect(self._on_tunnel_url)
        self._token = ""
        self._current_url = ""
        self._set_active_button("lan")

    def _set_active_button(self, which: str) -> None:
        is_lan = which == "lan"
        self.btn_lan._primary = is_lan
        self.btn_lan._cache.clear()
        self.btn_lan.update()
        self.btn_remote._primary = not is_lan
        self.btn_remote._cache.clear()
        self.btn_remote.update()

    def showEvent(self, event):
        super().showEvent(event)
        self.raise_()
        self.activateWindow()
        self.setFocus(Qt.ActiveWindowFocusReason)
        self._token = ensure_bridge_token()
        self.show_lan_qr()

    def closeEvent(self, event):
        event.accept()
        super().closeEvent(event)
        self.hide()

    def reject(self):
        super().reject()
        self.hide()

    def hideEvent(self, event):
        super().hideEvent(event)
        if not self.isVisible():
            self.closed.emit()

    def show_lan_qr(self):
        log.info("Mobil bağlantı: Aynı Wi-Fi tıklandı")
        self._set_active_button("lan")
        self.mode_badge.set_text("Aynı Wi-Fi")
        self.mode_badge.set_led("#3DFFB0", bright=True)
        self.btn_lan.setEnabled(True)
        self.btn_remote.setEnabled(True)
        url = lan_bridge_url()
        self._set_qr(url, "Telefon ve bilgisayar aynı Wi-Fi ağında olmalı.")
        QApplication.processEvents()

    def show_remote_qr(self):
        log.info("Mobil bağlantı: Uzaktan tıklandı")
        self._set_active_button("remote")
        self.mode_badge.set_text("Uzaktan (İnternet)")
        self.mode_badge.set_led("#3DF0FF", bright=True)
        self.status.setText("İnternet tüneli açılıyor… Birkaç saniye bekleyin.")
        self.qr_label.clear()
        self.btn_remote.setEnabled(False)
        self.btn_lan.setEnabled(True)
        QApplication.processEvents()

        if tunnel_manager.public_url:
            self._on_tunnel_url(tunnel_manager.public_url)
            self.btn_remote.setEnabled(True)
            return

        ok = tunnel_manager.start(on_url=lambda u: self.tunnel_ready.emit(u))
        if not ok:
            self.status.setText(
                "cloudflared bulunamadı. tools/cloudflared.exe dosyasını kontrol edin."
            )
            self.btn_remote.setEnabled(True)
            self._set_active_button("lan")

    def _on_tunnel_url(self, url: str):
        self.btn_remote.setEnabled(True)
        self._set_active_button("remote")
        self._set_qr(
            url,
            "Bu kod internet üzerinden bağlanır. Tünel açık kaldıkça geçerlidir.",
        )

    def _set_qr(self, base_url: str, note: str):
        self._token = ensure_bridge_token()
        self._current_url = base_url
        uri = pair_uri(base_url, self._token)
        pix = make_qr_pixmap(uri, 240)
        self.qr_label.setPixmap(pix)
        self.status.setText(note)
        log.info(f"Eşleştirme QR hazır: {base_url}")
