"""
Kimlik doğrulama, oturum yönetimi ve lisans anahtar yardımcıları.
Veritabanı bağımlılığı yoktur.
"""
import hashlib
import hmac
import os
import socket
import time
import uuid


def cihaz_id_uret() -> str:
    """Hostname + MAC adresinden tekil cihaz kimliği üretir."""
    try:
        mac = f"{uuid.getnode():012X}"
    except Exception:
        mac = '000000000000'
    try:
        host = socket.gethostname().upper()
    except Exception:
        host = 'BILGISAYAR'
    ham = f"{host}-{mac}"
    ozet = hashlib.sha256(ham.encode('utf-8')).hexdigest().upper()
    return f"ULTRA-{ozet[:6]}-{ozet[6:12]}-{ozet[12:18]}"


def bilgisayar_kodu_uret_v2() -> str:
    try:
        return cihaz_id_uret()
    except Exception:
        return ''


def ultra_oturum_terminal_adi() -> str:
    try:
        return str(socket.gethostname() or 'BILGISAYAR').strip().upper() or 'BILGISAYAR'
    except Exception:
        return 'BILGISAYAR'


def ultra_oturum_terminal_id() -> str:
    try:
        ham = f"{ultra_oturum_terminal_adi()}|{uuid.getnode():012X}"
        return hashlib.sha1(ham.encode('utf-8')).hexdigest().upper()[:24]
    except Exception:
        try:
            return hashlib.sha1(
                ultra_oturum_terminal_adi().encode('utf-8')
            ).hexdigest().upper()[:24]
        except Exception:
            return 'TERM-' + str(int(time.time()))


def ultra_oturum_token_uret(kullanici_adi: str = '') -> str:
    try:
        ham = f"{kullanici_adi}|{ultra_oturum_terminal_id()}|{time.time_ns()}|{os.getpid()}"
        return hashlib.sha256(ham.encode('utf-8')).hexdigest().upper()[:32]
    except Exception:
        return uuid.uuid4().hex.upper()


def lisans_kodu_uret(cihaz_id: str, bitis_tarihi: str) -> str:
    """Cihaz ID ve bitiş tarihinden lisans kodu üretir."""
    from ultrapos.config import LISANS_GIZLI_ANAHTAR
    cihaz_id = str(cihaz_id).strip().upper()
    bitis_tarihi = str(bitis_tarihi).strip()
    veri = f"{cihaz_id}|{bitis_tarihi}|{LISANS_GIZLI_ANAHTAR}"
    ozet = hashlib.sha256(veri.encode('utf-8')).hexdigest().upper()
    return f"ULTRAPOS-{bitis_tarihi.replace('-', '')}-{ozet[:12]}"


def lisans_kodu_gecerli_mi(cihaz_id: str, bitis_tarihi: str, lisans_kodu: str) -> bool:
    try:
        beklenen = lisans_kodu_uret(cihaz_id, bitis_tarihi)
        return str(lisans_kodu).strip().upper() == beklenen.upper()
    except Exception:
        return False


# ─── Şifre hashleme (Phase 4'te aktif olacak) ──────────────────────────────

def hash_sifre(plaintext: str) -> str:
    """SHA-256 ile şifre hashler. Gökkuşağı tablosuna karşı uygulama tuzu kullanır."""
    salt = 'ULTRAPOS_PW_'
    return hashlib.sha256((salt + str(plaintext)).encode('utf-8')).hexdigest()


def sifre_dogrula(plaintext: str, stored_hash: str) -> bool:
    """Zamanlama saldırısına karşı sabit zamanlı karşılaştırma yapar."""
    return hmac.compare_digest(hash_sifre(plaintext), str(stored_hash))
