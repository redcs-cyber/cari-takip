# 📊 Cari Takip

Oto yedek parça firması cari hesap takibi için yerel uygulama.
Cari raporunuzu (PDF) yüklersiniz; uygulama her müşterinin ödeme periyodunu
(haftalık / 15 günlük / aylık) hesaplar, geciken ödemeleri kırmızı listeler,
WhatsApp mesaj taslağı üretir ve haftalık e-posta özeti gönderebilir.

## Kurulum (bir kez)

Python 3.10+ kurulu olmalı ([python.org](https://www.python.org/downloads/)).

```bash
cd cari-takip
pip install -r requirements.txt
```

## Çalıştırma

```bash
streamlit run app.py
```

Tarayıcıda otomatik açılır (http://localhost:8501). Kapatmak için terminalde `Ctrl+C`.

## Kullanım

1. **📄 PDF İçe Aktar** — Cari programınızdan aldığınız *Ayrıntılı Cari Hareket Raporu* PDF'ini yükleyin. 170 cari tek seferde okunur, periyotlar hesaplanır.
2. **📌 Panel** — Bugün beklenen ödemeler, gecikenler (🔴), yaklaşanlar (🟡), tüm cariler.
3. **💵 Hızlı Ödeme** — Ödeme geldiğinde cari + tarih + tutar girin; bakiye ve periyot anında güncellenir.
4. **🔍 Cari Detay** — Müşteri başına ödeme geçmişi, beklenen ödeme tarihi, WhatsApp mesaj taslağı.
5. **✉️ Haftalık E-posta** — (Opsiyonel) aşağıya bakın.

## Haftalık e-posta özeti (opsiyonel)

1. `email.json` dosyası oluşturun (uygulama klasörüne):

```json
{
  "smtp_host": "smtp.gmail.com",
  "smtp_port": 587,
  "kullanici": "siz@gmail.com",
  "sifre": "UYGULAMA-SIFRESI",
  "alici": "siz@gmail.com"
}
```

Gmail'de [Uygulama Şifresi](https://myaccount.google.com/apppasswords) oluşturun; normal şifre çalışmaz.

2. **Elle göndermek için:** `python weekly_email.py`
3. **Otomatik (Windows):** Görev Zamanlayıcı → Görev Oluştur → Tetikleyici: *Haftalık, Pazartesi 09:00* → Eylem:
   - Program: `python` un tam yolu (örn. `C:\Users\...\python.exe`)
   - Bağımsız değişkenler: `weekly_email.py`
   - Başlangıç: uygulama klasörünün tam yolu

**Otomatik (Mac/Linux):** `crontab -e` → satır:
```
0 9 * * 1 cd /uygulama/klasoru/yolu && python weekly_email.py
```

## Veriler nerede?

Tüm veriler uygulama klasöründeki **`cariler.db`** dosyasında saklanır.
Yedek almak için bu dosyayı kopyalamanız yeterli.

## Sınırlamalar

- PDF metin tabanlı olmalı (taranmış/resim PDF ise okunmaz — cari programınızdan "PDF olarak kaydet" ile alın).
- İlk sürüm; test edip beğeninize göre detaylı sürüm eklenir (işlem geçmişi filtreleri, grafikler, telefon rehberi vb.).
