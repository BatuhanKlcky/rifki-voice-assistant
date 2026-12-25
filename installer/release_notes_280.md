# RIFKI v2.8.0 — Doğrudan Google Gemini API (gemini-3.8-flash)

## Neler Değişti?

1. **OmniRoute Tamamen Kaldırıldı — Doğrudan Google Gemini API:**
   - Ek bir aracı programa (`OmniRoute`) ihtiyaç kalmadı; RIFKI artık doğrudan `GEMINI_API_KEY` ile Google Gemini REST API'ye (`x-goog-api-key` başlığıyla) bağlanıyor.
   - Tüm 39 araç şeması (function calling), çok turlu `thoughtSignature` koruması ve ekran analizi (**Vision**) doğrudan Gemini API üzerinden çalışacak şekilde yenilendi.

2. **En Güncel Varsayılan Model (`gemini-3.8-flash`) & HTTP 503 Koruması:**
   - Varsayılan model **`gemini-3.8-flash`** olarak güncellendi.
   - Ayarlardaki model seçicisine `gemini-3.8-flash`, `gemini-flash-latest` ve `gemini-3.5-flash-lite` eklendi.
   - Geçici `HTTP 500/502/503/504` hatalarında otomatik yeniden deneme (backoff) ve `503`/`404` durumlarında yedek modele (`gemini-flash-latest`, `gemini-3.5-flash-lite`) otomatik geçiş eklendi (hem sohbet hem Vision için).

3. **Sistem Tepsisi “Gemini API Ayarları” & Sadeleştirilmiş Kurulum:**
   - Sistem tepsisi menüsüne tek tıkla açılan **Gemini API Ayarları** penceresi eklendi; değişiklikler anında `.env` dosyasına yazılır ve yeniden başlatma gerektirmeden uygulanır.
   - Windows kurulum sihirbazından (`RIFKI-Setup-2.8.0.exe`) eski OmniRoute adımları/dosyaları temizlendi; doğrudan `GEMINI_API_KEY` ve `Model` soran sade bir adım eklendi.
   - `write_env.ps1`, yükseltme sırasında eski `OMNIROUTE_*` anahtarlarını temizleyip diğer ayarları (ör. `MOBILE_BRIDGE_TOKEN`) korur.

---

## Kurulum Dosyası
- **Dosya:** `RIFKI-Setup-2.8.0.exe`
- **SHA-256:** `776FC91A022EAAF9FE6077F75DDFA136B1F7E5AB7957E815CB0FE6DB80F05057`
