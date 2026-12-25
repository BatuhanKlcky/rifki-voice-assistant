"""
core/ai.py
----------
Doğrudan Google Gemini REST API üzerinden çalışan yapay zekâ bağlantısı.

Sohbetin yanında Gemini native function calling kullanır: model bir işlem
isterse core/router.execute_tool ile gerçek aracı çalıştırır, sonucu geri
verir ve sesli okunacak kısa Türkçe cümleyi alır.
"""

import os
import re
import time

import requests
from dotenv import load_dotenv

from config.settings import settings
from core.logger import get_logger
from core.router import TOOL_SCHEMAS, execute_tool

load_dotenv(dotenv_path=settings.BASE_DIR / ".env")
log = get_logger("core.ai")

_MAX_ROUNDS = 4
_MAX_TOOL_CALLS = 6
_HISTORY_LIMIT = 8
_DEFAULT_MODEL = "gemini-3.8-flash"
_FALLBACK_MODELS = ("gemini-flash-latest", "gemini-3.5-flash-lite")
_TRANSIENT_HTTP_STATUSES = (500, 502, 503, 504)
_GEMINI_ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"


def _normalize_model_name(raw_model: str | None) -> str:
    model = (raw_model or _DEFAULT_MODEL).strip()
    if model.startswith("models/"):
        model = model[len("models/"):]
    return model or _DEFAULT_MODEL


def _gemini_tools() -> list[dict]:
    declarations = []
    for schema in TOOL_SCHEMAS:
        decl = {
            "name": schema["name"],
            "description": schema.get("description", ""),
        }
        input_schema = schema.get("input_schema") or {}
        props = input_schema.get("properties")
        # Gemini REST API, properties alanı boş ({}) olan OBJECT şemasını HTTP 400 ile reddeder.
        if isinstance(props, dict) and len(props) > 0:
            decl["parameters"] = input_schema
        declarations.append(decl)
    return declarations


def _strip_think(text: str) -> str:
    cleaned = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL).strip()
    return cleaned or text.strip()


def _extract_text(parts: list) -> str:
    texts = []
    for part in parts:
        if not isinstance(part, dict):
            continue
        if part.get("thought"):
            continue
        text = part.get("text")
        if text:
            texts.append(str(text))
    return _strip_think("\n".join(texts)) if texts else ""


def _extract_function_calls(parts: list) -> list[dict]:
    calls = []
    for part in parts:
        if isinstance(part, dict) and isinstance(part.get("functionCall"), dict):
            calls.append(part["functionCall"])
    return calls


