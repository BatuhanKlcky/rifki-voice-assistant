"""
tools/vision.py
---------------
Multimodal Vision Motoru.
Bilgisayar ekranının anlık görüntüsünü yakalar ve Google Gemini Vision API
üzerinden ekrandaki kodları, hata pencerelerini, metinleri ve görselleri analiz eder.
"""

import base64
import os
import time
from pathlib import Path

import requests
from dotenv import load_dotenv

from core.logger import get_logger
from tools.system import capture_screenshot_for_mobile

log = get_logger("tools.vision")

# .env yükle
_ENV_PATH = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(dotenv_path=_ENV_PATH)

_DEFAULT_MODEL = "gemini-3.8-flash"
_FALLBACK_MODELS = ("gemini-flash-latest", "gemini-3.5-flash-lite")
_TRANSIENT_HTTP_STATUSES = (500, 502, 503, 504)


def get_screen_base64(max_width: int = 1600, quality: int = 80) -> str:
    """Ekran görüntüsünü alıp base64 string olarak döner."""
    jpeg_bytes = capture_screenshot_for_mobile(max_width=max_width, quality=quality)
    return base64.b64encode(jpeg_bytes).decode("ascii")


def _analyze_with_gemini(prompt: str, b64_img: str, api_key: str) -> str:
    """Doğrudan Google Gemini Vision REST API çağırır (503/404 yedeklemeli)."""
    primary_model = (os.getenv("GEMINI_MODEL", _DEFAULT_MODEL) or _DEFAULT_MODEL).strip()
    if primary_model.startswith("models/"):
        primary_model = primary_model[len("models/"):]
    primary_model = primary_model or _DEFAULT_MODEL

    candidate_models = [primary_model] + [m for m in _FALLBACK_MODELS if m != primary_model]
    headers = {
        "Content-Type": "application/json",
        "x-goog-api-key": api_key.strip(),
    }

    payload = {
        "contents": [
            {
                "parts": [
                    {
                        "text": (
                            f"Kullanıcının isteği: {prompt}\n\n"
                            "Ekteki ekran görüntüsünü incele. Açık uygulamaları, metinleri, "
                            "hata pencerelerini veya kullanıcının sorduğu detayları Türkçe, açık ve net bir şekilde açıkla."
                        )
                    },
                    {
                        "inlineData": {
                            "mimeType": "image/jpeg",
                            "data": b64_img,
                        }
                    },
                ]
            }
        ]
    }

    last_error = ""
    for idx, model in enumerate(candidate_models):
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        max_attempts = 2 if idx == 0 else 1
        for attempt in range(max_attempts):
            resp = requests.post(url, headers=headers, json=payload, timeout=25)
            if resp.ok:
                data = resp.json()
                candidates = data.get("candidates") or []
                if candidates:
                    parts = candidates[0].get("content", {}).get("parts", [])
                    texts = [
                        p.get("text", "")
                        for p in parts
                        if isinstance(p, dict) and p.get("text") and not p.get("thought")
                    ]
                    if texts:
                        return "".join(texts).strip()
                return "Ekran analiz edilemedi (Gemini boş içerik döndürdü)."

            last_error = f"Gemini API HTTP {resp.status_code} ({model}): {resp.text[:150]}"
            if resp.status_code in _TRANSIENT_HTTP_STATUSES and attempt + 1 < max_attempts:
                log.warning(f"Gemini Vision {model} HTTP {resp.status_code}; 1.0s sonra tekrar deneniyor...")
                time.sleep(1.0)
                continue
            if resp.status_code in (404, *_TRANSIENT_HTTP_STATUSES) and idx + 1 < len(candidate_models):
                log.warning(f"Gemini Vision {model} kullanılamıyor (HTTP {resp.status_code}); yedek modele geçiliyor...")
                break
            raise RuntimeError(last_error)

    raise RuntimeError(last_error or "Gemini Vision yanıt vermedi.")


def _offline_fallback(prompt: str) -> str:
    """Vision API kullanılamıyorken yerel pencere ve sistem durumunu özetler."""
    try:
        from tools.desktop_automation import get_active_window_title
        active = get_active_window_title()
    except Exception:
        active = "Bilinmiyor"

    return (
        f"Görsel analiz API'sine erişilemedi. Ancak sistem tespitine göre şu an ön planda "
        f"aktif olan pencere: '{active}'. "
        f"(Tam AI Vision analizi için geçerli bir GEMINI_API_KEY tanımlı olmalıdır.)"
    )


def analyze_screen(question: str = "Ekranda ne görüyorsun? Özetle.") -> str:
    """
    Mevcut masaüstünün ekran görüntüsünü alır ve Google Gemini Vision AI ile inceler.
    Ekrandaki pencereleri, hataları, kodları veya metinleri analiz eder.
    """
    log.info(f"Ekran analizi başlatılıyor: {question}")
    try:
        b64_img = get_screen_base64(max_width=1600, quality=80)
    except Exception as e:
        log.error(f"Ekran görüntüsü alınamadı: {e}")
        return f"Ekran görüntüsü alınamadı: {e}"

    gemini_key = (os.getenv("GEMINI_API_KEY", "") or "").strip()

    if gemini_key and not gemini_key.startswith("AIzaSyXXXX"):
        try:
            res = _analyze_with_gemini(question, b64_img, gemini_key)
            if res:
                log.info("Ekran analizi Gemini üzerinden tamamlandı.")
                return res
        except Exception as e:
            log.warning(f"Gemini Vision başarısız oldu: {e}")

    return _offline_fallback(question)
