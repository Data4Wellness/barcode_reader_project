"""
ULTRAPOS entry point.

Run with:  python main.py
Build with: pyinstaller ultrapos.spec
"""
import sys
import socket

try:
    from PyQt6.QtWidgets import QApplication, QMessageBox, QDialog
    from PyQt6.QtGui import QIcon
except ImportError as e:
    print(f"PyQt6 yüklü değil: {e}")
    sys.exit(1)

from ultrapos.config import ICON_DATA
from ultrapos.db.database import Veritabani
from ultrapos.screens.login import LisansDialog, GirisDialog
from ultrapos.screens.market_app import MarketApp
from ultrapos.ui.image_utils import _ultra_embedded_icon_hazirla


def main():
    app = QApplication(sys.argv)

    # Single-instance guard
    _lock_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        _lock_sock.bind(('127.0.0.1', 48765))
    except OSError:
        QMessageBox.warning(None, 'Uyarı', 'Program zaten çalışıyor.')
        sys.exit()

    icon_path = _ultra_embedded_icon_hazirla(ICON_DATA)
    app.setWindowIcon(QIcon(icon_path))
    app.setStyle('Fusion')

    # Expose icon_path so _app_icon_path() helpers in dialogs can find it
    sys.modules[__name__].icon_path = icon_path  # type: ignore[attr-defined]

    db = Veritabani()
    try:
        lisans_durumu = db.lisans_durumu_hesapla()
        if lisans_durumu.get('durum') == 'kilitli_pasif':
            QMessageBox.critical(None, 'Lisans Pasif', lisans_durumu.get('mesaj') or 'Lisans iptal edildi. Program kilitli.')
            db.conn.close()
            sys.exit()

        if lisans_durumu.get('durum') == 'lisansli':
            lisans_onay = True
        else:
            lisans = LisansDialog(db)
            lisans_onay = (lisans.exec() == QDialog.DialogCode.Accepted)

        if not lisans_onay:
            db.conn.close()
            sys.exit()

        giris = GirisDialog(db)
        if giris.exec() != QDialog.DialogCode.Accepted:
            db.conn.close()
            sys.exit()

        aktif_kullanici = giris.inp_kullanici.currentText().strip()
        oturum_token = str(getattr(giris, 'oturum_token', '') or '')
        db.conn.close()

        window = MarketApp(aktif_kullanici, oturum_token)
        window.show()
        sys.exit(app.exec())

    except SystemExit:
        raise
    except Exception as e:
        try:
            QMessageBox.critical(None, 'Başlatma Hatası', str(e))
        except Exception:
            pass
        try:
            db.conn.close()
        except Exception:
            pass
        sys.exit(1)


if __name__ == '__main__':
    main()
