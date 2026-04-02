"""
Giriş ekranı ve lisans diyalogları.

LisansDialog   — lisans aktivasyon ekranı
GirisDialog    — kullanıcı giriş ekranı (tam ekran)
IletisimEkrani — teknik destek iletişim bilgisi sekmesi
"""

import os
from datetime import datetime

try:
    from PyQt6.QtCore import Qt, QTimer
    from PyQt6.QtGui import QIcon, QPixmap
    from PyQt6.QtWidgets import (
        QApplication,
        QComboBox,
        QDialog,
        QFormLayout,
        QFrame,
        QGridLayout,
        QHBoxLayout,
        QLabel,
        QLineEdit,
        QMessageBox,
        QPushButton,
        QSizePolicy,
        QTextEdit,
        QVBoxLayout,
        QWidget,
    )
    _PYQT6_YUKLU = True
except ImportError:
    _PYQT6_YUKLU = False
    Qt = QTimer = QIcon = QPixmap = None
    QApplication = QComboBox = QDialog = QFormLayout = QFrame = object
    QGridLayout = QHBoxLayout = QLabel = QLineEdit = QMessageBox = object
    QPushButton = QSizePolicy = QTextEdit = QVBoxLayout = QWidget = object


def _app_icon_path() -> str:
    """Uygulama ikon yolunu çalışma zamanında bulur (ULTRAPOSv90 modülünden)."""
    import sys
    for mod_name in ('ULTRAPOSv90', '__main__'):
        mod = sys.modules.get(mod_name)
        if mod and hasattr(mod, 'icon_path'):
            p = getattr(mod, 'icon_path', '')
            if p:
                return str(p)
    return ''


