"""
MarketApp — ana uygulama penceresi (QMainWindow).
"""
from datetime import datetime

try:
    from PyQt6.QtCore import Qt, QTimer
    from PyQt6.QtGui import QIcon, QKeySequence
    from PyQt6.QtWidgets import (
        QMainWindow,
        QWidget,
        QVBoxLayout,
        QHBoxLayout,
        QLabel,
        QPushButton,
        QStackedWidget,
        QDialog,
        QMessageBox,
        QApplication,
    )
    try:
        from PyQt6.QtGui import QShortcut
    except ImportError:
        from PyQt6.QtWidgets import QShortcut
    _PYQT6_YUKLU = True
except ImportError:
    _PYQT6_YUKLU = False
    Qt = QTimer = None
    QIcon = QKeySequence = QShortcut = None
    QMainWindow = QWidget = QVBoxLayout = QHBoxLayout = object
    QLabel = QPushButton = QStackedWidget = QDialog = QMessageBox = QApplication = object

try:
    from ultrapos.db.database import Veritabani
except Exception:
    Veritabani = None

try:
    from ultrapos.screens.login import LisansDialog, GirisDialog, IletisimEkrani
except Exception:
    LisansDialog = GirisDialog = IletisimEkrani = None

try:
    from ultrapos.screens.satis import SatisEkrani
except Exception:
    SatisEkrani = None

try:
    from ultrapos.screens.urun import UrunEkrani
except Exception:
    UrunEkrani = None

try:
    from ultrapos.screens.rapor import RaporEkrani
except Exception:
    RaporEkrani = None

try:
    from ultrapos.screens.kasa import KasaOturumlariDialog, KasaEkrani
except Exception:
    KasaOturumlariDialog = KasaEkrani = None

try:
    from ultrapos.screens.barkod import BarkodEkrani
except Exception:
    BarkodEkrani = None

try:
    from ultrapos.screens.ayar import AyarEkrani
except Exception:
    AyarEkrani = None

try:
    from ultrapos.screens.cari import CariEkrani
except Exception:
    CariEkrani = None

try:
    from ultrapos.core.auth import sifre_dogrula
except Exception:
    def sifre_dogrula(plain, hashed):
        return plain == hashed


def _app_icon_path() -> str:
    """Uygulama ikon yolunu çalışma zamanında bulur."""
    import sys
    for mod_name in ('ULTRAPOSv90', '__main__'):
        mod = sys.modules.get(mod_name)
        if mod and hasattr(mod, 'icon_path'):
            p = getattr(mod, 'icon_path', '')
            if p:
                return str(p)
    return ''


