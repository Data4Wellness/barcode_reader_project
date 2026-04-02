"""
UltraPOS veritabanı şema yönetimi.

create_all_tables(cursor, conn) — tüm tabloları, indeksleri, sütun eklemelerini
    ve tohum verisini idempotent olarak oluşturur.
migrate_plaintext_passwords(cursor, conn) — düz metin şifreleri SHA-256'ya geçirir
    (Phase 4 güvenlik sertleştirmesi).
"""

import logging

_logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Yardımcı
# ---------------------------------------------------------------------------

def _sutunlar(cursor, tablo):
    """Tablonun mevcut sütun adlarını küme olarak döner."""
    cursor.execute(f"PRAGMA table_info({tablo})")
    return {row[1] for row in cursor.fetchall()}


def _sutun_ekle_eger_yoksa(cursor, tablo, sutunlar):
    """sutunlar: {ad: tip_str} — mevcut sütunları atlar."""
    mevcut = _sutunlar(cursor, tablo)
    for ad, tip in sutunlar.items():
        if ad not in mevcut:
            try:
                cursor.execute(f"ALTER TABLE {tablo} ADD COLUMN {ad} {tip}")
            except Exception:
                _logger.exception("ALTER TABLE %s ADD COLUMN %s başarısız", tablo, ad)


# ---------------------------------------------------------------------------
# Ana geçiş fonksiyonu
# ---------------------------------------------------------------------------

def create_all_tables(cursor, conn):
    """
    Tüm tabloları, indeksleri ve sütun güncellemelerini oluşturur.
    Mevcut bir veritabanında güvenle çalışır (idempotent).
    """
    try:
        _pragma_ayarla(cursor, conn)
        _temel_tablolar(cursor)
        _satis_fisleri_tablolari(cursor)
        _iadeleri_tablolari(cursor)
        _iptal_yedek_tablolari(cursor)
        _lisans_tablolari(cursor)
        _stok_hareketleri_tablosu(cursor)
        _kategori_tablolari(cursor)
        _kdv_tablosu(cursor)
        _sync_meta_tablosu(cursor)
        _sutun_guncelleme(cursor)
        _tohum_verisi(cursor)
        conn.commit()
    except Exception:
        _logger.exception("create_all_tables başarısız")
        try:
            conn.rollback()
        except Exception:
            pass


# ---------------------------------------------------------------------------
# PRAGMA
# ---------------------------------------------------------------------------

def _pragma_ayarla(cursor, conn):
    try:
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.execute("PRAGMA temp_store=MEMORY")
        cursor.execute("PRAGMA cache_size=-20000")
        cursor.execute("PRAGMA foreign_keys=ON")
    except Exception:
        _logger.exception("PRAGMA ayarları başarısız")


# ---------------------------------------------------------------------------
# Temel tablolar
# ---------------------------------------------------------------------------

