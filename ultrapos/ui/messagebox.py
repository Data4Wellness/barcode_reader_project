"""
UltraPOS UI mesaj kutusu yardımcıları.

PyQt6 bağımlılığı: bu modül çalışma zamanında PyQt6 gerektirir
(içe aktarma sırasında değil).
"""

import logging
import traceback

_logger = logging.getLogger(__name__)


def mesaj_parent_stabil(widget=None):
    """
    Mesaj kutusu için güvenilir bir parent widget döner.

    widget görünür ise onu döner; değilse aktif pencereyi döner.
    Hiçbiri yoksa None döner.
    """
    try:
        if widget is not None and hasattr(widget, 'isVisible') and widget.isVisible():
            return widget
    except Exception:
        pass
    try:
        from PyQt6.QtWidgets import QApplication
        w = QApplication.activeWindow()
        if w is not None:
            return w
    except Exception:
        pass
    return None


# Geriye dönük uyumluluk için eski ad
_ultra_mesaj_parent_stabil = mesaj_parent_stabil


def hata_goster(parent, baslik, exc):
    """
    İstisna detayını QMessageBox.critical ile gösterir.
    QApplication yoksa konsola yazar.
    """
    try:
        detay = ''.join(traceback.format_exception_only(type(exc), exc)).strip()
    except Exception:
        detay = str(exc)
    try:
        from PyQt6.QtWidgets import QMessageBox
        QMessageBox.critical(parent, baslik, f'{baslik} sırasında hata oluştu.\n\n{detay}')
    except Exception:
        _logger.error("%s: %s", baslik, detay)
        print(baslik, detay)


# Geriye dönük uyumluluk için eski ad
_ultra_toplu_hata_goster = hata_goster


def bilgi_goster(parent, baslik, mesaj):
    """QMessageBox.information sarmalayıcı."""
    try:
        from PyQt6.QtWidgets import QMessageBox
        QMessageBox.information(parent, baslik, mesaj)
    except Exception:
        _logger.info("%s: %s", baslik, mesaj)


def uyari_goster(parent, baslik, mesaj):
    """QMessageBox.warning sarmalayıcı."""
    try:
        from PyQt6.QtWidgets import QMessageBox
        QMessageBox.warning(parent, baslik, mesaj)
    except Exception:
        _logger.warning("%s: %s", baslik, mesaj)


def soru_sor(parent, baslik, mesaj, varsayilan_evet=False):
    """
    QMessageBox.question ile Evet/Hayır sorar.
    True=Evet, False=Hayır döner.
    """
    try:
        from PyQt6.QtWidgets import QMessageBox
        butonlar = QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        varsayilan = (QMessageBox.StandardButton.Yes if varsayilan_evet
                      else QMessageBox.StandardButton.No)
        cevap = QMessageBox.question(parent, baslik, mesaj, butonlar, varsayilan)
        return cevap == QMessageBox.StandardButton.Yes
    except Exception:
        return varsayilan_evet