class LisansDialog(QDialog):
    def __init__(self, db):
        super().__init__()
        self.db = db
        self.setWindowTitle('ULTRAPOS Lisans')
        self.setWindowIcon(QIcon(_app_icon_path()))
        self.setModal(True)
        self.resize(720, 520)
        self.setStyleSheet("""
            QDialog{background:#f2f4f7;}
            QFrame#panel{background:white;border:1px solid #d0d7de;border-radius:2px;}
            QLabel#baslik{font-size:24px;font-weight:bold;color:#2c3e50;}
            QLabel#durum{font-size:14px;color:#34495e;padding:6px;background:#ecf0f1;border-radius:6px;}
            QLineEdit,QTextEdit{font-size:15px;padding:8px;border:1px solid #c7ced6;background:white;color:#2c3e50;}
            QPushButton{font-size:15px;font-weight:bold;padding:10px 12px;border:none;border-radius:8px;}
        """)
        self.kontrol_sonucu = False
        ana = QVBoxLayout(self)
        panel = QFrame()
        panel.setObjectName('panel')
        lay = QVBoxLayout(panel)
        lay.setContentsMargins(20, 20, 20, 20)
        lay.setSpacing(12)
        baslik = QLabel('ULTRAPOS Lisans Aktivasyonu')
        baslik.setObjectName('baslik')
        self.lbl_durum = QLabel('')
        self.lbl_durum.setObjectName('durum')
        self.inp_cihaz = QLineEdit()
        self.inp_cihaz.setReadOnly(True)
        self.btn_cihaz_kopyala = QPushButton('Cihaz ID Kopyala')
        self.btn_cihaz_kopyala.setStyleSheet('background:#2980b9;color:white;')
        cihaz_satir = QHBoxLayout()
        cihaz_satir.addWidget(self.inp_cihaz, 1)
        cihaz_satir.addWidget(self.btn_cihaz_kopyala)
        self.inp_bitis = QLineEdit()
        self.inp_bitis.setPlaceholderText('Bitiş tarihi örnek: 2026-12-31')
        self.inp_kod = QTextEdit()
        self.inp_kod.setPlaceholderText('Lisans kodunu buraya yapıştırın')
        self.inp_kod.setFixedHeight(90)
        form = QFormLayout()
        form.addRow('Cihaz ID:', cihaz_satir)
        form.addRow('Lisans Bitiş Tarihi:', self.inp_bitis)
        form.addRow('Lisans Kodu:', self.inp_kod)
        bilgi = QLabel(
            'Müşteri bu ekrandaki cihaz ID bilgisini size gönderir.\n'
            'Siz lisans üretip bitiş tarihi ve lisans kodunu girersiniz.\n'
            'Demo süresi dolduğunda programa giriş için aktivasyon gerekir.'
        )
        bilgi.setWordWrap(True)
        destek = QLabel('''<div style="text-align:center; line-height:1.5;">
            <div style="font-size:18px; font-weight:800; color:#b03a2e;">İletişim için mutlaka arayın</div>
            <div style="font-size:22px; font-weight:900; color:#0b5ed7;">📞 0507 597 92 54</div>
            <div style="margin-top:6px;">
                <span style="display:inline-block; background:#25D366; color:white; padding:6px 12px; border-radius:2px; font-weight:700;">WhatsApp</span>
                <span style="display:inline-block; background:#0d6efd; color:white; padding:6px 12px; border-radius:2px; font-weight:700; margin-left:8px;">Ara</span>
            </div>
        </div>''')
        destek.setTextFormat(Qt.TextFormat.RichText)
        destek.setStyleSheet(
            'font-size:16px;font-weight:bold;padding:10px;'
            'background:#fff3cd;border:2px solid #f1c40f;border-radius:2px;'
        )
        destek.setAlignment(Qt.AlignmentFlag.AlignCenter)
        btn_lay = QHBoxLayout()
        self.btn_demo = QPushButton('Demo ile Devam Et')
        self.btn_demo.setStyleSheet('background:#95a5a6;color:white;')
        self.btn_aktiflestir = QPushButton('Lisansı Aktifleştir')
        self.btn_aktiflestir.setStyleSheet('background:#27ae60;color:white;')
        self.btn_kapat = QPushButton('Kapat')
        self.btn_kapat.setStyleSheet('background:#c0392b;color:white;')
        btn_lay.addWidget(self.btn_demo)
        btn_lay.addWidget(self.btn_aktiflestir)
        btn_lay.addWidget(self.btn_kapat)
        lay.addWidget(baslik)
        lay.addWidget(self.lbl_durum)
        lay.addLayout(form)
        lay.addWidget(bilgi)
        lay.addWidget(destek)
        lay.addLayout(btn_lay)
        ana.addWidget(panel)
        self.btn_cihaz_kopyala.clicked.connect(self.cihaz_id_kopyala)
        self.btn_demo.clicked.connect(self.demo_ile_devam_et)
        self.btn_aktiflestir.clicked.connect(self.aktiflestir)
        self.btn_kapat.clicked.connect(self.reject)
        self.durum_yaz()

    def durum_yaz(self):
        durum = self.db.lisans_durumu_hesapla()
        self.inp_cihaz.setText(durum.get('cihaz_id', ''))
        if durum['durum'] == 'lisansli':
            self.lbl_durum.setText(
                f"Durum: Lisans aktif | Bitiş: {durum.get('bitis','')} | Kalan gün: {durum.get('kalan_gun',0)}"
            )
            self.btn_demo.setText('Programa Gir')
        elif durum['durum'] == 'demo':
            self.lbl_durum.setText(f"Durum: Demo kullanım | Kalan gün: {durum.get('kalan_gun',0)}")
            self.btn_demo.setText('Demo ile Devam Et')
        else:
            self.lbl_durum.setText('Durum: Demo süresi doldu. Lisans zorunlu.')
            self.btn_demo.setEnabled(True)

    def cihaz_id_kopyala(self):
        cihaz = self.inp_cihaz.text().strip()
        if not cihaz:
            QMessageBox.warning(self, 'Cihaz ID', 'Kopyalanacak cihaz ID bulunamadı.')
            return
        QApplication.clipboard().setText(cihaz)
        QMessageBox.information(self, 'Kopyalandı', 'Cihaz ID panoya kopyalandı.')

    def demo_ile_devam_et(self):
        durum = self.db.lisans_durumu_hesapla()
        if durum['durum'] in ('lisansli', 'demo'):
            self.kontrol_sonucu = True
            self.accept()
            return
        QMessageBox.warning(
            self, 'Lisans Gerekli',
            'Demo süresi dolmuş. Lisans girmeden programa devam edemezsiniz.'
        )

    def aktiflestir(self):
        bitis = self.inp_bitis.text().strip()
        kod = self.inp_kod.toPlainText().strip().upper()
        ok, mesaj = self.db.lisans_uygula_ve_kontrol_et(kod, bitis, self.inp_cihaz.text().strip())
        if ok:
            QMessageBox.information(self, 'Başarılı', mesaj)
            self.kontrol_sonucu = True
            self.accept()
        else:
            QMessageBox.warning(self, 'Lisans Hatası', mesaj)


