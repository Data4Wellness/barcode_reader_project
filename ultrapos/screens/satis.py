"""
Satış ekranı — barkod okuma, sepet, ödeme, kasa açma/kapama, hızlı tuşlar.
"""
import html
import os
from datetime import datetime

try:
    from PyQt6.QtCore import Qt, QSize, QSizeF
    from PyQt6.QtGui import QIcon, QTextDocument, QFont
    from PyQt6.QtWidgets import (
        QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
        QLabel, QPushButton, QLineEdit, QComboBox, QRadioButton,
        QTableWidget, QTableWidgetItem, QHeaderView,
        QDialog, QInputDialog, QMessageBox, QMenu, QTextEdit,
        QSizePolicy,
    )
    try:
        from PyQt6.QtPrintSupport import QPrinter, QPrinterInfo
        from PyQt6.QtGui import QPageLayout, QPageSize
        try:
            from PyQt6.QtCore import QMarginsF
        except ImportError:
            from PyQt6.QtGui import QMarginsF
        _PRINT_YUKLU = True
    except ImportError:
        QPrinter = QPrinterInfo = QPageLayout = QPageSize = QMarginsF = None
        _PRINT_YUKLU = False
    _PYQT6_YUKLU = True
except ImportError:
    _PYQT6_YUKLU = False
    Qt = QSize = QSizeF = QIcon = QTextDocument = QFont = None
    QWidget = QVBoxLayout = QHBoxLayout = QGridLayout = object
    QLabel = QPushButton = QLineEdit = QComboBox = QRadioButton = object
    QTableWidget = QTableWidgetItem = QHeaderView = object
    QDialog = QInputDialog = QMessageBox = QMenu = QTextEdit = object
    QSizePolicy = object
    QPrinter = QPrinterInfo = QPageLayout = QPageSize = QMarginsF = None
    _PRINT_YUKLU = False

try:
    from ultrapos.config import ADMIN_KASA_SIFRE, ADMIN_UYARI_METNI
except Exception:
    ADMIN_KASA_SIFRE = '963671'
    ADMIN_UYARI_METNI = 'Yönetici şifresi gereklidir.'

try:
    from ultrapos.core.data_utils import sayi_temizle, tamsayi_temizle
except Exception:
    def sayi_temizle(v):
        try: return float(str(v or '0').replace(',', '.'))
        except: return 0.0
    def tamsayi_temizle(v):
        try: return int(float(str(v or '0').replace(',', '.')))
        except: return 0

try:
    from ultrapos.ui.image_utils import kopyala_resim
except Exception:
    def kopyala_resim(p): return p

try:
    from ultrapos.core.barcode_utils import terazi_barkod_coz_basit as terazi_barkod_coz
except Exception:
    def terazi_barkod_coz(b): return None, None

try:
    from ultrapos.dialogs.product_dialogs import YeniUrunDialog, UrunAramaDialog
except Exception:
    YeniUrunDialog = UrunAramaDialog = None

try:
    from ultrapos.dialogs.sales_dialogs import ParcaliOdemeDialog, BekleyenSepetDialog
except Exception:
    ParcaliOdemeDialog = BekleyenSepetDialog = None


