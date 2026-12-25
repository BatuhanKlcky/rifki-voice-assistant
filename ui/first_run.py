"""
ui/first_run.py
---------------
İlk açılış / Gemini API ayarı: anahtar ve model formu, .env güncelleme.
"""

from __future__ import annotations

import os
from pathlib import Path

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QLabel,
    QLineEdit,
    QMessageBox,
    QVBoxLayout,
)

from config.settings import ENV_PATH, settings
from core.logger import get_logger

log = get_logger("ui.first_run")

DEFAULT_MODEL = "gemini-3.8-flash"
AVAILABLE_MODELS = [
    "gemini-3.8-flash",
    "gemini-flash-latest",
    "gemini-3.5-flash-lite",
]


def _normalize_model(raw: str | None) -> str:
    model = (raw or DEFAULT_MODEL).strip()
    if model.startswith("models/"):
        model = model[len("models/"):]
    return model or DEFAULT_MODEL


def api_key_present() -> bool:
    key = (os.getenv("GEMINI_API_KEY") or "").strip()
    return bool(key) and not key.startswith("AIzaSyXXXX")


def needs_first_run() -> bool:
    """Yalnızca geçerli GEMINI_API_KEY yoksa form göster."""
    return not api_key_present()


def _upsert_env(path: Path, updates: dict[str, str]) -> None:
    lines: list[str] = []
    if path.is_file():
        lines = path.read_text(encoding="utf-8").splitlines()
    keys_done = set()
    out: list[str] = []
    for line in lines:
        matched = False
        for key, value in updates.items():
            if line.startswith(f"{key}="):
                out.append(f"{key}={value}")
                keys_done.add(key)
                matched = True
                break
        if not matched:
            out.append(line)
    for key, value in updates.items():
        if key not in keys_done:
            out.append(f"{key}={value}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(out) + "\n", encoding="utf-8")
    for key, value in updates.items():
        os.environ[key] = value


def apply_gemini_settings(api_key: str, model: str = "") -> None:
    clean_key = api_key.strip()
    clean_model = _normalize_model(model)
    updates = {
        "GEMINI_API_KEY": clean_key,
        "GEMINI_MODEL": clean_model,
    }
    _upsert_env(ENV_PATH, updates)

    settings.GEMINI_API_KEY = clean_key
    settings.GEMINI_MODEL = clean_model

    # core.ai rifki_brain singleton — runtime'da canlı güncelle
    try:
        from core import ai as ai_mod
        ai_mod.rifki_brain.api_key = clean_key
        ai_mod.rifki_brain.model_name = clean_model
    except Exception as e:
        log.warning(f"Gemini ayarları canlı güncellenemedi: {e}")
    log.info(f"Gemini ayarları .env dosyasına yazıldı (model={clean_model}).")


class FirstRunDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("RIFKI — Gemini API Ayarları")
        self.setWindowFlags(self.windowFlags() | Qt.WindowStaysOnTopHint)
        self.setMinimumWidth(440)

        layout = QVBoxLayout(self)
        has_key = api_key_present()
        key_note = (
            "Durum: <b>API anahtarı kayıtlı.</b> İstersen aşağıdan güncelleyebilirsin."
            if has_key
            else "Durum: <b>API anahtarı henüz kayıtlı değil.</b>"
        )
        tip = QLabel(
            f"{key_note}<br><br>"
            "RIFKI doğrudan Google Gemini API ile çalışır (ek program gerekmez).<br>"
            "Ücretsiz API anahtarını buradan alabilirsin:<br>"
            "<a href='https://aistudio.google.com/apikey'>"
            "aistudio.google.com/apikey</a>"
            "<br><br>Kaydet'e bastığında ayarlar <code>.env</code> dosyasına otomatik yazılır."
        )
        tip.setOpenExternalLinks(True)
        tip.setWordWrap(True)
        tip.setTextFormat(Qt.RichText)
        layout.addWidget(tip)

        layout.addWidget(QLabel("GEMINI_API_KEY"))
        self.key_edit = QLineEdit()
        current_key = (os.getenv("GEMINI_API_KEY") or "").strip()
        if current_key and not current_key.startswith("AIzaSyXXXX"):
            self.key_edit.setText(current_key)
        self.key_edit.setEchoMode(QLineEdit.Password)
        self.key_edit.setPlaceholderText("AIzaSy...")
        layout.addWidget(self.key_edit)

        layout.addWidget(QLabel("Model (GEMINI_MODEL)"))
        self.model_combo = QComboBox()
        self.model_combo.setEditable(True)
        self.model_combo.addItems(AVAILABLE_MODELS)
        current_model = _normalize_model(os.getenv("GEMINI_MODEL", DEFAULT_MODEL))
        self.model_combo.setCurrentText(current_model)
        layout.addWidget(self.model_combo)

        buttons = QDialogButtonBox(
            QDialogButtonBox.Save | QDialogButtonBox.Ignore
        )
        buttons.button(QDialogButtonBox.Save).setText("Kaydet")
        buttons.button(QDialogButtonBox.Ignore).setText("Sonra")
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _save(self):
        key = self.key_edit.text().strip()
        if not key or key.startswith("AIzaSyXXXX"):
            QMessageBox.warning(
                self,
                "RIFKI",
                "Geçerli bir Gemini API anahtarı gir (AIzaSy...).",
            )
            return
        model = self.model_combo.currentText().strip() or DEFAULT_MODEL
        apply_gemini_settings(key, model)
        self.accept()


def maybe_show_first_run(parent=None) -> None:
    """GEMINI_API_KEY yoksa ilk açılış formunu aç."""
    if not needs_first_run():
        return
    dlg = FirstRunDialog(None)
    dlg.raise_()
    dlg.activateWindow()
    dlg.exec_()


def open_api_settings_dialog(parent=None) -> None:
    """Tepsi menüsünden Gemini API ayarlarını üstte aç."""
    dlg = FirstRunDialog(None)
    dlg.raise_()
    dlg.activateWindow()
    dlg.exec_()