def _temel_tablolar(cursor):
    stmts = [
        # Ürünler
        """CREATE TABLE IF NOT EXISTS urunler (
            barkod TEXT PRIMARY KEY,
            ad TEXT,
            kategori TEXT,
            birim TEXT DEFAULT 'adet',
            terazi INTEGER DEFAULT 0,
            alis REAL,
            satis1 REAL,
            satis2 REAL,
            stok REAL,
            kdv INTEGER,
            resim_yolu TEXT DEFAULT '',
            iskonto REAL DEFAULT 0,
            created_at TEXT DEFAULT '',
            updated_at TEXT DEFAULT ''
        )""",
        # Satışlar
        """CREATE TABLE IF NOT EXISTS satislar (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tarih TEXT,
            urun_adi TEXT,
            adet INTEGER,
            toplam REAL,
            kar REAL,
            kdv_tutari REAL,
            odeme_turu TEXT,
            musteri_adi TEXT,
            barkod TEXT,
            kullanici_adi TEXT DEFAULT ''
        )""",
        # Hızlı tuşlar
        """CREATE TABLE IF NOT EXISTS hizli_tuslar (
            id INTEGER PRIMARY KEY,
            barkod TEXT,
            ad TEXT,
            resim_yolu TEXT DEFAULT ''
        )""",
        # Müşteriler
        """CREATE TABLE IF NOT EXISTS musteriler (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ad_soyad TEXT UNIQUE,
            telefon TEXT,
            adres TEXT,
            borc REAL DEFAULT 0,
            tc_kimlik_no TEXT DEFAULT '',
            vergi_no TEXT DEFAULT '',
            firma_ismi TEXT DEFAULT '',
            dogum_tarihi TEXT DEFAULT '',
            islem_limiti REAL DEFAULT 0
        )""",
        # Ayarlar (tüm sütunlar baştan dahil)
        """CREATE TABLE IF NOT EXISTS ayarlar (
            id INTEGER PRIMARY KEY,
            firma_adi TEXT,
            adres TEXT,
            telefon TEXT,
            vergi_dairesi TEXT,
            vergi_no TEXT,
            eposta TEXT,
            web_sitesi TEXT,
            logo_yolu TEXT,
            fis_aktif INTEGER DEFAULT 0,
            oto_yedek INTEGER DEFAULT 1,
            son_yedek TEXT DEFAULT '',
            kasa_acik INTEGER DEFAULT 0,
            kasa_acilis TEXT DEFAULT '',
            kasa_kapanis TEXT DEFAULT '',
            kasa_acilis_tutar REAL DEFAULT 0,
            kasa_kapanis_not TEXT DEFAULT '',
            kasa_devir_tutar REAL DEFAULT 0,
            son_kasa_toplam REAL DEFAULT 0,
            aktif_kasa_oturum_id INTEGER DEFAULT 0,
            lisans_kodu TEXT DEFAULT '',
            lisans_bitis TEXT DEFAULT '',
            lisans_ciha_id TEXT DEFAULT '',
            lisans_aktif INTEGER DEFAULT 0,
            demo_baslangic TEXT DEFAULT '',
            fis_genislik TEXT DEFAULT '80mm',
            fis_yazici TEXT DEFAULT '',
            fis_tasarim TEXT DEFAULT 'Klasik',
            barkod_yazici TEXT DEFAULT '',
            fis_tasarim_dosyasi TEXT DEFAULT '',
            barkod_tasarim_dosyasi TEXT DEFAULT '',
            terazi_aktif INTEGER DEFAULT 0,
            terazi_model TEXT DEFAULT 'GENERIC',
            terazi_port TEXT DEFAULT '',
            terazi_baud INTEGER DEFAULT 9600,
            terazi_otomatik_port INTEGER DEFAULT 1,
            terazi_otomatik_tartim INTEGER DEFAULT 1,
            terazi_min_agirlik REAL DEFAULT 0.005,
            terazi_stabil_ornek INTEGER DEFAULT 4,
            lisans_baslangic TEXT DEFAULT '',
            lisans_turu TEXT DEFAULT '',
            lisans_versiyon TEXT DEFAULT '',
            program_versiyon TEXT DEFAULT '',
            lisans_musteri TEXT DEFAULT '',
            lisans_son_kontrol TEXT DEFAULT '',
            yonetici_sifre TEXT DEFAULT '',
            kampanya_yazi TEXT DEFAULT '',
            musteri_monitor INTEGER DEFAULT 1,
            lisans_ilk_kasa_kapali_uygulandi INTEGER DEFAULT 0
        )""",
        # Kullanıcılar
        """CREATE TABLE IF NOT EXISTS kullanicilar (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            kullanici_adi TEXT UNIQUE,
            sifre TEXT,
            ad_soyad TEXT DEFAULT ''
        )""",
        # Aktif oturumlar
        """CREATE TABLE IF NOT EXISTS aktif_kullanici_oturumlari (
            kullanici_adi TEXT PRIMARY KEY,
            oturum_token TEXT DEFAULT '',
            terminal_id TEXT DEFAULT '',
            terminal_adi TEXT DEFAULT '',
            login_zamani TEXT DEFAULT '',
            son_gorulme TEXT DEFAULT '',
            pid INTEGER DEFAULT 0
        )""",
        "CREATE INDEX IF NOT EXISTS idx_aktif_kullanici_oturum_terminal ON aktif_kullanici_oturumlari(terminal_id)",
        # Silinen satışlar
        """CREATE TABLE IF NOT EXISTS silinen_satislar (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            silme_tarihi TEXT,
            satis_id INTEGER DEFAULT 0,
            orijinal_tarih TEXT DEFAULT '',
            urun_adi TEXT DEFAULT '',
            barkod TEXT DEFAULT '',
            adet REAL DEFAULT 0,
            toplam REAL DEFAULT 0,
            odeme_turu TEXT DEFAULT '',
            musteri_adi TEXT DEFAULT '',
            kullanici_adi TEXT DEFAULT '',
            silen_kullanici TEXT DEFAULT '',
            aciklama TEXT DEFAULT ''
        )""",
        # Cari hareketleri
        """CREATE TABLE IF NOT EXISTS cari_hareketleri (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tarih TEXT,
            musteri_id INTEGER DEFAULT 0,
            musteri_adi TEXT DEFAULT '',
            tur TEXT DEFAULT '',
            tutar REAL DEFAULT 0,
            aciklama TEXT DEFAULT '',
            kullanici_adi TEXT DEFAULT '',
            referans_id INTEGER DEFAULT 0,
            odeme_turu TEXT DEFAULT ''
        )""",
        # Kasa hareketleri
        """CREATE TABLE IF NOT EXISTS kasa_hareketleri (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tarih TEXT,
            tur TEXT,
            odeme_turu TEXT,
            tutar REAL DEFAULT 0,
            aciklama TEXT DEFAULT '',
            kullanici_adi TEXT DEFAULT '',
            referans_id INTEGER DEFAULT 0,
            kasa_oturum_id INTEGER DEFAULT 0
        )""",
        # Kasa oturumları
        """CREATE TABLE IF NOT EXISTS kasa_oturumlari (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            acilis_tarih TEXT,
            kapanis_tarih TEXT DEFAULT '',
            acilis_tutar REAL DEFAULT 0,
            kapanis_tutar REAL DEFAULT 0,
            acan_kullanici TEXT DEFAULT '',
            kapatan_kullanici TEXT DEFAULT '',
            kapanis_not TEXT DEFAULT '',
            durum TEXT DEFAULT 'ACIK'
        )""",
        # Ürün/birim liste tabloları
        "CREATE TABLE IF NOT EXISTS urun_kategori_listesi (ad TEXT PRIMARY KEY)",
        "CREATE TABLE IF NOT EXISTS urun_birim_listesi (ad TEXT PRIMARY KEY)",
        "CREATE TABLE IF NOT EXISTS urun_kdv_listesi (ad TEXT PRIMARY KEY)",
    ]
    for stmt in stmts:
        try:
            cursor.execute(stmt)
        except Exception:
            _logger.exception("DDL başarısız: %.80s", stmt.strip())


