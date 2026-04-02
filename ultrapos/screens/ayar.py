"""
Ayarlar ekranı — firma bilgileri, yazıcı, logo, kullanıcı yönetimi, yedek/geri yükle.
"""
import os
import shutil
import sqlite3
from datetime import datetime

try:
    from PyQt6.QtCore import Qt
    from PyQt6.QtGui import QPixmap
    from PyQt6.QtWidgets import (
        QWidget,
        QVBoxLayout,
        QHBoxLayout,
        QGridLayout,
        QLabel,
        QPushButton,
        QLineEdit,
        QComboBox,
        QCheckBox,
        QTableWidget,
        QTableWidgetItem,
        QHeaderView,
        QFrame,
        QFileDialog,
        QInputDialog,
        QMessageBox,
        QApplication,
    )
    try:
        from PyQt6.QtPrintSupport import QPrinterInfo
        _PRINT_YUKLU = True
    except ImportError:
        QPrinterInfo = None
        _PRINT_YUKLU = False
    _PYQT6_YUKLU = True
except ImportError:
    _PYQT6_YUKLU = False
    Qt = QPixmap = None
    QWidget = QVBoxLayout = QHBoxLayout = QGridLayout = object
    QLabel = QPushButton = QLineEdit = QComboBox = QCheckBox = object
    QTableWidget = QTableWidgetItem = QHeaderView = QFrame = object
    QFileDialog = QInputDialog = QMessageBox = QApplication = object
    QPrinterInfo = None
    _PRINT_YUKLU = False

try:
    from ultrapos.config import db_path, img_dir
except Exception:
    db_path = ''
    img_dir = ''

try:
    from ultrapos.ui.image_utils import kopyala_resim
except Exception:
    def kopyala_resim(p):
        return p