class MarketApp(QMainWindow):
    def __init__(self, aktif_kullanici='', oturum_token=''):
        super().__init__()
        self.db = Veritabani()
        self.aktif_kullanici = aktif_kullanici
        self.oturum_token = str(oturum_token or '')
        self.setWindowIcon(QIcon(_app_icon_path()))
        self.lisans_baslik_guncelle()
        self.setMinimumSize(1100, 720)
        self.showFullScreen()

        merkez = QWidget()
        self.setCentralWidget(merkez)
        ana = QVBoxLayout(merkez)
        nav = QHBoxLayout()
        self.stack = QStackedWidget()

        self.satis_ekrani = SatisEkrani(self.db)
        self.cari_ekrani = CariEkrani(self.db)
        self.urun_ekrani = UrunEkrani(self.db, self.satis_ekrani)
        self.rapor_ekrani = RaporEkrani(self.db)
        self.kasa_ekrani = KasaEkrani(self.db)
        self.barkod_ekrani = BarkodEkrani(self.db)
        self.ayar_ekrani = AyarEkrani(self.db)

        self.satis_ekrani.satis_sonrasi_guncelle = self.anlik_ekran_guncelle

        self.stack.addWidget(self.satis_ekrani)
        self.stack.addWidget(self.cari_ekrani)
        self.stack.addWidget(self.urun_ekrani)
        self.stack.addWidget(self.rapor_ekrani)
        self.stack.addWidget(self.kasa_ekrani)
        self.stack.addWidget(self.barkod_ekrani)
        self.stack.addWidget(self.ayar_ekrani)
        self.stack.addWidget(IletisimEkrani())

        for t, i in [
            ('🛒 SATIŞ', 0),
            ('👤 CARİ - VERESİYE', 1),
            ('📦 ÜRÜNLER', 2),
            ('📊 RAPORLAR', 3),
            ('💰 KASA', 4),
            ('🏷️ BARKOD-ETİKET', 5),
            ('⚙️ AYARLAR', 6),
            ('📞 DESTEK', 7),
        ]:
            btn = QPushButton(t)
            btn.setFixedHeight(50)
            btn.setStyleSheet('background:#34495e;color:white;font-weight:bold;border:none;border-radius:0px;padding:8px 12px;')
            btn.clicked.connect(lambda ch, x=i: self.stack.setCurrentIndex(x))
            nav.addWidget(btn)

        btn_indir = QPushButton('🗕')
        btn_indir.setToolTip('Görev çubuğuna küçült')
        btn_indir.setFixedSize(56, 50)
        btn_indir.setStyleSheet('background:#7f8c8d;color:white;font-size:24px;font-weight:bold;border:none;border-radius:0px;padding:4px;')
        btn_indir.clicked.connect(self.showMinimized)
        nav.addWidget(btn_indir)

        btn_cikis = QPushButton('⏻ ÇIKIŞ')
        btn_cikis.setFixedHeight(50)
        btn_cikis.setStyleSheet('background:#c0392b;color:white;font-weight:bold;border:none;border-radius:0px;padding:8px 12px;')
        btn_cikis.clicked.connect(self.programdan_cikis)
        nav.addWidget(btn_cikis)

        self.stack.currentChanged.connect(self.ekran_degisti)
        self.sc_kullanici_degistir = QShortcut(QKeySequence('F9'), self)
        self.sc_kullanici_degistir.activated.connect(self.kullanici_degistir)

        alt_bilgi = QHBoxLayout()
        self.lbl_tarih_saat = QLabel('')
        self.lbl_tarih_saat.setStyleSheet('font-weight:bold;color:#2c3e50;padding:4px;')
        self.lbl_aktif_kullanici = QLabel(f'Aktif Kullanıcı: {self.aktif_kullanici or "-"}   |   F9: Kullanıcı Değiştir')
        self.lbl_aktif_kullanici.setStyleSheet('font-weight:bold;color:#2c3e50;padding:4px;')
        alt_bilgi.addWidget(self.lbl_tarih_saat)
        alt_bilgi.addStretch(1)
        alt_bilgi.addWidget(self.lbl_aktif_kullanici)

        self.timer_bilgi = QTimer(self)
        self.timer_bilgi.timeout.connect(self.tarih_saat_guncelle)
        self.timer_bilgi.start(1000)
        self.tarih_saat_guncelle()

        self.timer_kullanici_oturum = QTimer(self)
        self.timer_kullanici_oturum.timeout.connect(self.kullanici_oturumunu_tazele)
        self.timer_kullanici_oturum.start(15000)
        self.kullanici_oturumunu_tazele()

        ana.addLayout(nav)
        ana.addLayout(alt_bilgi)
        ana.addWidget(self.stack)

    def kullanici_oturumunu_tazele(self):
        try:
            if not str(self.aktif_kullanici or '').strip() or not str(getattr(self, 'oturum_token', '') or '').strip():
                return
            self.db.kullanici_oturumu_guncelle(self.aktif_kullanici, self.oturum_token)
        except Exception:
            pass

    def aktif_kullanici_oturumunu_kapat(self):
        try:
            if not str(self.aktif_kullanici or '').strip():
                return
            self.db.kullanici_oturumu_kapat(self.aktif_kullanici, getattr(self, 'oturum_token', ''))
        except Exception:
            pass

    def veritabani_degisikliklerini_yenile(self):
        try:
            try:
                if hasattr(self.satis_ekrani, 'hizli_yukle'):
                    self.satis_ekrani.hizli_yukle()
            except Exception:
                pass
            try:
                if hasattr(self.satis_ekrani, 'kasa_durumunu_yukle'):
                    self.satis_ekrani.kasa_durumunu_yukle()
            except Exception:
                pass
            try:
                if hasattr(self.cari_ekrani, 'listele'):
                    self.cari_ekrani.listele()
            except Exception:
                pass
            try:
                if hasattr(self.urun_ekrani, 'listele'):
                    self.urun_ekrani.listele()
            except Exception:
                pass
            try:
                if hasattr(self.rapor_ekrani, 'kullanicilari_yukle'):
                    self.rapor_ekrani.kullanicilari_yukle()
                if hasattr(self.rapor_ekrani, 'listele'):
                    self.rapor_ekrani.listele()
            except Exception:
                pass
            try:
                if hasattr(self.kasa_ekrani, 'listele'):
                    self.kasa_ekrani.listele()
            except Exception:
                pass
            try:
                if hasattr(self.barkod_ekrani, 'listele'):
                    self.barkod_ekrani.listele()
            except Exception:
                pass
            try:
                if hasattr(self.ayar_ekrani, 'yukle'):
                    self.ayar_ekrani.yukle()
                if hasattr(self.ayar_ekrani, 'kullanicilari_listele'):
                    self.ayar_ekrani.kullanicilari_listele()
            except Exception:
                pass
        except Exception:
            pass

    def lisans_baslik_guncelle(self):
        try:
            durum = self.db.lisans_durumu_hesapla()
            if durum.get('durum') == 'lisansli':
                self.setWindowTitle(f"ULTRAPOS2026 | Lisanslı | Bitiş: {durum.get('bitis','')}")
            elif durum.get('durum') == 'demo':
                self.setWindowTitle(f"ULTRAPOS2026 | Demo | Kalan: {durum.get('kalan_gun',0)} gün")
            else:
                self.setWindowTitle('ULTRAPOS2026 | Lisans Gerekli')
        except Exception:
            self.setWindowTitle('ULTRAPOS2026')

    def tarih_saat_guncelle(self):
        try:
            self.lbl_tarih_saat.setText(datetime.now().strftime('Tarih/Saat: %d.%m.%Y  %H:%M:%S'))
        except Exception:
            pass

    def anlik_ekran_guncelle(self):
        try:
            self.cari_ekrani.yenile()
        except Exception:
            pass
        try:
            self.rapor_ekrani.kullanicilari_yukle()
            self.rapor_ekrani.listele()
        except Exception:
            pass
        try:
            self.kasa_ekrani.listele()
            self.satis_ekrani.kasa_durumunu_yukle()
        except Exception:
            pass
        try:
            if hasattr(self.urun_ekrani, 'listele'):
                self.urun_ekrani.listele()
        except Exception:
            pass
        try:
            if hasattr(self.barkod_ekrani, 'listele'):
                self.barkod_ekrani.listele()
        except Exception:
            pass

    def ekran_degisti(self, index):
        if index == 1:
            self.cari_ekrani.yenile()
        elif index == 3:
            self.rapor_ekrani.kullanicilari_yukle()
            self.rapor_ekrani.listele()
        elif index == 4:
            self.kasa_ekrani.listele()
        elif index == 5:
            self.barkod_ekrani.listele()

    def kullanici_degistir(self):
        db = Veritabani()
        giris = GirisDialog(db)
        sonuc = giris.exec()
        if sonuc == QDialog.DialogCode.Accepted:
            eski_kullanici = str(getattr(self, 'aktif_kullanici', '') or '')
            eski_token = str(getattr(self, 'oturum_token', '') or '')
            try:
                _kadi = giris.inp_kullanici.currentText().strip()
                _sifre = giris.inp_sifre.text().strip()
                db.cursor.execute("SELECT kullanici_adi, sifre FROM kullanicilar WHERE kullanici_adi=?", (_kadi,))
                _row = db.cursor.fetchone()
                r = _row if (_row and sifre_dogrula(_sifre, _row[1])) else None
                if r:
                    self.aktif_kullanici = r[0]
                    self.oturum_token = str(getattr(giris, 'oturum_token', '') or '')
                    if eski_kullanici and eski_token and (eski_kullanici != self.aktif_kullanici or eski_token != self.oturum_token):
                        try:
                            self.db.kullanici_oturumu_kapat(eski_kullanici, eski_token)
                        except Exception:
                            pass
                    self.lbl_aktif_kullanici.setText(f'Aktif Kullanıcı: {self.aktif_kullanici or "-"}   |   F9: Kullanıcı Değiştir')
                    self.kullanici_oturumunu_tazele()
                    self.veritabani_degisikliklerini_yenile()
            except Exception:
                pass
        elif getattr(giris, 'cikis_programi', False):
            try:
                db.conn.close()
            except Exception:
                pass
            self.close()
            return
        try:
            db.conn.close()
        except Exception:
            pass

    def programdan_cikis(self):
        if QMessageBox.question(self, 'Çıkış', 'Programdan çıkmak istiyor musunuz?') == QMessageBox.StandardButton.Yes:
            self.close()

    def closeEvent(self, event):
        try:
            self.aktif_kullanici_oturumunu_kapat()
        except Exception:
            pass
        try:
            self.db.conn.close()
        except Exception:
            pass
        event.accept()