# ---------------------------------------------------------------------------
# Satış fişleri
# ---------------------------------------------------------------------------

def _satis_fisleri_tablolari(cursor):
    stmts = [
        """CREATE TABLE IF NOT EXISTS satis_fisleri (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fis_no TEXT DEFAULT '',
            tarih TEXT DEFAULT '',
            musteri_adi TEXT DEFAULT '',
            kullanici_adi TEXT DEFAULT '',
            odeme_turu TEXT DEFAULT '',
            odeme_detay TEXT DEFAULT '',
            toplam REAL DEFAULT 0,
            kar REAL DEFAULT 0,
            kdv_tutari REAL DEFAULT 0,
            urun_adedi REAL DEFAULT 0,
            satir_sayisi INTEGER DEFAULT 0
        )""",
        """CREATE TABLE IF NOT EXISTS satis_fis_detaylari (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fis_id INTEGER DEFAULT 0,
            satis_id INTEGER DEFAULT 0,
            barkod TEXT DEFAULT '',
            urun_adi TEXT DEFAULT '',
            adet REAL DEFAULT 0,
            toplam REAL DEFAULT 0,
            kar REAL DEFAULT 0,
            kdv_tutari REAL DEFAULT 0
        )""",
        "CREATE INDEX IF NOT EXISTS idx_satis_fisleri_tarih ON satis_fisleri(tarih)",
        "CREATE INDEX IF NOT EXISTS idx_satis_fis_detay_fis_id ON satis_fis_detaylari(fis_id)",
        "CREATE INDEX IF NOT EXISTS idx_satis_fis_detay_satis_id ON satis_fis_detaylari(satis_id)",
    ]
    for stmt in stmts:
        try:
            cursor.execute(stmt)
        except Exception:
            _logger.exception("satis_fisleri DDL başarısız: %.80s", stmt.strip())