class SatisEkrani(QWidget):

    def __init__(self, db):
        super().__init__(); self.db = db; self.sepet = []; self.bekleyen_sepetler = []; self.toplam_tutar = 0.0; self.ara_toplam = 0.0; self.indirim_tutari = 0.0; self.printer = QPrinter() if QPrinter else None; self._son_hizli_genislik = 0; self.satis_sonrasi_guncelle = None; self.secili_musteri_id = 0; self.secili_musteri_adi = 'Perakende'; self.init_ui()

    def init_ui(self):
        self.main_lay = QVBoxLayout(self)
        ust_nav = QHBoxLayout()
        self.lbl_stok_uyari = QLabel('✅ Stoklar Normal'); self.lbl_stok_uyari.setStyleSheet('color:#27ae60;font-weight:bold;')
        self.lbl_kasa_durum = QLabel('Kasa: -')
        self.lbl_kasa_ozet = QLabel('')
        self.lbl_kasa_ozet.hide()
        self.lbl_kasa_durum.setStyleSheet('color:#2c3e50;font-weight:bold;padding:0 8px;')
        self.btn_kasa_toggle = QPushButton('KASA DURUMU')
        self.btn_kasa_toggle.setFixedHeight(34)
        self.btn_kasa_toggle.clicked.connect(self.kasa_durumu_degistir)
        ust_nav.addWidget(self.lbl_stok_uyari); ust_nav.addStretch(); ust_nav.addWidget(self.lbl_kasa_durum); ust_nav.addWidget(self.btn_kasa_toggle)
        self.main_lay.addLayout(ust_nav)
        icerik = QHBoxLayout(); sol = QVBoxLayout()
        ust_giris = QHBoxLayout()
        self.brk = QLineEdit(); self.brk.setPlaceholderText('Barkod okutun...'); self.brk.setStyleSheet('font-size:24px;padding:8px;border:2px solid #341f97;'); self.brk.returnPressed.connect(self.urun_ekle)
        self.adet_giris = QLineEdit(); self.adet_giris.setPlaceholderText('Miktar'); self.adet_giris.setText('1'); self.adet_giris.setFixedWidth(90); self.adet_giris.setAlignment(Qt.AlignmentFlag.AlignCenter); self.adet_giris.setStyleSheet('font-size:22px;padding:8px;border:2px solid #27ae60;font-weight:bold;')
        self.f1 = QRadioButton('FİYAT 1'); self.f1.setChecked(True)
        self.f2 = QRadioButton('FİYAT 2')
        self.f1.setStyleSheet("QRadioButton{background:#dff3e3;color:#1e5631;font-weight:bold;padding:10px 16px;border:2px solid #8fd19e;} QRadioButton::indicator{width:0;height:0;} QRadioButton:checked{background:#27ae60;color:white;border:2px solid #1e8449;}")
        self.f2.setStyleSheet("QRadioButton{background:#e6eef8;color:#1f4e79;font-weight:bold;padding:10px 16px;border:2px solid #a8c4e5;} QRadioButton::indicator{width:0;height:0;} QRadioButton:checked{background:#2980b9;color:white;border:2px solid #1f618d;}")
        self.f1.toggled.connect(self.sepetteki_fiyatlari_guncelle)
        self.f2.toggled.connect(self.sepetteki_fiyatlari_guncelle)
        ust_giris.addWidget(self.brk, 60); ust_giris.addWidget(self.adet_giris, 10); ust_giris.addWidget(self.f1, 15); ust_giris.addWidget(self.f2, 15); sol.addLayout(ust_giris)

        sol_aksiyon = QHBoxLayout()
        self.btn_urun_ara = QPushButton('🔎 ÜRÜN ARA'); self.btn_urun_ara.clicked.connect(self.urun_ara_penceresi)
        self.btn_fiyat_gor = QPushButton('💲 FİYAT GÖR'); self.btn_fiyat_gor.clicked.connect(self.fiyat_gor_penceresi)
        self.btn_beklet = QPushButton('⏸ BEKLET'); self.btn_beklet.clicked.connect(self.musteri_beklet)
        self.btn_geri_cagir = QPushButton('↩ GERİ ÇAĞIR'); self.btn_geri_cagir.clicked.connect(self.bekleyen_cagir)
        self.btn_fis_yazdir = QPushButton('🧾 FİŞ YAZDIR'); self.btn_fis_yazdir.clicked.connect(self.proforma_fis_yazdir)
        self.btn_fis_onizleme = QPushButton('👁️ FİŞ ÖNİZLE'); self.btn_fis_onizleme.clicked.connect(self.fis_onizleme_ac)
        self.btn_satis_iptal = QPushButton('❌ SATIŞ İPTAL'); self.btn_satis_iptal.clicked.connect(self.satis_iptal_et)
        self.btn_son_satis_iptal = QPushButton('↩ SON SATIŞ İPTAL'); self.btn_son_satis_iptal.clicked.connect(self.son_satisi_iptal_et)
        self.btn_urun_ara.setStyleSheet("QPushButton{background:#16a085;color:white;font-weight:bold;font-size:15px;padding:10px;border-radius:0px;} QPushButton:hover{background:#13856f;}")
        self.btn_fiyat_gor.setStyleSheet("QPushButton{background:#2ecc71;color:white;font-weight:bold;font-size:15px;padding:10px;border-radius:0px;} QPushButton:hover{background:#27ae60;}")
        self.btn_beklet.setStyleSheet("QPushButton{background:#f39c12;color:white;font-weight:bold;font-size:15px;padding:10px;border-radius:0px;} QPushButton:hover{background:#e67e22;}")
        self.btn_geri_cagir.setStyleSheet("QPushButton{background:#3498db;color:white;font-weight:bold;font-size:15px;padding:10px;border-radius:0px;} QPushButton:hover{background:#2980b9;}")
        self.btn_fis_yazdir.setStyleSheet("QPushButton{background:#8e44ad;color:white;font-weight:bold;font-size:15px;padding:10px;border-radius:0px;} QPushButton:hover{background:#7d3c98;}")
        self.btn_fis_onizleme.setStyleSheet("QPushButton{background:#6c5ce7;color:white;font-weight:bold;font-size:15px;padding:10px;border-radius:0px;} QPushButton:hover{background:#5b4bc4;}")
        self.btn_satis_iptal.setStyleSheet("QPushButton{background:#e74c3c;color:white;font-weight:bold;font-size:15px;padding:10px;border-radius:0px;} QPushButton:hover{background:#c0392b;}")
        self.btn_son_satis_iptal.setStyleSheet("QPushButton{background:#7f8c8d;color:white;font-weight:bold;font-size:15px;padding:10px;border-radius:0px;} QPushButton:hover{background:#616a6b;}")
        for b in [self.btn_urun_ara, self.btn_fiyat_gor, self.btn_beklet, self.btn_geri_cagir, self.btn_fis_onizleme, self.btn_fis_yazdir, self.btn_satis_iptal, self.btn_son_satis_iptal]:
            sol_aksiyon.addWidget(b)
        sol.addLayout(sol_aksiyon)

        musteri_lay = QHBoxLayout()
        self.lbl_secili_musteri = QLabel('Müşteri: Perakende')
        self.lbl_secili_musteri.setStyleSheet('background:#eef3f8;color:#2c3e50;font-weight:bold;padding:10px;border:1px solid #cfd8e3;')
        self.btn_musteri_sec = QPushButton('👤 MÜŞTERİ SEÇ'); self.btn_musteri_sec.clicked.connect(self.satis_musteri_sec)
        self.btn_musteri_temizle = QPushButton('🧹 MÜŞTERİ TEMİZLE'); self.btn_musteri_temizle.clicked.connect(self.satis_musteri_temizle)
        musteri_lay.addWidget(self.lbl_secili_musteri, 1)
        musteri_lay.addWidget(self.btn_musteri_sec)
        musteri_lay.addWidget(self.btn_musteri_temizle)
        sol.addLayout(musteri_lay)

        indirim_lay = QHBoxLayout()
        self.cmb_indirim = QComboBox(); self.cmb_indirim.addItems(['Yüzde (%)', 'Tutar (TL)']); self.cmb_indirim.currentIndexChanged.connect(self.tutar_guncelle)
        self.inp_indirim = QLineEdit(); self.inp_indirim.setPlaceholderText('İndirim'); self.inp_indirim.setFixedWidth(120); self.inp_indirim.textChanged.connect(self.tutar_guncelle)
        self.btn_indirim_temizle = QPushButton('İNDİRİM UYGULA'); self.btn_indirim_temizle.clicked.connect(self.indirim_temizle)
        self.btn_musteri_ekrani = QPushButton('MÜŞTERİ EKRANI')
        self.lbl_indirim_ozet = QLabel('Ara: 0.00 TL | İnd: 0.00 TL')
        self.lbl_indirim_ozet.setStyleSheet('color:#111111;font-weight:600;')
        indirim_lay.addWidget(self.cmb_indirim)
        indirim_lay.addWidget(self.inp_indirim)
        indirim_lay.addWidget(self.btn_indirim_temizle)
        indirim_lay.addWidget(self.lbl_indirim_ozet, 1)
        sol.addLayout(indirim_lay)

        self.tablo = QTableWidget(0, 7); self.tablo.setHorizontalHeaderLabels(['Barkod','Ürün Adı','Fiyat','Adet','İskonto %','KDV %','Toplam'])
        self.tablo.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        try:
            self.tablo.setColumnWidth(0, 150); self.tablo.setColumnWidth(1, 280)
            self.tablo.setColumnWidth(4, 85); self.tablo.setColumnWidth(5, 70); self.tablo.setColumnWidth(6, 110)
        except Exception:
            pass
        self._tablo_guncelleniyor = False
        self.tablo.itemChanged.connect(self.sepet_fiyat_degisti)
        self.tablo.setAlternatingRowColors(True)
        self.tablo.verticalHeader().setVisible(False)
        self.tablo.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tablo.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tablo.customContextMenuRequested.connect(self.sepet_sag_menu)
        self.tablo.setStyleSheet("QTableWidget{alternate-background-color:#f7f9fb;font-size:13px;} QHeaderView::section{font-weight:bold;padding:6px;background:#ecf0f1;} QTableWidget::item{padding:6px;}")
        sol.addWidget(self.tablo)

        hesap = QHBoxLayout()
        self.lbl_tutar = QLabel('0.00 TL'); self.lbl_tutar.setStyleSheet('background:#1e272e;color:#00ff00;font-size:45px;font-weight:bold;padding:10px;border-radius:0px;')
        vp = QVBoxLayout(); self.nakit_alindi = QLineEdit(); self.nakit_alindi.setPlaceholderText('Nakit Alınan...'); self.nakit_alindi.textChanged.connect(self.para_ustu_hesapla)
        self.lbl_para_ustu = QLabel('0.00 TL'); self.lbl_para_ustu.setAlignment(Qt.AlignmentFlag.AlignCenter); self.lbl_para_ustu.setStyleSheet('background:#2980b9;color:white;font-size:20px;font-weight:bold;border-radius:0px;min-height:35px;')
        vp.addWidget(self.nakit_alindi); vp.addWidget(self.lbl_para_ustu)
        hesap.addWidget(self.lbl_tutar, 60); hesap.addLayout(vp, 40); sol.addLayout(hesap)

        odeme = QHBoxLayout()
        self.odeme_butonlari = []
        for t, c in [('NAKİT','#27ae60'),('KREDİ KARTI','#2980b9'),('PAKET','#f1c40f'),('VERESİYE','#e67e22'),('PARÇALI ÖDEME','#8e44ad')]:
            btn = QPushButton(t); btn.setFixedHeight(60); btn.setStyleSheet(f'background:{c};color:white;font-weight:bold;')
            btn.clicked.connect(lambda ch, m=t: self.parcali_odeme() if m=='PARÇALI ÖDEME' else self.satis_kapat(m))
            odeme.addWidget(btn); self.odeme_butonlari.append(btn)
        sol.addLayout(odeme); icerik.addLayout(sol, 68)

        self.sag_panel = QWidget()
        self.grid = QGridLayout(self.sag_panel); self.grid.setContentsMargins(0,0,0,0); self.grid.setHorizontalSpacing(0); self.grid.setVerticalSpacing(0)
        self.hizli_yukle()
        sag_kapsayici = QVBoxLayout()
        sag_kapsayici.setContentsMargins(0,0,0,0); sag_kapsayici.setSpacing(0)
        sag_kapsayici.addWidget(self.sag_panel, 0); sag_kapsayici.addStretch(1)
        icerik.addLayout(sag_kapsayici, 32)
        self.main_lay.addLayout(icerik); self.stok_kontrol(); self.kasa_durumunu_yukle(); self.brk.setFocus()

    def kasa_bilgisi_getir(self):
        try:
            self.db.cursor.execute("SELECT kasa_acik, kasa_acilis, kasa_kapanis, kasa_acilis_tutar, kasa_kapanis_not, kasa_devir_tutar, son_kasa_toplam, COALESCE(aktif_kasa_oturum_id,0) FROM ayarlar WHERE id=1")
            sonuc = self.db.cursor.fetchone()
            if sonuc:
                return int(sonuc[0] or 0), str(sonuc[1] or ''), str(sonuc[2] or ''), float(sonuc[3] or 0), str(sonuc[4] or ''), float(sonuc[5] or 0), float(sonuc[6] or 0), int(sonuc[7] or 0)
        except Exception:
            pass
        return 1, '', '', 0.0, '', 0.0, 0.0, 0

    def kasa_ozet_metni(self):
        return self.db.kasa_toplamlarini_getir()

    def bugun_satis_ozeti(self):
        try:
            bas = datetime.now().strftime('%Y-%m-%d') + ' 00:00:00'
            bit = datetime.now().strftime('%Y-%m-%d') + ' 23:59:59'
            self.db.cursor.execute("SELECT COUNT(*), COALESCE(SUM(toplam),0) FROM satislar WHERE tarih BETWEEN ? AND ?", (bas, bit))
            adet, toplam = self.db.cursor.fetchone()
            return int(adet or 0), float(toplam or 0)
        except Exception:
            return 0, 0.0

    def kasa_durumunu_yukle(self):
        acik, acilis, kapanis, acilis_tutar, kapanis_not, devir_tutar, son_kasa_toplam, aktif_oturum_id = self.kasa_bilgisi_getir()
        top = self.db.kasa_toplamlarini_getir()
        self.lbl_kasa_ozet.setText(f"Nakit Kasa: {top['nakit']:.2f} TL | Diğer Ödemeler: {(top['kredi'] + top['paket']):.2f} TL | Genel: {top['genel']:.2f} TL | Veresiye Satış: {top['veresiye']:.2f} TL")
        if acik:
            metin = '🟢 Kasa Açık'
            if acilis: metin += f' | Açılış: {acilis}'
            metin += f' | Açılış Nakit: {acilis_tutar:.2f} TL'
            self.lbl_kasa_durum.setText(metin)
            self.btn_kasa_toggle.setText('🔒 KASA KAPAT')
            self.btn_kasa_toggle.setStyleSheet('background:#c0392b;color:white;font-weight:bold;padding:6px 12px;')
        else:
            metin = '🔴 Kasa Kapalı'
            if kapanis: metin += f' | Kapanış: {kapanis}'
            if kapanis_not: metin += f' | Not: {kapanis_not[:30]}'
            self.lbl_kasa_durum.setText(metin)
            self.btn_kasa_toggle.setText('🔓 KASA AÇ')
            self.btn_kasa_toggle.setStyleSheet('background:#27ae60;color:white;font-weight:bold;padding:6px 12px;')
        for btn in getattr(self, 'odeme_butonlari', []):
            btn.setEnabled(bool(acik))

    def kasa_durumu_degistir(self):
        acik, _, _, _, _, _, _, aktif_oturum_id = self.kasa_bilgisi_getir()
        pencere = self.window()
        kullanici = getattr(pencere, 'aktif_kullanici', '') if pencere else ''
        if acik:
            QMessageBox.warning(self, 'Yönetici Şifresi', ADMIN_UYARI_METNI)
            sifre, ok = QInputDialog.getText(self, 'Yönetici Şifresi', 'Kasa kapanışı için yönetici şifresi:', QLineEdit.EchoMode.Password)
            if not ok: return
            if sifre != ADMIN_KASA_SIFRE:
                QMessageBox.critical(self, 'Hata', 'Yönetici şifresi hatalı.'); return
            bugun_islem, bugun_ciro = self.bugun_satis_ozeti()
            top = self.db.kasa_toplamlarini_getir()
            mesaj = (f"Kasa kapatılacak.\n\nBugünkü işlem sayısı: {bugun_islem}\nBugünkü toplam satış: {bugun_ciro:.2f} TL\nKasadaki nakit: {top['nakit']:.2f} TL\n\nDevam edilsin mi?")
            if QMessageBox.question(self, 'Kasa Kapat', mesaj) != QMessageBox.StandardButton.Yes: return
            if QMessageBox.question(self, 'Son Onay', 'Bu işlemden sonra kasa kapanacak ve oturum kaydı kapatılacak. Emin misiniz?') != QMessageBox.StandardButton.Yes: return
            not_metin, ok = QInputDialog.getText(self, 'Kasa Kapat', 'Kapanış notu (isteğe bağlı):')
            if not ok: return
            beklenen_nakit = float(top['nakit'] or 0)
            beklenen_diger = float(top['kredi'] or 0) + float(top['paket'] or 0)
            sayilan_nakit, ok = QInputDialog.getDouble(self, 'Kapanış Nakit Sayımı', f'Kasadaki sayılan nakit tutarı:\n(Beklenen: {beklenen_nakit:.2f} TL)', beklenen_nakit, -100000000.0, 100000000.0, 2)
            if not ok: return
            sayilan_diger, ok = QInputDialog.getDouble(self, 'Kapanış Diğer Ödemeler', f'Diğer ödemeler (Kart + Paket) sayılan / kontrol edilen tutar:\n(Beklenen: {beklenen_diger:.2f} TL)', beklenen_diger, -100000000.0, 100000000.0, 2)
            if not ok: return
            fark_nakit = float(sayilan_nakit) - beklenen_nakit
            fark_diger = float(sayilan_diger) - beklenen_diger
            kapanis_tarihi = datetime.now().strftime('%d.%m.%Y %H:%M:%S')
            self.db.cursor.execute("UPDATE ayarlar SET kasa_acik=0, kasa_kapanis=?, kasa_acilis=COALESCE(kasa_acilis, ''), kasa_kapanis_not=?, son_kasa_toplam=?, kasa_devir_tutar=?, aktif_kasa_oturum_id=0 WHERE id=1", (kapanis_tarihi, not_metin.strip(), float(sayilan_nakit), float(sayilan_nakit)))
            if aktif_oturum_id:
                self.db.cursor.execute("UPDATE kasa_oturumlari SET kapanis_tarih=?, kapanis_tutar=?, kapatan_kullanici=?, kapanis_not=?, durum='KAPALI' WHERE id=?", (datetime.now().strftime('%Y-%m-%d %H:%M:%S'), float(sayilan_nakit), kullanici, not_metin.strip(), int(aktif_oturum_id)))
            self.db.kasa_hareket_ekle('KAPANIS', float(sayilan_nakit), 'NAKİT', f'Kasa kapanışı - {not_metin.strip()}', kullanici, 0, datetime.now().strftime('%Y-%m-%d %H:%M:%S'), aktif_oturum_id)
            if abs(fark_nakit) >= 0.01:
                self.db.kasa_hareket_ekle('KASA_FARKI', float(fark_nakit), 'NAKİT', f'Kapanış nakit kasa farkı | Beklenen: {beklenen_nakit:.2f} TL | Sayılan: {sayilan_nakit:.2f} TL', kullanici, 0, datetime.now().strftime('%Y-%m-%d %H:%M:%S'), aktif_oturum_id)
            if abs(fark_diger) >= 0.01:
                self.db.kasa_hareket_ekle('KASA_FARKI_DIGER', float(fark_diger), 'DİĞER', f'Kapanış diğer ödemeler farkı | Beklenen: {beklenen_diger:.2f} TL | Sayılan: {sayilan_diger:.2f} TL', kullanici, 0, datetime.now().strftime('%Y-%m-%d %H:%M:%S'), aktif_oturum_id)
            self.db.conn.commit()
            self.kasa_durumunu_yukle()
            if hasattr(pencere, 'kasa_ekrani'): pencere.kasa_ekrani.listele()
            fark_bilgi = ''
            if abs(fark_nakit) >= 0.01 or abs(fark_diger) >= 0.01:
                fark_bilgi = f'\nNakit farkı: {fark_nakit:+.2f} TL\nDiğer ödemeler farkı: {fark_diger:+.2f} TL'
            QMessageBox.information(self, 'Kasa', f"Kasa kapatıldı.\nSayılan nakit: {sayilan_nakit:.2f} TL\nDiğer ödemeler: {sayilan_diger:.2f} TL{fark_bilgi}\nBugünkü satış: {bugun_ciro:.2f} TL")
        else:
            onceki_devir = 0.0
            try:
                self.db.cursor.execute("SELECT COALESCE(son_kasa_toplam,0) FROM ayarlar WHERE id=1")
                onceki_devir = float((self.db.cursor.fetchone() or [0])[0] or 0)
            except Exception:
                onceki_devir = 0.0
            acilis_tutar, ok = QInputDialog.getDouble(self, 'Kasa Aç', f'Açılış kasası / devir (son kapanış bakiyesi {onceki_devir:.2f} TL):', onceki_devir, 0.0, 100000000.0, 2)
            if not ok: return
            if QMessageBox.question(self, 'Kasa Aç', f'Kasa {acilis_tutar:.2f} TL ile açılsın mı?') != QMessageBox.StandardButton.Yes: return
            acilis_zamani = datetime.now()
            self.db.cursor.execute("INSERT INTO kasa_oturumlari (acilis_tarih, acilis_tutar, acan_kullanici, durum) VALUES (?,?,?, 'ACIK')", (acilis_zamani.strftime('%Y-%m-%d %H:%M:%S'), float(acilis_tutar), kullanici))
            yeni_oturum_id = int(self.db.cursor.lastrowid or 0)
            onceki_devir = float(onceki_devir or 0)
            kasa_farki = float(acilis_tutar) - onceki_devir
            self.db.cursor.execute("UPDATE ayarlar SET kasa_acik=1, kasa_acilis=?, kasa_kapanis='', kasa_acilis_tutar=?, kasa_kapanis_not='', kasa_devir_tutar=?, son_kasa_toplam=?, aktif_kasa_oturum_id=? WHERE id=1", (acilis_zamani.strftime('%d.%m.%Y %H:%M:%S'), float(acilis_tutar), float(onceki_devir), float(acilis_tutar), yeni_oturum_id))
            acilis_hareket_tutari = float(acilis_tutar) if onceki_devir <= 0 else float(onceki_devir)
            self.db.kasa_hareket_ekle('ACILIS', float(acilis_hareket_tutari), 'NAKİT', 'Kasa açılış / devir tutarı', kullanici, 0, acilis_zamani.strftime('%Y-%m-%d %H:%M:%S'), yeni_oturum_id)
            if onceki_devir > 0 and abs(kasa_farki) >= 0.01:
                self.db.kasa_hareket_ekle('KASA_FARKI', float(kasa_farki), 'NAKİT', f'Kasa farkı ({kasa_farki:+.2f} TL) | Önceki kapanış: {onceki_devir:.2f} TL | Yeni açılış: {float(acilis_tutar):.2f} TL', kullanici, 0, acilis_zamani.strftime('%Y-%m-%d %H:%M:%S'), yeni_oturum_id)
            self.db.conn.commit()
            self.kasa_durumunu_yukle()
            if hasattr(pencere, 'kasa_ekrani'): pencere.kasa_ekrani.listele()
            if onceki_devir > 0 and abs(kasa_farki) >= 0.01:
                QMessageBox.information(self, 'Kasa', f'Kasa açıldı.\nAçılış kasası: {acilis_tutar:.2f} TL\nÖnceki kapanış: {onceki_devir:.2f} TL\nKasa farkı: {kasa_farki:+.2f} TL')
            else:
                QMessageBox.information(self, 'Kasa', f'Kasa açıldı.\nAçılış kasası: {acilis_tutar:.2f} TL')

    def miktar_hizli_gir(self, deger):
        if deger == 'C': self.adet_giris.setText('1')
        else: self.adet_giris.setText(deger)
        self.adet_giris.setFocus()

    def musteri_beklet(self):
        if not self.sepet:
            QMessageBox.information(self, 'Bilgi', 'Bekletilecek sepet yok.'); return
        ad, ok = QInputDialog.getText(self, 'Müşteri Beklet', 'Bekleyen sepet adı / müşteri adı:')
        if not ok: return
        ad = ad.strip() or f'Bekleyen {len(self.bekleyen_sepetler)+1}'
        kayit = {'ad': ad, 'sepet': [list(x) for x in self.sepet], 'indirim_tip': self.cmb_indirim.currentIndex(), 'indirim_deger': self.inp_indirim.text().strip(), 'nakit': self.nakit_alindi.text().strip()}
        self.bekleyen_sepetler.append(kayit)
        self.yenile()
        try: self.btn_geri_cagir.setText(f'↩ BEKLEYENİ ÇAĞIR ({len(self.bekleyen_sepetler)})')
        except Exception: pass
        QMessageBox.information(self, 'Tamam', f'{ad} beklemeye alındı.')

    def bekleyen_cagir(self):
        if not self.bekleyen_sepetler:
            QMessageBox.information(self, 'Bilgi', 'Bekleyen müşteri yok.'); return
        dlg = BekleyenSepetDialog(self.bekleyen_sepetler, self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            try: self.btn_geri_cagir.setText(f'↩ BEKLEYENİ ÇAĞIR ({len(self.bekleyen_sepetler)})' if self.bekleyen_sepetler else '↩ BEKLEYENİ ÇAĞIR')
            except Exception: pass
            return
        idx = dlg.secili_index
        if idx is None or idx < 0 or idx >= len(self.bekleyen_sepetler): return
        kayit = self.bekleyen_sepetler.pop(idx)
        self.yenile()
        try: self.btn_geri_cagir.setText(f'↩ BEKLEYENİ ÇAĞIR ({len(self.bekleyen_sepetler)})' if self.bekleyen_sepetler else '↩ BEKLEYENİ ÇAĞIR')
        except Exception: pass
        self.sepet = [list(x) for x in kayit['sepet']]
        self.tablo.setRowCount(0)
        for i in range(len(self.sepet)):
            self.tablo.insertRow(i); self.sepet_satiri_guncelle(i)
        self.cmb_indirim.setCurrentIndex(kayit.get('indirim_tip', 0))
        self.inp_indirim.setText(kayit.get('indirim_deger', ''))
        self.nakit_alindi.setText(kayit.get('nakit', ''))
        self.tutar_guncelle(); self.brk.setFocus()

    def aktif_fiyat_kolonu(self):
        return 'satis1' if self.f1.isChecked() else 'satis2'

    def sepetteki_fiyatlari_guncelle(self):
        if not getattr(self, 'sepet', None):
            self.tutar_guncelle(); return
        fiyat_alani = self.aktif_fiyat_kolonu()
        for i, item in enumerate(self.sepet):
            barkod = item[0]
            self.db.cursor.execute(f"SELECT {fiyat_alani}, alis FROM urunler WHERE barkod=?", (barkod,))
            sonuc = self.db.cursor.fetchone()
            if sonuc:
                yeni_fiyat = float(sonuc[0] or 0)
                alis = float(sonuc[1] or 0)
                self.sepet[i][2] = yeni_fiyat
                self.sepet[i][4] = yeni_fiyat - alis
                self.sepet_satiri_guncelle(i)
        self.tutar_guncelle()

    def barkod_bulunamadi_yeni_urun(self, barkod):
        cevap = QMessageBox.question(self, 'Ürün Yok', f'{barkod} barkodlu ürün bulunamadı. Yeni ürün eklemek ister misiniz?')
        if cevap != QMessageBox.StandardButton.Yes: return False
        dlg = YeniUrunDialog(barkod)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            barkod = dlg.inp_barkod.text().strip(); ad = dlg.inp_ad.text().strip()
            if not barkod or not ad:
                QMessageBox.warning(self, 'Hata', 'Barkod ve ürün adı zorunlu.'); return False
            resim = kopyala_resim(dlg.resim_yolu) if dlg.resim_yolu else ''
            self.db.cursor.execute("INSERT OR REPLACE INTO urunler (barkod, ad, kategori, birim, terazi, alis, satis1, satis2, stok, kdv, resim_yolu) VALUES (?,?,?,?,?,?,?,?,?,?,?)", (barkod, ad, dlg.inp_kategori.text().strip(), dlg.inp_birim.currentText(), 1 if dlg.chk_terazi.isChecked() else 0, sayi_temizle(dlg.inp_alis.text()), sayi_temizle(dlg.inp_satis1.text()), sayi_temizle(dlg.inp_satis2.text()), sayi_temizle(dlg.inp_stok.text()), tamsayi_temizle(dlg.inp_kdv.text()), resim))
            self.db.conn.commit(); return True
        return False

    def urun_ekle(self):
        barkod_okunan = self.brk.text().strip()
        if not barkod_okunan: return
        urun_barkod = barkod_okunan
        terazi_kod, kg = terazi_barkod_coz(barkod_okunan)
        terazi_miktar = kg if terazi_kod else None
        if terazi_kod: urun_barkod = terazi_kod
        miktar_giris = sayi_temizle(self.adet_giris.text()) or 1.0
        if miktar_giris <= 0: miktar_giris = 1.0
        self.db.cursor.execute("SELECT ad, satis1, satis2, alis, kdv, stok, birim, terazi FROM urunler WHERE barkod=?", (urun_barkod,))
        u = self.db.cursor.fetchone()
        if not u:
            if self.barkod_bulunamadi_yeni_urun(urun_barkod):
                self.brk.setText(barkod_okunan); self.urun_ekle()
            else:
                self.brk.clear(); self.brk.setFocus()
            return
        ad, s1, s2, alis, kdv, stok, birim, terazi = u
        fiyat = s1 if self.f1.isChecked() else s2
        miktar = terazi_miktar if (terazi_miktar is not None and int(terazi or 0) == 1) else miktar_giris
        if float(stok or 0) <= 0:
            QMessageBox.warning(self, 'Stok Hatası', f'{ad} için stok yok.'); self.brk.clear(); return
        for i, item in enumerate(self.sepet):
            if item[0] == urun_barkod:
                yeni_miktar = float(item[3]) + float(miktar)
                if yeni_miktar > float(stok or 0):
                    QMessageBox.warning(self, 'Stok Hatası', f'{ad} için yeterli stok yok.'); self.brk.clear(); return
                self.sepet[i][3] = yeni_miktar; self.sepet[i][6] = birim
                self.sepet_satiri_guncelle(i); self.tutar_guncelle()
                self.brk.clear(); self.adet_giris.setText('1'); self.brk.setFocus(); return
        if float(miktar) > float(stok or 0):
            QMessageBox.warning(self, 'Stok Hatası', f'{ad} için yeterli stok yok.'); self.brk.clear(); return
        row = self.tablo.rowCount()
        self.tablo.insertRow(row)
        self.sepet.append([urun_barkod, ad, fiyat, float(miktar), fiyat - alis, kdv, birim])
        self.sepet_satiri_guncelle(row); self.tutar_guncelle()
        self.brk.clear(); self.adet_giris.setText('1'); self.brk.setFocus()

    def sepet_satiri_guncelle(self, row):
        barkod, ad, fiyat, adet, _, kdv, birim = self.sepet[row]
        miktar_yazi = (f'{adet:.3f}'.rstrip('0').rstrip('.') + f' {birim}') if birim in ('kg', 'lt', 'metre') else ((str(int(adet)) if float(adet).is_integer() else str(adet).replace('.', ',')) + f' {birim}')
        vals = [str(barkod), ad, f'{float(fiyat):.2f}', miktar_yazi, str(kdv), f'{float(fiyat) * float(adet):.2f}']
        self._tablo_guncelleniyor = True
        for c, v in enumerate(vals):
            item = QTableWidgetItem(v)
            if c == 3 or c == 4: item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            if c in (0, 1, 4, 5): item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.tablo.setItem(row, c, item)
        self._tablo_guncelleniyor = False

    def sepet_fiyat_degisti(self, item):
        if self._tablo_guncelleniyor: return
        row = item.row()
        if row < 0 or row >= len(self.sepet): return
        if item.column() == 2:
            yeni_fiyat = sayi_temizle(item.text())
            if yeni_fiyat <= 0:
                QMessageBox.warning(self, 'Hatalı Fiyat', 'Satış fiyatı 0 veya negatif olamaz.')
                self.sepet_satiri_guncelle(row); return
            barkod = self.sepet[row][0]
            self.db.cursor.execute("SELECT alis FROM urunler WHERE barkod=?", (barkod,))
            sonuc = self.db.cursor.fetchone()
            alis = float(sonuc[0] or 0) if sonuc else 0.0
            self.sepet[row][2] = float(yeni_fiyat); self.sepet[row][4] = float(yeni_fiyat) - float(alis)
            self.sepet_satiri_guncelle(row); self.tutar_guncelle()

    def hesaplanan_indirim(self):
        ham = sayi_temizle(self.inp_indirim.text()) if hasattr(self, 'inp_indirim') else 0.0
        if ham <= 0: return 0.0
        if self.cmb_indirim.currentText().startswith('Yüzde'):
            return min(self.ara_toplam, self.ara_toplam * ham / 100.0)
        return min(self.ara_toplam, ham)

    def indirim_temizle(self):
        self.inp_indirim.clear(); self.cmb_indirim.setCurrentIndex(0); self.tutar_guncelle()

    def tutar_guncelle(self):
        self.ara_toplam = sum(float(x[2]) * float(x[3]) for x in self.sepet)
        self.indirim_tutari = self.hesaplanan_indirim()
        self.toplam_tutar = max(0.0, self.ara_toplam - self.indirim_tutari)
        self.lbl_indirim_ozet.setText(f'Ara: {self.ara_toplam:.2f} TL | İnd: {self.indirim_tutari:.2f} TL')
        self.lbl_tutar.setText(f'{self.toplam_tutar:.2f} TL'); self.para_ustu_hesapla()

    def para_ustu_hesapla(self):
        val = sayi_temizle(self.nakit_alindi.text()); ustu = val - self.toplam_tutar
        self.lbl_para_ustu.setText(f'{ustu:.2f} TL' if ustu >= 0 else 'YOK')

    def hizli_grid_olcusu(self):
        toplam = 24
        panel_genislik = max(320, self.sag_panel.width() or 420)
        cols = max(2, min(4, panel_genislik // 150))
        boyut = max(90, (panel_genislik // cols) - 2)
        return toplam, cols, boyut

    def resizeEvent(self, event):
        super().resizeEvent(event)
        genislik = self.sag_panel.width() if hasattr(self, 'sag_panel') else 0
        if abs(genislik - self._son_hizli_genislik) > 30:
            self._son_hizli_genislik = genislik; self.hizli_yukle()

    def hizli_yukle(self):
        toplam, cols, boyut = self.hizli_grid_olcusu()
        for i in reversed(range(self.grid.count())):
            item = self.grid.itemAt(i)
            if item and item.widget(): item.widget().setParent(None)
        self.db.cursor.execute("SELECT id, barkod, ad, resim_yolu FROM hizli_tuslar ORDER BY id")
        for tid, barkod, ad, resim in self.db.cursor.fetchall():
            btn = QPushButton(ad[:20] if ad else f'BOŞ #{tid}')
            btn.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
            btn.setMinimumSize(boyut, boyut)
            btn.setStyleSheet("QPushButton{border:1px solid #999;background:#f8f8f8;font-weight:bold;}")
            if resim and os.path.exists(resim):
                btn.setIcon(QIcon(resim)); btn.setIconSize(QSize(boyut-10, boyut-10)); btn.setText("")
            btn.clicked.connect(lambda ch, b=barkod, i=tid: self.hizli_buton_tikla(i, b))
            btn.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
            btn.customContextMenuRequested.connect(lambda pos, i=tid, b=btn: self.hizli_sag_menu(i, b.mapToGlobal(pos)))
            self.grid.addWidget(btn, (tid-1)//cols, (tid-1)%cols)

    def hizli_buton_tikla(self, tid, barkod):
        if barkod: self.brk.setText(barkod); self.urun_ekle()
        else: self.hizli_sag_menu(tid)

    def hizli_sag_menu(self, tid, global_pos=None):
        menu = QMenu(self)
        act_urun_sec = menu.addAction('Ürün Ekle / Seç')
        act_barkod = menu.addAction('Barkod ile Ata')
        act_temizle = menu.addAction('Butonu Temizle')
        secilen = menu.exec(global_pos) if global_pos else menu.exec(self.cursor().pos())
        if secilen == act_urun_sec: self.hizli_urun_secerek_ata(tid)
        elif secilen == act_barkod: self.hizli_ata(tid)
        elif secilen == act_temizle:
            self.db.cursor.execute("UPDATE hizli_tuslar SET barkod='', ad='', resim_yolu='' WHERE id=?", (tid,))
            self.db.conn.commit(); self.hizli_yukle()

    def hizli_urun_secerek_ata(self, tid):
        dlg = UrunAramaDialog(self.db, self)
        if dlg.exec() != QDialog.DialogCode.Accepted or not dlg.secili_barkod: return
        barkod = str(dlg.secili_barkod).strip()
        self.db.cursor.execute("SELECT ad, COALESCE(resim_yolu,'') FROM urunler WHERE barkod=?", (barkod,))
        u = self.db.cursor.fetchone()
        if not u: QMessageBox.warning(self, 'Bulunamadı', 'Seçilen ürün bulunamadı.'); return
        ad, resim = u
        self.db.cursor.execute("INSERT OR REPLACE INTO hizli_tuslar (id, barkod, ad, resim_yolu) VALUES (?,?,?,?)", (tid, barkod, ad, resim or ''))
        self.db.conn.commit(); self.hizli_yukle()

    def hizli_ata(self, tid):
        barkod, ok = QInputDialog.getText(self, 'Hızlı Buton Ata', 'Barkod Yaz / Okut:')
        if not ok: return
        barkod = barkod.strip()
        if not barkod:
            self.db.cursor.execute("UPDATE hizli_tuslar SET barkod='', ad='', resim_yolu='' WHERE id=?", (tid,))
            self.db.conn.commit(); self.hizli_yukle(); return
        self.db.cursor.execute("SELECT ad, resim_yolu FROM urunler WHERE barkod=?", (barkod,))
        u = self.db.cursor.fetchone()
        if not u:
            if not self.barkod_bulunamadi_yeni_urun(barkod): return
            self.db.cursor.execute("SELECT ad, resim_yolu FROM urunler WHERE barkod=?", (barkod,)); u = self.db.cursor.fetchone()
        ad, resim = u
        self.db.cursor.execute("INSERT OR REPLACE INTO hizli_tuslar (id, barkod, ad, resim_yolu) VALUES (?,?,?,?)", (tid, barkod, ad, resim or ''))
        self.db.conn.commit(); self.hizli_yukle()

    def satis_musteri_sec(self):
        musteri_id, musteri = self.cari_sec_ve_limit_kontrol(0)
        if musteri_id > 0:
            self.secili_musteri_id = int(musteri_id); self.secili_musteri_adi = str(musteri)
            self.lbl_secili_musteri.setText(f'Müşteri: {self.secili_musteri_adi}')

    def satis_musteri_temizle(self):
        self.secili_musteri_id = 0; self.secili_musteri_adi = 'Perakende'
        self.lbl_secili_musteri.setText('Müşteri: Perakende')

    def mevcut_musteri_bilgisi(self, veresiye_tutar=0.0, zorunlu=False):
        if self.secili_musteri_id > 0 and self.secili_musteri_adi:
            if float(veresiye_tutar or 0) > 0:
                self.db.cursor.execute("SELECT COALESCE(borc,0), COALESCE(islem_limiti,0) FROM musteriler WHERE id=?", (int(self.secili_musteri_id),))
                sonuc = self.db.cursor.fetchone()
                mevcut_borc = float((sonuc or [0, 0])[0] or 0)
                limit = float((sonuc or [0, 0])[1] or 0)
                if limit > 0 and (mevcut_borc + float(veresiye_tutar or 0)) > limit:
                    QMessageBox.warning(self, 'İşlem Limiti', f"Bu carinin işlem limiti aşılır.\nMevcut borç: {mevcut_borc:.2f} TL\nLimit: {limit:.2f} TL")
                    return 0, ''
            return int(self.secili_musteri_id), str(self.secili_musteri_adi)
        if zorunlu: return self.cari_sec_ve_limit_kontrol(veresiye_tutar)
        return 0, 'Perakende'

    def urun_ara_penceresi(self):
        dlg = UrunAramaDialog(self.db, self)
        if dlg.exec() == QDialog.DialogCode.Accepted and getattr(dlg, 'secili_barkod', ''):
            self.brk.setText(str(dlg.secili_barkod)); self.urun_ekle()

    def fiyat_gor_penceresi(self):
        barkod, ok = QInputDialog.getText(self, 'Fiyat Gör', 'Barkod Okutun:')
        if ok and barkod:
            self.db.cursor.execute("SELECT ad, satis1, satis2, stok FROM urunler WHERE barkod=?", (barkod.strip(),))
            u = self.db.cursor.fetchone()
            if u: QMessageBox.information(self, 'Fiyat', f'{u[0]}\nFiyat-1: {float(u[1] or 0):.2f}\nFiyat-2: {float(u[2] or 0):.2f}\nStok: {float(u[3] or 0):g}')
            else: QMessageBox.warning(self, 'Bulunamadı', 'Ürün bulunamadı.')

    def cari_sec_ve_limit_kontrol(self, veresiye_tutar):
        self.db.cursor.execute("SELECT id, ad_soyad, COALESCE(firma_ismi,''), COALESCE(borc,0), COALESCE(islem_limiti,0) FROM musteriler ORDER BY ad_soyad")
        cariler = self.db.cursor.fetchall()
        if not cariler:
            QMessageBox.warning(self, 'Hata', 'Önce CARİ - VERESİYE sekmesinden müşteri ekleyin.'); return 0, ''
        liste = [f"{m[1]} | {m[2]} | Borç: {float(m[3] or 0):.2f} TL | Limit: {float(m[4] or 0):.2f} TL" for m in cariler]
        secim, ok = QInputDialog.getItem(self, 'Cari Seç', 'Müşteri:', liste, 0, False)
        if not ok: return 0, ''
        sec_index = liste.index(secim)
        musteri_id = int(cariler[sec_index][0]); musteri = str(cariler[sec_index][1])
        mevcut_borc = float(cariler[sec_index][3] or 0); limit = float(cariler[sec_index][4] or 0)
        if limit > 0 and (mevcut_borc + float(veresiye_tutar or 0)) > limit:
            QMessageBox.warning(self, 'İşlem Limiti', f"Bu carinin işlem limiti aşılır.\nMevcut borç: {mevcut_borc:.2f} TL\nLimit: {limit:.2f} TL")
            return 0, ''
        return musteri_id, musteri

    def proforma_fis_yazdir(self):
        if not self.sepet: QMessageBox.warning(self, 'Uyarı', 'Sepet boş.'); return
        musteri = self.secili_musteri_adi if self.secili_musteri_id > 0 else 'Perakende'
        self.fis_yazdir(datetime.now().strftime('%Y-%m-%d %H:%M:%S'), 'ONAY BEKLEYEN FİŞ', musteri)
        QMessageBox.information(self, 'Fiş Yazdırıldı', 'Satış onaylanmadan fiş yazdırıldı.')

    def satis_iptal_et(self):
        if not self.sepet: QMessageBox.warning(self, 'Uyarı', 'İptal edilecek sepet yok.'); return
        if QMessageBox.question(self, 'Satış İptal', 'Bu sepet iptal edilsin mi?') != QMessageBox.StandardButton.Yes: return
        if QMessageBox.question(self, 'Son Onay', 'Sepetteki tüm ürünler silinecek. Emin misiniz?') != QMessageBox.StandardButton.Yes: return
        self.yenile(); self.satis_musteri_temizle()
        QMessageBox.information(self, 'İptal', 'Sepet iptal edildi.')

    def son_satisi_iptal_et(self):
        QMessageBox.warning(self, 'Yönetici Şifresi', ADMIN_UYARI_METNI)
        sifre, ok = QInputDialog.getText(self, 'Yönetici Şifresi', 'Son satışı iptal etmek için yönetici şifresi:', QLineEdit.EchoMode.Password)
        if not ok: return
        if sifre != ADMIN_KASA_SIFRE: QMessageBox.critical(self, 'Hata', 'Yönetici şifresi hatalı.'); return
        if QMessageBox.question(self, 'Satış İptali', 'Son tamamlanan satış iptal edilsin mi?') != QMessageBox.StandardButton.Yes: return
        try: ok, mesaj = self.db.son_satisi_iptal_et()
        except Exception as e: ok, mesaj = False, str(e)
        if ok:
            self.kasa_durumunu_yukle(); self.stok_kontrol()
            if callable(self.satis_sonrasi_guncelle):
                try: self.satis_sonrasi_guncelle()
                except Exception: pass
            QMessageBox.information(self, 'Başarılı', mesaj)
        else:
            QMessageBox.warning(self, 'Uyarı', mesaj)

    def satisi_kaydet_ve_tamamla(self, tur, odeme_parcalari=None, musteri='Perakende', musteri_id=0):
        t = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        kullanici = ''
        try:
            pencere = self.window(); kullanici = getattr(pencere, 'aktif_kullanici', '') if pencere else ''
        except Exception: kullanici = ''
        if musteri_id <= 0 and self.secili_musteri_id > 0:
            musteri_id = int(self.secili_musteri_id); musteri = str(self.secili_musteri_adi or 'Perakende')
        odeme_parcalari = odeme_parcalari or {tur: float(self.toplam_tutar)}
        odeme_parcalari = {str(k): float(v or 0) for k, v in odeme_parcalari.items() if float(v or 0) > 0}
        odeme_etiketi = tur if len(odeme_parcalari) == 1 else 'PARÇALI'
        try:
            oran = (self.toplam_tutar / self.ara_toplam) if self.ara_toplam > 0 else 1.0
            for br, ad, f, adt, kar, kdv, birim in self.sepet:
                satir_brut = float(f) * float(adt); satir_net = satir_brut * oran
                satir_kar = (kar * adt) * oran
                kdv_tutar = ((satir_net) * kdv / (100 + kdv)) if kdv > 0 else 0
                self.db.cursor.execute("INSERT INTO satislar (tarih, urun_adi, adet, toplam, kar, kdv_tutari, odeme_turu, musteri_adi, barkod, kullanici_adi) VALUES (?,?,?,?,?,?,?,?,?,?)", (t, f"{ad} ({birim})", float(adt), satir_net, satir_kar, kdv_tutar, odeme_etiketi, musteri, br, kullanici))
                self.db.cursor.execute("UPDATE urunler SET stok = stok - ? WHERE barkod=?", (adt, br))
            for odeme_turu, tutar in odeme_parcalari.items():
                if odeme_turu == 'VERESİYE':
                    if musteri_id <= 0: raise Exception('Veresiye bölümü için cari müşteri seçilmedi.')
                    self.db.cursor.execute("UPDATE musteriler SET borc = borc + ? WHERE id=?", (float(tutar), musteri_id))
                    self.db.cursor.execute("INSERT INTO cari_hareketleri (tarih, musteri_id, musteri_adi, tur, tutar, odeme_turu, aciklama, kullanici_adi, referans_id) VALUES (?,?,?,?,?,?,?,?,0)", (t, musteri_id, musteri, 'BORCLANMA', float(tutar), 'VERESİYE', 'Veresiye satış', kullanici))
                else:
                    self.db.kasa_hareket_ekle('SATIS', float(tutar), odeme_turu, f'Satış - {musteri}', kullanici, 0, t)
            self.db.conn.commit()
        except Exception as e:
            self.db.conn.rollback(); QMessageBox.critical(self, 'Satış Hatası', str(e)); return
        self.db.cursor.execute("SELECT fis_aktif FROM ayarlar WHERE id=1")
        if int(self.db.cursor.fetchone()[0] or 0) == 1:
            fis_odeme = tur if len(odeme_parcalari) == 1 else ('PARÇALI: ' + ' | '.join([f"{k} {v:.2f} TL" for k, v in odeme_parcalari.items()]))
            self.fis_yazdir(t, fis_odeme, musteri)
        if callable(self.satis_sonrasi_guncelle):
            try: self.satis_sonrasi_guncelle()
            except Exception: pass
        self.kasa_durumunu_yukle(); self.stok_kontrol(); self.yenile(); self.satis_musteri_temizle()

    def parcali_odeme(self):
        acik, _, _, _, _, _, _, _ = self.kasa_bilgisi_getir()
        if not acik: QMessageBox.warning(self, 'Kasa Kapalı', 'Kasa kapalıyken satış tamamlanamaz.'); return
        if not self.sepet: QMessageBox.warning(self, 'Uyarı', 'Sepet boş.'); return
        dlg = ParcaliOdemeDialog(self.toplam_tutar, self)
        if dlg.exec() != QDialog.DialogCode.Accepted or not dlg.sonuc: return
        parcali = {k: v for k, v in dlg.sonuc.items() if float(v or 0) > 0}
        musteri_id, musteri = self.mevcut_musteri_bilgisi(0, False)
        veresiye_tutar = float(parcali.get('VERESİYE', 0) or 0)
        if veresiye_tutar > 0:
            musteri_id, musteri = self.mevcut_musteri_bilgisi(veresiye_tutar, True)
            if musteri_id <= 0: return
        self.satisi_kaydet_ve_tamamla('PARÇALI', parcali, musteri, musteri_id)

    def satis_kapat(self, tur):
        acik, _, _, _, _, _, _, _ = self.kasa_bilgisi_getir()
        if not acik: QMessageBox.warning(self, 'Kasa Kapalı', 'Kasa kapalıyken satış tamamlanamaz.'); return
        if not self.sepet: QMessageBox.warning(self, 'Uyarı', 'Sepet boş.'); return
        musteri_id, musteri = self.mevcut_musteri_bilgisi(0, False)
        if tur == 'VERESİYE':
            musteri_id, musteri = self.mevcut_musteri_bilgisi(self.toplam_tutar, True)
            if musteri_id <= 0: return
        self.satisi_kaydet_ve_tamamla(tur, {tur: float(self.toplam_tutar)}, musteri, musteri_id)

    def _fis_ayarlarini_getir(self):
        self.db.cursor.execute("SELECT firma_adi, adres, telefon, logo_yolu, vergi_dairesi, vergi_no, fis_genislik, fis_yazici, fis_tasarim FROM ayarlar WHERE id=1")
        res = self.db.cursor.fetchone()
        if not res: return ('Firma', 'Adres', '000', '', '', '', '80mm', '', 'Klasik')
        f_adi, f_adres, f_tel, f_logo, vd, vn, fis_genislik, fis_yazici, fis_tasarim = res
        return (f_adi or 'Firma', f_adres or '', f_tel or '', f_logo or '', vd or '', vn or '', fis_genislik or '80mm', fis_yazici or '', fis_tasarim or 'Klasik')

    def _fis_html_olustur(self, t, tur, m, fis_genislik='80mm', fis_tasarim='Klasik'):
        f_adi, f_adres, f_tel, f_logo, vd, vn, _, _, _ = self._fis_ayarlarini_getir()
        mm = 58 if str(fis_genislik).lower().startswith('58') else 80
        icerik_mm = 56 if mm == 58 else 79
        logo_genislik = 36 if mm == 58 else 56
        baslik_font = '11.6pt' if mm == 58 else '14pt'
        normal_font = '8.1pt' if mm == 58 else '9.6pt'
        urun_font = '8.8pt' if mm == 58 else '10.7pt'
        kucuk_font = '7.1pt' if mm == 58 else '8.4pt'
        kalin_font = '10.4pt' if mm == 58 else '12.4pt'
        miktar_toplam = sum(float(x[3]) for x in self.sepet)
        toplam_urun = len(self.sepet)
        satis_kodu = datetime.now().strftime('%y%m%d%H%M%S')
        musteri_yazi = html.escape(str(m or 'Perakende'))
        tur_yazi = html.escape(str(tur))
        aktif_kullanici = getattr(self, 'aktif_kullanici', '') or getattr(self.window(), 'aktif_kullanici', '') if self.window() else getattr(self, 'aktif_kullanici', '')
        para_ustu = html.escape(str(self.lbl_para_ustu.text()))
        satirlar = []
        for barkod, ad, fiyat, adet, _, _, birim in self.sepet:
            barkod_yazi = html.escape(str(barkod or '')); ad_yazi = html.escape(str(ad or ''))
            adet_val = float(adet)
            miktar_yazi = (f"{adet_val:.3f}".rstrip('0').rstrip('.') + f" {birim}") if birim in ('kg', 'lt', 'metre') else ((str(int(adet_val)) if adet_val.is_integer() else str(adet_val).replace('.', ',')) + f" {birim}")
            satir_toplam = adet_val * float(fiyat)
            detay = f"{html.escape(miktar_yazi)}   x   {float(fiyat):.2f} TL" if fis_tasarim == 'Detaylı' else f"{html.escape(miktar_yazi)}"
            satirlar.append(f"<div style='padding:1.1mm 0;border-bottom:1px solid #444;'><div style='font-size:{kucuk_font};'>{barkod_yazi}</div><div style='font-size:{urun_font};font-weight:bold;line-height:1.16;'>{ad_yazi}</div><table style='width:100%;border-collapse:collapse;font-size:{normal_font};margin-top:0.4mm;'><tr><td style='width:70%;'>{detay}</td><td style='width:30%;text-align:right;font-weight:bold;white-space:nowrap;'>*{satir_toplam:.2f}</td></tr></table></div>")
        logo_html = ''
        if f_logo and os.path.exists(f_logo):
            yuk = 14 if mm == 58 else 20
            logo_html = f"<div style='text-align:center;margin-bottom:1.4mm;'><img src='{f_logo}' style='max-width:{logo_genislik}mm;max-height:{yuk}mm;'></div>"
        html_icerik = f"<div style='font-family:Arial,Helvetica,sans-serif;width:{icerik_mm}mm;color:#000;margin:0 auto;padding:0;'>{logo_html}<div style='text-align:center;font-size:{baslik_font};font-weight:bold;line-height:1.15;'>{html.escape(str(f_adi))}</div><div style='text-align:center;font-size:{normal_font};margin-top:0.7mm;'>{html.escape(str(f_adres))}</div><div style='text-align:center;font-size:{normal_font};'>Tel: {html.escape(str(f_tel))}</div><div style='border-top:1px solid #000;margin:1.6mm 0 1.2mm 0;'></div><table style='width:100%;font-size:{normal_font};border-collapse:collapse;'><tr><td style='font-weight:bold;width:38%;'>SATIŞ KODU</td><td style='text-align:right;'>{satis_kodu}</td></tr><tr><td style='font-weight:bold;'>TARİH</td><td style='text-align:right;'>{html.escape(str(t))}</td></tr><tr><td style='font-weight:bold;'>ÖDEME TİPİ</td><td style='text-align:right;'>{tur_yazi}</td></tr><tr><td style='font-weight:bold;'>MÜŞTERİ</td><td style='text-align:right;'>{musteri_yazi}</td></tr></table><div style='border-top:1px solid #000;margin:1.1mm 0;'></div>{''.join(satirlar)}<div style='border-top:1px solid #000;margin:1.3mm 0 1mm 0;'></div><table style='width:100%;font-size:{normal_font};border-collapse:collapse;'><tr><td>Toplam Ürün</td><td style='text-align:right;'>{toplam_urun:.2f} ürün</td></tr><tr><td>Toplam Miktar</td><td style='text-align:right;'>{miktar_toplam:.2f} / birim</td></tr><tr><td>KDV HARİÇ</td><td style='text-align:right;font-weight:bold;'>TRY {self.ara_toplam:.2f}</td></tr><tr><td>KDV</td><td style='text-align:right;font-weight:bold;'>TRY 0.00</td></tr><tr><td>İndirim</td><td style='text-align:right;'>TRY {self.indirim_tutari:.2f}</td></tr><tr><td>Para Üstü</td><td style='text-align:right;'>{para_ustu}</td></tr><tr><td style='padding-top:1.2mm;font-size:{kalin_font};font-weight:bold;'>TOPLAM</td><td style='padding-top:1.2mm;text-align:right;font-size:{kalin_font};font-weight:bold;'>TRY {self.toplam_tutar:.2f}</td></tr></table><div style='margin-top:2mm;text-align:center;font-size:{normal_font};'>İşlem Yapan : {html.escape(str(aktif_kullanici))}</div><div style='margin-top:2.2mm;text-align:center;font-size:{normal_font};font-weight:bold;'>-- AÇIKLAMALAR --</div><div style='margin-top:1mm;text-align:center;font-size:{normal_font};'>Bilgilendirme Amaçlıdır</div></div>"
        return html_icerik, mm

    def fis_onizleme_ac(self):
        try:
            musteri = getattr(self, 'secili_musteri_adi', 'Perakende') or 'Perakende'
            _, _, _, _, _, _, fis_genislik, _, fis_tasarim = self._fis_ayarlarini_getir()
            html_icerik, mm = self._fis_html_olustur(datetime.now().strftime('%Y-%m-%d %H:%M:%S'), 'ÖNİZLEME', musteri, fis_genislik, fis_tasarim)
            dlg = QDialog(self); dlg.setWindowTitle('Fiş Önizleme'); dlg.resize(560 if mm == 58 else 700, 820)
            lay = QVBoxLayout(dlg)
            info = QLabel(f'Fiş ölçüsü: {fis_genislik}  |  Tasarım: {fis_tasarim}')
            info.setStyleSheet('font-weight:bold;color:#2c3e50;padding:4px;')
            lay.addWidget(info)
            txt = QTextEdit(); txt.setReadOnly(True); txt.setHtml(html_icerik); lay.addWidget(txt)
            btns = QHBoxLayout()
            btn_yazdir = QPushButton('🖨️ Yazdır'); btn_kapat = QPushButton('Kapat')
            btn_yazdir.clicked.connect(lambda: (self.fis_yazdir(datetime.now().strftime('%Y-%m-%d %H:%M:%S'), 'ÖNİZLEME', musteri), dlg.accept()))
            btn_kapat.clicked.connect(dlg.reject)
            btns.addStretch(1); btns.addWidget(btn_yazdir); btns.addWidget(btn_kapat)
            lay.addLayout(btns); dlg.exec()
        except Exception as e:
            QMessageBox.warning(self, 'Önizleme Hatası', str(e))

    def fis_yazdir(self, t, tur, m):
        if not _PRINT_YUKLU:
            return
        try:
            _, _, _, _, _, _, fis_genislik, fis_yazici, fis_tasarim = self._fis_ayarlarini_getir()
            html_icerik, mm = self._fis_html_olustur(t, tur, m, fis_genislik, fis_tasarim)
            printer = QPrinter(QPrinter.PrinterMode.HighResolution)
            if fis_yazici:
                try: printer.setPrinterName(fis_yazici)
                except Exception: pass
            try:
                yukseklik = 180 if mm == 58 else 260
                printer.setPageLayout(QPageLayout(QPageSize(QSizeF(mm, yukseklik), QPageSize.Unit.Millimeter), QPageLayout.Orientation.Portrait, QMarginsF(0.6, 0.6, 0.6, 0.6)))
            except Exception: pass
            doc = QTextDocument()
            doc.setDocumentMargin(0); doc.setHtml(html_icerik)
            doc.setPageSize(QSizeF((56 if mm == 58 else 79) * 3.78, (180 if mm == 58 else 260) * 3.78))
            doc.print(printer)
        except Exception as e:
            QMessageBox.warning(self, 'Fiş Hatası', str(e))

    def stok_kontrol(self):
        self.db.cursor.execute("SELECT COUNT(*) FROM urunler WHERE stok < 5")
        az = self.db.cursor.fetchone()[0]
        if az > 0:
            self.lbl_stok_uyari.setText(f'⚠️ Kritik Stok: {az}'); self.lbl_stok_uyari.setStyleSheet('color:#c0392b;font-weight:bold;')
        else:
            self.lbl_stok_uyari.setText('✅ Stoklar Normal'); self.lbl_stok_uyari.setStyleSheet('color:#27ae60;font-weight:bold;')

    def sepet_sag_menu(self, pos):
        row = self.tablo.rowAt(pos.y())
        if row < 0: return
        self.tablo.selectRow(row)
        menu = QMenu(self)
        sil_aksiyon = menu.addAction('🗑️ Ürünü Sil')
        secilen = menu.exec(self.tablo.viewport().mapToGlobal(pos))
        if secilen == sil_aksiyon: self.sepetten_cikar(row)

    def sepetten_cikar(self, index):
        row = index.row() if hasattr(index, 'row') else int(index)
        if 0 <= row < len(self.sepet):
            urun_adi = str(self.sepet[row][1])
            if QMessageBox.question(self, 'Ürünü Sil', f'{urun_adi} sepetten silinsin mi?') != QMessageBox.StandardButton.Yes: return
            if QMessageBox.question(self, 'Son Uyarı', 'Bu ürün sepetten kaldırılacak. Emin misiniz?') != QMessageBox.StandardButton.Yes: return
            self.sepet.pop(row); self.tablo.removeRow(row); self.tutar_guncelle()

    def yenile(self):
        self.tablo.setRowCount(0); self.sepet = []
        self.toplam_tutar = 0.0; self.ara_toplam = 0.0; self.indirim_tutari = 0.0
        self.lbl_tutar.setText('0.00 TL'); self.lbl_para_ustu.setText('0.00 TL')
        self.lbl_indirim_ozet.setText('Ara: 0.00 TL | İnd: 0.00 TL')
        self.nakit_alindi.clear(); self.brk.clear(); self.adet_giris.setText('1')
        self.inp_indirim.clear(); self.cmb_indirim.setCurrentIndex(0); self.brk.setFocus()
