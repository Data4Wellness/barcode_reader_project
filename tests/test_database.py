"""Tests for ultrapos.db.database — Veritabani class."""
import os
import sqlite3
import tempfile
from pathlib import Path
from unittest.mock import patch

import pytest

from ultrapos.db.database import Veritabani


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def tmp_db(tmp_path):
    """Patch db_path and backup_dir to a temp directory."""
    db_file = str(tmp_path / 'vt_test.db')
    bak_dir = str(tmp_path / 'yedekler')
    os.makedirs(bak_dir, exist_ok=True)
    with (
        patch('ultrapos.db.database.db_path', db_file),
        patch('ultrapos.db.database.backup_dir', bak_dir),
    ):
        yield db_file, bak_dir


@pytest.fixture
def db(tmp_db):
    db_file, bak_dir = tmp_db
    return Veritabani()


# ---------------------------------------------------------------------------
# Init / tablolar
# ---------------------------------------------------------------------------

class TestVeritabaniInit:
    def test_tables_created(self, db):
        db.cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = {r[0] for r in db.cursor.fetchall()}
        assert 'urunler' in tables
        assert 'satislar' in tables
        assert 'ayarlar' in tables
        assert 'kullanicilar' in tables
        assert 'kasa_hareketleri' in tables

    def test_default_kullanici_exists(self, db):
        db.cursor.execute("SELECT kullanici_adi FROM kullanicilar")
        rows = db.cursor.fetchall()
        assert len(rows) >= 1

    def test_default_ayarlar_row(self, db):
        db.cursor.execute("SELECT id FROM ayarlar WHERE id=1")
        assert db.cursor.fetchone() is not None

    def test_tablolari_olustur_idempotent(self, db):
        """Calling tablolari_olustur again must not raise."""
        db.tablolari_olustur()


# ---------------------------------------------------------------------------
# Kullanıcı oturumları
# ---------------------------------------------------------------------------

class TestKullaniciOturumlari:
    def test_ac_and_get(self, db):
        ok, msg, token = db.kullanici_oturumu_ac('ultra')
        assert ok
        assert token
        bilgi = db.kullanici_oturum_bilgisi('ultra')
        assert bilgi is not None
        assert bilgi['kullanici_adi'] == 'ultra'
        assert bilgi['oturum_token'] == token

    def test_ac_empty_user_fails(self, db):
        ok, msg, token = db.kullanici_oturumu_ac('')
        assert not ok
        assert 'boş' in msg.lower()

    def test_guncelle(self, db):
        ok, _, token = db.kullanici_oturumu_ac('ultra')
        result = db.kullanici_oturumu_guncelle('ultra', token)
        assert result

    def test_kapat(self, db):
        ok, _, token = db.kullanici_oturumu_ac('ultra')
        db.kullanici_oturumu_kapat('ultra', token)
        assert db.kullanici_oturum_bilgisi('ultra') is None

    def test_bilgi_nonexistent_returns_none(self, db):
        assert db.kullanici_oturum_bilgisi('yokbirillanici') is None


# ---------------------------------------------------------------------------
# Lisans
# ---------------------------------------------------------------------------

class TestLisans:
    def test_bilgisi_getir_empty(self, db):
        bilgi = db.lisans_bilgisi_getir()
        assert bilgi[3] == 0  # lisans_aktif = 0

    def test_kaydet_ve_getir(self, db):
        db.lisans_kaydet('TEST-KOD', '2099-12-31', 'MAC-AABBCCDDEEFF')
        bilgi = db.lisans_bilgisi_getir()
        assert bilgi[0] == 'TEST-KOD'
        assert bilgi[1] == '2099-12-31'
        assert bilgi[3] == 1  # aktif

    def test_temizle(self, db):
        db.lisans_kaydet('X', '2099-01-01', 'Y')
        db.lisans_temizle()
        bilgi = db.lisans_bilgisi_getir()
        assert bilgi[3] == 0

    def test_demo_baslangic(self, db):
        tarih = db.demo_baslangic_getir_veya_olustur()
        assert len(tarih) == 10
        assert tarih[4] == '-'

    def test_lisans_durumu_demo(self, db):
        sonuc = db.lisans_durumu_hesapla()
        assert sonuc['durum'] in ('demo', 'lisansli', 'kilitli')
        assert 'mesaj' in sonuc

    def test_lisans_uygula_gecersiz(self, db):
        ok, msg = db.lisans_uygula_ve_kontrol_et('BAD', '2020-01-01')
        assert not ok


# ---------------------------------------------------------------------------
# Kasa
# ---------------------------------------------------------------------------

class TestKasa:
    def test_aktif_kasa_oturum_id_default_zero(self, db):
        assert db.aktif_kasa_oturum_id_getir() == 0

    def test_kasa_toplamlarini_getir_empty(self, db):
        sonuc = db.kasa_toplamlarini_getir()
        assert 'nakit' in sonuc
        assert isinstance(sonuc['nakit'], float)

    def test_kasa_hareket_ekle(self, db):
        db.cursor.execute("UPDATE ayarlar SET kasa_acik=1, aktif_kasa_oturum_id=1 WHERE id=1")
        db.cursor.execute(
            "INSERT INTO kasa_oturumlari (id, acilis_tarih, durum) VALUES (1,'2024-01-01','ACIK')"
        )
        db.conn.commit()
        db.kasa_hareket_ekle('SATIS', 50.0, 'NAKİT', 'Test', 'ultra', 0, kasa_oturum_id=1)
        db.cursor.execute("SELECT COUNT(*) FROM kasa_hareketleri WHERE tur='SATIS'")
        assert db.cursor.fetchone()[0] == 1

    def test_kasa_hareket_sil(self, db):
        db.cursor.execute(
            "INSERT INTO kasa_hareketleri (tarih, tur, odeme_turu, tutar) VALUES ('2024-01-01','SATIS','NAKİT',10)"
        )
        db.conn.commit()
        db.cursor.execute("SELECT id FROM kasa_hareketleri LIMIT 1")
        hid = db.cursor.fetchone()[0]
        db.kasa_hareket_sil(hid)
        db.cursor.execute("SELECT COUNT(*) FROM kasa_hareketleri WHERE id=?", (hid,))
        assert db.cursor.fetchone()[0] == 0

    def test_kasa_oturumu_iptal(self, db):
        db.cursor.execute(
            "INSERT INTO kasa_oturumlari (id, acilis_tarih, durum) VALUES (99,'2024-01-01','ACIK')"
        )
        db.conn.commit()
        ok, msg = db.kasa_oturumu_iptal_et(99)
        assert ok

    def test_kasa_oturumu_iptal_gecersiz(self, db):
        ok, msg = db.kasa_oturumu_iptal_et(0)
        assert not ok


# ---------------------------------------------------------------------------
# Yardımcı
# ---------------------------------------------------------------------------

class TestYardimci:
    def test_baglanti_ozeti_default(self, db):
        result = db.baglanti_ozeti()
        assert result == 'Local'

    def test_aktif_kullanici_getir(self, db):
        result = db.aktif_kullanici_getir()
        assert isinstance(result, str)

    def test_son_satisi_iptal_et_empty(self, db):
        ok, msg = db.son_satisi_iptal_et()
        assert not ok
        assert 'bulunamadı' in msg.lower()