# ---------------------------------------------------------------------------
# İade tabloları
# ---------------------------------------------------------------------------

def _iadeleri_tablolari(cursor):
    stmts = [
        """CREATE TABLE IF NOT EXISTS satis_iadeleri (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tarih TEXT DEFAULT '',
            fis_id INTEGER DEFAULT 0,
            detay_id INTEGER DEFAULT 0,
            satis_id INTEGER DEFAULT 0,
            barkod TEXT DEFAULT '',
            urun_adi TEXT DEFAULT '',
            iade_adet REAL DEFAULT 0,
            iade_tutar REAL DEFAULT 0,
            odeme_turu TEXT DEFAULT '',
            musteri_adi TEXT DEFAULT '',
            kullanici_adi TEXT DEFAULT '',
            aciklama TEXT DEFAULT ''
        )""",
        "CREATE INDEX IF NOT EXISTS idx_satis_iadeleri_detay ON satis_iadeleri(detay_id)",
        "CREATE INDEX IF NOT EXISTS idx_satis_iadeleri_fis ON satis_iadeleri(fis_id)",
        """CREATE TABLE IF NOT EXISTS satis_fis_iptalleri (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            iptal_tarih TEXT DEFAULT '',
            fis_id INTEGER DEFAULT 0,
            fis_no TEXT DEFAULT '',
            orijinal_tarih TEXT DEFAULT '',
            musteri_adi TEXT DEFAULT '',
            kullanici_adi TEXT DEFAULT '',
            iptal_eden TEXT DEFAULT '',
            odeme_turu TEXT DEFAULT '',
            satir_sayisi INTEGER DEFAULT 0,
            urun_adedi REAL DEFAULT 0,
            toplam REAL DEFAULT 0,
            kar REAL DEFAULT 0,
            kdv_tutari REAL DEFAULT 0,
            kaynak TEXT DEFAULT '',
            aciklama TEXT DEFAULT ''
        )""",
        "CREATE INDEX IF NOT EXISTS idx_satis_fis_iptalleri_fis_id ON satis_fis_iptalleri(fis_id)",
        "CREATE INDEX IF NOT EXISTS idx_satis_fis_iptalleri_tarih ON satis_fis_iptalleri(iptal_tarih)",
    ]
    for stmt in stmts:
        try:
            cursor.execute(stmt)
        except Exception:
            _logger.exception("iadeleri DDL başarısız: %.80s", stmt.strip())


# ---------------------------------------------------------------------------
# İptal yedek tabloları
# ---------------------------------------------------------------------------

