"""
ui/spotlight.py
---------------
Modern Spatial Liquid Glass hızlı komut ve soru çubuğu (Ctrl+Space / Ctrl+Shift+R).
"""

from __future__ import annotations

from typing import Optional

from PyQt5.QtCore import Qt, QThread, pyqtSignal
from PyQt5.QtGui import QKeySequence
from PyQt5.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLineEdit,
    QShortcut,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from core.logger import get_logger
from ui.ui_3d import Badge3DPlaque, Icon3DButton, Panel3D

log = get_logger("ui.spotlight")


class VoiceWorkerThread(QThread):
    transcription_ready = pyqtSignal(str)
    error_occurred = pyqtSignal(str)

    def run(self):
        try:
            from voice.speech_to_text import listen_and_transcribe
            text = listen_and_transcribe(timeout=4, phrase_time_limit=12)
            self.transcription_ready.emit(text)
        except Exception as e:
            self.error_occurred.emit(str(e))


class CommandWorkerThread(QThread):
    response_ready = pyqtSignal(str)
    error_occurred = pyqtSignal(str)

    def __init__(self, command_text: str, parent=None):
        super().__init__(parent)
        self.command_text = command_text

    def run(self):
        try:
            cmd = self.command_text.casefold()
            if any(k in cmd for k in (
                "ekrana bak", "ekrani incele", "ekranı incele",
                "vizyon", "vision", "ekranda ne var", "ekran analizi",
            )):
                from tools.vision import analyze_screen
                reply = analyze_screen(self.command_text)
            else:
                from core.ai import rifki_brain
                reply = rifki_brain.process(self.command_text)
            self.response_ready.emit(reply)
        except Exception as e:
            self.error_occurred.emit(f"Hata: {e}")


