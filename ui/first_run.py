"""
ui/first_run.py
---------------
Modern Spatial Liquid Glass Gemini API ayarları penceresi.
"""

from __future__ import annotations

import os
from pathlib import Path

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QVBoxLayout,
)

from config.settings import ENV_PATH, settings
from core.logger import get_logger
from ui.ui_3d import Badge3DPlaque, GlassDialogBase, Icon3DButton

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

    try:
        from core import ai as ai_mod
        ai_mod.rifki_brain.api_key = clean_key
        ai_mod.rifki_brain.model_name = clean_model
    except Exception as e:
        log.warning(f"Gemini ayarları canlı güncellenemedi: {e}")
    log.info(f"Gemini ayarları .env dosyasına yazıldı (model={clean_model}).")


_FIELD_QSS = """
QLineEdit, QComboBox {
    background-color: rgba(6, 14, 24, 175);
    border: 1px solid rgba(255, 255, 255, 38);
    border-radius: 10px;
    padding: 8px 12px;
    color: #F2FAFF;
    font-family: 'Segoe UI';
    font-size: 13px;
}
QLineEdit:focus, QComboBox:focus {
    border: 1px solid rgba(61, 240, 255, 175);
    background-color: rgba(8, 18, 30, 210);
}
QComboBox::drop-down {
    border: none;
    width: 24px;
}
QComboBox QAbstractItemView {
    background-color: #0B1522;
    color: #E7F4FC;
    border: 1px solid rgba(255, 255, 255, 42);
    selection-background-color: rgba(61, 240, 255, 70);
    outline: none;
}
"""


class FirstRunDialog(GlassDialogBase):
    def __init__(self, parent=None):
        super().__init__("Gemini API Ayarları", accent="#3DF0FF", parent=parent)
        self.setFixedWidth(468)

        has_key = api_key_present()
        status_badge = Badge3DPlaque(
            "API anahtarı kayıtlı" if has_key else "API anahtarı gerekli",
            accent="#3DFFB0" if has_key else "#FFB020",
            title_pt=9,
            show_led=True,
            align=Qt.AlignLeft,
            radius=13.0,
            depth=1.5,
            pad_x=14,
            pad_y=4,
        )
        self.content_layout.addWidget(status_badge, alignment=Qt.AlignLeft)

        info_card = QFrame()
        info_card.setStyleSheet(
            "QFrame { background: rgba(6, 14, 24, 130); "
            "border: 1px solid rgba(255, 255, 255, 28); border-radius: 12px; }"
        )
        il = QVBoxLayout(info_card)
        il.setContentsMargins(14, 11, 14, 11)
        tip = QLabel(
            "RIFKI doğrudan Google Gemini API ile çalışır (ek program gerekmez).<br>"
            "Ücretsiz anahtarını buradan alabilirsin: "
            "<a style='color:#3DF0FF; text-decoration:none;' "
            "href='https://aistudio.google.com/apikey'>aistudio.google.com/apikey</a><br>"
            "<span style='color:#8EA8BC; font-size:11px;'>"
            "Kaydet'e bastığında ayarlar .env dosyasına otomatik yazılır.</span>"
        )
        tip.setOpenExternalLinks(True)
        tip.setWordWrap(True)
        tip.setTextFormat(Qt.RichText)
        tip.setStyleSheet(
            "color: #D7ECF8; font-family: 'Segoe UI'; font-size: 12px; "
            "background: transparent; border: none;"
        )
        il.addWidget(tip)
        self.content_layout.addWidget(info_card)

        lbl_key = QLabel("GEMINI_API_KEY")
        lbl_key.setStyleSheet(
            "color: #96B8CE; font-family: 'Segoe UI'; font-size: 11px; "
            "font-weight: 600; background: transparent;"
        )
        self.content_layout.addWidget(lbl_key)

        self.key_edit = QLineEdit()
        current_key = (os.getenv("GEMINI_API_KEY") or "").strip()
        if current_key and not current_key.startswith("AIzaSyXXXX"):
            self.key_edit.setText(current_key)
        self.key_edit.setEchoMode(QLineEdit.Password)
        self.key_edit.setPlaceholderText("AIzaSy…")
        self.key_edit.setStyleSheet(_FIELD_QSS)
        self.content_layout.addWidget(self.key_edit)

        lbl_model = QLabel("Model (GEMINI_MODEL)")
        lbl_model.setStyleSheet(
            "color: #96B8CE; font-family: 'Segoe UI'; font-size: 11px; "
            "font-weight: 600; background: transparent;"
        )
        self.content_layout.addWidget(lbl_model)

        self.model_combo = QComboBox()
        self.model_combo.setEditable(True)
        self.model_combo.addItems(AVAILABLE_MODELS)
        current_model = _normalize_model(os.getenv("GEMINI_MODEL", DEFAULT_MODEL))
        self.model_combo.setCurrentText(current_model)
        self.model_combo.setStyleSheet(_FIELD_QSS)
        self.content_layout.addWidget(self.model_combo)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)
        btn_row.addStretch(1)

        self.btn_later = Icon3DButton("Sonra", kind="close", accent="#7B98AC")
        self.btn_later.setMinimumSize(112, 44)
        self.btn_later.clicked.connect(self.reject)
        btn_row.addWidget(self.btn_later)

        self.btn_save = Icon3DButton("Kaydet", kind="check", accent="#3DF0FF", primary=True)
        self.btn_save.setMinimumSize(132, 44)
        self.btn_save.clicked.connect(self._save)
        btn_row.addWidget(self.btn_save)

        self.content_layout.addSpacing(4)
        self.content_layout.addLayout(btn_row)
        self.adjustSize()

    def _save(self):
        key = self.key_edit.text().strip()
        if not key or key.startswith("AIzaSyXXXX"):
            QMessageBox.warning(
                self,
                "RIFKI",
                "Geçerli bir Gemini API anahtarı gir (AIzaSy…).",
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