def _iptal_yedek_tablolari(cursor):
    stmts = [
        """CREATE TABLE IF NOT EXISTS satis_fis_iptal_yedekleri (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            orijinal_fis_id INTEGER DEFAULT 0,
            fis_no TEXT DEFAULT '',
            orijinal_tarih TEXT DEFAULT '',
            musteri_adi TEXT DEFAULT '',
            kullanici_adi TEXT DEFAULT '',
            odeme_turu TEXT DEFAULT '',
            odeme_detay TEXT DEFAULT '',
            toplam REAL DEFAULT 0,
            kar REAL DEFAULT 0,
            kdv_tutari REAL DEFAULT 0,
            urun_adedi REAL DEFAULT 0,
            satir_sayisi INTEGER DEFAULT 0,
            iptal_tarih TEXT DEFAULT '',
            iptal_eden TEXT DEFAULT '',
            kaynak TEXT DEFAULT '',
            aciklama TEXT DEFAULT '',
            geri_alindi INTEGER DEFAULT 0,
            geri_alinma_tarih TEXT DEFAULT '',
            geri_fis_id INTEGER DEFAULT 0
        )""",
        """CREATE TABLE IF NOT EXISTS satis_fis_iptal_yedek_detaylari (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            yedek_id INTEGER DEFAULT 0,
            orijinal_satis_id INTEGER DEFAULT 0,
            barkod TEXT DEFAULT '',
            urun_adi TEXT DEFAULT '',
            adet REAL DEFAULT 0,
            toplam REAL DEFAULT 0,
            kar REAL DEFAULT 0,
            kdv_tutari REAL DEFAULT 0
        )""",
        """CREATE TABLE IF NOT EXISTS satis_fis_iptal_yedek_kasa (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            yedek_id INTEGER DEFAULT 0,
            tarih TEXT DEFAULT '',
            tur TEXT DEFAULT '',
            odeme_turu TEXT DEFAULT '',
            tutar REAL DEFAULT 0,
            aciklama TEXT DEFAULT '',
            kullanici_adi TEXT DEFAULT '',
            referans_id INTEGER DEFAULT 0,
            kasa_oturum_id INTEGER DEFAULT 0
        )""",
        """CREATE TABLE IF NOT EXISTS satis_fis_iptal_yedek_cari (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            yedek_id INTEGER DEFAULT 0,
            tarih TEXT DEFAULT '',
            musteri_id INTEGER DEFAULT 0,
            musteri_adi TEXT DEFAULT '',
            tur TEXT DEFAULT '',
            tutar REAL DEFAULT 0,
            aciklama TEXT DEFAULT '',
            kullanici_adi TEXT DEFAULT '',
            referans_id INTEGER DEFAULT 0,
            odeme_turu TEXT DEFAULT ''
        )""",
        "CREATE INDEX IF NOT EXISTS idx_satis_fis_iptal_yedekleri_fis ON satis_fis_iptal_yedekleri(orijinal_fis_id)",
        "CREATE INDEX IF NOT EXISTS idx_satis_fis_iptal_yedekleri_tarih ON satis_fis_iptal_yedekleri(orijinal_tarih)",
        "CREATE INDEX IF NOT EXISTS idx_satis_fis_iptal_yedek_detaylari_yedek ON satis_fis_iptal_yedek_detaylari(yedek_id)",
        "CREATE INDEX IF NOT EXISTS idx_satis_fis_iptal_yedek_kasa_yedek ON satis_fis_iptal_yedek_kasa(yedek_id)",
        "CREATE INDEX IF NOT EXISTS idx_satis_fis_iptal_yedek_cari_yedek ON satis_fis_iptal_yedek_cari(yedek_id)",
    ]
    for stmt in stmts:
        try:
            cursor.execute(stmt)
        except Exception:
            _logger.exception("iptal_yedek DDL başarısız: %.80s", stmt.strip())


# ---------------------------------------------------------------------------
# Lisans tabloları
# ---------------------------------------------------------------------------

def _lisans_tablolari(cursor):
    try:
        cursor.execute(
            """CREATE TABLE IF NOT EXISTS lisans_gecmisi (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tarih TEXT,
                olay TEXT,
                cihaz_id TEXT DEFAULT '',
                onceki_cihaz TEXT DEFAULT '',
                lisans_turu TEXT DEFAULT '',
                lisans_versiyon TEXT DEFAULT '',
                mesaj TEXT DEFAULT ''
            )"""
        )
    except Exception:
        _logger.exception("lisans_gecmisi DDL başarısız")


# ---------------------------------------------------------------------------
# Stok hareketleri
# ---------------------------------------------------------------------------

def _stok_hareketleri_tablosu(cursor):
    stmts = [
        """CREATE TABLE IF NOT EXISTS urun_hareketleri (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tarih TEXT DEFAULT '',
            barkod TEXT DEFAULT '',
            urun_adi TEXT DEFAULT '',
            hareket_turu TEXT DEFAULT '',
            onceki_deger TEXT DEFAULT '',
            yeni_deger TEXT DEFAULT '',
            adet REAL DEFAULT 0,
            tutar REAL DEFAULT 0,
            aciklama TEXT DEFAULT '',
            kullanici_adi TEXT DEFAULT '',
            kaynak TEXT DEFAULT ''
        )""",
        "CREATE INDEX IF NOT EXISTS idx_urun_hareketleri_barkod ON urun_hareketleri(barkod)",
    ]
    for stmt in stmts:
        try:
            cursor.execute(stmt)
        except Exception:
            _logger.exception("urun_hareketleri DDL başarısız: %.80s", stmt.strip())


