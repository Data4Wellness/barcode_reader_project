"""
UltraPOS veritabanı katmanı — Veritabani sınıfı.

Orijinal 9 monkey-patch __init__ zinciri ve 11 yeni/değiştirilmiş metod
tek bir temiz sınıf gövdesinde birleştirilmiştir.

Not: Çok-terminalli (V83) cursor proxy ve multi-kasa (V77) metodları
şimdilik geriye dönük uyumlu basit implementasyonla sağlanmaktadır.
Bunlar Phase 5e/5f'de tam olarak entegre edilecektir.
"""

import logging
import os
import shutil
import sqlite3
from datetime import datetime

from ultrapos.config import (
    DENEME_SURESI_GUN,
    backup_dir,
    db_path,
)
from ultrapos.core.auth import (
    lisans_kodu_gecerli_mi,
    ultra_oturum_terminal_adi,
    ultra_oturum_terminal_id,
    ultra_oturum_token_uret,
)
from ultrapos.core.data_utils import tarih_bugun, tarih_parse
from ultrapos.core.license import cihaz_id_uret
from ultrapos.db.migrations import create_all_tables, migrate_plaintext_passwords

_logger = logging.getLogger(__name__)

# Oturum zaman aşımı (saniye)
_OTURUM_TIMEOUT = 3600


