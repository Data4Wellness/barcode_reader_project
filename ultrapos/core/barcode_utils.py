"""
Barkod yardımcı fonksiyonlar.
EAN-13 hesaplama ve doğrulama (veritabanı bağımlılığı yok).
DB gerektiren fonksiyonlar (ultra_next_ean13, terazi_barkod_coz) Phase 2'de eklenir.
"""
try:
    from reportlab.graphics.barcode import eanbc as _eanbc
except ImportError:
    _eanbc = None  # reportlab isteğe bağlı — sadece barkod baskısında gereklidir


def _ean13_kontrol_hane_hesapla(govde12: str) -> str:
    """12 haneli EAN-13 gövdesinden kontrol hanesini hesaplar."""
    toplam = sum(
        int(d) * (3 if i % 2 else 1)
        for i, d in enumerate(govde12)
    )
    return str((10 - (toplam % 10)) % 10)


def _ultra_ean13_bilgisi_hesapla(barkod_degeri, strict: bool = False) -> dict:
    """
    EAN-13 barkod bilgilerini hesaplar, kontrol hanesini düzeltir.

    Args:
        barkod_degeri: 12 veya 13 haneli barkod
        strict: True ise yanlış kontrol hanesi ValueError fırlatır

    Returns:
        dict: raw, body, full, widget, corrected anahtarlarını içerir
        widget, reportlab kurulu değilse None döner.
    """
    sade = ''.join(ch for ch in str(barkod_degeri or '') if ch.isdigit())
    if len(sade) not in (12, 13):
        raise ValueError('EAN13 için barkod 12 veya 13 haneli olmalı.')
    govde = sade[:12]
    kontrol = _ean13_kontrol_hane_hesapla(govde)
    tam = govde + kontrol
    duzeltildi = (len(sade) == 13 and sade != tam)
    if strict and duzeltildi:
        raise ValueError(f'EAN13 kontrol hanesi hatalı. Girilen: {sade} | Doğru: {tam}')
    widget = None
    if _eanbc is not None:
        try:
            widget = _eanbc.Ean13BarcodeWidget(govde)
        except Exception:
            pass
    return {
        'raw': sade,
        'body': govde,
        'full': tam,
        'widget': widget,
        'corrected': duzeltildi,
    }


def terazi_barkod_coz_basit(barkod) -> tuple:
    """
    Sabit ön ekleri (20-23, 27-29) kullanarak terazi barkodan ürün kodu ve ağırlığı çözer.
    Ayarlanabilir ön ek desteği için ultrapos.db.database üzerinden
    terazi_barkod_coz() kullanın.
    """
    barkod = str(barkod).strip()
    if len(barkod) == 13 and barkod[:2] in ('20', '21', '22', '23', '27', '28', '29'):
        urun_kod = barkod[2:7]
        agirlik = int(barkod[7:12]) / 1000.0
        return urun_kod, agirlik
    return None, None