# ---------------------------------------------------------------------------
# Kategori ve hızlı tuş tabloları
# ---------------------------------------------------------------------------

def _kategori_tablolari(cursor):
    stmts = [
        """CREATE TABLE IF NOT EXISTS hizli_kategori_tuslar (
            kategori TEXT NOT NULL,
            slot_no INTEGER NOT NULL,
            barkod TEXT DEFAULT '',
            ad TEXT DEFAULT '',
            resim_yolu TEXT DEFAULT '',
            PRIMARY KEY (kategori, slot_no)
        )""",
        """CREATE TABLE IF NOT EXISTS hizli_kategori_renkler (
            kategori TEXT PRIMARY KEY,
            renk TEXT DEFAULT ''
        )""",
    ]
    for stmt in stmts:
        try:
            cursor.execute(stmt)
        except Exception:
            _logger.exception("kategori DDL başarısız: %.80s", stmt.strip())


# ---------------------------------------------------------------------------
# KDV oranları
# ---------------------------------------------------------------------------

def _kdv_tablosu(cursor):
    try:
        cursor.execute(
            "CREATE TABLE IF NOT EXISTS kdv_oranlari (oran TEXT PRIMARY KEY, sira INTEGER DEFAULT 0)"
        )
        cursor.execute("SELECT COUNT(*) FROM kdv_oranlari")
        adet = int((cursor.fetchone() or [0])[0] or 0)
        if adet == 0:
            for sira, oran in enumerate(['0', '1', '8', '10', '18', '20'], start=1):
                cursor.execute(
                    "INSERT OR IGNORE INTO kdv_oranlari (oran, sira) VALUES (?, ?)",
                    (oran, sira)
                )
    except Exception:
        _logger.exception("kdv_oranlari DDL başarısız")


# ---------------------------------------------------------------------------
# Senkronizasyon meta tablosu
# ---------------------------------------------------------------------------

def _sync_meta_tablosu(cursor):
    try:
        cursor.execute(
            """CREATE TABLE IF NOT EXISTS ultra_sync_meta (
                id INTEGER PRIMARY KEY,
                revision INTEGER DEFAULT 0,
                updated_at TEXT DEFAULT ''
            )"""
        )
        cursor.execute("INSERT OR IGNORE INTO ultra_sync_meta (id, revision, updated_at) VALUES (1, 0, '')")
    except Exception:
        _logger.exception("ultra_sync_meta DDL başarısız")


# ---------------------------------------------------------------------------
# Sütun güncellemeleri (mevcut veritabanlarına ek sütunlar)
# ---------------------------------------------------------------------------

