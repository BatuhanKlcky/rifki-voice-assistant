# RIFKI v2.9.0 — 3B Sıvı Cam Arayüz, Yeni İkon & Performans Optimizasyonu

## Neler Yeni?

1. **3B Buzlu Sıvı Cam (Frosted Liquid Glass) Masaüstü HUD (`ui/ui_3d.py`):**
   - **3B Cam İkon & Gömülü Metin:** Özel çizilmiş küresel madalyon ikonlu düğmeler (`Icon3DButton`: Hızlı Komut, Vizyon AI, Oyun Modu, RAM Temizle, Ses Bağlantısı ve dairesel Küçült/Kapat). Tüm yazılar 3B gövdenin içinde yüksek kontrastlı konturla yer alır; düz emoji ve CSS kutuları kaldırıldı.
   - **Yarı Saydam Cam Paneller & Rozetler:** `Panel3D`, `Badge3DPlaque` ve `Step3DCard` bileşenleri buzlu sıvı cam dolgusu, çapraz kristal ışık yansıması ve kırınımlı icy-cyan kenarlıkla yenilendi; arkadaki ASCII akışı camın arkasından yumuşak şekilde görünür.
   - **3B Cam Küre Göstergeler (`OrbGauge3D`):** `CPU`, `RAM` ve `DİSK` göstergeleri cam kürelere dönüştürüldü; yüzde değeri ve etiket kürenin içinde gösterilir.

2. **Yeni 3B Cam Uygulama İkonu:**
   - Şeffaf yuvarlatılmış squircle çerçeve içinde parlayan cyan nöral göz lensli yeni [rifki.png](assets/rifki.png) (`512×512`) ve çoklu çözünürlüklü [rifki.ico](assets/rifki.ico) (`16–256px`) tasarlandı; EXE ve sistem tepsisi ikonu güncellendi.

3. **Mobil Web Kokpiti Glassmorphism:**
   - `bridge/static/style.css` dosyasında kartlar, üst bar, hap rozetler ve düğmeler `backdrop-filter: blur(18px) saturate(145%)` buzlu sıvı cam efektine geçirildi.

4. **Yüksek Performans Optimizasyonları:**
   - Tüm 3B bileşenler HiDPI uyumlu `QPixmap` önbelleğinde tutulur; durum geçişlerinde pahalı `setStyleSheet()` yeniden çizimleri kaldırıldı.
   - `AsciiBackdrop` tam ekran ara buffer'ı kaldırılarak doğrudan kırpılmış `clip_rect` alanına çizim yapılır; göz katmanı kendi `_eye_pixmap` önbelleğinde ve ön ayrılmış NumPy tamponuyla güncellenir (`IDLE: 0.49 ms/kare`, `SPEAKING: 0.72 ms/kare`).
   - Adaptif FPS (beklemede ~15 FPS, aktifte ~30 FPS, Oyun Modu'nda 4 FPS) ve pencere gizliyken tüm zamanlayıcıları durdurma (sıfır boşta CPU).

---

## Kurulum Dosyası
- **Dosya:** `RIFKI-Setup-2.9.0.exe` (264.42 MB)
- **SHA-256:** `535D9AD87308DE8B042FAEA18319740AFA3A57B5C5BC705461BEE77FF38D40DA`
