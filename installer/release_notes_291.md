# RIFKI v2.9.1 — Modern Spatial Liquid Glass Arayüz (Tüm Pencereler)

## Neler Yeni?

1. **Tüm Pencerelerde Birleşik Spatial Liquid Glass Tasarımı (`ui/ui_3d.py`):**
   - Eski kaba metalik kenarlar, ağır alt dudaklar, sert beyaz parlamalar ve perçinler kaldırıldı.
   - Derin obsidyen buzlu cam, ince yönlü specular ışık kenarı, yumuşak ambient gölge ve modern **`Segoe UI`** tipografisi (saat, `%` ve `01`–`04` sayıları için `Consolas`) tüm uygulamaya yayıldı.

2. **Ana HUD & Alt Dock (`ui/main_window.py`, `ui/animations.py`):**
   - Yeni 3B cam uygulama ikonu doğrudan üst marka kapsülünün (`RIFKI / Sesli Yapay Zekâ`) içine yerleştirildi.
   - Sağ üst bara hızlı erişim için dairesel 3B **`QR` (Mobil Bağlantı)** ve **`Ayarlar` (Gemini API)** küreleri eklendi.
   - Onlarca küçük etiket yerine birleşik **`InfoCard3D`** cam kartları (`Alt Sistemler`, `Oturum` — aktif model `gemini-3.8-flash` dahil) ve altta tek bir yüzen cam aksiyon dock'u eklendi.
   - Arka plan ASCII akışı yumuşatıldı; önbellekli radyal vinyet ve merkez cyan aura ile göz ve cam paneller öne çıkarıldı.

3. **Spotlight, Mobil Bağlantı QR & Gemini API Ayarları:**
   - **Spotlight (`ui/spotlight.py`):** `Panel3D` cam kabuk, LED'li `RIFKI · Hazır` rozeti, dairesel 3B `voice`/`vision`/`send` küreleri ve cam giriş/yanıt kartları.
   - **Mobil Bağlantı QR (`ui/mobile_pairing.py`):** Çerçevesiz, sürüklenebilir `GlassDialogBase` cam pencere, cam yuva içinde beyaz yuvarlatılmış QR kartı, `wifi`/`globe` 3B düğmeleri (`Esc` / `✕` ile anında gizleme).
   - **Gemini API Ayarları (`ui/first_run.py`):** `GlassDialogBase` cam pencere, LED'li durum rozeti, tıklanabilir `aistudio.google.com/apikey` kartı, cam giriş alanları ve 3B `Sonra` / `Kaydet` düğmeleri.
   - Sistem menüleri (`QMenu`, `QMessageBox`, `QToolTip`) obsidyen cam paletine uyarlandı.

---

## Kurulum Dosyası
- **Dosya:** `RIFKI-Setup-2.9.1.exe` (264.41 MB)
- **SHA-256:** `B98BD4338DAE7C0208F8D1B1DB8C51E0B690A201E80FB27495BFE0FBDF368CD0`