def _sutun_guncelleme(cursor):
    """Önceki sürümlerde eksik olan sütunları ekler."""
    _sutun_ekle_eger_yoksa(cursor, 'urunler', {
        'birim': "TEXT DEFAULT 'adet'",
        'terazi': 'INTEGER DEFAULT 0',
        'resim_yolu': "TEXT DEFAULT ''",
        'iskonto': 'REAL DEFAULT 0',
        'created_at': "TEXT DEFAULT ''",
        'updated_at': "TEXT DEFAULT ''",
    })
    _sutun_ekle_eger_yoksa(cursor, 'hizli_tuslar', {
        'resim_yolu': "TEXT DEFAULT ''",
    })
    _sutun_ekle_eger_yoksa(cursor, 'satislar', {
        'kullanici_adi': "TEXT DEFAULT ''",
    })
    _sutun_ekle_eger_yoksa(cursor, 'musteriler', {
        'telefon': 'TEXT',
        'adres': 'TEXT',
        'tc_kimlik_no': 'TEXT DEFAULT ""',
        'vergi_no': 'TEXT DEFAULT ""',
        'firma_ismi': 'TEXT DEFAULT ""',
        'dogum_tarihi': 'TEXT DEFAULT ""',
        'islem_limiti': 'REAL DEFAULT 0',
    })
    _sutun_ekle_eger_yoksa(cursor, 'cari_hareketleri', {
        'tarih': 'TEXT',
        'musteri_id': 'INTEGER DEFAULT 0',
        'musteri_adi': 'TEXT DEFAULT ""',
        'tur': 'TEXT DEFAULT ""',
        'tutar': 'REAL DEFAULT 0',
        'aciklama': 'TEXT DEFAULT ""',
        'kullanici_adi': 'TEXT DEFAULT ""',
        'referans_id': 'INTEGER DEFAULT 0',
        'odeme_turu': 'TEXT DEFAULT ""',
    })
    _sutun_ekle_eger_yoksa(cursor, 'kasa_hareketleri', {
        'tarih': 'TEXT',
        'tur': 'TEXT',
        'odeme_turu': 'TEXT',
        'tutar': 'REAL DEFAULT 0',
        'aciklama': "TEXT DEFAULT ''",
        'kullanici_adi': "TEXT DEFAULT ''",
        'referans_id': 'INTEGER DEFAULT 0',
        'kasa_oturum_id': 'INTEGER DEFAULT 0',
    })
    _sutun_ekle_eger_yoksa(cursor, 'kasa_oturumlari', {
        'acilis_tarih': 'TEXT',
        'kapanis_tarih': "TEXT DEFAULT ''",
        'acilis_tutar': 'REAL DEFAULT 0',
        'kapanis_tutar': 'REAL DEFAULT 0',
        'acan_kullanici': "TEXT DEFAULT ''",
        'kapatan_kullanici': "TEXT DEFAULT ''",
        'kapanis_not': "TEXT DEFAULT ''",
        'durum': "TEXT DEFAULT 'ACIK'",
    })
    _sutun_ekle_eger_yoksa(cursor, 'ayarlar', {
        'vergi_dairesi': 'TEXT',
        'vergi_no': 'TEXT',
        'eposta': 'TEXT',
        'web_sitesi': 'TEXT',
        'fis_aktif': 'INTEGER DEFAULT 0',
        'oto_yedek': 'INTEGER DEFAULT 1',
        'son_yedek': 'TEXT DEFAULT ""',
        'kasa_acik': 'INTEGER DEFAULT 0',
        'kasa_acilis': 'TEXT DEFAULT ""',
        'kasa_kapanis': 'TEXT DEFAULT ""',
        'kasa_acilis_tutar': 'REAL DEFAULT 0',
        'kasa_kapanis_not': 'TEXT DEFAULT ""',
        'kasa_devir_tutar': 'REAL DEFAULT 0',
        'son_kasa_toplam': 'REAL DEFAULT 0',
        'aktif_kasa_oturum_id': 'INTEGER DEFAULT 0',
        'lisans_kodu': 'TEXT DEFAULT ""',
        'lisans_bitis': 'TEXT DEFAULT ""',
        'lisans_ciha_id': 'TEXT DEFAULT ""',
        'lisans_aktif': 'INTEGER DEFAULT 0',
        'demo_baslangic': 'TEXT DEFAULT ""',
        'fis_genislik': 'TEXT DEFAULT "80mm"',
        'fis_yazici': 'TEXT DEFAULT ""',
        'fis_tasarim': 'TEXT DEFAULT "Klasik"',
        'barkod_yazici': 'TEXT DEFAULT ""',
        'fis_tasarim_dosyasi': 'TEXT DEFAULT ""',
        'barkod_tasarim_dosyasi': 'TEXT DEFAULT ""',
        'terazi_aktif': 'INTEGER DEFAULT 0',
        'terazi_model': "TEXT DEFAULT 'GENERIC'",
        'terazi_port': 'TEXT DEFAULT ""',
        'terazi_baud': 'INTEGER DEFAULT 9600',
        'terazi_otomatik_port': 'INTEGER DEFAULT 1',
        'terazi_otomatik_tartim': 'INTEGER DEFAULT 1',
        'terazi_min_agirlik': 'REAL DEFAULT 0.005',
        'terazi_stabil_ornek': 'INTEGER DEFAULT 4',
        'lisans_baslangic': 'TEXT DEFAULT ""',
        'lisans_turu': 'TEXT DEFAULT ""',
        'lisans_versiyon': 'TEXT DEFAULT ""',
        'program_versiyon': 'TEXT DEFAULT ""',
        'lisans_musteri': 'TEXT DEFAULT ""',
        'lisans_son_kontrol': 'TEXT DEFAULT ""',
        'yonetici_sifre': 'TEXT DEFAULT ""',
        'kampanya_yazi': 'TEXT DEFAULT ""',
        'musteri_monitor': 'INTEGER DEFAULT 1',
        'lisans_ilk_kasa_kapali_uygulandi': 'INTEGER DEFAULT 0',
    })


