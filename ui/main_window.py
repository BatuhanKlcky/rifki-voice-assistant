"""
ui/main_window.py
------------------
RIFKI komuta ekranı. Masaüstüne sabitlenmiş bir arka plan katmanı:
diğer pencerelerin arkasında durur, boş camdan duvar kâğıdı görünür.
"""

import ctypes
import datetime
import html
import threading
from ctypes import wintypes
from typing import Optional

import psutil
from PyQt5.QtCore import (
    Qt, QThread, pyqtSignal, pyqtSlot, QTimer, QPoint, QPointF, QRectF, QEvent, QMetaObject, Q_ARG,
)
from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QTextEdit, QPushButton, QMessageBox, QFrame, QSystemTrayIcon, QMenu, QAction,
)
from PyQt5.QtGui import QFont, QColor, QPainter, QPen, QPixmap, QIcon

from ui.animations import (
    CoreWidget, RadialGauge, WaveformWidget, paint_command_deck, paint_brackets,
    AsciiBackdrop, AsciiEyeAnchor,
)
from ui.ui_3d import (
    Icon3DButton, Badge3DPlaque, Panel3D, InfoCard3D, Step3DCard, OrbGauge3D,
)
from bridge.pairing import ensure_bridge_token, tunnel_manager
from bridge.service import mobile_bridge
from config.settings import settings
from core.ai import rifki_brain
from core.logger import get_logger
from core.updater import ReleaseInfo, check_for_update, download_setup, launch_installer
from core.version import APP_VERSION
from ui.first_run import maybe_show_first_run, open_api_settings_dialog
from ui.mobile_pairing import MobilePairingWindow
from ui.spotlight import SpotlightWindow
from ui.hotkey_manager import GlobalHotkeyManager
from voice.wake_word import wait_for_wake_word, matches_wake_word
from voice.speech_to_text import listen_and_transcribe, MicrophoneError, SpeechServiceError
from voice.text_to_speech import speak

log = get_logger("ui.main_window")

WM_NCHITTEST = 0x0084
WM_MOUSEACTIVATE = 0x0021
WM_SYSCOMMAND = 0x0112
HTTRANSPARENT = -1
MA_NOACTIVATE = 3
SC_MINIMIZE = 0xF020
HWND_BOTTOM = 1
HWND_TOPMOST = -1
SW_SHOWNOACTIVATE = 4
SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOACTIVATE = 0x0010
SWP_SHOWWINDOW = 0x0040
SWP_NOOWNERZORDER = 0x0200

_user32 = ctypes.windll.user32

NEON_CYAN = "#3DF0FF"
BG_DARK = "#02060C"
MONTHS_TR = (
    "Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran",
    "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık",
)

# QThread'lerin Windows'taki varsayılan stack boyutu (~1MB) Piper/onnxruntime
# gibi ağır native kütüphaneler için yetersiz kalıp sessiz bir çökmeye (stack
# overflow) yol açabiliyor. VoiceWorker.start() çağrılmadan ÖNCE ayarlanmalı.
VOICE_WORKER_STACK_SIZE = 16 * 1024 * 1024  # 16 MB

APP_QSS = """
QMessageBox {
    background-color: #0A1320;
    border: 1px solid rgba(255, 255, 255, 38);
    border-radius: 12px;
}
QMessageBox QLabel {
    color: #E7F4FC;
    font-family: 'Segoe UI';
    font-size: 13px;
}
QMessageBox QPushButton {
    background-color: rgba(16, 32, 48, 220);
    color: #E7F4FC;
    border: 1px solid rgba(61, 240, 255, 110);
    border-radius: 8px;
    padding: 6px 16px;
    font-family: 'Segoe UI';
    font-weight: 600;
    min-width: 88px;
}
QMessageBox QPushButton:hover {
    background-color: rgba(24, 52, 76, 235);
    border-color: #3DF0FF;
}
QMenu {
    background-color: #0A1320;
    color: #E7F4FC;
    border: 1px solid rgba(255, 255, 255, 42);
    border-radius: 10px;
    font-family: 'Segoe UI';
    font-size: 12px;
    padding: 6px;
}
QMenu::item {
    padding: 7px 20px;
    border-radius: 6px;
}
QMenu::item:selected {
    background-color: rgba(61, 240, 255, 48);
    color: #FFFFFF;
}
QMenu::separator {
    height: 1px;
    background: rgba(255, 255, 255, 22);
    margin: 4px 10px;
}
QToolTip {
    background-color: #0A1320;
    color: #E7F4FC;
    border: 1px solid rgba(255, 255, 255, 48);
    border-radius: 8px;
    font-family: 'Segoe UI';
    font-size: 11px;
    padding: 4px 8px;
}
"""

STATUS_COPY = {
    "IDLE": ("Uyandırma", "Uyandırma kelimesi bekleniyor"),
    "LISTENING": ("Dinliyor", "Komut alınıyor"),
    "THINKING": ("Analiz", "İstek yorumlanıyor"),
    "PROCESSING": ("İşlem", "Araç çalıştırılıyor"),
    "SPEAKING": ("Konuşuyor", "Sesli yanıt veriliyor"),
}

PILL_COPY = {
    "OFF": ("Sistem Kapalı", "#7B98AC"),
    "IDLE": ("Sistem Dinlemede", "#7FD8FF"),
    "LISTENING": ("Sinyal Algılandı", "#3DFFB0"),
    "THINKING": ("Analiz Ediliyor", "#FFB020"),
    "PROCESSING": ("İşlem Sürüyor", "#FF8A3D"),
    "SPEAKING": ("Yanıt Veriliyor", "#3DF0FF"),
}