class AyarEkrani(QWidget):

    def __init__(self, db):
        super().__init__()
        self.db = db
        lay = QVBoxLayout(self)
        grid = QGridLayout()
        self.inps = {}
        self.chk_fis = QCheckBox('📜 Satış Sonunda Fiş Yazdır')
        self.chk_oto = QCheckBox('🗂️ Günlük Otomatik Yedek')
        lay.addWidget(self.chk_fis)
        lay.addWidget(self.chk_oto)
        alanlar = [
            ('firma_adi', 'Firma Adı'),
            ('adres', 'Adres'),
            ('telefon', 'Telefon'),
            ('vergi_dairesi', 'Vergi Dairesi'),
            ('vergi_no', 'Vergi No'),
            ('eposta', 'E-Posta'),
            ('web_sitesi', 'Web Sitesi'),
        ]
        for i, (k, l) in enumerate(alanlar):
            grid.addWidget(QLabel(l + ':'), i, 0)
            self.inps[k] = QLineEdit()
            grid.addWidget(self.inps[k], i, 1)
        self.lbl_logo = QLabel('Logo')
        self.lbl_logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_logo.setFixedSize(100, 100)
        self.lbl_logo.setStyleSheet('border:1px solid gray;')
        btn_logo = QPushButton('🖼️ LOGO SEÇ')
        btn_logo.clicked.connect(self.logo_sec)
        grid.addWidget(self.lbl_logo, 0, 2, 3, 1)
        grid.addWidget(btn_logo, 3, 2)
        self.cmb_fis_genislik = QComboBox()
        self.cmb_fis_genislik.addItems(['80mm', '58mm'])
        self.cmb_yazici = QComboBox()
        self.yazicilari_yukle()
        grid.addWidget(QLabel('Fiş Ölçüsü:'), 4, 0)
        grid.addWidget(self.cmb_fis_genislik, 4, 1)
        grid.addWidget(QLabel('Fiş Yazıcı:'), 5, 0)
        grid.addWidget(self.cmb_yazici, 5, 1)
        lay.addLayout(grid)
        self.logo_path = ''
        btn_lay = QHBoxLayout()
        self.btn_kaydet = QPushButton('💾 KAYDET')
        self.btn_kaydet.clicked.connect(self.kaydet)
        self.btn_yedekle = QPushButton('📁 YEDEKLE')
        self.btn_yedekle.clicked.connect(self.yedekle)
        self.btn_geri = QPushButton('⏪ GERİ YÜKLE')
        self.btn_geri.clicked.connect(self.geri_yukle)
        for b in [self.btn_kaydet, self.btn_yedekle, self.btn_geri]:
            btn_lay.addWidget(b)
        lay.addLayout(btn_lay)

        kul_box = QFrame()
        kul_box.setStyleSheet('QFrame{border:1px solid #dfe6e9;background:#f8f9fa;}')
        kul_lay = QVBoxLayout(kul_box)
        kul_baslik = QLabel('🔐 Kullanıcı Yönetimi')
        kul_baslik.setStyleSheet('font-size:16px;font-weight:bold;')
        kul_lay.addWidget(kul_baslik)

        kul_form = QGridLayout()
        self.inp_yeni_kullanici = QLineEdit()
        self.inp_yeni_sifre = QLineEdit()
        self.inp_yeni_adsoyad = QLineEdit()
        self.inp_yeni_sifre.setEchoMode(QLineEdit.EchoMode.Password)
        kul_form.addWidget(QLabel('Kullanıcı Adı:'), 0, 0)
        kul_form.addWidget(self.inp_yeni_kullanici, 0, 1)
        kul_form.addWidget(QLabel('Şifre:'), 1, 0)
        kul_form.addWidget(self.inp_yeni_sifre, 1, 1)
        kul_form.addWidget(QLabel('Ad Soyad:'), 2, 0)
        kul_form.addWidget(self.inp_yeni_adsoyad, 2, 1)
        kul_lay.addLayout(kul_form)

        kul_btn_lay = QHBoxLayout()
        self.btn_kullanici_ekle = QPushButton('👤 KULLANICI OLUŞTUR')
        self.btn_kullanici_sil = QPushButton('🗑️ KULLANICI SİL')
        self.btn_sifre_degistir = QPushButton('🔑 ŞİFRE DEĞİŞTİR')
        self.btn_kullanici_ekle.clicked.connect(self.kullanici_ekle)
        self.btn_kullanici_sil.clicked.connect(self.kullanici_sil)
        self.btn_sifre_degistir.clicked.connect(self.sifre_degistir)
        kul_btn_lay.addWidget(self.btn_kullanici_ekle)
        kul_btn_lay.addWidget(self.btn_kullanici_sil)
        kul_btn_lay.addWidget(self.btn_sifre_degistir)
        kul_lay.addLayout(kul_btn_lay)

        self.tablo_kullanicilar = QTableWidget(0, 3)
        self.tablo_kullanicilar.setHorizontalHeaderLabels(['ID', 'Kullanıcı Adı', 'Ad Soyad'])
        self.tablo_kullanicilar.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        kul_lay.addWidget(self.tablo_kullanicilar)
        lay.addWidget(kul_box)

        self.yukle()
        self.kullanicilari_listele()

    def yazicilari_yukle(self):
        self.cmb_yazici.clear()
        self.cmb_yazici.addItem('Varsayılan Yazıcı', '')
        if _PRINT_YUKLU and QPrinterInfo is not None:
            try:
                for p in QPrinterInfo.availablePrinters():
                    try:
                        ad = p.printerName()
                    except Exception:
                        ad = str(p)
                    self.cmb_yazici.addItem(ad, ad)
            except Exception:
                pass

    def logo_sec(self):
        f, _ = QFileDialog.getOpenFileName(self, 'Logo Seç', '', 'Resimler (*.png *.jpg *.jpeg *.webp)')
        if f:
            self.logo_path = f
            try:
                self.lbl_logo.setPixmap(QPixmap(f).scaled(100, 100, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
            except Exception:
                pass

    def yukle(self):
        self.db.cursor.execute("SELECT firma_adi, adres, telefon, vergi_dairesi, vergi_no, eposta, web_sitesi, logo_yolu, fis_aktif, oto_yedek, fis_genislik, fis_yazici FROM ayarlar WHERE id=1")
        res = self.db.cursor.fetchone()
        if res:
            keys = ['firma_adi', 'adres', 'telefon', 'vergi_dairesi', 'vergi_no', 'eposta', 'web_sitesi']
            for i, k in enumerate(keys):
                self.inps[k].setText(str(res[i]) if res[i] else '')
            self.logo_path = res[7] if res[7] else ''
            if self.logo_path and os.path.exists(self.logo_path):
                try:
                    self.lbl_logo.setPixmap(QPixmap(self.logo_path).scaled(100, 100, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
                except Exception:
                    pass
            self.chk_fis.setChecked(bool(res[8]))
            self.chk_oto.setChecked(bool(res[9]))
            self.cmb_fis_genislik.setCurrentText(str(res[10] or '80mm'))
            idx = self.cmb_yazici.findData(str(res[11] or ''))
            if idx >= 0:
                self.cmb_yazici.setCurrentIndex(idx)

    def kaydet(self):
        vals = [self.inps[k].text().strip() for k in ['firma_adi', 'adres', 'telefon', 'vergi_dairesi', 'vergi_no', 'eposta', 'web_sitesi']]
        logo = self.logo_path
        if logo and os.path.exists(logo) and img_dir and not logo.startswith(img_dir):
            logo = kopyala_resim(logo)
        vals += [logo, 1 if self.chk_fis.isChecked() else 0, 1 if self.chk_oto.isChecked() else 0, self.cmb_fis_genislik.currentText(), self.cmb_yazici.currentData()]
        self.db.cursor.execute("UPDATE ayarlar SET firma_adi=?, adres=?, telefon=?, vergi_dairesi=?, vergi_no=?, eposta=?, web_sitesi=?, logo_yolu=?, fis_aktif=?, oto_yedek=?, fis_genislik=?, fis_yazici=? WHERE id=1", vals)
        self.db.conn.commit()
        QMessageBox.information(self, 'OK', 'Ayarlar kaydedildi.')

    def kullanicilari_listele(self):
        self.db.cursor.execute("SELECT id, kullanici_adi, ad_soyad FROM kullanicilar ORDER BY kullanici_adi")
        kayitlar = self.db.cursor.fetchall()
        self.tablo_kullanicilar.setRowCount(0)
        for r in kayitlar:
            row = self.tablo_kullanicilar.rowCount()
            self.tablo_kullanicilar.insertRow(row)
            for i, v in enumerate(r):
                self.tablo_kullanicilar.setItem(row, i, QTableWidgetItem(str(v or '')))

    def kullanici_ekle(self):
        kullanici = self.inp_yeni_kullanici.text().strip()
        sifre = self.inp_yeni_sifre.text().strip()
        ad_soyad = self.inp_yeni_adsoyad.text().strip()
        if not kullanici or not sifre:
            QMessageBox.warning(self, 'Yok Bilgi', 'Kullanıcı adı ve şifre zorunludur.')
            return
        try:
            self.db.cursor.execute("INSERT INTO kullanicilar (kullanici_adi, sifre, ad_soyad) VALUES (?,?,?)", (kullanici, sifre, ad_soyad))
            self.db.conn.commit()
            self.inp_yeni_kullanici.clear()
            self.inp_yeni_sifre.clear()
            self.inp_yeni_adsoyad.clear()
            self.kullanicilari_listele()
            QMessageBox.information(self, 'Başarılı', 'Kullanıcı oluşturuldu.')
        except sqlite3.IntegrityError:
            QMessageBox.warning(self, 'Hata', 'Bu kullanıcı adı zaten kayıtlı.')

    def kullanici_sil(self):
        row = self.tablo_kullanicilar.currentRow()
        if row < 0:
            QMessageBox.warning(self, 'Uyarı', 'Silmek için kullanıcı seçin.')
            return
        kid = self.tablo_kullanicilar.item(row, 0).text()
        kullanici = self.tablo_kullanicilar.item(row, 1).text()
        if kullanici == 'ultra':
            QMessageBox.warning(self, 'Uyarı', 'Varsayılan ultra kullanıcısı silinemez.')
            return
        if QMessageBox.question(self, 'Sil', f'{kullanici} silinsin mi?') == QMessageBox.StandardButton.Yes:
            self.db.cursor.execute("DELETE FROM kullanicilar WHERE id=?", (kid,))
            self.db.conn.commit()
            self.kullanicilari_listele()

    def sifre_degistir(self):
        row = self.tablo_kullanicilar.currentRow()
        if row < 0:
            QMessageBox.warning(self, 'Uyarı', 'Kullanıcı seçin.')
            return
        kullanici = self.tablo_kullanicilar.item(row, 1).text()
        yeni_sifre, ok = QInputDialog.getText(
            self,
            'Şifre Değiştir',
            f'{kullanici} için yeni şifre:',
            QLineEdit.EchoMode.Password
        )
        if ok and yeni_sifre.strip():
            self.db.cursor.execute(
                "UPDATE kullanicilar SET sifre=? WHERE kullanici_adi=?",
                (yeni_sifre.strip(), kullanici)
            )
            self.db.conn.commit()
            QMessageBox.information(self, 'Tamam', 'Şifre güncellendi.')

    def yedekle(self):
        f, _ = QFileDialog.getSaveFileName(self, 'Yedek Kaydet', f"yedek_{datetime.now().strftime('%Y%m%d')}.db", 'Database Files (*.db)')
        if f:
            shutil.copy2(db_path, f)
            QMessageBox.information(self, 'Tamam', 'Veritabanı yedeklendi.')

    def geri_yukle(self):
        if QMessageBox.question(self, 'DİKKAT', 'Geri yükleme yapıldığında mevcut veriler silinecektir. Devam?') != QMessageBox.StandardButton.Yes:
            return
        f, _ = QFileDialog.getOpenFileName(self, 'Yedek Seç', '', 'Database Files (*.db)')
        if f:
            self.db.conn.close()
            shutil.copy2(f, db_path)
            QMessageBox.information(self, 'Başarılı', 'Veriler yüklendi. Uygulama kapatılacak.')
            QApplication.quit()