# ---------------------------------------------------------------------------
# Tohum verisi
# ---------------------------------------------------------------------------

def _tohum_verisi(cursor):
    # Ayarlar satırı
    try:
        cursor.execute("SELECT COUNT(*) FROM ayarlar")
        if int((cursor.fetchone() or [0])[0] or 0) == 0:
            cursor.execute(
                "INSERT INTO ayarlar (id, firma_adi, fis_aktif, oto_yedek, son_yedek, "
                "kasa_acik, kasa_acilis, kasa_kapanis, kasa_acilis_tutar, kasa_kapanis_not, "
                "kasa_devir_tutar, son_kasa_toplam, aktif_kasa_oturum_id, lisans_kodu, "
                "lisans_bitis, lisans_ciha_id, lisans_aktif, demo_baslangic, fis_genislik, "
                "fis_yazici, fis_tasarim, barkod_yazici) "
                "VALUES (1, 'FİRMA ADI', 0, 1, '', 0, '', '', 0, '', 0, 0, 0, '', '', '', 0, '', "
                "'80mm', '', 'Klasik', '')"
            )
    except Exception:
        _logger.exception("ayarlar tohum verisi başarısız")

    # Hızlı tuş slotları
    try:
        cursor.execute("SELECT id FROM hizli_tuslar")
        mevcut = {int(x[0]) for x in cursor.fetchall()}
        for i in range(1, 25):
            if i not in mevcut:
                cursor.execute(
                    "INSERT INTO hizli_tuslar (id, barkod, ad, resim_yolu) VALUES (?, '', '', '')",
                    (i,)
                )
    except Exception:
        _logger.exception("hizli_tuslar tohum verisi başarısız")

    # Varsayılan yönetici kullanıcı (düz metin — Phase 4'te hash'e geçilecek)
    try:
        cursor.execute("SELECT COUNT(*) FROM kullanicilar")
        if int((cursor.fetchone() or [0])[0] or 0) == 0:
            cursor.execute(
                "INSERT OR IGNORE INTO kullanicilar (kullanici_adi, sifre, ad_soyad) "
                "VALUES (?, ?, ?)",
                ('ultra', '963671', 'Yönetici')
            )
    except Exception:
        _logger.exception("kullanicilar tohum verisi başarısız")


# ---------------------------------------------------------------------------
# Phase 4: Düz metin şifre geçişi
# ---------------------------------------------------------------------------

def migrate_plaintext_passwords(cursor, conn):
    """
    Kullanicilar tablosundaki düz metin şifreleri SHA-256 hash'e dönüştürür.
    Zaten hash'lenmiş kayıtları (64 karakter hex) atlar — idempotent.
    """
    from ultrapos.core.auth import hash_sifre
    try:
        cursor.execute("SELECT id, sifre FROM kullanicilar")
        satirlar = cursor.fetchall() or []
        degistirilen = 0
        for row_id, sifre in satirlar:
            sifre = str(sifre or '')
            if len(sifre) != 64:
                yeni_hash = hash_sifre(sifre)
                cursor.execute(
                    "UPDATE kullanicilar SET sifre=? WHERE id=?",
                    (yeni_hash, row_id)
                )
                degistirilen += 1
        if degistirilen:
            conn.commit()
            _logger.info("migrate_plaintext_passwords: %d kayıt hash'lendi", degistirilen)
    except Exception:
        _logger.exception("migrate_plaintext_passwords başarısız")
        try:
            conn.rollback()
        except Exception:
            pass
