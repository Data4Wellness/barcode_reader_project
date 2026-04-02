"""
UltraPOS lisans ve cihaz kimlik doğrulama katmanı.

Saf mantık fonksiyonları — PyQt6 veya DB bağımlılığı yok.
DB'ye lisans yazan/okuyan yardımcılar (lisans_kaydet, lisans_durumu_hesapla)
Phase 5'te Veritabani sınıfına taşınacaktır.
"""

import hashlib
import json
import logging
import os
import re
import subprocess
import uuid
from pathlib import Path

_logger = logging.getLogger(__name__)

try:
    import winreg as _winreg
except ImportError:
    _winreg = None  # sadece Windows'ta mevcuttur

from ultrapos.config import base_dir, DENEME_SURESI_GUN
from ultrapos.core.data_utils import tarih_bugun, tarih_parse
from ultrapos.core.auth import lisans_kodu_gecerli_mi   # noqa: F401 (re-export)

# ---------------------------------------------------------------------------
# Lisans durumu dosyası
# ---------------------------------------------------------------------------

def lisans_lokal_dizin():
    """Platforma göre lisans durumu dosyasının tutulacağı dizini döner."""
    try:
        root = os.environ.get('PROGRAMDATA') or os.environ.get('APPDATA') or str(Path.home())
        p = Path(root) / 'UltraBarkod' / 'ULTRAPOS'
        p.mkdir(parents=True, exist_ok=True)
        return p
    except Exception:
        p = Path(base_dir) / '_ultra_local'
        p.mkdir(parents=True, exist_ok=True)
        return p


def lisans_durum_dosyasi():
    return lisans_lokal_dizin() / 'license_state.json'


def durum_yukle():
    """Lokal lisans durumu JSON dosyasını okur; hata durumunda boş dict döner."""
    try:
        p = lisans_durum_dosyasi()
        if p.exists():
            veri = json.loads(p.read_text(encoding='utf-8'))
            if isinstance(veri, dict):
                return veri
    except Exception:
        _logger.exception("Lisans durum dosyası okunamadı")
    return {}


def durum_kaydet(veri):
    """Lisans durumunu lokal JSON dosyasına yazar."""
    try:
        veri = dict(veri or {})
        import datetime
        veri['son_guncelleme'] = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        lisans_durum_dosyasi().write_text(
            json.dumps(veri, ensure_ascii=False, indent=2),
            encoding='utf-8'
        )
    except Exception:
        _logger.exception("Lisans durum dosyası yazılamadı")


# Eski adlar (geriye dönük uyumluluk)
_ultra_state_yukle = durum_yukle
_ultra_state_kaydet = durum_kaydet
_ultra_license_local_dir = lisans_lokal_dizin
_ultra_license_state_path = lisans_durum_dosyasi

# ---------------------------------------------------------------------------
# Makine tanımlama
# ---------------------------------------------------------------------------

def _machine_guid():
    """Windows kayıt defterinden MachineGuid okur."""
    if _winreg is None:
        return ''
    yollar = [
        (_winreg.HKEY_LOCAL_MACHINE, r'SOFTWARE\Microsoft\Cryptography', 'MachineGuid'),
        (_winreg.HKEY_LOCAL_MACHINE, r'SOFTWARE\WOW6432Node\Microsoft\Cryptography', 'MachineGuid'),
    ]
    for root, subkey, value_name in yollar:
        try:
            with _winreg.OpenKey(root, subkey) as key:
                val, _ = _winreg.QueryValueEx(key, value_name)
                if val:
                    return str(val).strip()
        except Exception:
            pass
    return ''


def _mac_hex_duzelt(mac_degeri):
    """MAC adresini 12-karakter büyük harf hex'e normalleştirir; geçersizse '' döner."""
    try:
        s = re.sub(r'[^0-9A-F]', '', str(mac_degeri or '').upper())
        if len(s) == 12 and s != '000000000000':
            return s
    except Exception:
        pass
    return ''


def _mac_gorunur_format(mac_hex):
    """MAC hex'ini 'XX-XX-XX-XX-XX-XX' biçimine çevirir."""
    mac_hex = _mac_hex_duzelt(mac_hex)
    if not mac_hex:
        return ''
    return '-'.join(mac_hex[i:i+2] for i in range(0, 12, 2))


