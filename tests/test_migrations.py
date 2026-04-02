"""Tests for ultrapos.db.migrations"""
import sqlite3
import pytest
from ultrapos.db.migrations import create_all_tables, migrate_plaintext_passwords


@pytest.fixture
def db():
    conn = sqlite3.connect(":memory:")
    cursor = conn.cursor()
    yield cursor, conn
    conn.close()


def tables(cursor):
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
    return {r[0] for r in cursor.fetchall()}


def columns(cursor, table):
    cursor.execute(f"PRAGMA table_info({table})")
    return {r[1] for r in cursor.fetchall()}


class TestCreateAllTables:
    def test_creates_all_core_tables(self, db):
        cursor, conn = db
        create_all_tables(cursor, conn)
        t = tables(cursor)
        for expected in [
            'urunler', 'satislar', 'hizli_tuslar', 'musteriler', 'ayarlar',
            'kullanicilar', 'aktif_kullanici_oturumlari', 'silinen_satislar',
            'cari_hareketleri', 'kasa_hareketleri', 'kasa_oturumlari',
        ]:
            assert expected in t, f"Tablo eksik: {expected}"

    def test_creates_fis_tables(self, db):
        cursor, conn = db
        create_all_tables(cursor, conn)
        t = tables(cursor)
        assert 'satis_fisleri' in t
        assert 'satis_fis_detaylari' in t

    def test_creates_iade_tables(self, db):
        cursor, conn = db
        create_all_tables(cursor, conn)
        t = tables(cursor)
        assert 'satis_iadeleri' in t
        assert 'satis_fis_iptalleri' in t

    def test_creates_iptal_yedek_tables(self, db):
        cursor, conn = db
        create_all_tables(cursor, conn)
        t = tables(cursor)
        assert 'satis_fis_iptal_yedekleri' in t
        assert 'satis_fis_iptal_yedek_detaylari' in t
        assert 'satis_fis_iptal_yedek_kasa' in t
        assert 'satis_fis_iptal_yedek_cari' in t

    def test_creates_lisans_table(self, db):
        cursor, conn = db
        create_all_tables(cursor, conn)
        assert 'lisans_gecmisi' in tables(cursor)

    def test_creates_hareket_and_kdv_tables(self, db):
        cursor, conn = db
        create_all_tables(cursor, conn)
        t = tables(cursor)
        assert 'urun_hareketleri' in t
        assert 'kdv_oranlari' in t
        assert 'ultra_sync_meta' in t

    def test_creates_kategori_tables(self, db):
        cursor, conn = db
        create_all_tables(cursor, conn)
        t = tables(cursor)
        assert 'hizli_kategori_tuslar' in t
        assert 'hizli_kategori_renkler' in t

    def test_urunler_has_all_columns(self, db):
        cursor, conn = db
        create_all_tables(cursor, conn)
        cols = columns(cursor, 'urunler')
        for c in ['barkod', 'ad', 'kategori', 'birim', 'terazi', 'alis',
                  'satis1', 'satis2', 'stok', 'kdv', 'resim_yolu', 'iskonto',
                  'created_at', 'updated_at']:
            assert c in cols, f"urunler sütunu eksik: {c}"

    def test_ayarlar_has_terazi_columns(self, db):
        cursor, conn = db
        create_all_tables(cursor, conn)
        cols = columns(cursor, 'ayarlar')
        for c in ['terazi_aktif', 'terazi_model', 'terazi_port', 'terazi_baud',
                  'terazi_min_agirlik', 'terazi_stabil_ornek']:
            assert c in cols, f"ayarlar sütunu eksik: {c}"

    def test_ayarlar_has_lisans_columns(self, db):
        cursor, conn = db
        create_all_tables(cursor, conn)
        cols = columns(cursor, 'ayarlar')
        for c in ['lisans_kodu', 'lisans_bitis', 'lisans_aktif', 'lisans_baslangic',
                  'lisans_turu', 'lisans_versiyon', 'lisans_musteri']:
            assert c in cols

    def test_idempotent_second_call(self, db):
        cursor, conn = db
        create_all_tables(cursor, conn)
        create_all_tables(cursor, conn)  # must not raise
        assert 'urunler' in tables(cursor)

    def test_seeds_hizli_tuslar_24_slots(self, db):
        cursor, conn = db
        create_all_tables(cursor, conn)
        cursor.execute("SELECT COUNT(*) FROM hizli_tuslar")
        assert cursor.fetchone()[0] == 24

    def test_seeds_ayarlar_row(self, db):
        cursor, conn = db
        create_all_tables(cursor, conn)
        cursor.execute("SELECT id, firma_adi FROM ayarlar WHERE id=1")
        row = cursor.fetchone()
        assert row is not None
        assert row[0] == 1

    def test_seeds_kdv_oranlari(self, db):
        cursor, conn = db
        create_all_tables(cursor, conn)
        cursor.execute("SELECT COUNT(*) FROM kdv_oranlari")
        assert cursor.fetchone()[0] == 6

    def test_seeds_default_kullanici(self, db):
        cursor, conn = db
        create_all_tables(cursor, conn)
        cursor.execute("SELECT kullanici_adi FROM kullanicilar WHERE kullanici_adi='ultra'")
        assert cursor.fetchone() is not None

    def test_idempotent_on_existing_db_with_missing_columns(self, db):
        """Eski şema (eksik sütunlar) üzerinde çalışabilmeli."""
        cursor, conn = db
        # Eski minimal şema
        cursor.execute("CREATE TABLE urunler (barkod TEXT PRIMARY KEY, ad TEXT)")
        cursor.execute("CREATE TABLE kullanicilar (id INTEGER PRIMARY KEY, kullanici_adi TEXT, sifre TEXT)")
        cursor.execute("INSERT INTO kullanicilar VALUES (1, 'ultra', '963671')")
        conn.commit()
        create_all_tables(cursor, conn)  # must not raise and must add columns
        cols = columns(cursor, 'urunler')
        assert 'iskonto' in cols
        assert 'created_at' in cols


class TestMigratePlaintextPasswords:
    def test_hashes_plaintext_password(self, db):
        cursor, conn = db
        create_all_tables(cursor, conn)
        # ultra kullanıcısı düz metin şifre ile oluşturulmuş olacak
        cursor.execute("SELECT sifre FROM kullanicilar WHERE kullanici_adi='ultra'")
        original = cursor.fetchone()[0]
        assert len(original) != 64  # düz metin
        migrate_plaintext_passwords(cursor, conn)
        cursor.execute("SELECT sifre FROM kullanicilar WHERE kullanici_adi='ultra'")
        hashed = cursor.fetchone()[0]
        assert len(hashed) == 64  # SHA-256 hex

    def test_skips_already_hashed(self, db):
        cursor, conn = db
        create_all_tables(cursor, conn)
        migrate_plaintext_passwords(cursor, conn)
        cursor.execute("SELECT sifre FROM kullanicilar WHERE kullanici_adi='ultra'")
        hash1 = cursor.fetchone()[0]
        migrate_plaintext_passwords(cursor, conn)  # second run
        cursor.execute("SELECT sifre FROM kullanicilar WHERE kullanici_adi='ultra'")
        hash2 = cursor.fetchone()[0]
        assert hash1 == hash2  # idempotent

    def test_idempotent_on_empty_table(self, db):
        cursor, conn = db
        create_all_tables(cursor, conn)
        cursor.execute("DELETE FROM kullanicilar")
        conn.commit()
        migrate_plaintext_passwords(cursor, conn)  # must not raise