class Veritabani:
    """SQLite3 veritabanı katmanı.

    Her örnek kendi bağlantısını açar; bağlantı paylaşımı yapılmaz.
    Ağ modu (server/client) ULTRAPOSv90.py içindeki sarmalayıcı
    tarafından şeffaf biçimde ele alınır.
    """

    def __init__(self):
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        self.conn = sqlite3.connect(db_path)
        self.cursor = self.conn.cursor()
        create_all_tables(self.cursor, self.conn)
        try:
            migrate_plaintext_passwords(self.cursor, self.conn)
        except Exception:
            _logger.exception("Şifre hash geçişi başarısız")
        self.gunluk_yedek_al()

    # ------------------------------------------------------------------
    # Geriye dönük uyumluluk — eski kod tablolari_olustur'u doğrudan çağırabilir
    # ------------------------------------------------------------------

    def tablolari_olustur(self):
        """Geriye dönük uyumluluk sarmalayıcısı — create_all_tables'a yönlendirir."""
        create_all_tables(self.cursor, self.conn)

    # ------------------------------------------------------------------
    # Kullanıcı oturumları
    # ------------------------------------------------------------------

    def kullanici_oturumlarini_temizle(self, timeout_saniye=_OTURUM_TIMEOUT):
        try:
            self.cursor.execute(
                "SELECT kullanici_adi, COALESCE(son_gorulme,''), "
                "COALESCE(terminal_adi,''), COALESCE(terminal_id,'') "
                "FROM aktif_kullanici_oturumlari"
            )
            satirlar = self.cursor.fetchall() or []
            silinecekler = []
            simdi = datetime.now()
            for kullanici_adi, son_gorulme, terminal_adi, terminal_id in satirlar:
                try:
                    if not str(son_gorulme or '').strip():
                        continue
                    son_dt = datetime.strptime(str(son_gorulme), '%Y-%m-%d %H:%M:%S')
                    fark = (simdi - son_dt).total_seconds()
                    if fark > float(timeout_saniye or 0):
                        silinecekler.append(str(kullanici_adi or ''))
                except Exception:
                    continue
            for kullanici_adi in silinecekler:
                self.cursor.execute(
                    "DELETE FROM aktif_kullanici_oturumlari WHERE kullanici_adi=?",
                    (kullanici_adi,)
                )
            if silinecekler:
                self.conn.commit()
        except Exception:
            try:
                self.conn.rollback()
            except Exception:
                pass

    def kullanici_oturum_bilgisi(self, kullanici_adi):
        try:
            self.kullanici_oturumlarini_temizle()
            self.cursor.execute(
                "SELECT COALESCE(kullanici_adi,''), COALESCE(oturum_token,''), "
                "COALESCE(terminal_id,''), COALESCE(terminal_adi,''), "
                "COALESCE(login_zamani,''), COALESCE(son_gorulme,'') "
                "FROM aktif_kullanici_oturumlari WHERE kullanici_adi=?",
                (str(kullanici_adi or '').strip(),)
            )
            row = self.cursor.fetchone()
            if not row:
                return None
            return {
                'kullanici_adi': str(row[0] or ''),
                'oturum_token': str(row[1] or ''),
                'terminal_id': str(row[2] or ''),
                'terminal_adi': str(row[3] or ''),
                'login_zamani': str(row[4] or ''),
                'son_gorulme': str(row[5] or ''),
            }
        except Exception:
            return None

    def kullanici_oturumu_ac(self, kullanici_adi, terminal_id=None, terminal_adi=None):
        kullanici_adi = str(kullanici_adi or '').strip()
        if not kullanici_adi:
            return False, 'Kullanıcı adı boş.', ''
        terminal_id = str(terminal_id or ultra_oturum_terminal_id()).strip()
        terminal_adi = str(terminal_adi or ultra_oturum_terminal_adi()).strip()
        token = ultra_oturum_token_uret(kullanici_adi)
        simdi = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        try:
            self.kullanici_oturumlarini_temizle()
            self.cursor.execute(
                "SELECT COALESCE(oturum_token,''), COALESCE(terminal_id,''), "
                "COALESCE(terminal_adi,''), COALESCE(login_zamani,''), "
                "COALESCE(son_gorulme,''), COALESCE(pid,0) "
                "FROM aktif_kullanici_oturumlari WHERE kullanici_adi=?",
                (kullanici_adi,)
            )
            kayit = self.cursor.fetchone()
            if kayit:
                mevcut_terminal_id = str(kayit[1] or '').strip()
                mevcut_terminal_adi = (
                    str(kayit[2] or '').strip() or mevcut_terminal_id or 'Bilinmeyen Bilgisayar'
                )
                try:
                    mevcut_pid = int(kayit[5] or 0)
                except Exception:
                    mevcut_pid = 0
                suanki_pid = int(os.getpid() or 0)
                if (mevcut_pid != suanki_pid) or (
                    mevcut_terminal_id and mevcut_terminal_id != terminal_id
                ):
                    return (
                        False,
                        f"{kullanici_adi} kullanıcısı şu anda "
                        f"{mevcut_terminal_adi} bilgisayarında açık.",
                        '',
                    )
                self.cursor.execute(
                    "UPDATE aktif_kullanici_oturumlari "
                    "SET oturum_token=?, terminal_id=?, terminal_adi=?, "
                    "login_zamani=?, son_gorulme=?, pid=? "
                    "WHERE kullanici_adi=?",
                    (token, terminal_id, terminal_adi, simdi, simdi, int(os.getpid() or 0), kullanici_adi),
                )
            else:
                self.cursor.execute(
                    "INSERT INTO aktif_kullanici_oturumlari "
                    "(kullanici_adi, oturum_token, terminal_id, terminal_adi, "
                    "login_zamani, son_gorulme, pid) VALUES (?,?,?,?,?,?,?)",
                    (kullanici_adi, token, terminal_id, terminal_adi, simdi, simdi, int(os.getpid() or 0)),
                )
            self.conn.commit()
            return True, '', token
        except Exception as e:
            try:
                self.conn.rollback()
            except Exception:
                pass
            return False, f'Oturum kontrolü yapılamadı: {e}', ''

    def kullanici_oturumu_guncelle(self, kullanici_adi, oturum_token, terminal_id=None):
        kullanici_adi = str(kullanici_adi or '').strip()
        oturum_token = str(oturum_token or '').strip()
        if not kullanici_adi or not oturum_token:
            return False
        terminal_id = str(terminal_id or ultra_oturum_terminal_id()).strip()
        try:
            simdi = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            self.cursor.execute(
                "UPDATE aktif_kullanici_oturumlari SET son_gorulme=?, pid=? "
                "WHERE kullanici_adi=? AND oturum_token=? "
                "AND COALESCE(terminal_id,'')=?",
                (simdi, int(os.getpid() or 0), kullanici_adi, oturum_token, terminal_id),
            )
            self.conn.commit()
            return True
        except Exception:
            _logger.exception("kullanici_oturumu_guncelle hatası: %s", kullanici_adi)
            try:
                self.conn.rollback()
            except Exception:
                pass
            return False

    def kullanici_oturumu_kapat(self, kullanici_adi, oturum_token=None, terminal_id=None):
        kullanici_adi = str(kullanici_adi or '').strip()
        if not kullanici_adi:
            return False
        oturum_token = str(oturum_token or '').strip()
        terminal_id = str(terminal_id or ultra_oturum_terminal_id()).strip()
        try:
            if oturum_token:
                self.cursor.execute(
                    "DELETE FROM aktif_kullanici_oturumlari "
                    "WHERE kullanici_adi=? AND oturum_token=? "
                    "AND COALESCE(terminal_id,'')=?",
                    (kullanici_adi, oturum_token, terminal_id),
                )
            else:
                self.cursor.execute(
                    "DELETE FROM aktif_kullanici_oturumlari "
                    "WHERE kullanici_adi=? AND COALESCE(terminal_id,'')=?",
                    (kullanici_adi, terminal_id),
                )
            self.conn.commit()
            return True
        except Exception:
            try:
                self.conn.rollback()
            except Exception:
                pass
            return False

    # ------------------------------------------------------------------
    # Son satış iptali
    # ------------------------------------------------------------------

    def son_satisi_iptal_et(self):
        self.cursor.execute("SELECT tarih FROM satislar ORDER BY id DESC LIMIT 1")
        sat = self.cursor.fetchone()
        if not sat:
            return False, 'İptal edilecek satış bulunamadı.'
        satis_tarih = str(sat[0] or '')
        self.cursor.execute(
            "SELECT barkod, adet, odeme_turu, musteri_adi, COALESCE(kullanici_adi,'') "
            "FROM satislar WHERE tarih=? ORDER BY id",
            (satis_tarih,)
        )
        satirlar = self.cursor.fetchall()
        if not satirlar:
            return False, 'Satış satırları bulunamadı.'
        musteri = str(satirlar[0][3] or 'Perakende')
        odeme_turu = str(satirlar[0][2] or '')
        try:
            for barkod, adet, _, _, _ in satirlar:
                self.cursor.execute(
                    "UPDATE urunler SET stok = stok + ? WHERE barkod=?",
                    (float(adet or 0), str(barkod or ''))
                )
            if odeme_turu == 'VERESİYE':
                self.cursor.execute(
                    "SELECT id, musteri_id, tutar FROM cari_hareketleri "
                    "WHERE tarih=? AND tur='BORCLANMA' ORDER BY id DESC",
                    (satis_tarih,)
                )
                hareketler = self.cursor.fetchall()
                for hid, mid, tutar in hareketler:
                    if int(mid or 0) > 0:
                        self.cursor.execute(
                            "UPDATE musteriler SET borc = borc - ? WHERE id=?",
                            (float(tutar or 0), int(mid))
                        )
                    self.cursor.execute("DELETE FROM cari_hareketleri WHERE id=?", (int(hid),))
            else:
                self.cursor.execute(
                    "DELETE FROM kasa_hareketleri "
                    "WHERE tarih=? AND aciklama=? AND tur='SATIS'",
                    (satis_tarih, f'Satış - {musteri}')
                )
            self.cursor.execute("DELETE FROM satislar WHERE tarih=?", (satis_tarih,))
            self.conn.commit()
            return True, f'Son satış iptal edildi. Tarih: {satis_tarih}'
        except Exception:
            self.conn.rollback()
            raise

    # ------------------------------------------------------------------
    # Lisans metodları
    # ------------------------------------------------------------------

    def lisans_bilgisi_getir(self):
        try:
            self.cursor.execute(
                "SELECT COALESCE(lisans_kodu,''), COALESCE(lisans_bitis,''), "
                "COALESCE(lisans_ciha_id,''), COALESCE(lisans_aktif,0), "
                "COALESCE(demo_baslangic,'') FROM ayarlar WHERE id=1"
            )
            sonuc = self.cursor.fetchone()
            if sonuc:
                return sonuc
        except Exception:
            pass
        return ('', '', '', 0, '')

    def demo_baslangic_getir_veya_olustur(self):
        lisans_kodu, lisans_bitis, lisans_ciha_id, lisans_aktif, demo_baslangic = (
            self.lisans_bilgisi_getir()
        )
        if not demo_baslangic:
            demo_baslangic = tarih_bugun().strftime('%Y-%m-%d')
            try:
                self.cursor.execute(
                    "UPDATE ayarlar SET demo_baslangic=? WHERE id=1",
                    (demo_baslangic,)
                )
                self.conn.commit()
            except Exception:
                pass
        return demo_baslangic

    def lisans_kaydet(self, lisans_kodu, bitis_tarihi, cihaz_id):
        self.cursor.execute(
            "UPDATE ayarlar SET lisans_kodu=?, lisans_bitis=?, "
            "lisans_ciha_id=?, lisans_aktif=1 WHERE id=1",
            (str(lisans_kodu).strip(), str(bitis_tarihi).strip(), str(cihaz_id).strip())
        )
        self.conn.commit()

    def lisans_temizle(self):
        self.cursor.execute(
            "UPDATE ayarlar SET lisans_kodu='', lisans_bitis='', "
            "lisans_ciha_id='', lisans_aktif=0 WHERE id=1"
        )
        self.conn.commit()

    def lisans_durumu_hesapla(self):
        cihaz_id = cihaz_id_uret()
        lisans_kodu, lisans_bitis, lisans_ciha_id, lisans_aktif, demo_baslangic = (
            self.lisans_bilgisi_getir()
        )
        bugun = tarih_bugun()
        if int(lisans_aktif or 0) == 1 and lisans_kodu and lisans_bitis and lisans_ciha_id:
            try:
                bitis = tarih_parse(lisans_bitis)
                if (
                    lisans_ciha_id == cihaz_id
                    and lisans_kodu_gecerli_mi(cihaz_id, lisans_bitis, lisans_kodu)
                    and bugun <= bitis
                ):
                    return {
                        'durum': 'lisansli',
                        'cihaz_id': cihaz_id,
                        'bitis': lisans_bitis,
                        'kalan_gun': (bitis - bugun).days,
                        'mesaj': f'Lisans aktif. Bitiş: {lisans_bitis}',
                    }
            except Exception:
                pass
        demo_baslangic = self.demo_baslangic_getir_veya_olustur()
        try:
            demo_tarih = tarih_parse(demo_baslangic)
        except Exception:
            demo_tarih = bugun
        gecen = (bugun - demo_tarih).days
        kalan = DENEME_SURESI_GUN - gecen
        if kalan > 0:
            return {
                'durum': 'demo',
                'cihaz_id': cihaz_id,
                'bitis': '',
                'kalan_gun': kalan,
                'mesaj': f'Demo kullanım kaldı: {kalan} gün',
            }
        return {
            'durum': 'kilitli',
            'cihaz_id': cihaz_id,
            'bitis': '',
            'kalan_gun': 0,
            'mesaj': 'Demo süresi doldu. Lisans giriniz.',
        }

    def lisans_uygula_ve_kontrol_et(self, lisans_kodu, bitis_tarihi, cihaz_id=None):
        cihaz_id = cihaz_id or cihaz_id_uret()
        try:
            bitis = tarih_parse(bitis_tarihi)
        except Exception:
            return False, 'Bitiş tarihi YYYY-AA-GG formatında olmalı.'
        if bitis < tarih_bugun():
            return False, 'Bu lisansın süresi dolmuş.'
        if not lisans_kodu_gecerli_mi(cihaz_id, bitis_tarihi, lisans_kodu):
            return False, 'Lisans kodu bu bilgisayar için geçerli değil.'
        self.lisans_kaydet(lisans_kodu, bitis_tarihi, cihaz_id)
        return True, f'Lisans aktif edildi. Bitiş: {bitis_tarihi}'

    # ------------------------------------------------------------------
    # Yardımcı sorgular
    # ------------------------------------------------------------------

    def aktif_kullanici_getir(self):
        try:
            self.cursor.execute("SELECT kullanici_adi FROM kullanicilar ORDER BY id LIMIT 1")
            sonuc = self.cursor.fetchone()
            return str(sonuc[0]) if sonuc and sonuc[0] else ''
        except Exception:
            return ''

    def baglanti_ozeti(self):
        try:
            if getattr(self, 'is_remote', False):
                return f'Client | {getattr(self, "_uzak_adres", "")}'
            mod = str(getattr(self, 'calisma_modu', 'LOCAL') or 'LOCAL').upper()
            if mod == 'SERVER':
                return 'Server'
            return 'Local'
        except Exception:
            return 'Local'

    # ------------------------------------------------------------------
    # Kasa metodları
    # ------------------------------------------------------------------

    def aktif_kasa_oturum_id_getir(self):
        try:
            self.cursor.execute(
                "SELECT COALESCE(aktif_kasa_oturum_id,0) FROM ayarlar WHERE id=1"
            )
            sonuc = self.cursor.fetchone()
            return int((sonuc or [0])[0] or 0)
        except Exception:
            return 0

    def kasa_toplamlarini_getir(self, tarih_str=None, oturum_id=None):
        _bos = {
            'nakit': 0.0, 'gider': 0.0, 'kredi': 0.0,
            'paket': 0.0, 'veresiye': 0.0, 'genel': 0.0,
            'acilis': 0.0, 'nakit_fark': 0.0, 'diger_fark': 0.0,
        }
        try:
            self.cursor.execute(
                "SELECT COALESCE(kasa_acik,0), COALESCE(son_kasa_toplam,0), "
                "COALESCE(aktif_kasa_oturum_id,0) FROM ayarlar WHERE id=1"
            )
            ayar = self.cursor.fetchone() or (0, 0, 0)
            kasa_acik = int(ayar[0] or 0)
            aktif_oturum_id = int(ayar[2] or 0)

            where_parts = []
            params = []
            gunluk_mod = False

            if oturum_id is not None and int(oturum_id or 0) > 0:
                where_parts.append("kasa_oturum_id=?")
                params.append(int(oturum_id))
            elif tarih_str:
                where_parts.append("substr(tarih,1,10)=?")
                params.append(str(tarih_str))
                gunluk_mod = True
            elif aktif_oturum_id > 0:
                where_parts.append("kasa_oturum_id=?")
                params.append(aktif_oturum_id)

            where_clause = (" WHERE " + " AND ".join(where_parts)) if where_parts else ""

            self.cursor.execute(
                "SELECT tarih, tur, odeme_turu, COALESCE(tutar,0), "
                "COALESCE(aciklama,''), COALESCE(kasa_oturum_id,0) "
                f"FROM kasa_hareketleri{where_clause} "
                "ORDER BY datetime(tarih) ASC, id ASC",
                tuple(params),
            )
            hareketler = self.cursor.fetchall()

            nakit = gider = kredi = paket = veresiye = 0.0
            acilis_hareket = nakit_fark = diger_fark = 0.0
            ilk_acilis_alindi = False

            for _tarih, tur, odeme_turu, tutar, _aciklama, _oturum_id in hareketler:
                tutar = float(tutar or 0)
                tur = str(tur or '').upper()
                odeme_turu = str(odeme_turu or '').upper()

                if tur == 'KAPANIS':
                    continue
                if tur == 'ACILIS':
                    if gunluk_mod:
                        if not ilk_acilis_alindi:
                            nakit += tutar
                            acilis_hareket += tutar
                            ilk_acilis_alindi = True
                    else:
                        nakit += tutar
                        acilis_hareket += tutar
                    continue
                if tur == 'KASA_FARKI':
                    nakit += tutar
                    nakit_fark += tutar
                    if tutar < 0:
                        gider += abs(tutar)
                    continue
                if tur == 'KASA_FARKI_DIGER':
                    diger_fark += tutar
                    continue
                if tur in ('GELIR', 'DEVIR'):
                    nakit += tutar
                    continue
                if tur == 'GIDER':
                    if odeme_turu == 'KREDİ KARTI':
                        kredi -= tutar
                    elif odeme_turu == 'PAKET':
                        paket -= tutar
                    else:
                        nakit -= tutar
                    gider += abs(tutar)
                    continue
                if tur == 'SATIS':
                    if odeme_turu == 'NAKİT':
                        nakit += tutar
                    elif odeme_turu == 'KREDİ KARTI':
                        kredi += tutar
                    elif odeme_turu == 'PAKET':
                        paket += tutar
                    elif odeme_turu == 'VERESİYE':
                        veresiye += tutar
                    continue
                if tur == 'TAHSILAT':
                    if odeme_turu == 'NAKİT':
                        nakit += tutar
                    elif odeme_turu == 'KREDİ KARTI':
                        kredi += tutar
                    elif odeme_turu == 'PAKET':
                        paket += tutar
                    continue

            if not where_clause and not kasa_acik:
                return dict(_bos)

            genel = nakit + kredi + paket
            return {
                'nakit': float(nakit),
                'gider': float(gider),
                'kredi': float(kredi),
                'paket': float(paket),
                'veresiye': float(veresiye),
                'genel': float(genel),
                'acilis': float(acilis_hareket),
                'nakit_fark': float(nakit_fark),
                'diger_fark': float(diger_fark),
            }
        except Exception:
            return dict(_bos)

    def kasa_hareket_ekle(
        self,
        tur,
        tutar=0.0,
        odeme_turu='',
        aciklama='',
        kullanici_adi='',
        referans_id=0,
        tarih=None,
        kasa_oturum_id=None,
    ):
        try:
            tarih = tarih or datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            if kasa_oturum_id is None:
                kasa_oturum_id = self.aktif_kasa_oturum_id_getir()
            self.cursor.execute(
                "INSERT INTO kasa_hareketleri "
                "(tarih, tur, odeme_turu, tutar, aciklama, kullanici_adi, "
                "referans_id, kasa_oturum_id) VALUES (?,?,?,?,?,?,?,?)",
                (
                    tarih,
                    str(tur),
                    str(odeme_turu),
                    float(tutar or 0),
                    str(aciklama or ''),
                    str(kullanici_adi or ''),
                    int(referans_id or 0),
                    int(kasa_oturum_id or 0),
                ),
            )
            self.conn.commit()
        except Exception:
            try:
                self.conn.rollback()
            except Exception:
                pass
            raise

    def kasa_hareket_sil(self, hareket_id):
        self.cursor.execute("DELETE FROM kasa_hareketleri WHERE id=?", (int(hareket_id),))
        self.conn.commit()

    def kasa_oturumu_iptal_et(self, oturum_id):
        oturum_id = int(oturum_id or 0)
        if not oturum_id:
            return False, 'Geçersiz oturum.'
        self.cursor.execute("SELECT id FROM kasa_oturumlari WHERE id=?", (oturum_id,))
        kayit = self.cursor.fetchone()
        if not kayit:
            return False, 'Oturum bulunamadı.'
        self.cursor.execute(
            "DELETE FROM kasa_hareketleri WHERE kasa_oturum_id=? AND tur IN ('ACILIS','KAPANIS')",
            (oturum_id,)
        )
        self.cursor.execute("DELETE FROM kasa_oturumlari WHERE id=?", (oturum_id,))
        self.cursor.execute(
            "SELECT COALESCE(MAX(id),0) FROM kasa_oturumlari WHERE durum='ACIK'"
        )
        aktif = int((self.cursor.fetchone() or [0])[0] or 0)
        if aktif == 0:
            self.cursor.execute(
                "UPDATE ayarlar SET kasa_acik=0, aktif_kasa_oturum_id=0 WHERE id=1"
            )
        self.conn.commit()
        return True, 'Kasa açılış/kapanış kaydı iptal edildi.'

    # ------------------------------------------------------------------
    # Yedek
    # ------------------------------------------------------------------

    def gunluk_yedek_al(self):
        try:
            self.cursor.execute("SELECT oto_yedek, son_yedek FROM ayarlar WHERE id=1")
            row = self.cursor.fetchone()
            if not row:
                return
            aktif, son = row
            bugun = datetime.now().strftime('%Y-%m-%d')
            if int(aktif or 0) == 1 and son != bugun and os.path.exists(db_path):
                os.makedirs(backup_dir, exist_ok=True)
                hedef = os.path.join(
                    backup_dir, f"yedek_{datetime.now().strftime('%Y%m%d')}.db"
                )
                shutil.copy2(db_path, hedef)
                self.cursor.execute(
                    "UPDATE ayarlar SET son_yedek=? WHERE id=1", (bugun,)
                )
                self.conn.commit()
        except Exception:
            _logger.exception("Günlük yedek alınamadı")