class SpotlightWindow(QWidget):
    command_executed = pyqtSignal(str, str)  # (user_text, assistant_reply)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("RIFKI Spotlight")
        self.setWindowFlags(
            Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
        )
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, False)

        self._voice_thread: Optional[VoiceWorkerThread] = None
        self._cmd_thread: Optional[CommandWorkerThread] = None
        self._is_listening = False

        self._build_ui()
        self._setup_shortcuts()

    def _build_ui(self):
        self.setFixedWidth(700)

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(8, 8, 8, 8)

        self.container = Panel3D("", accent="#3DF0FF", parent=self)
        main_layout.addWidget(self.container)

        container_layout = QVBoxLayout(self.container)
        container_layout.setContentsMargins(16, 14, 16, 16)
        container_layout.setSpacing(12)

        # Header bar with 3D glass status pill + subtle hint pill
        header_layout = QHBoxLayout()
        header_layout.setSpacing(8)

        self.status_badge = Badge3DPlaque(
            "RIFKI · Hazır",
            accent="#3DF0FF",
            title_pt=9,
            show_led=True,
            align=Qt.AlignLeft,
            radius=13.0,
            depth=1.5,
            pad_x=14,
            pad_y=4,
        )
        header_layout.addWidget(self.status_badge)
        header_layout.addStretch(1)

        hint_badge = Badge3DPlaque(
            "Esc · Kapat   Enter · Gönder",
            accent="#5A7A90",
            title_pt=8,
            radius=11.0,
            depth=1.5,
            pad_x=12,
            pad_y=4,
        )
        header_layout.addWidget(hint_badge)

        self.btn_close = Icon3DButton("", kind="close", accent="#FF6B6B", circular=True)
        self.btn_close.setFixedSize(28, 28)
        self.btn_close.setToolTip("Kapat (Esc)")
        self.btn_close.clicked.connect(self.hide)
        header_layout.addWidget(self.btn_close)

        container_layout.addLayout(header_layout)

        # Input Row
        input_row = QHBoxLayout()
        input_row.setSpacing(8)

        self.btn_mic = Icon3DButton("", kind="voice", accent="#7FD8FF", circular=True)
        self.btn_mic.setFixedSize(38, 38)
        self.btn_mic.setToolTip("Bas ve Konuş (Mikrofon)")
        self.btn_mic.clicked.connect(self._toggle_voice_input)
        input_row.addWidget(self.btn_mic)

        self.btn_vision = Icon3DButton("", kind="vision", accent="#58C4FF", circular=True)
        self.btn_vision.setFixedSize(38, 38)
        self.btn_vision.setToolTip("Ekrana Bak / Canlı Vizyon Analizi")
        self.btn_vision.clicked.connect(self._trigger_screen_vision)
        input_row.addWidget(self.btn_vision)

        self.input_edit = QLineEdit()
        self.input_edit.setPlaceholderText("Rıfkı'ya sor veya komut ver… (örn: 'Spotify aç', 'sesi %40 yap')")
        self.input_edit.setFixedHeight(40)
        self.input_edit.setStyleSheet("""
            QLineEdit {
                background-color: rgba(6, 14, 24, 165);
                border: 1px solid rgba(255, 255, 255, 38);
                border-radius: 12px;
                padding: 0 14px;
                color: #F2FAFF;
                font-family: 'Segoe UI';
                font-size: 13px;
                selection-background-color: #3DF0FF;
                selection-color: #031018;
            }
            QLineEdit:focus {
                border: 1px solid rgba(61, 240, 255, 165);
                background-color: rgba(8, 18, 30, 200);
            }
        """)
        self.input_edit.returnPressed.connect(self._submit_command)
        input_row.addWidget(self.input_edit, stretch=1)

        self.btn_send = Icon3DButton("", kind="send", accent="#3DF0FF", circular=True, primary=True)
        self.btn_send.setFixedSize(38, 38)
        self.btn_send.setToolTip("Komutu Çalıştır (Enter)")
        self.btn_send.clicked.connect(self._submit_command)
        input_row.addWidget(self.btn_send)

        container_layout.addLayout(input_row)

        # Response Card Area (hidden by default)
        self.response_area = QTextEdit()
        self.response_area.setReadOnly(True)
        self.response_area.setFixedHeight(130)
        self.response_area.setStyleSheet("""
            QTextEdit {
                background-color: rgba(6, 14, 24, 155);
                border: 1px solid rgba(255, 255, 255, 32);
                border-radius: 12px;
                padding: 12px;
                color: #E2F8FF;
                font-family: 'Segoe UI';
                font-size: 13px;
            }
            QScrollBar:vertical { background: transparent; width: 6px; margin: 4px 2px; }
            QScrollBar::handle:vertical { background: rgba(140, 210, 238, 100); border-radius: 3px; min-height: 20px; }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
        """)
        self.response_area.hide()
        container_layout.addWidget(self.response_area)

    def _setup_shortcuts(self):
        esc_shortcut = QShortcut(QKeySequence(Qt.Key_Escape), self)
        esc_shortcut.activated.connect(self.hide)

    def show_spotlight(self):
        screen = QApplication.primaryScreen()
        if screen:
            geo = screen.availableGeometry()
            x = (geo.width() - self.width()) // 2
            y = geo.height() // 4
            self.move(x, y)

        self.input_edit.clear()
        self.response_area.hide()
        self.adjustSize()
        self._set_status("Hazır", "#3DF0FF")
        self.show()
        self.raise_()
        self.activateWindow()
        self.input_edit.setFocus()

    def _set_status(self, text: str, color: str = "#3DF0FF"):
        self.status_badge.set_text(f"RIFKI · {text}")
        self.status_badge.set_led(color, bright=True)

    def _toggle_voice_input(self):
        if self._is_listening:
            return
        self._is_listening = True
        self.btn_mic.set_accent("#FF5A6B")
        self._set_status("Dinliyor…", "#FF5A6B")

        self._voice_thread = VoiceWorkerThread(self)
        self._voice_thread.transcription_ready.connect(self._on_voice_transcribed)
        self._voice_thread.error_occurred.connect(self._on_voice_error)
        self._voice_thread.start()

    def _on_voice_transcribed(self, text: str):
        self._is_listening = False
        self.btn_mic.set_accent("#7FD8FF")
        if text.strip():
            self.input_edit.setText(text.strip())
            self._submit_command()
        else:
            self._set_status("Ses duyulmadı", "#FFB020")

    def _on_voice_error(self, err: str):
        self._is_listening = False
        self.btn_mic.set_accent("#7FD8FF")
        self._set_status("Mikrofon hatası", "#FF5A6B")

    def _trigger_screen_vision(self):
        current_text = self.input_edit.text().strip()
        cmd = current_text if current_text else "Ekrana bak, ekranda ne var ve önemli detayları özetle."
        self.input_edit.setText(cmd)
        self._submit_command()

    def _submit_command(self):
        text = self.input_edit.text().strip()
        if not text:
            return

        self._set_status("Düşünüyor…", "#FFB020")
        self.input_edit.setEnabled(False)
        self.btn_send.setEnabled(False)
        self.response_area.show()
        self.response_area.setText("Komut işleniyor…")
        self.adjustSize()

        self._cmd_thread = CommandWorkerThread(text, self)
        self._cmd_thread.response_ready.connect(lambda reply: self._on_command_finished(text, reply))
        self._cmd_thread.error_occurred.connect(lambda err: self._on_command_finished(text, err))
        self._cmd_thread.start()

    def _on_command_finished(self, text: str, reply: str):
        self.input_edit.setEnabled(True)
        self.btn_send.setEnabled(True)
        self._set_status("Tamamlandı", "#3DFFB0")
        self.response_area.setText(reply)
        self.command_executed.emit(text, reply)

        try:
            import threading
            from voice.text_to_speech import speak
            threading.Thread(target=speak, args=(reply,), daemon=True).start()
        except Exception:
            pass
