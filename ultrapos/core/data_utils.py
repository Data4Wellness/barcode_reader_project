"""
Saf veri dönüştürme yardımcı fonksiyonlar.
Qt veya veritabanı bağımlılığı yoktur.
"""
import re
from datetime import datetime, date


def sayi_temizle(metin) -> float:
    if metin is None:
        return 0.0
    metin = str(metin).strip()
    if not metin or metin.lower() == 'nan':
        return 0.0
    metin = metin.replace('₺', '').replace('TL', '').replace('tl', '').replace(' ', '')
    if ',' in metin and '.' in metin:
        if metin.rfind(',') > metin.rfind('.'):
            metin = metin.replace('.', '').replace(',', '.')
        else:
            metin = metin.replace(',', '')
    else:
        metin = metin.replace(',', '.')
    try:
        return float(metin)
    except Exception:
        return 0.0


def tamsayi_temizle(metin) -> int:
    return int(round(sayi_temizle(metin)))


def normalize_header(text) -> str:
    s = str(text).strip().lower()
    repl = str.maketrans({'ı': 'i', 'İ': 'i', 'ş': 's', 'ğ': 'g', 'ü': 'u', 'ö': 'o', 'ç': 'c'})
    s = s.translate(repl)
    return re.sub(r'[^a-z0-9]+', '', s)


def tarih_bugun() -> date:
    return date.today()


def tarih_parse(tarih_metin) -> date:
    return datetime.strptime(str(tarih_metin).strip(), '%Y-%m-%d').date()


def _safe_float_text(v) -> float:
    try:
        s = str(v).strip().replace("TL", "").replace("tl", "").replace(",", ".")
        if not s:
            return 0.0
        return float(s)
    except Exception:
        return 0.0


def _ultra_bugun_str() -> str:
    try:
        return tarih_bugun().strftime('%Y-%m-%d')
    except Exception:
        return date.today().strftime('%Y-%m-%d')


def _ultra_guvenli_widget_text(widget, default='') -> str:
    """Qt widget'ından güvenli şekilde metin okur."""
    try:
        if widget is None:
            return default
        return str(widget.text()).strip()
    except RuntimeError:
        return default
    except Exception:
        try:
            return str(widget.text()).strip()
        except Exception:
            return default