class GeminiAI:
    def __init__(self):
        self.api_key = (os.getenv("GEMINI_API_KEY", "") or "").strip()
        self.model_name = _normalize_model_name(os.getenv("GEMINI_MODEL", _DEFAULT_MODEL))
        self._tools = _gemini_tools()
        self._history = []
        self.system_prompt = (
            "Sen RIFKI adlı masaüstü sesli asistanısın. Yanıtların sesli okunur: "
            "kısa, net, günlük Türkçe kur. "
            "Kullanıcı bilgisayarda bir işlem istiyorsa ilgili aracı çağır ve "
            "işlemi yapmadan yaptığını söyleme. Araç sonucunu aldıktan sonra "
            "ne olduğunu bir veya iki cümleyle anlat. "
            "Sohbet, açıklama ve fikir sorularında araç çağırma. "
            "Birden fazla işlem varsa araçları sırayla çağır."
        )

    def _is_key_configured(self) -> bool:
        key = (self.api_key or "").strip()
        return bool(key) and not key.startswith("AIzaSyXXXX")

    def process(self, prompt: str, ask_fn=None, status_callback=None) -> str:
        try:
            if not self._is_key_configured():
                return (
                    "Gemini API anahtarı ayarlı değil. Tepsi simgesinden "
                    "«Gemini API Ayarları»na girip anahtarını kaydet."
                )

            if status_callback:
                status_callback("THINKING")

            system_content = self.system_prompt
            try:
                from core.memory import long_term_memory
                known = long_term_memory.get_known_facts_summary(limit=10)
                if known:
                    system_content += f"\n\nKullanıcı hakkında hafızandaki bilgiler:\n{known}"
            except Exception:
                pass

            contents = list(self._history)
            contents.append({"role": "user", "parts": [{"text": prompt}]})

            use_tools = True
            tool_runs = 0
            last_tool_text = ""

            for _round in range(_MAX_ROUNDS):
                try:
                    data = self._complete(system_content, contents, use_tools=use_tools)
                except _ToolsUnsupported:
                    if not use_tools:
                        raise
                    log.warning("Gemini araç çağrısını kabul etmedi; düz sohbet kullanılıyor.")
                    use_tools = False
                    contents = list(self._history)
                    contents.append({"role": "user", "parts": [{"text": prompt}]})
                    continue

                candidate = (data.get("candidates") or [{}])[0]
                content = candidate.get("content") or {}
                parts = content.get("parts") or []
                calls = _extract_function_calls(parts) if use_tools else []

                if not calls:
                    text = _extract_text(parts) or last_tool_text or "Tamam."
                    self._remember(prompt, text)
                    log.info(f"Rıfkı Yanıtı Hazır: {text[:50]}...")
                    return text

                if status_callback:
                    status_callback("PROCESSING")

                # Gemini 2.5/3.x thoughtSignature alanlarını korumak için model parts aynen eklenir.
                contents.append({"role": "model", "parts": parts})

                response_parts = []
                for call in calls:
                    if tool_runs >= _MAX_TOOL_CALLS:
                        break
                    tool_runs += 1
                    name = call.get("name") or ""
                    args = call.get("args") or {}
                    if not isinstance(args, dict):
                        args = {}
                    log.info(f"Araç çağrısı: {name} {args}")
                    result = execute_tool(name, args, ask_fn=ask_fn)
                    last_tool_text = str(result)
                    response_parts.append({
                        "functionResponse": {
                            "name": name,
                            "response": {"result": last_tool_text},
                        }
                    })

                if not response_parts:
                    break
                contents.append({"role": "user", "parts": response_parts})

            fallback = last_tool_text or "İşlemi tamamlayamadım."
            self._remember(prompt, fallback)
            return fallback

        except requests.exceptions.ConnectionError as e:
            log.error(f"Kritik İletişim Hatası: {e}")
            return "Google Gemini servisine ulaşılamıyor. İnternet bağlantını kontrol et."
        except requests.exceptions.ReadTimeout:
            log.error("İstek zaman aşımına uğradı!")
            return "Gemini bağlantısı zaman aşımına uğradı."
        except _GeminiHttpError as e:
            return self._http_error_message(e.status, e.detail)
        except Exception as e:
            detail = str(e)
            match = re.search(r"\bHTTP\s+(\d{3})\b", detail, flags=re.IGNORECASE)
            if match:
                return self._http_error_message(int(match.group(1)), detail)
            log.error(f"Kritik İletişim Hatası: {e}", exc_info=True)
            return f"Bir hata oluştu: {detail[:160]}"

    def _http_error_message(self, status: int, detail: str) -> str:
        text = (detail or "").lower()
        log.error(f"Gemini HTTP {status}: {(detail or '')[:200]}")
        if status == 429:
            return "Gemini API kotası doldu; biraz sonra tekrar dene."
        if status in _TRANSIENT_HTTP_STATUSES:
            return f"Gemini sunucuları şu an yoğun ({status}). Birkaç saniye sonra tekrar dene."
        if status in (401, 403) or (
            status == 400 and ("api key" in text or "api_key" in text)
        ):
            return (
                "Gemini API anahtarı geçersiz veya yetkisiz. "
                "Tepsi simgesinden «Gemini API Ayarları»nı kontrol et."
            )
        if status == 404:
            return (
                f"Seçili Gemini modeli bulunamadı ({self.model_name}). "
                f"Ayarlardan modeli {_DEFAULT_MODEL} olarak seç."
            )
        return f"Gemini servisi hata verdi ({status})."

    def _complete(self, system_content: str, contents: list, use_tools: bool) -> dict:
        primary_model = _normalize_model_name(self.model_name)
        candidate_models = [primary_model] + [m for m in _FALLBACK_MODELS if m != primary_model]
        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": self.api_key.strip(),
        }

        payload = {
            "systemInstruction": {"parts": [{"text": system_content}]},
            "contents": contents,
        }
        if use_tools and self._tools:
            payload["tools"] = [{"functionDeclarations": self._tools}]
            payload["toolConfig"] = {"functionCallingConfig": {"mode": "AUTO"}}

        last_error: _GeminiHttpError | None = None
        for idx, model in enumerate(candidate_models):
            url = _GEMINI_ENDPOINT.format(model=model)
            # Ana modelde geçici 5xx hatalarında kısa backoff ile 2 kez yeniden dene.
            max_attempts = 3 if idx == 0 else 1
            for attempt in range(max_attempts):
                if idx == 0:
                    log.info(f"Google Gemini'ye {model} ile istek iletiliyor...")
                else:
                    log.warning(f"Yedek Gemini modeli deneniyor: {model}")
                response = requests.post(url, headers=headers, json=payload, timeout=30)

                if use_tools and response.status_code in (400, 422):
                    body = (response.text or "").lower()
                    if (
                        "api key" not in body
                        and "api_key" not in body
                        and ("tool" in body or "function" in body or "schema" in body)
                    ):
                        log.error(
                            f"Gemini araç isteğini reddetti ({response.status_code}): "
                            f"{response.text[:300]}"
                        )
                        raise _ToolsUnsupported()

                if response.ok:
                    try:
                        return response.json()
                    except ValueError as e:
                        log.error(f"JSON İşleme Hatası: {e} | Gelen cevap: {response.text[:200]}")
                        raise

                log.error(f"Gemini Hata Detayı ({model} HTTP {response.status_code}): {response.text}")
                last_error = _GeminiHttpError(response.status_code, response.text or "")

                if response.status_code in _TRANSIENT_HTTP_STATUSES and attempt + 1 < max_attempts:
                    delay = 1.0 * (attempt + 1)
                    log.warning(
                        f"Gemini {model} HTTP {response.status_code} döndürdü; "
                        f"{delay:.1f}s sonra tekrar deneniyor..."
                    )
                    time.sleep(delay)
                    continue

                if response.status_code in (404, *_TRANSIENT_HTTP_STATUSES) and idx + 1 < len(candidate_models):
                    log.warning(
                        f"Gemini {model} kullanılamıyor (HTTP {response.status_code}); "
                        f"yedek modele geçiliyor..."
                    )
                    break

                raise last_error

        assert last_error is not None
        raise last_error

    def _remember(self, user_text: str, assistant_text: str):
        self._history.append({"role": "user", "parts": [{"text": user_text}]})
        self._history.append({"role": "model", "parts": [{"text": assistant_text}]})
        if len(self._history) > _HISTORY_LIMIT:
            self._history = self._history[-_HISTORY_LIMIT:]


class _ToolsUnsupported(Exception):
    pass


class _GeminiHttpError(Exception):
    def __init__(self, status: int, detail: str):
        self.status = status
        self.detail = detail or ""
        super().__init__(f"HTTP {status}: {self.detail[:180]}")


rifki_brain = GeminiAI()