def _mac_adaylari_topla():
    """Sistemdeki tüm geçerli MAC adreslerini toplar."""
    adaylar = []
    try:
        bayrak = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
        cikti = subprocess.check_output(
            ['getmac', '/fo', 'csv', '/nh'],
            stderr=subprocess.DEVNULL,
            creationflags=bayrak
        ).decode('utf-8', errors='ignore')
        for satir in cikti.splitlines():
            for eslesme in re.findall(r'([0-9A-F]{2}(?:[-:][0-9A-F]{2}){5})', satir.upper()):
                mac_hex = _mac_hex_duzelt(eslesme)
                if mac_hex:
                    adaylar.append(mac_hex)
    except Exception:
        pass
    try:
        mac_hex = _mac_hex_duzelt(f"{uuid.getnode():012X}")
        if mac_hex:
            adaylar.append(mac_hex)
    except Exception:
        pass
    temiz = []
    for mac_hex in adaylar:
        if mac_hex and mac_hex not in temiz:
            temiz.append(mac_hex)
    return temiz


def birincil_mac_hex():
    """
    Birincil MAC adresini hex olarak döner.
    Değeri lokal dosyaya sabitler (bir kez seçilince değişmez).
    """
    try:
        veri = durum_yukle()
    except Exception:
        veri = {}
    try:
        kayitli = _mac_hex_duzelt((veri or {}).get('kalici_mac_adresi', ''))
        if kayitli:
            return kayitli
    except Exception:
        pass
    adaylar = _mac_adaylari_topla()
    if adaylar:
        secilen = sorted(adaylar)[0]
        try:
            veri['kalici_mac_adresi'] = secilen
            durum_kaydet(veri)
        except Exception:
            pass
        return secilen
    return ''


def _current_machine_fingerprint():
    parcalar = []
    try:
        mg = _machine_guid()
        if mg:
            parcalar.append(f"MGUID:{mg}")
    except Exception:
        pass
    try:
        parcalar.append(f"MAC:{uuid.getnode()}")
    except Exception:
        pass
    try:
        import socket
        host = socket.gethostname().upper().strip()
        if host:
            parcalar.append(f"HOST:{host}")
    except Exception:
        pass
    try:
        cname = os.environ.get('COMPUTERNAME', '').upper().strip()
        if cname:
            parcalar.append(f"COMPUTERNAME:{cname}")
    except Exception:
        pass
    try:
        proc = os.environ.get('PROCESSOR_IDENTIFIER', '').upper().strip()
        if proc:
            parcalar.append(f"CPU:{proc}")
    except Exception:
        pass
    ham = '|'.join([str(x).strip() for x in parcalar if str(x).strip()])
    return ham or 'ULTRAPOS-FALLBACK-CIHAZ'


def _hash_to_device_id(seed):
    try:
        seed = str(seed or '').strip() or 'ULTRAPOS-FALLBACK-CIHAZ'
        ozet = hashlib.sha256(seed.encode('utf-8')).hexdigest().upper()
        return f"ULTRA-{ozet[:6]}-{ozet[6:12]}-{ozet[12:18]}"
    except Exception:
        return 'ULTRA-000000-000000-000000'


def _eski_cihaz_id_adayi():
    try:
        mg = str(_machine_guid() or '').strip()
        if mg:
            return _hash_to_device_id(f"ULTRAPOS|MACHINEGUID|{mg}")
    except Exception:
        pass
    return _hash_to_device_id(_current_machine_fingerprint())


# ---------------------------------------------------------------------------
# Cihaz ID yönetimi
# ---------------------------------------------------------------------------

def cihaz_id_normalize(cihaz_id):
    """Cihaz ID'sini standart forma normalleştirir; tanınamazsa '' döner."""
    try:
        cihaz_id = str(cihaz_id or '').strip().upper()
        if not cihaz_id:
            return ''
        if cihaz_id.startswith('ULTRA-') and len(cihaz_id) >= 24:
            return cihaz_id
        mac_hex = _mac_hex_duzelt(cihaz_id)
        if mac_hex:
            return f"MAC-{mac_hex}"
    except Exception:
        pass
    return ''


def cihaz_id_aliaslar():
    """Bu makinenin tüm olası cihaz ID takma adlarını listeler."""
    aliaslar = []
    try:
        mevcut_mac = birincil_mac_hex()
        if mevcut_mac:
            aliaslar.append(_mac_gorunur_format(mevcut_mac))
            aliaslar.append(f"MAC-{mevcut_mac}")
    except Exception:
        pass
    try:
        eski = _eski_cihaz_id_adayi()
        if eski:
            aliaslar.append(eski)
    except Exception:
        pass
    try:
        veri = durum_yukle()
        for alan in ('kalici_cihaz_id', 'son_lisans_cihaz_id', 'demo_cihaz_id', 'kalici_mac_adresi'):
            raw = str((veri or {}).get(alan, '') or '').strip()
            if raw:
                aliaslar.append(raw)
                norm = cihaz_id_normalize(raw)
                if norm:
                    aliaslar.append(norm)
    except Exception:
        pass
    temiz = []
    for item in aliaslar:
        s = str(item or '').strip()
        if s and s.upper() not in [x.upper() for x in temiz]:
            temiz.append(s)
    return temiz