class GirisDialog(QDialog):
    def __init__(self, db):
        super().__init__()
        self.db = db
        self.setWindowTitle('ULTRAPOS')
        self.setWindowIcon(QIcon(_app_icon_path()))
        self.setModal(True)
        self.cikis_programi = False
        self.showFullScreen()
        self.setStyleSheet("""
            QDialog { background:#eef2f7; }
            QFrame#girisKart {
                background:white;
                border:1px solid #d7dee7;
                border-radius:6px;
            }
            QLabel#anaBaslik {
                font-size:32px;
                font-weight:800;
                color:#1f2d3d;
            }
            QLabel#altBilgi {
                font-size:13px;
                color:#5f6b77;
            }
            QLabel#durumBilgi {
                font-size:13px;
                font-weight:700;
            }
            QLineEdit {
                font-size:22px;
                padding:12px 14px;
                border:1px solid #c7d1db;
                border-radius:2px;
                background:white;
                color:#1f2d3d;
                min-height:34px;
            }
            QPushButton#girisBtn {
                font-size:22px;
                font-weight:800;
                padding:12px 14px;
                background:#1f77d0;
                color:white;
                border:none;
                border-radius:2px;
                min-height:40px;
            }
            QPushButton#girisBtn:hover { background:#1667b5; }
            QPushButton#kapatBtn {
                font-size:20px;
                padding:12px 14px;
                background:#f1f5f9;
                color:#1f2d3d;
                border:1px solid #d6dde5;
                border-radius:2px;
                min-height:40px;
            }
            QPushButton#padBtn {
                font-size:22px;
                font-weight:700;
                background:#f8fafc;
                color:#1f2d3d;
                border:1px solid #d6dde5;
                border-radius:2px;
                min-height:58px;
                min-width:58px;
            }
            QPushButton#padBtn:hover { background:#e9eff6; }
        """)

        ana = QVBoxLayout(self)
        ana.setContentsMargins(30, 24, 30, 24)
        ana.addStretch(1)

        orta = QHBoxLayout()
        orta.addStretch(1)

        kart = QFrame()
        kart.setObjectName('girisKart')
        kart.setFixedSize(780, 760)

        k_lay = QVBoxLayout(kart)
        k_lay.setContentsMargins(34, 28, 34, 28)
        k_lay.setSpacing(14)

        ust_logo = QLabel()
        ust_logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        try:
            self.db.cursor.execute("SELECT logo_yolu FROM ayarlar WHERE id=1")
            sonuc = self.db.cursor.fetchone()
            if sonuc and sonuc[0] and os.path.exists(sonuc[0]):
                pix = QPixmap(sonuc[0])
                ust_logo.setPixmap(
                    pix.scaled(
                        220, 220,
                        Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation,
                    )
                )
        except Exception:
            pass
        ust_logo.setMinimumHeight(220)

        baslik = QLabel("ULTRAPOS")
        baslik.setObjectName("anaBaslik")
        baslik.setAlignment(Qt.AlignmentFlag.AlignCenter)

        versiyon = QLabel("Versiyon : v3.0")
        versiyon.setObjectName("altBilgi")
        versiyon.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop)

        try:
            lis = self.db.lisans_durumu_hesapla()
            if lis.get("durum") == "lisansli":
                kalan = int(lis.get("kalan_gun", 0) or 0)
                lisans_text = f"Lisans Durumu : Aktif ({kalan} gün)"
                lisans_color = "#1f9d55"
            else:
                lisans_text = "Lisans Durumu : Demo"
                lisans_color = "#d35400"
        except Exception:
            lisans_text = "Lisans Durumu : Demo"
            lisans_color = "#d35400"

        lisans_label = QLabel(lisans_text)
        lisans_label.setObjectName("durumBilgi")
        lisans_label.setStyleSheet(f"color:{lisans_color};")
        lisans_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.lbl_saat = QLabel()
        self.lbl_saat.setObjectName("altBilgi")
        self.lbl_saat.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop)

        def saat_guncelle():
            self.lbl_saat.setText(datetime.now().strftime("%d.%m.%Y  %H:%M:%S"))

        self.timer = QTimer(self)
        self.timer.timeout.connect(saat_guncelle)
        self.timer.start(1000)
        saat_guncelle()

        logo_wrap = QWidget()
        logo_wrap.setMinimumHeight(220)
        logo_grid = QGridLayout(logo_wrap)
        logo_grid.setContentsMargins(0, 0, 0, 0)
        logo_grid.setHorizontalSpacing(0)
        logo_grid.setVerticalSpacing(2)
        logo_grid.setColumnStretch(0, 1)
        logo_grid.setColumnStretch(1, 0)
        logo_grid.setColumnStretch(2, 1)
        logo_grid.setRowStretch(0, 0)
        logo_grid.setRowStretch(1, 1)

        logo_info_wrap = QWidget()
        logo_info_lay = QVBoxLayout(logo_info_wrap)
        logo_info_lay.setContentsMargins(0, 0, 0, 0)
        logo_info_lay.setSpacing(2)
        logo_info_lay.addWidget(versiyon, 0, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop)
        logo_info_lay.addWidget(self.lbl_saat, 0, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop)
        logo_info_lay.addStretch(1)
        logo_info_wrap.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Preferred)

        logo_grid.addWidget(ust_logo, 0, 1, 2, 1, Qt.AlignmentFlag.AlignCenter)
        logo_grid.addWidget(logo_info_wrap, 0, 2, 2, 1, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop)

        ayirici = QFrame()
        ayirici.setFixedHeight(1)
        ayirici.setStyleSheet("background:#e6ecf2;border:none;")

        form_wrap = QHBoxLayout()
        form_wrap.setSpacing(18)

        sol = QVBoxLayout()
        sol.setSpacing(12)

        self.inp_kullanici = QComboBox()
        self.inp_kullanici.setStyleSheet("""
        QComboBox{
            font-size:20px;
            padding:10px;
            background:white;
            color:#1f2d3d;
            border:1px solid #c7d1db;
            min-height:56px;
        }
        QComboBox::drop-down{
            border:none;
            width:30px;
        }
        QComboBox QAbstractItemView{
            background:white;
            border:1px solid #c7d1db;
            padding:4px;
            outline:0;
        }
        QComboBox QAbstractItemView::item{
            min-height:48px;
            padding:8px;
            margin:4px;
            background:#f5f7fa;
            border:1px solid #d6dde5;
        }
        QComboBox QAbstractItemView::item:hover{
            background:#2e86de;
            color:white;
        }
        QComboBox QAbstractItemView::item:selected{
            background:#2e86de;
            color:white;
        }
        """)
        self.inp_kullanici.setMaxVisibleItems(10)
        self.inp_kullanici.setFixedHeight(56)
        try:
            self.db.cursor.execute("SELECT kullanici_adi FROM kullanicilar ORDER BY kullanici_adi")
            for k in self.db.cursor.fetchall():
                self.inp_kullanici.addItem(k[0])
        except Exception:
            pass

        self.inp_sifre = QLineEdit()
        self.inp_sifre.setPlaceholderText("Şifre")
        self.inp_sifre.setFixedHeight(56)
        self.inp_sifre.setEchoMode(QLineEdit.EchoMode.Password)
        self.inp_sifre.returnPressed.connect(self.giris_yap)

        btn_lay = QHBoxLayout()
        btn_lay.setSpacing(10)

        btn_giris = QPushButton("GİRİŞ")
        btn_giris.setObjectName("girisBtn")
        btn_giris.clicked.connect(self.giris_yap)

        btn_kapat = QPushButton("KAPAT")
        btn_kapat.setObjectName("kapatBtn")
        btn_kapat.clicked.connect(self.kapat_tiklandi)

        btn_giris.setMinimumWidth(250)
        btn_kapat.setMinimumWidth(130)
        btn_lay.addWidget(btn_giris, 2)
        btn_lay.addWidget(btn_kapat, 1)

        web = QLabel("Web : www.ultrabarkod.com")
        web.setObjectName("altBilgi")
        web.setAlignment(Qt.AlignmentFlag.AlignCenter)

        mail = QLabel("Mail : ultrabarkod@gmail.com")
        mail.setObjectName("altBilgi")
        mail.setAlignment(Qt.AlignmentFlag.AlignCenter)

        destek = QLabel("Destek : 0507 597 92 54")
        destek.setObjectName("altBilgi")
        destek.setAlignment(Qt.AlignmentFlag.AlignCenter)

        sol.addWidget(self.inp_kullanici)
        sol.addWidget(self.inp_sifre)
        sol.addSpacing(10)
        sol.addLayout(btn_lay)
        sol.addSpacing(42)
        sol.addWidget(web)
        sol.addSpacing(4)
        sol.addWidget(mail)
        sol.addSpacing(4)
        sol.addWidget(destek)
        sol.addStretch(1)

        sag = QGridLayout()
        sag.setHorizontalSpacing(8)
        sag.setVerticalSpacing(8)

        tuslar = [
            ("1", 0, 0), ("2", 0, 1), ("3", 0, 2),
            ("4", 1, 0), ("5", 1, 1), ("6", 1, 2),
            ("7", 2, 0), ("8", 2, 1), ("9", 2, 2),
            ("TEMİZLE", 3, 0), ("0", 3, 1), ("SİL", 3, 2),
        ]

        for yazi, r, c in tuslar:
            b = QPushButton(yazi)
            b.setObjectName("padBtn")
            b.setFixedSize(86, 78)
            if yazi == "TEMİZLE":
                b.setStyleSheet("font-size:14px;font-weight:700;")
            b.clicked.connect(lambda _, t=yazi: self.tus_takimi_basilan(t))
            sag.addWidget(b, r, c)

        sag_wrap = QWidget()
        sag_wrap.setLayout(sag)
        sag_wrap.setFixedWidth(290)

        form_wrap.addLayout(sol, 3)
        form_wrap.addWidget(sag_wrap, 2)

        k_lay.addWidget(logo_wrap)
        k_lay.addWidget(baslik)
        k_lay.addWidget(lisans_label)
        k_lay.addWidget(ayirici)
        k_lay.addLayout(form_wrap)

        orta.addWidget(kart)
        orta.addStretch(1)

        ana.addLayout(orta)
        ana.addStretch(1)

        self.inp_kullanici.setFocus()

    def aktif_giris_alani(self):
        fw = QApplication.focusWidget()
        if fw in (self.inp_kullanici, self.inp_sifre):
            return fw
        if self.inp_sifre.hasFocus():
            return self.inp_sifre
        return self.inp_sifre if self.inp_kullanici.currentText().strip() else self.inp_kullanici

    def tus_takimi_basilan(self, tus):
        alan = self.aktif_giris_alani()
        if alan is None:
            return
        if tus == "TEMİZLE":
            alan.clear()
            return
        if tus == "SİL":
            alan.backspace()
            return
        alan.insert(str(tus))

    def kapat_tiklandi(self):
        self.cikis_programi = True
        self.reject()

    def giris_yap(self):
        from ultrapos.core.auth import sifre_dogrula
        kullanici = self.inp_kullanici.currentText().strip()
        sifre = self.inp_sifre.text().strip()
        self.db.cursor.execute(
            "SELECT id, sifre FROM kullanicilar WHERE kullanici_adi=?", (kullanici,)
        )
        row = self.db.cursor.fetchone()
        sonuc = row if (row and sifre_dogrula(sifre, row[1])) else None
        if sonuc:
            ok, mesaj, token = self.db.kullanici_oturumu_ac(kullanici)
            if not ok:
                QMessageBox.warning(
                    self, "Kullanıcı Zaten Açık",
                    mesaj or "Bu kullanıcı başka bilgisayarda açık."
                )
                return
            self.oturum_token = str(token or '')
            self.oturum_kullanici = kullanici
            self.accept()
        else:
            QMessageBox.warning(self, "Hatalı Giriş", "Kullanıcı adı veya şifre yanlış.")


class IletisimEkrani(QWidget):
    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl = QLabel('📞 Teknik Destek: 0507 597 92 54             BU ÜRÜN DEMODUR.')
        lbl.setStyleSheet('font-size:18px;font-weight:bold;')
        lay.addWidget(lbl)