# ---------------------------------------------------------------------------
# Barkod üretimi (DB'ye bağımlı yardımcılar)
# ---------------------------------------------------------------------------

def ultra_next_ean13():
    """Veritabanındaki en yüksek 0-başlangıçlı 13 haneli barkodun bir üstünü döner."""
    try:
        db = Veritabani()
        db.cursor.execute("SELECT barkod FROM urunler")
        rows = db.cursor.fetchall()
        max_no = 0
        for (b,) in rows:
            s = ''.join(c for c in str(b or '') if c.isdigit())
            if len(s) == 13 and s.startswith('0'):
                try:
                    n = int(s)
                    if n > max_no:
                        max_no = n
                except Exception:
                    pass
        return str((max_no + 1) if max_no else 1).zfill(13)
    except Exception:
        return "0000000000001"


def ultra_next_scale():
    """Veritabanındaki en yüksek terazi barkodunun bir üstünü (5 hane) döner."""
    try:
        db = Veritabani()
        db.cursor.execute("SELECT barkod, terazi FROM urunler")
        rows = db.cursor.fetchall()
        max_no = 0
        for barkod, terazi in rows:
            try:
                if int(terazi or 0) != 1:
                    continue
            except Exception:
                continue
            s = ''.join(c for c in str(barkod or '') if c.isdigit())
            if 0 < len(s) <= 5:
                try:
                    n = int(s)
                    if n > max_no:
                        max_no = n
                except Exception:
                    pass
        return str((max_no + 1) if max_no else 1).zfill(5)
    except Exception:
        return "00001"