def cihaz_id_uret():
    """Bu makine için kalıcı cihaz ID'sini üretir veya döner."""
    mac_hex = birincil_mac_hex()
    if mac_hex:
        return _mac_gorunur_format(mac_hex)
    return _eski_cihaz_id_adayi()


def cihaz_eslesir(kayitli_cihaz, aktif_cihaz=None):
    """
    Kayıtlı cihaz ID'sinin bu makineyle eşleşip eşleşmediğini döner.
    aktif_cihaz verilmezse o anki makineye karşı kontrol eder.
    """
    kayitli_norm = cihaz_id_normalize(kayitli_cihaz)
    if not kayitli_norm:
        return False
    adaylar = set()
    for item in cihaz_id_aliaslar():
        norm = cihaz_id_normalize(item)
        if norm:
            adaylar.add(norm)
    if aktif_cihaz:
        norm = cihaz_id_normalize(aktif_cihaz)
        if norm:
            adaylar.add(norm)
    return kayitli_norm in adaylar


# Eski adlar
_ultra_normalize_device_id = cihaz_id_normalize
_ultra_all_device_id_aliases = cihaz_id_aliaslar
_ultra_primary_mac_hex = birincil_mac_hex
_ultra_mac_gorunur_format = _mac_gorunur_format
_ultra_legacy_device_id_candidate = _eski_cihaz_id_adayi
_ultra_cihaz_eslesir = cihaz_eslesir

# ---------------------------------------------------------------------------
# Demo süresi
# ---------------------------------------------------------------------------

def demo_durumu_getir(guncelle=True):
    """
    Demo başlangıç tarihini döner; cihaz değişmişse sıfırlar.

    Returns:
        dict: cihaz_id, demo_baslangic, demo_sifirlandi
    """
    bugun = tarih_bugun().strftime('%Y-%m-%d')
    aktif_cihaz_id = cihaz_id_uret()
    veri = durum_yukle()

    kayitli_cihaz = str(veri.get('demo_cihaz_id', '') or '').strip().upper()
    demo_baslangic = str(veri.get('demo_baslangic', '') or '').strip()

    demo_sifirlandi = False
    if not cihaz_eslesir(kayitli_cihaz, aktif_cihaz_id) or not demo_baslangic:
        demo_baslangic = bugun
        veri['demo_cihaz_id'] = aktif_cihaz_id
        veri['demo_baslangic'] = demo_baslangic
        demo_sifirlandi = True
        if guncelle:
            durum_kaydet(veri)
    else:
        try:
            tarih_parse(demo_baslangic)
        except Exception:
            demo_baslangic = bugun
            veri['demo_cihaz_id'] = aktif_cihaz_id
            veri['demo_baslangic'] = demo_baslangic
            demo_sifirlandi = True
            if guncelle:
                durum_kaydet(veri)

    return {
        'cihaz_id': aktif_cihaz_id,
        'demo_baslangic': demo_baslangic,
        'demo_sifirlandi': demo_sifirlandi,
    }


def demo_gun_sayisi(demo_baslangic=None):
    """Demo başlangıcından bu yana geçen gün sayısını döner."""
    if demo_baslangic is None:
        demo_baslangic = demo_durumu_getir().get('demo_baslangic', '')
    try:
        baslangic = tarih_parse(demo_baslangic)
        return (tarih_bugun() - baslangic).days
    except Exception:
        return 0


def demo_suresi_doldu_mu(demo_baslangic=None):
    """Demo süresinin dolup dolmadığını döner."""
    return demo_gun_sayisi(demo_baslangic) > DENEME_SURESI_GUN


# Eski ad
_ultra_demo_durumu_getir_ve_gerekirse_sifirla = demo_durumu_getir


# ---------------------------------------------------------------------------
# Veri normalleştirme
# ---------------------------------------------------------------------------

def norm_lisans6(veri):
    """
    Lisans bilgisi tuple'ını 6 elemanlı forma normalleştirir:
    (lisans_kodu, lisans_bitis, lisans_ciha_id, lisans_aktif, demo_baslangic, lisans_baslangic)
    """
    try:
        if not veri:
            return ('', '', '', 0, '', '')
        if len(veri) == 5:
            return (veri[0], veri[1], veri[2], veri[3], veri[4], '')
        if len(veri) >= 6:
            return (veri[0], veri[1], veri[2], veri[3], veri[4], veri[5])
    except Exception:
        pass
    return ('', '', '', 0, '', '')


_ultra_norm_lisans6 = norm_lisans6