def _build_tray_icon_pixmap() -> QPixmap:
    import sys
    from pathlib import Path
    candidates = [settings.BASE_DIR / "assets" / "rifki.png"]
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidates.append(Path(meipass) / "assets" / "rifki.png")
    for icon_path in candidates:
        if icon_path.is_file():
            pm = QPixmap(str(icon_path))
            if not pm.isNull():
                return pm.scaled(64, 64, Qt.KeepAspectRatio, Qt.SmoothTransformation)

    size = 64
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    pen = QPen(QColor(61, 240, 255))
    pen.setWidth(4)
    painter.setPen(pen)
    painter.setBrush(QColor(4, 18, 28))
    painter.drawEllipse(8, 8, size - 16, size - 16)
    painter.setBrush(Qt.NoBrush)
    painter.drawEllipse(16, 16, size - 32, size - 32)
    painter.setBrush(QColor(61, 240, 255))
    painter.setPen(Qt.NoPen)
    r = 5
    painter.drawEllipse(size // 2 - r, size // 2 - r, r * 2, r * 2)
    painter.end()
    return pixmap


def _pretty_wake(word: str) -> str:
    word = (word or "rıfkı").strip()
    return word[:1].upper() + word[1:]


class HudPanel(QFrame):
    """Köşe nişangâhlı, başlığı çerçevenin üstüne oturan cam plaka."""

    def __init__(self, title="", parent=None):
        super().__init__(parent)
        self._title = title
        self.setStyleSheet("background-color: rgba(4, 12, 22, 242); border: none;")

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        paint_brackets(painter, 1, 1, self.width() - 2, self.height() - 2, length=16, color=QColor(61, 240, 255, 180), width=1.4)
        hairline = QPen(QColor(61, 240, 255, 90))
        hairline.setWidthF(1.0)
        painter.setPen(hairline)
        painter.drawLine(18, 1, self.width() - 18, 1)
        if self._title:
            painter.setFont(QFont("Consolas", 9))
            painter.setPen(QColor(61, 240, 255))
            painter.drawText(18, 20, self._title)


class PipelineStep(QFrame):
    def __init__(self, code: str, title: str, parent=None):
        super().__init__(parent)
        self.setObjectName("pipelineStep")
        self.setFixedHeight(34)
        row = QHBoxLayout(self)
        row.setContentsMargins(10, 0, 10, 0)
        row.setSpacing(8)
        self.code = QLabel(code)
        self.code.setObjectName("stepCode")
        self.name = QLabel(title)
        self.name.setObjectName("stepName")
        self.phase = QLabel("—")
        self.phase.setObjectName("stepPhase")
        self.phase.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        row.addWidget(self.code)
        row.addWidget(self.name)
        row.addStretch()
        row.addWidget(self.phase)
        self.set_mode("idle")

    def set_mode(self, mode: str, accent: str = "#3DF0FF"):
        if mode == "active":
            bg, border, text, phase_color, phase = f"rgba(61, 240, 255, 22)", accent, "#F4FDFF", accent, "AKTİF"
        elif mode == "armed":
            bg, border, text, phase_color, phase = "rgba(127, 216, 255, 16)", "#7FD8FF", "#D7F4FF", "#9BDCFF", "ARANIYOR"
        elif mode == "done":
            bg, border, text, phase_color, phase = "transparent", "#1F8A62", "#8EE0C2", "#5DBE9A", "TAMAM"
        else:
            bg, border, text, phase_color, phase = "transparent", "rgba(61, 240, 255, 45)", "#6D8FA3", "#4E7084", "—"
        self.phase.setText(phase)
        self.setStyleSheet(
            f"""
            QFrame#pipelineStep {{
                background: {bg};
                border: none;
                border-left: 3px solid {border};
            }}
            QLabel#stepCode {{
                color: {phase_color};
                font-family: Consolas;
                font-size: 12px;
                font-weight: bold;
                background: transparent;
            }}
            QLabel#stepName {{
                color: {text};
                font-family: Consolas;
                font-size: 12px;
                font-weight: bold;
                background: transparent;
            }}
            QLabel#stepPhase {{
                color: {phase_color};
                font-family: Consolas;
                font-size: 10px;
                letter-spacing: 1px;
                background: transparent;
            }}
            """
        )


class ConfirmBridge:
    def __init__(self):
        self._event = threading.Event()
        self._answer = ""
        self.request_signal = None

    def ask(self, prompt: str) -> str:
        self._event.clear()
        if self.request_signal:
            self.request_signal.emit(prompt)
        self._event.wait(timeout=60)
        return self._answer

    def provide_answer(self, answer: str):
        self._answer = answer
        self._event.set()


# Konuşarak dinlemeyi durdurmak için söylenebilecek ifadeler (küçük harfe
# çevrilip içinde geçip geçmediğine bakılır, tam eşleşme aranmaz).
STOP_LISTENING_PHRASES = ("dinlemeyi durdur", "dinlemeyi kapat", "sustur", "sus artık")


class VisionWorker(QThread):
    """Arka planda ekran görüntüsü alıp multimodal yapay zekâ ile analiz eder."""

    analysis_finished = pyqtSignal(str)
    analysis_failed = pyqtSignal(str)

    def __init__(self, question: str = "Ekrana bak, ekranda ne var ve önemli detayları özetle.", parent=None):
        super().__init__(parent)
        self.question = question

    def run(self):
        try:
            from tools.vision import analyze_screen
            res = analyze_screen(self.question)
            self.analysis_finished.emit(res)
        except Exception as ex:
            self.analysis_failed.emit(str(ex))


class UpdateWorker(QThread):
    """Arka planda GitHub Releases kontrol / indirme."""

    checked = pyqtSignal(object)  # ReleaseInfo | None
    failed = pyqtSignal(str)
    progress = pyqtSignal(int, int)
    downloaded = pyqtSignal(str)  # setup path

    def __init__(self, mode: str = "check", release: Optional[ReleaseInfo] = None):
        super().__init__()
        self.mode = mode  # "check" | "download"
        self.release = release

    def run(self):
        try:
            if self.mode == "check":
                info = check_for_update()
                self.checked.emit(info)
                return
            if self.mode == "download" and self.release is not None:
                path = download_setup(
                    self.release,
                    on_progress=lambda d, t: self.progress.emit(d, t),
                )
                self.downloaded.emit(str(path))
                return
            self.failed.emit("Geçersiz güncelleme işlemi.")
        except Exception as e:
            log.error(f"Güncelleme işçisi: {e}")
            self.failed.emit(str(e))


class VoiceWorker(QThread):
    status_changed = pyqtSignal(str)
    user_message = pyqtSignal(str)
    assistant_message = pyqtSignal(str)
    error_message = pyqtSignal(str)
    confirmation_requested = pyqtSignal(str)
    # Sesli "dinlemeyi durdur" komutuyla worker kendi kendini durdurduğunda
    # arayüzdeki butonu/metni senkronize etmek için UI'a haber verir.
    stopped_by_voice = pyqtSignal()
    wake_acknowledged = pyqtSignal()

    def __init__(self, confirm_bridge: ConfirmBridge):
        super().__init__()
        self._running = True
        self.confirm_bridge = confirm_bridge
        self.confirm_bridge.request_signal = self.confirmation_requested

    def stop(self):
        self._running = False

    def run(self):
        while self._running:
            self.status_changed.emit("IDLE")
            try:
                heard = wait_for_wake_word(stop_flag_check=lambda: not self._running)
            except MicrophoneError as e:
                self.error_message.emit(str(e))
                self.msleep(2000)
                continue
            except Exception as e:
                log.error(f"Wake word döngüsü hatası: {e}")
                self.error_message.emit("Mikrofon erişiminde bir sorun oluştu.")
                self.msleep(2000)
                continue

            if not heard or not self._running:
                continue

            self.wake_acknowledged.emit()
            self.status_changed.emit("SPEAKING")
            try:
                speak("Efendim.")
            except Exception as e:
                log.error(f"Uyandırma yanıtı söylenemedi: {e}")

            # Wake word bir kez söylendikten sonra, kullanıcı "dinlemeyi
            # durdur" demedikçe veya arayüzdeki buton kapatılmadıkça sohbet
            # sürekli devam eder — sessizlikte veya boş algılamada wake
            # word'ü tekrar söylemeye gerek kalmaz.
            in_conversation = True
            consecutive_mic_errors = 0
            while in_conversation and self._running:
                self.status_changed.emit("LISTENING")
                try:
                    command_text = listen_and_transcribe(timeout=8, phrase_time_limit=12)
                    consecutive_mic_errors = 0
                except (MicrophoneError, SpeechServiceError) as e:
                    consecutive_mic_errors += 1
                    self.error_message.emit(str(e))
                    if consecutive_mic_errors >= 5:
                        break
                    continue

                if not command_text:
                    continue

                normalized = command_text.strip().lower()
                if matches_wake_word(normalized) and len(normalized.split()) <= 3:
                    self.wake_acknowledged.emit()
                    self.status_changed.emit("SPEAKING")
                    try:
                        speak("Efendim.")
                    except Exception as e:
                        log.error(f"Uyandırma yanıtı söylenemedi: {e}")
                    continue

                if any(phrase in normalized for phrase in STOP_LISTENING_PHRASES):
                    self.assistant_message.emit("Dinlemeyi durduruyorum.")
                    self.status_changed.emit("SPEAKING")
                    try:
                        speak("Dinlemeyi durduruyorum.")
                    except Exception as e:
                        log.error(f"TTS hatası: {e}")
                    self._running = False
                    self.stopped_by_voice.emit()
                    break

                self.user_message.emit(command_text)
                self.status_changed.emit("THINKING")

                try:
                    response_text = rifki_brain.process(
                        command_text,
                        ask_fn=self.confirm_bridge.ask,
                        status_callback=self.status_changed.emit,
                    )
                except Exception as e:
                    log.error(f"AI işleme hatası: {e}")
                    response_text = "Yapay zekâ servisine şu anda ulaşamıyorum."

                self.assistant_message.emit(response_text)
                self.status_changed.emit("SPEAKING")
                try:
                    speak(response_text)
                except Exception as e:
                    log.error(f"TTS hatası: {e}")
                # Yanıt bittikten sonra tekrar LISTENING'e dön, wake word
                # aranmaz — in_conversation True kaldığı sürece döngü sürer.


class MainWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("RIFKI")
        self._wake_pretty = _pretty_wake(settings.WAKE_WORD)
        self._dot_color = "#6d8fa3"
        self._dot_on = True

        self.setWindowFlags(
            Qt.FramelessWindowHint | Qt.WindowStaysOnBottomHint
        )
        # Şeffaf arka plan katmanı. Bayraklardan SONRA verilmeli; aksi halde
        # Windows katmanlı pencereyi opak çizer.
        # NOT: Qt.Tool bayrağı kasıtlı olarak KALDIRILDI — o bayrak pencereyi
        # görev çubuğundan ve Alt+Tab listesinden gizliyordu.
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_NoSystemBackground, True)

        self.setMinimumSize(900, 600)
        self.ascii_backdrop = AsciiBackdrop(pixel_size=12)
        self._build_ui()
        self._apply_theme()
        self._setup_tray_icon()

        self.confirm_bridge = ConfirmBridge()
        self.voice_worker = VoiceWorker(self.confirm_bridge)
        # ÖNEMLİ: start()'tan önce ayarlanmalı. Piper/onnxruntime gibi ağır
        # native kütüphaneler QThread'in küçük varsayılan stack'inde sessizce
        # çöküyordu (bkz. VOICE_WORKER_STACK_SIZE açıklaması yukarıda).
        self.voice_worker.setStackSize(VOICE_WORKER_STACK_SIZE)
        self.voice_worker.status_changed.connect(self.on_status_changed)
        self.voice_worker.user_message.connect(self.on_user_message)
        self.voice_worker.assistant_message.connect(self.on_assistant_message)
        self.voice_worker.error_message.connect(self.on_error_message)
        self.voice_worker.confirmation_requested.connect(self.on_confirmation_requested)
        self.voice_worker.stopped_by_voice.connect(self.on_stopped_by_voice)
        self.voice_worker.wake_acknowledged.connect(self.on_wake_acknowledged)

        self._mobile_busy = False
        self._game_mode_active = False
        self._pairing_window = None
        self._pending_release: Optional[ReleaseInfo] = None
        self._update_worker: Optional[UpdateWorker] = None
        self._vision_worker: Optional[VisionWorker] = None
        self._update_action = None
        self._spotlight_window = SpotlightWindow(None)
        self._spotlight_window.command_executed.connect(self._on_spotlight_command_executed)
        self._hotkey_manager = GlobalHotkeyManager(self)
        self._hotkey_manager.spotlight_triggered.connect(self.toggle_spotlight)
        self._hotkey_started = False
        # Mobil QR açıkken HUD tıklamayı yutmasın (pencere camın arkasında kalabiliyor)
        self._pairing_mouse_passthrough = False
        ensure_bridge_token()
        mobile_bridge.set_command_handler(self._handle_mobile_command)
        if mobile_bridge.start():
            log.info(
                f"Mobil köprü dinliyor: {settings.MOBILE_BRIDGE_HOST}:"
                f"{settings.MOBILE_BRIDGE_PORT}"
            )

        self._disk_sample_every = 5  # her N stats tick (2s * 5 = 10s)
        self._stats_tick = 0
        self._stats_timer = QTimer(self)
        self._stats_timer.timeout.connect(self._update_stats)
        self._stats_timer.start(2000)
        self._update_stats()

        self._clock_timer = QTimer(self)
        self._clock_timer.timeout.connect(self._update_clock)
        self._clock_timer.start(1000)
        self._update_clock()

        self._blink_timer = QTimer(self)
        self._blink_timer.timeout.connect(self._blink_dot)
        self._blink_timer.start(700)

        self._desktop_timer = QTimer(self)
        self._desktop_timer.timeout.connect(self._keep_behind_windows)
        self._desktop_timer.start(2500)

        from tools.system import register_game_mode_callback
        register_game_mode_callback(self._notify_game_mode_from_thread)

        self._ascii_timer = QTimer(self)
        self._ascii_timer.timeout.connect(self.update)
        self._ascii_timer.start(66)  # adaptif: beklemede ~15 FPS, aktifte ~30 FPS, oyun modunda 4 FPS

    def _setup_tray_icon(self):
        icon = QIcon(_build_tray_icon_pixmap())
        self.setWindowIcon(icon)
        if not QSystemTrayIcon.isSystemTrayAvailable():
            self.tray_icon = None
            return
        self.tray_icon = QSystemTrayIcon(icon, self)
        self.tray_icon.setToolTip(f"RIFKI v{APP_VERSION}")
        menu = QMenu()
        show_action = QAction("Göster", self)
        show_action.triggered.connect(self._show_from_tray)
        hide_action = QAction("Gizle", self)
        hide_action.triggered.connect(self.hide)
        quit_action = QAction("Çıkış", self)
        quit_action.triggered.connect(self._quit_app)
        mobile_action = QAction("Mobil bağlantı", self)
        mobile_action.triggered.connect(self._open_mobile_pairing)
        api_settings_action = QAction("Gemini API Ayarları", self)
        api_settings_action.triggered.connect(lambda: open_api_settings_dialog(self))
        self._update_action = QAction("Güncellemeleri kontrol et", self)
        self._update_action.triggered.connect(self._manual_update_check)
        menu.addAction(show_action)
        menu.addAction(hide_action)
        spotlight_action = QAction("Hızlı Komut Çubuğu (Ctrl+Space)", self)
        spotlight_action.triggered.connect(self.toggle_spotlight)
        menu.addAction(spotlight_action)
        menu.addAction(mobile_action)
        menu.addAction(api_settings_action)
        menu.addSeparator()
        menu.addAction(self._update_action)
        menu.addSeparator()
        menu.addAction(quit_action)
        self.tray_icon.setContextMenu(menu)
        self.tray_icon.activated.connect(self._on_tray_activated)
        self.tray_icon.show()
        QTimer.singleShot(600, self._announce_started)
        if settings.AUTO_UPDATE:
            QTimer.singleShot(12_000, self._silent_update_check)

    def _open_mobile_pairing(self):
        ensure_bridge_token()
        if not mobile_bridge.start():
            mobile_bridge.start()
        if self._pairing_window is None:
            # Ana HUD wallpaper katmanında; pairing ayrı top-level dialog olmalı
            self._pairing_window = MobilePairingWindow(None)
            self._pairing_window.closed.connect(self._on_pairing_closed)
        self._pairing_mouse_passthrough = True
        self._pairing_window.show()
        self._pairing_window.raise_()
        self._pairing_window.activateWindow()
        try:
            hwnd = int(self._pairing_window.winId())
            _user32.SetWindowPos(
                hwnd,
                HWND_TOPMOST,
                0,
                0,
                0,
                0,
                SWP_NOMOVE | SWP_NOSIZE | SWP_SHOWWINDOW | SWP_NOOWNERZORDER,
            )
            _user32.SetForegroundWindow(hwnd)
        except Exception as e:
            log.error(f"Mobil pencere öne alınamadı: {e}")

    def _on_pairing_closed(self):
        self._pairing_mouse_passthrough = False

    def _silent_update_check(self):
        if not settings.AUTO_UPDATE:
            return
        self._start_update_check(silent=True)

    def _manual_update_check(self):
        if self._pending_release is not None:
            self._prompt_install_update(self._pending_release)
            return
        self._start_update_check(silent=False)

    def _start_update_check(self, silent: bool):
        if self._update_worker is not None and self._update_worker.isRunning():
            return
        if self._update_action is not None and not silent:
            self._update_action.setEnabled(False)
            self._update_action.setText("Kontrol ediliyor…")
        worker = UpdateWorker("check")
        self._update_worker = worker
        worker.checked.connect(
            lambda info: self._on_update_checked(info, silent=silent)
        )
        worker.failed.connect(
            lambda err: self._on_update_failed(err, silent=silent)
        )
        worker.start()

    def _on_update_checked(self, info, silent: bool):
        if self._update_action is not None:
            self._update_action.setEnabled(True)
        if info is None:
            if self._update_action is not None:
                self._update_action.setText("Güncellemeleri kontrol et")
            if not silent:
                QMessageBox.information(
                    None,
                    "RIFKI",
                    f"RIFKI güncel (v{APP_VERSION}).",
                )
            return
        self._pending_release = info
        if self._update_action is not None:
            self._update_action.setText(f"Güncellemeyi yükle (v{info.version})")
        if silent and self.tray_icon is not None:
            self.tray_icon.showMessage(
                "RIFKI güncelleme",
                f"v{info.version} hazır. Tepsi → Güncellemeyi yükle.",
                QSystemTrayIcon.Information,
                10000,
            )
            return
        self._prompt_install_update(info)

    def _on_update_failed(self, err: str, silent: bool):
        if self._update_action is not None:
            self._update_action.setEnabled(True)
            self._update_action.setText("Güncellemeleri kontrol et")
        if silent:
            log.warning(f"Otomatik güncelleme kontrolü: {err}")
            return
        QMessageBox.warning(
            None,
            "RIFKI",
            f"Güncelleme kontrol edilemedi:\n{err}",
        )

    def _prompt_install_update(self, info: ReleaseInfo):
        box = QMessageBox(None)
        box.setWindowTitle("RIFKI güncelleme")
        box.setIcon(QMessageBox.Question)
        box.setWindowFlag(Qt.WindowStaysOnTopHint, True)
        box.setText(f"Yeni sürüm: v{info.version}\nŞu an: v{APP_VERSION}")
        box.setInformativeText(
            "Kurulum indirilip sessizce uygulanacak. RIFKI kapanıp yeniden açılır."
        )
        install = box.addButton("Şimdi güncelle", QMessageBox.AcceptRole)
        box.addButton("Sonra", QMessageBox.RejectRole)
        box.exec_()
        if box.clickedButton() is install:
            self._download_and_install(info)

    def _download_and_install(self, info: ReleaseInfo):
        if self._update_worker is not None and self._update_worker.isRunning():
            return
        if self._update_action is not None:
            self._update_action.setEnabled(False)
            self._update_action.setText("İndiriliyor…")
        if self.tray_icon is not None:
            self.tray_icon.showMessage(
                "RIFKI",
                f"v{info.version} indiriliyor…",
                QSystemTrayIcon.Information,
                5000,
            )
        worker = UpdateWorker("download", release=info)
        self._update_worker = worker
        worker.downloaded.connect(self._on_update_downloaded)
        worker.failed.connect(
            lambda err: self._on_update_failed(err, silent=False)
        )
        worker.start()

    def _on_update_downloaded(self, path: str):
        try:
            launch_installer(path)
        except Exception as e:
            self._on_update_failed(str(e), silent=False)
            return
        if self.tray_icon is not None:
            self.tray_icon.showMessage(
                "RIFKI",
                "Kurulum başladı. RIFKI kapanıyor…",
                QSystemTrayIcon.Information,
                4000,
            )
        QTimer.singleShot(800, self._quit_app)

    def _announce_started(self):
        if self.tray_icon is not None:
            self.tray_icon.showMessage(
                "RIFKI",
                "Açık. Arayüz masaüstünde (Win+D). Tepsi → Mobil bağlantı / Çıkış.",
                QSystemTrayIcon.Information,
                8000,
            )
        # GEMINI_API_KEY yoksa kurulum formu (TXT yok).
        maybe_show_first_run(self)
        box = QMessageBox(self)
        box.setWindowTitle("RIFKI")
        box.setIcon(QMessageBox.Information)
        box.setWindowFlags(box.windowFlags() | Qt.WindowStaysOnTopHint)
        box.setText("RIFKI açıldı.")
        box.setInformativeText(
            "Arayüz masaüstünde, diğer pencerelerin arkasında (Win+D).\n"
            "Mobil QR: tepsi simgesi → Mobil bağlantı"
        )
        box.setStandardButtons(QMessageBox.Ok)
        box.exec_()


    def _on_tray_activated(self, reason):
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            self._bring_to_front()

    def _show_from_tray(self):
        self._bring_to_front()

    @pyqtSlot()
    def _bring_to_front(self):
        """Kullanıcı simgeye tıkladığında veya kısayoldan açtığında pencereyi anında öne getirir."""
        self.show()
        self.setWindowState(self.windowState() & ~Qt.WindowMinimized | Qt.WindowActive)
        self.raise_()
        self.activateWindow()
        hwnd = int(self.winId())
        if hwnd:
            _user32.ShowWindow(hwnd, SW_SHOW)
            _user32.SetWindowPos(
                hwnd, HWND_TOPMOST, 0, 0, 0, 0,
                SWP_NOSIZE | SWP_NOMOVE | SWP_SHOWWINDOW
            )
            # Bir anlık TOPMOST yapıp ardından normal pencere seviyesine al
            _user32.SetWindowPos(
                hwnd, HWND_NOTOPMOST, 0, 0, 0, 0,
                SWP_NOSIZE | SWP_NOMOVE | SWP_SHOWWINDOW
            )
            _user32.SetForegroundWindow(hwnd)

    def _sync_render_cadence(self):
        if not self.isVisible():
            for name in ("_ascii_timer", "_blink_timer", "_stats_timer", "_clock_timer"):
                t = getattr(self, name, None)
                if t is not None:
                    t.stop()
            if hasattr(self, "waveform"):
                self.waveform.set_paused(True)
            return

        if hasattr(self, "_stats_timer") and not self._stats_timer.isActive():
            self._stats_timer.start(2000)
        if hasattr(self, "_clock_timer") and not self._clock_timer.isActive():
            self._clock_timer.start(1000)
        if hasattr(self, "_blink_timer") and not self._blink_timer.isActive():
            self._blink_timer.start(700)
        if hasattr(self, "waveform"):
            self.waveform.set_paused(False)

        if hasattr(self, "ascii_backdrop") and self.ascii_backdrop is not None:
            self.ascii_backdrop.set_eco_mode(self._game_mode_active)
            state = self.ascii_backdrop.state
        else:
            state = "OFF"

        if hasattr(self, "_ascii_timer"):
            if self._game_mode_active:
                interval = 250
            elif state in ("OFF", "IDLE"):
                interval = 66
            else:
                interval = 33
            self._ascii_timer.setInterval(interval)
            if not self._ascii_timer.isActive():
                self._ascii_timer.start(interval)

    def showEvent(self, event):
        super().showEvent(event)
        self._sync_render_cadence()
        QTimer.singleShot(0, self._anchor_to_desktop)
        if not self._listening_autostarted:
            self._listening_autostarted = True
            QTimer.singleShot(400, self._arm_listening)
        if hasattr(self, "_hotkey_manager") and not getattr(self, "_hotkey_started", False):
            self._hotkey_started = True
            self._hotkey_manager.start(int(self.winId()))

    def hideEvent(self, event):
        super().hideEvent(event)
        self._sync_render_cadence()

    def _arm_listening(self):
        if self._listening_active or self.voice_worker.isRunning():
            return
        self.toggle_listening()

    def changeEvent(self, event):
        if event.type() == QEvent.WindowStateChange and self.isMinimized():
            self.setWindowState(Qt.WindowNoState)
            QTimer.singleShot(0, self._anchor_to_desktop)
        super().changeEvent(event)

    def _anchor_to_desktop(self):
        """Ekranı kaplar ama en arkada kalır; konum sabit."""
        screen = QApplication.primaryScreen()
        if screen is not None:
            self.setGeometry(screen.geometry())
        self._keep_behind_windows()

    def _keep_behind_windows(self):
        if not self.isVisible():
            return
        hwnd = int(self.winId())
        if _user32.IsIconic(hwnd):
            _user32.ShowWindow(hwnd, SW_SHOWNOACTIVATE)
        _user32.SetWindowPos(
            hwnd, HWND_BOTTOM, 0, 0, 0, 0,
            SWP_NOSIZE | SWP_NOMOVE | SWP_NOACTIVATE | SWP_SHOWWINDOW,
        )

    def _quit_app(self):
        if hasattr(self, "_hotkey_manager"):
            self._hotkey_manager.stop()
        if hasattr(self, "_spotlight_window") and self._spotlight_window is not None:
            self._spotlight_window.close()
        tunnel_manager.stop()
        mobile_bridge.stop()
        self.voice_worker.stop()
        self.voice_worker.wait(2000)
        QApplication.quit()

    def toggle_spotlight(self):
        if not hasattr(self, "_spotlight_window") or self._spotlight_window is None:
            return
        if self._spotlight_window.isVisible():
            self._spotlight_window.hide()
        else:
            self._spotlight_window.show_spotlight()

    def _on_spotlight_command_executed(self, text: str, reply: str):
        self.on_user_message(text)
        self.on_assistant_message(reply)
        mobile_bridge.publish_user(text)
        mobile_bridge.publish_assistant(reply)

    def _handle_mobile_command(self, text: str) -> str:
        """Telefondan gelen komut. aiohttp thread pool'undan çağrılır."""
        if self._mobile_busy:
            return "Şu an başka bir mobil komut işleniyor."
        self._mobile_busy = True
        try:
            mobile_bridge.publish_user(text)
            QMetaObject.invokeMethod(
                self, "_ui_show_user", Qt.QueuedConnection,
                Q_ARG(str, text),
            )
            mobile_bridge.publish_state("THINKING")
            QMetaObject.invokeMethod(
                self, "_ui_set_status", Qt.QueuedConnection,
                Q_ARG(str, "THINKING"),
            )

            def _status(state: str):
                mobile_bridge.publish_state(state)
                QMetaObject.invokeMethod(
                    self, "_ui_set_status", Qt.QueuedConnection,
                    Q_ARG(str, state),
                )

            # AI'sız kısa yollar (Gemini API anahtarı yoksa da çalışır)
            folded = (text or "").casefold()
            if any(k in folded for k in ("ekran görüntüsü", "ekran goruntusu", "screenshot", "ekranı al", "ekrani al")):
                try:
                    from tools.system import take_screenshot
                    reply = take_screenshot() + " Mobilde görmek için üstteki «Ekran görüntüsü» düğmesini kullan."
                except Exception as e:
                    log.error(f"Mobil screenshot kısayolu: {e}")
                    reply = "Ekran görüntüsü alınamadı."
            elif any(k in folded for k in ("ekrana bak", "ekrani incele", "ekranı incele", "vizyon", "vision", "ekranda ne var", "ekran analizi")):
                try:
                    from tools.vision import analyze_screen
                    reply = analyze_screen(text)
                except Exception as e:
                    log.error(f"Vision analizi hatası: {e}")
                    reply = f"Görsel analiz yapılırken hata oluştu: {e}"
            else:
                try:
                    reply = rifki_brain.process(
                        text,
                        ask_fn=self.confirm_bridge.ask,
                        status_callback=_status,
                    )
                except Exception as e:
                    log.error(f"Mobil komut AI hatası: {e}")
                    reply = "Yapay zekâ servisine şu anda ulaşamıyorum."

            mobile_bridge.publish_assistant(reply)
            QMetaObject.invokeMethod(
                self, "_ui_show_assistant", Qt.QueuedConnection,
                Q_ARG(str, reply),
            )
            mobile_bridge.publish_state("SPEAKING")
            QMetaObject.invokeMethod(
                self, "_ui_set_status", Qt.QueuedConnection,
                Q_ARG(str, "SPEAKING"),
            )
            try:
                speak(reply)
            except Exception as e:
                log.error(f"Mobil TTS hatası: {e}")
            idle = "LISTENING" if self._listening_active else "IDLE"
            mobile_bridge.publish_state(idle)
            QMetaObject.invokeMethod(
                self, "_ui_set_status", Qt.QueuedConnection,
                Q_ARG(str, idle),
            )
            return reply
        finally:
            self._mobile_busy = False

    def paintEvent(self, event):
        painter = QPainter(self)
        clip = QRectF(event.rect()) if event is not None else QRectF(self.rect())

        if hasattr(self, "_eye_anchor") and self._eye_anchor is not None:
            anchor_pos = self._eye_anchor.mapTo(self, QPoint(0, 0))
            eye_cx = anchor_pos.x() + self._eye_anchor.width() / 2.0
            eye_cy = anchor_pos.y() + self._eye_anchor.height() / 2.0
            eye_center = QPointF(eye_cx, eye_cy)
        else:
            eye_center = QPointF(self.width() / 2.0, self.height() * 0.44)

        if hasattr(self, "ascii_backdrop") and self.ascii_backdrop is not None:
            self.ascii_backdrop.paint(painter, self.width(), self.height(), eye_center, clip_rect=clip)
        else:
            painter.fillRect(clip, QColor(2, 6, 12))
            paint_command_deck(painter, self.rect(), glass=True)
        painter.end()

    def nativeEvent(self, eventType, message):
        """Arka planda kalır. Boş cam tıklamayı masaüstüne bırakır.
        Paneller ve düğmeler kendi tıklamasını tutar.
        Mobil QR açıkken tüm HUD tıklamayı geçirir (QR arkasında kalabiliyor)."""
        try:
            if eventType in (b"windows_generic_MSG", "windows_generic_MSG"):
                msg = wintypes.MSG.from_address(int(message))
                if msg.message == WM_MOUSEACTIVATE:
                    return True, MA_NOACTIVATE
                if msg.message == WM_SYSCOMMAND and (int(msg.wParam) & 0xFFF0) == SC_MINIMIZE:
                    return True, 0
                if msg.message == WM_NCHITTEST:
                    if self._pairing_mouse_passthrough or self._point_is_glass(msg.lParam):
                        return True, HTTRANSPARENT
        except Exception as e:
            log.error(f"Masaüstü katmanı hatası: {e}")
        return QWidget.nativeEvent(self, eventType, message)

    def _point_is_glass(self, lparam) -> bool:
        packed = int(lparam) & 0xFFFFFFFF
        x = ctypes.c_short(packed & 0xFFFF).value
        y = ctypes.c_short((packed >> 16) & 0xFFFF).value
        local = self.mapFromGlobal(QPoint(x, y))
        if not self.rect().contains(local):
            return False
        widget = self.childAt(local)
        if widget is None or widget is self._center_host or widget is getattr(self, "_eye_anchor", None):
            return True
        return False

    def _section_label(self, text: str) -> Badge3DPlaque:
        badge = Badge3DPlaque(
            text,
            accent="#7FD8FF",
            title_pt=8,
            align=Qt.AlignLeft,
            radius=7.0,
            depth=2.0,
            pad_x=10,
            pad_y=3,
        )
        return badge

    def _meta_row(self, key: str, value: str):
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(6)
        key_badge = Badge3DPlaque(
            key,
            accent="#4A7E96",
            title_pt=8,
            align=Qt.AlignLeft,
            radius=6.0,
            depth=1.5,
            pad_x=9,
            pad_y=2,
        )
        val_badge = Badge3DPlaque(
            value,
            accent="#3DF0FF",
            title_pt=8,
            align=Qt.AlignRight,
            radius=6.0,
            depth=1.5,
            pad_x=9,
            pad_y=2,
        )
        row.addWidget(key_badge)
        row.addStretch()
        row.addWidget(val_badge)
        return row, val_badge

    def _window_button(self, kind: str, color: str, slot, tip: str) -> Icon3DButton:
        button = Icon3DButton("", kind=kind, accent=color, circular=True)
        button.setToolTip(tip)
        button.clicked.connect(slot)
        return button

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 26, 28, 22)
        root.setSpacing(12)

        root.addLayout(self._build_header())

        middle = QHBoxLayout()
        middle.setSpacing(18)
        middle.addStretch(1)
        middle.addWidget(self._build_left_panel(), stretch=0)
        middle.addWidget(self._build_center(), stretch=0)
        middle.addWidget(self._build_right_panel(), stretch=0)
        middle.addStretch(1)
        root.addLayout(middle, stretch=1)

        root.addLayout(self._build_bottom())
        self._listening_active = False
        self._listening_autostarted = False
        self._style_arm_button(False)
        self._set_sys_pill("OFF")
        self._paint_pipeline("OFF")

    def _build_header(self):
        top_bar = QHBoxLayout()
        top_bar.setSpacing(12)

        self.brand_badge = Badge3DPlaque(
            "RIFKI",
            "Sesli Yapay Zekâ",
            accent=NEON_CYAN,
            title_pt=13,
            sub_pt=8,
            icon_pixmap=_build_tray_icon_pixmap(),
            align=Qt.AlignLeft,
            radius=16.0,
            depth=2.0,
            pad_x=14,
            pad_y=6,
        )
        top_bar.addWidget(self.brand_badge)

        top_bar.addStretch()

        self.sys_status_badge = Badge3DPlaque(
            "Sistem Kapalı",
            accent="#6d8fa3",
            title_pt=9,
            show_led=True,
            align=Qt.AlignLeft,
            radius=18.0,
            depth=2.0,
            pad_x=18,
            pad_y=7,
        )
        top_bar.addWidget(self.sys_status_badge)

        top_bar.addStretch()

        self.clock_badge = Badge3DPlaque(
            "00:00:00",
            "",
            accent=NEON_CYAN,
            title_pt=13,
            sub_pt=8,
            mono_title=True,
            align=Qt.AlignRight,
            radius=15.0,
            depth=2.0,
            pad_x=16,
            pad_y=5,
        )
        self.clock_badge.setMinimumWidth(148)
        top_bar.addWidget(self.clock_badge)

        top_bar.addWidget(self._window_button("qr", "#3DF0FF", self._open_mobile_pairing, "Mobil Bağlantı (QR)"))
        top_bar.addWidget(self._window_button("settings", "#7FD8FF", lambda: open_api_settings_dialog(self), "Gemini API Ayarları"))
        top_bar.addWidget(self._window_button("minimize", "#9AD8F0", self.hide, "Tepsiye küçült"))
        top_bar.addWidget(self._window_button("close", "#FF6B6B", self._quit_app, "Çıkış"))
        return top_bar

    def _build_left_panel(self):
        panel = Panel3D("Sinyal Hattı")
        panel.setFixedWidth(340)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(16, 52, 16, 16)
        layout.setSpacing(8)

        self._steps = [
            Step3DCard("01", "Dinleme"),
            Step3DCard("02", "Analiz"),
            Step3DCard("03", "Üretim"),
            Step3DCard("04", "Ses Çıkışı"),
        ]
        for step in self._steps:
            layout.addWidget(step)

        layout.addSpacing(8)
        msg_card = QFrame()
        msg_card.setStyleSheet(
            "QFrame { background: rgba(6, 14, 24, 128); "
            "border: 1px solid rgba(255, 255, 255, 36); border-radius: 12px; }"
        )
        ml = QVBoxLayout(msg_card)
        ml.setContentsMargins(14, 10, 14, 12)
        ml.setSpacing(6)
        msg_hdr = QLabel("SON İLETİ")
        msg_hdr.setStyleSheet(
            "color: rgba(135, 198, 224, 215); font-family: 'Segoe UI'; "
            "font-size: 8pt; font-weight: 600; background: transparent; border: none;"
        )
        self.ai_status_desc = QLabel(
            f"Bağlantı kapalı. Açıldığında «{self._wake_pretty}» ile uyanırım."
        )
        self.ai_status_desc.setWordWrap(True)
        self.ai_status_desc.setTextFormat(Qt.PlainText)
        self.ai_status_desc.setMinimumHeight(56)
        self.ai_status_desc.setStyleSheet(
            "color: #E7F4FC; font-family: 'Segoe UI'; font-size: 10pt; "
            "background: transparent; border: none;"
        )
        ml.addWidget(msg_hdr)
        ml.addWidget(self.ai_status_desc)
        layout.addWidget(msg_card)

        layout.addStretch()

        engine = {"piper": "Piper", "edge": "Edge", "gtts": "gTTS", "pyttsx3": "SAPI"}.get(
            settings.TTS_ENGINE, settings.TTS_ENGINE.title()
        )
        self.subsystems_card = InfoCard3D(
            "Alt Sistemler",
            rows=[
                ("Ses Bağlantısı", "Kapalı"),
                ("Ses Motoru", engine),
                ("Uyandırma", self._wake_pretty),
                ("Kanal", settings.STT_LANGUAGE.upper()),
            ],
        )
        self.subsystems_card.set_row_value("Ses Bağlantısı", "Kapalı", "#8BA8BC")
        layout.addWidget(self.subsystems_card)
        return panel

    def _build_center(self):
        host = QWidget()
        host.setFixedWidth(540)
        host.setAttribute(Qt.WA_TranslucentBackground, True)
        host.setAutoFillBackground(False)
        host.setStyleSheet("background: transparent;")
        self._center_host = host
        center = QVBoxLayout(host)
        center.setContentsMargins(0, 0, 0, 0)
        center.setSpacing(10)
        center.addStretch(1)

        self._eye_anchor = AsciiEyeAnchor(self.ascii_backdrop)
        self.core_widget = self._eye_anchor
        center.addWidget(self._eye_anchor, alignment=Qt.AlignHCenter)

        center.addSpacing(12)
        self.status_badge = Badge3DPlaque(
            "Beklemede",
            "Ses bağlantısı kapalı",
            accent=NEON_CYAN,
            title_pt=13,
            sub_pt=9,
            radius=20.0,
            depth=2.5,
            pad_x=28,
            pad_y=7,
        )
        self.status_badge.setMinimumWidth(260)
        center.addWidget(self.status_badge, alignment=Qt.AlignHCenter)

        self.waveform = WaveformWidget()
        self.waveform.setFixedSize(360, 48)
        center.addSpacing(4)
        center.addWidget(self.waveform, alignment=Qt.AlignHCenter)
        center.addStretch(1)
        return host

    def _build_right_panel(self):
        panel = Panel3D("İletişim Kaydı")
        panel.setFixedWidth(380)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(16, 52, 16, 16)
        layout.setSpacing(10)

        self.chat_log = QTextEdit()
        self.chat_log.setReadOnly(True)
        self.chat_log.setStyleSheet(
            """
            QTextEdit {
                background-color: rgba(6, 14, 24, 128);
                color: #E7F4FC;
                font-family: 'Segoe UI';
                font-size: 12px;
                border: 1px solid rgba(255, 255, 255, 36);
                border-radius: 12px;
                padding: 10px;
            }
            QScrollBar:vertical { background: transparent; width: 6px; margin: 4px 2px; }
            QScrollBar::handle:vertical { background: rgba(140, 210, 238, 100); border-radius: 3px; min-height: 24px; }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
            QScrollBar:horizontal { height: 0; }
            """
        )
        self.chat_log.append(
            "<span style='color:#7E9DB3'>Oturum hazır. Ses bağlantısı bekleniyor.</span>"
        )
        layout.addWidget(self.chat_log, stretch=1)

        self.session_card = InfoCard3D(
            "Oturum",
            rows=[
                ("Model", settings.GEMINI_MODEL),
                ("Hafıza", "Yerel"),
                ("Kayıt", "Ses / Metin"),
            ],
        )
        layout.addWidget(self.session_card)
        return panel

    def _build_bottom(self):
        bottom = QHBoxLayout()
        bottom.setSpacing(12)

        self.cpu_gauge = OrbGauge3D("CPU", QColor(61, 240, 255))
        self.ram_gauge = OrbGauge3D("RAM", QColor(61, 255, 176))
        self.disk_gauge = OrbGauge3D("DİSK", QColor(255, 176, 32))
        for gauge in (self.cpu_gauge, self.ram_gauge, self.disk_gauge):
            bottom.addWidget(gauge)

        bottom.addStretch()

        self.btn_spotlight = Icon3DButton("Hızlı Komut", kind="spotlight", accent="#3DF0FF", subtitle="Ctrl+Space")
        self.btn_spotlight.setMinimumSize(148, 50)
        self.btn_spotlight.clicked.connect(self.toggle_spotlight)

        self.btn_vision = Icon3DButton("Vizyon AI", kind="vision", accent="#58C4FF", subtitle="Ekrana Bak")
        self.btn_vision.setMinimumSize(140, 50)
        self.btn_vision.clicked.connect(self._run_vision_ai)

        self.btn_game_mode = Icon3DButton("Oyun Modu", kind="game", accent="#FFB020", subtitle="Eco HUD")
        self.btn_game_mode.setMinimumSize(144, 50)
        self.btn_game_mode.setToolTip("Yüksek Performans Güç Planı + RAM Temizliği + Düşük GPU/CPU Eco HUD")
        self.btn_game_mode.clicked.connect(self._toggle_game_mode_ui)
        self._style_game_mode_button(False)

        self.btn_ram_boost = Icon3DButton("RAM Temizle", kind="ram", accent="#3DFFB0", subtitle="Bellek Aç")
        self.btn_ram_boost.setMinimumSize(148, 50)
        self.btn_ram_boost.setToolTip("Arka plan uygulamalarının RAM önbelleğini güvenli şekilde boşaltır")
        self.btn_ram_boost.clicked.connect(self._run_ram_boost_ui)

        self.toggle_button = Icon3DButton(
            "Ses Bağlantısını Aç", kind="voice", accent=NEON_CYAN,
            subtitle="Dinlemeyi başlat", primary=True,
        )
        self.toggle_button.setMinimumSize(218, 50)
        self.toggle_button.clicked.connect(self.toggle_listening)

        dock = QFrame()
        dock.setStyleSheet(
            "QFrame { background: rgba(8, 16, 28, 150); "
            "border: 1px solid rgba(255, 255, 255, 38); border-radius: 18px; }"
        )
        dock_row = QHBoxLayout(dock)
        dock_row.setContentsMargins(10, 8, 10, 8)
        dock_row.setSpacing(8)
        dock_row.addWidget(self.btn_spotlight)
        dock_row.addWidget(self.btn_vision)
        dock_row.addWidget(self.btn_game_mode)
        dock_row.addWidget(self.btn_ram_boost)
        dock_row.addWidget(self.toggle_button)

        bottom.addWidget(dock, alignment=Qt.AlignBottom)
        return bottom

    def _style_game_mode_button(self, active: bool):
        if not hasattr(self, "btn_game_mode"):
            return
        if active:
            self.btn_game_mode.set_label("Oyun Modu", "Aktif")
            self.btn_game_mode.set_accent("#3DFFB0")
        else:
            self.btn_game_mode.set_label("Oyun Modu", "Eco HUD")
            self.btn_game_mode.set_accent("#FFB020")

    def _notify_game_mode_from_thread(self, active: bool):
        QMetaObject.invokeMethod(
            self, "_apply_game_mode_hud", Qt.QueuedConnection, Q_ARG(bool, bool(active))
        )

    @pyqtSlot(bool)
    def _apply_game_mode_hud(self, active: bool):
        self._game_mode_active = bool(active)
        self._style_game_mode_button(self._game_mode_active)
        self._sync_render_cadence()

    def _toggle_game_mode_ui(self):
        import threading
        def _job():
            from tools.system import toggle_game_mode
            msg = toggle_game_mode()
            QMetaObject.invokeMethod(
                self, "_ui_show_assistant", Qt.QueuedConnection, Q_ARG(str, msg)
            )
            mobile_bridge.publish_assistant(msg)
        threading.Thread(target=_job, daemon=True).start()

    def _run_ram_boost_ui(self):
        import threading
        def _job():
            from tools.system import optimize_system_ram
            msg = optimize_system_ram()
            QMetaObject.invokeMethod(
                self, "_ui_show_assistant", Qt.QueuedConnection, Q_ARG(str, msg)
            )
            mobile_bridge.publish_assistant(msg)
        threading.Thread(target=_job, daemon=True).start()

    def _run_vision_ai(self):
        """Kullanıcı butona bastığında ekranı analiz eder ve hem HUD'a yazar hem seslendirir."""
        if self._vision_worker is not None and self._vision_worker.isRunning():
            return
        self.btn_vision.setEnabled(False)
        self.btn_vision.set_label("Analiz Ediliyor", "Bekleyin")
        self.btn_vision.set_accent("#FFB020")
        self.on_user_message("Canlı Vizyon Analizi (Ekrana Bak)")
        self._set_sys_pill("THINKING")

        worker = VisionWorker(parent=self)
        self._vision_worker = worker
        worker.analysis_finished.connect(self._on_vision_success)
        worker.analysis_failed.connect(self._on_vision_failure)
        worker.start()

    def _on_vision_success(self, res: str):
        self.btn_vision.setEnabled(True)
        self.btn_vision.set_label("Vizyon AI", "Ekrana Bak")
        self.btn_vision.set_accent("#58C4FF")
        idle = "LISTENING" if self._listening_active else "IDLE"
        self._set_sys_pill(idle)
        self.on_assistant_message(res)
        try:
            from voice.text_to_speech import speak, clean_text_for_speech
            clean = clean_text_for_speech(res)
            if len(clean) > 260:
                truncated = clean[:260]
                last_dot = max(truncated.rfind("."), truncated.rfind("!"), truncated.rfind("?"))
                spoken = truncated[:last_dot + 1] if last_dot > 80 else truncated.rstrip() + "."
            else:
                spoken = clean
            import threading
            threading.Thread(target=speak, args=(spoken,), daemon=True).start()
        except Exception as e:
            log.error(f"Vision TTS hatası: {e}")

    def _on_vision_failure(self, err: str):
        self.btn_vision.setEnabled(True)
        self.btn_vision.set_label("Vizyon AI", "Ekrana Bak")
        self.btn_vision.set_accent("#58C4FF")
        idle = "LISTENING" if self._listening_active else "IDLE"
        self._set_sys_pill(idle)
        self.on_error_message(f"Vizyon analizi hatası: {err}")

    def _apply_theme(self):
        self.setAutoFillBackground(False)

    def _style_arm_button(self, live: bool):
        if live:
            self.toggle_button.set_label("Ses Bağlantısını Kes", "Mikrofon aktif")
            self.toggle_button.set_accent("#FFB020")
        else:
            self.toggle_button.set_label("Ses Bağlantısını Aç", "Dinlemeyi başlat")
            self.toggle_button.set_accent(NEON_CYAN)

    def _set_directive(self, text: str):
        clean = " ".join((text or "").split())
        if len(clean) > 180:
            clean = clean[:177] + "…"
        self.ai_status_desc.setText(clean or "—")

    def _set_sys_pill(self, state: str):
        label, color = PILL_COPY.get(state, PILL_COPY["OFF"])
        self._dot_color = color
        self.sys_status_badge.set_text(label)
        self.sys_status_badge.set_led(color, bright=True)

    def _blink_dot(self):
        if not self.isVisible():
            return
        if not self._listening_active:
            self.sys_status_badge.set_led(self._dot_color, bright=True)
            return
        self._dot_on = not self._dot_on
        self.sys_status_badge.set_led(self._dot_color, bright=self._dot_on)

    def _paint_pipeline(self, state: str):
        accents = {
            "LISTENING": "#3DFFB0",
            "THINKING": "#FFB020",
            "PROCESSING": "#FF8A3D",
            "SPEAKING": "#3DF0FF",
        }
        if state == "IDLE":
            modes = ["armed", "idle", "idle", "idle"]
        elif state in accents:
            index = {"LISTENING": 0, "THINKING": 1, "PROCESSING": 2, "SPEAKING": 3}[state]
            modes = []
            for i in range(4):
                if i < index:
                    modes.append("done")
                elif i == index:
                    modes.append("active")
                else:
                    modes.append("idle")
        else:
            modes = ["idle", "idle", "idle", "idle"]
        for step, mode in zip(self._steps, modes):
            step.set_mode(mode, accents.get(state, "#3DF0FF"))

    def _enter_standby_ui(self):
        self._listening_active = False
        self._style_arm_button(False)
        self.subsystems_card.set_row_value("Ses Bağlantısı", "Kapalı", "#8BA8BC")
        self._set_directive(f"Bağlantı kapalı. Açıldığında «{self._wake_pretty}» ile uyanırım.")
        self.status_badge.set_text("Beklemede", "Ses bağlantısı kapalı")
        self.status_badge.set_accent(NEON_CYAN)
        self.core_widget.set_state("OFF")
        self.waveform.set_state("IDLE")
        self._set_sys_pill("OFF")
        self._paint_pipeline("OFF")
        self._sync_render_cadence()
        mobile_bridge.set_listening(False)
        mobile_bridge.publish_state("OFF")

    def toggle_listening(self):
        if not self._listening_active:
            self.voice_worker.start()
            self._listening_active = True
            self._style_arm_button(True)
            self.subsystems_card.set_row_value("Ses Bağlantısı", "Açık", "#3DFFB0")
            self._set_directive(
                f"Dinliyorum — netçe «{self._wake_pretty}» deyin "
                "(mikrofon açık, internet gerekli)."
            )
            self.status_badge.set_text("Uyandırma", "Uyandırma kelimesi bekleniyor")
            self.status_badge.set_accent("#7FD8FF")
            self.core_widget.set_state("IDLE")
            self._sync_render_cadence()
            mobile_bridge.set_listening(True)
            mobile_bridge.publish_state("IDLE")
            if self.tray_icon is not None:
                self.tray_icon.showMessage(
                    "RIFKI dinliyor",
                    f"«{self._wake_pretty}» deyin.",
                    QSystemTrayIcon.Information,
                    4000,
                )
        else:
            self.voice_worker.stop()
            self._enter_standby_ui()

    @pyqtSlot(str)
    def _ui_set_status(self, state: str):
        self.on_status_changed(state, from_bridge=True)

    @pyqtSlot(str)
    def _ui_show_user(self, text: str):
        self.on_user_message(text, from_bridge=True)

    @pyqtSlot(str)
    def _ui_show_assistant(self, text: str):
        self.on_assistant_message(text, from_bridge=True)

    def on_status_changed(self, state: str, from_bridge: bool = False):
        self.core_widget.set_state(state)
        self.waveform.set_state(state)
        self._paint_pipeline(state)
        self._set_sys_pill(state)
        title, detail = STATUS_COPY.get(state, (state, ""))
        _, accent = PILL_COPY.get(state, PILL_COPY["IDLE"])
        self.status_badge.set_text(title, detail)
        self.status_badge.set_accent(accent)
        self._sync_render_cadence()
        if not from_bridge:
            mobile_bridge.publish_state(state)

    def on_user_message(self, text: str, from_bridge: bool = False):
        safe = html.escape(text)
        self.chat_log.append(
            f"<div style='margin-top:8px'><span style='color:#6D8FA3'>KULLANICI</span><br>"
            f"<span style='color:#E7F7FF'>{safe}</span></div>"
        )
        self._set_directive(text)
        if not from_bridge:
            mobile_bridge.publish_user(text)

    def on_assistant_message(self, text: str, from_bridge: bool = False):
        safe = html.escape(text)
        self.chat_log.append(
            f"<div style='margin-top:8px'><span style='color:#3DFFB0'>RIFKI</span><br>"
            f"<span style='color:#D7FFF0'>{safe}</span></div>"
        )
        self._set_directive(text)
        if not from_bridge:
            mobile_bridge.publish_assistant(text)

    def on_error_message(self, text: str):
        safe = html.escape(text)
        self.chat_log.append(
            f"<div style='margin-top:8px'><span style='color:#FF6B6B'>HATA</span><br>"
            f"<span style='color:#FFB4B4'>{safe}</span></div>"
        )
        self._set_directive(text)
        mobile_bridge.publish_error(text)

    def on_wake_acknowledged(self):
        if self.tray_icon is None:
            return
        self.tray_icon.showMessage(
            "RIFKI",
            "Efendim, dinliyorum.",
            QSystemTrayIcon.Information,
            4000,
        )

    def on_stopped_by_voice(self):
        """VoiceWorker sesli 'dinlemeyi durdur' komutuyla kendi kendini
        durdurduğunda butonu ve durumu senkronize eder."""
        self._enter_standby_ui()

    def on_confirmation_requested(self, prompt: str):
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Warning)
        box.setWindowFlag(Qt.WindowStaysOnTopHint, True)
        box.setWindowTitle("ONAY GEREKLİ")
        box.setText(prompt)
        yes = box.addButton("ONAYLA", QMessageBox.YesRole)
        no = box.addButton("İPTAL", QMessageBox.NoRole)
        box.setDefaultButton(no)
        box.exec_()
        answer = "evet" if box.clickedButton() is yes else "hayır"
        self.confirm_bridge.provide_answer(answer)

    def _update_stats(self):
        if not self.isVisible():
            return
        # interval=None: blocking yok (önceki çağrıdan bu yana ölçüm)
        self.cpu_gauge.set_value(psutil.cpu_percent(interval=None))
        self.ram_gauge.set_value(psutil.virtual_memory().percent)
        self._stats_tick += 1
        if self._stats_tick == 1 or self._stats_tick % self._disk_sample_every == 0:
            try:
                import os as _os
                disk_path = "C:\\" if _os.name == "nt" else "/"
                self.disk_gauge.set_value(psutil.disk_usage(disk_path).percent)
            except Exception:
                pass

    def _update_clock(self):
        if not self.isVisible():
            return
        now = datetime.datetime.now()
        self.clock_badge.set_text(
            now.strftime("%H:%M:%S"),
            f"{now.day} {MONTHS_TR[now.month - 1]} {now.year}",
        )

    def closeEvent(self, event):
        tunnel_manager.stop()
        mobile_bridge.stop()
        self.voice_worker.stop()
        self.voice_worker.wait(2000)
        event.accept()


def run_app():
    import sys
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setQuitOnLastWindowClosed(False)
    app.setStyleSheet(APP_QSS)
    window = MainWindow()
    from core.single_instance import start_single_instance_listener
    start_single_instance_listener(lambda: QMetaObject.invokeMethod(window, "_bring_to_front", Qt.QueuedConnection))
    window.show()
    sys.exit(app.exec_())
