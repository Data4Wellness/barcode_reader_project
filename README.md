# ULTRAPOS

Türkçe market / perakende satış noktası (POS) uygulaması. PyQt6 tabanlı, SQLite veritabanı.

---

## Özellikler

| Ekran | Açıklama |
|---|---|
| **Satış** | Barkod okuma, sepet yönetimi, f1/f2 fiyat, indirim, kısmi ödeme, fiş yazdırma |
| **Ürünler** | Ürün formu, EAN-13 / terazi barkod üretimi, Excel içe/dışa aktarım |
| **Raporlar** | Tarih/ödeme/kullanıcı filtreli satış raporu, gün sonu, PDF/Excel export |
| **Kasa** | Günlük kasa hareketleri, açılış-kapanış oturumları, bilgisayar bazlı özet |
| **Cari** | Müşteri kaydı, veresiye takibi, bakiye/ödeme |
| **Barkod/Etiket** | 7 şablon (raf etiketi, Zebra/TSC, A4 çoklu), önizleme, yazdırma |
| **Ayarlar** | Firma bilgisi, logo, yazıcı seçimi, kullanıcı yönetimi, yedek/geri yükleme |
| **Lisans** | Demo / lisanslı mod, cihaz bazlı aktivasyon |

---

## Gereksinimler

```
Python >= 3.10
PyQt6  >= 6.6
```

İsteğe bağlı:

```
pandas / openpyxl   → Excel import/export
reportlab           → Code128 barkod yazdırma
pyserial            → Terazi (seri port) entegrasyonu
```

Kurulum:

```bash
pip install -r requirements.txt
```

---

## Çalıştırma

```bash
python main.py
```

---

## Derleme (PyInstaller)

```bash
pip install pyinstaller
pyinstaller ultrapos.spec
# Çıktı: dist/ULTRAPOS/
```

---

## Proje Yapısı

```
barcode_reader_project/
├── main.py                  # Uygulama giriş noktası
├── ultrapos.spec            # PyInstaller build tanımı
├── requirements.txt
│
├── ultrapos/                # Ana paket
│   ├── config.py            # Sabitler, yollar, gömülü ikon
│   ├── logging_setup.py     # Dönen dosya logger
│   │
│   ├── core/
│   │   ├── auth.py          # Şifre hash, oturum token, lisans
│   │   ├── barcode_utils.py # EAN-13 hesaplama, terazi barkod çözme
│   │   └── data_utils.py    # sayi_temizle, normalize_header, vb.
│   │
│   ├── db/
│   │   ├── database.py      # Veritabani sınıfı (SQLite)
│   │   ├── migrations.py    # Tablo oluşturma, şifre migrasyonu
│   │   └── network.py       # TCP sunucu/istemci (çok terminal)
│   │
│   ├── dialogs/
│   │   ├── product_dialogs.py  # YeniUrunDialog, UrunAramaDialog
│   │   └── sales_dialogs.py    # ParcaliOdemeDialog, BekleyenSepetDialog
│   │
│   ├── hardware/
│   │   └── scale.py         # TeraziManager (seri port)
│   │
│   ├── screens/
│   │   ├── market_app.py    # QMainWindow — ana pencere
│   │   ├── satis.py         # SatisEkrani
│   │   ├── urun.py          # UrunEkrani
│   │   ├── rapor.py         # RaporEkrani
│   │   ├── kasa.py          # KasaEkrani, KasaOturumlariDialog
│   │   ├── barkod.py        # BarkodEkrani
│   │   ├── ayar.py          # AyarEkrani
│   │   ├── customers.py     # CariEkrani
│   │   └── login.py         # LisansDialog, GirisDialog
│   │
│   └── ui/
│       ├── image_utils.py   # Resim kopyalama, ikon üretme
│       ├── messagebox.py    # Güvenli mesaj kutusu yardımcıları
│       └── table_helpers.py # Sütun filtresi altyapısı
│
├── tests/                   # 138 unit test
│   ├── test_auth.py
│   ├── test_barcode_utils.py
│   ├── test_data_utils.py
│   ├── test_database.py
│   ├── test_license.py
│   ├── test_migrations.py
│   └── test_scale.py
│
└── ULTRAPOSv90.py           # Orijinal monolith (geriye dönük uyumluluk)
```

---

## Testler

```bash
python -m pytest tests/ -q
# 138 passed
```

---

## Lisans

Özel / ticari kullanım. Kaynak kod sahibi tarafından korunmaktadır.
