"""
Ürün ekranı — ürün formu, liste, excel import/export, barkod üretimi.
"""
import os

try:
    import pandas as pd
    _PANDAS_YUKLU = True
except ImportError:
    pd = None
    _PANDAS_YUKLU = False

try:
    from PyQt6.QtCore import Qt
    from PyQt6.QtWidgets import (
        QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
        QLabel, QPushButton, QLineEdit, QComboBox, QCheckBox,
        QTableWidget, QTableWidgetItem, QHeaderView,
        QGroupBox, QFileDialog, QInputDialog, QMessageBox,
    )
    _PYQT6_YUKLU = True
except ImportError:
    _PYQT6_YUKLU = False
    Qt = None
    QWidget = QVBoxLayout = QHBoxLayout = QGridLayout = object
    QLabel = QPushButton = QLineEdit = QComboBox = QCheckBox = object
    QTableWidget = QTableWidgetItem = QHeaderView = object
    QGroupBox = QFileDialog = QInputDialog = QMessageBox = object

try:
    from ultrapos.core.data_utils import sayi_temizle, tamsayi_temizle, normalize_header
except Exception:
    def sayi_temizle(v):
        try: return float(str(v or '0').replace(',', '.'))
        except: return 0.0
    def tamsayi_temizle(v):
        try: return int(float(str(v or '0').replace(',', '.')))
        except: return 0
    def normalize_header(t):
        import unicodedata, re
        t = str(t or '').lower()
        t = unicodedata.normalize('NFD', t)
        t = ''.join(c for c in t if unicodedata.category(c) != 'Mn')
        return re.sub(r'[^a-z0-9]', '', t)

try:
    from ultrapos.ui.image_utils import kopyala_resim, ultra_resim_yolu_coz, ultra_label_resim_goster
except Exception:
    def kopyala_resim(p): return p
    def ultra_resim_yolu_coz(p): return p or ''
    def ultra_label_resim_goster(lbl, path, w, h, default=''): pass

try:
    from ultrapos.db.database import ultra_next_ean13, ultra_next_scale
except Exception:
    def ultra_next_ean13(): return '0000000000001'
    def ultra_next_scale(): return '2000000000000'

try:
    from ultrapos.config import img_dir
except Exception:
    img_dir = ''


class UrunEkrani(QWidget):
    def __init__(self, db, satis_ekrani):
        super().__init__()
        self.db = db
        self.satis_ekrani = satis_ekrani
        self.resim_path = ''
        self.ins = {}
        self._alis_sync_lock = False
        self._alis_last_source = 'haric'

        ana = QVBoxLayout(self)
        ana.setContentsMargins(8, 8, 8, 8)
        ana.setSpacing(8)

        grp_genel = QGroupBox('Ürün Bilgileri')
        grp_genel.setMaximumHeight(460)
        grp_genel.setStyleSheet("QGroupBox{font-weight:bold;font-size:13px;} QGroupBox::title{subcontrol-origin: margin; left: 10px; padding: 0 4px;}")
        genel_grid = QGridLayout(grp_genel)
        genel_grid.setHorizontalSpacing(10)
        genel_grid.setVerticalSpacing(6)

        alanlar = [('Barkod',0,0),('Ürün Adı',1,0),('Kategori',2,0),('Birim',3,0),('Alış',0,2),('Alış KDV Dahil',1,2),('Satış-1',2,2),('Satış-2',3,2),('Stok',4,2),('KDV Oranı (%)',5,2)]
        for ad, r, c in alanlar:
            etiket_text = ad
            if ad == 'Alış': etiket_text = 'Alış (KDV Hariç)'
            elif ad == 'Alış KDV Dahil': etiket_text = 'Alış (KDV Dahil)'
            et = QLabel(etiket_text + ':'); et.setMinimumWidth(120); et.setStyleSheet('font-weight:600;')
            if ad == 'Birim':
                self.cmb_birim = QComboBox()
                self.cmb_birim.addItems(['adet', 'kg', 'lt', 'paket', 'kutu', 'metre'])
                self.cmb_birim.setMinimumHeight(30); w = self.cmb_birim
            else:
                self.ins[ad] = QLineEdit(); self.ins[ad].setMinimumHeight(30); self.ins[ad].setStyleSheet('padding:5px;')
                if ad == 'Alış': self.ins[ad].setPlaceholderText('KDV hariç alış fiyatı')
                elif ad == 'Alış KDV Dahil': self.ins[ad].setPlaceholderText('KDV dahil alış fiyatı')
                w = self.ins[ad]
            genel_grid.addWidget(et, r, c); genel_grid.addWidget(w, r, c + 1)

        self.chk_terazi = QCheckBox('Terazi ürünü'); self.chk_terazi.setStyleSheet('font-weight:600;')
        genel_grid.addWidget(self.chk_terazi, 4, 0, 1, 2)

        self.lbl_resim = QLabel('Resim Önizleme'); self.lbl_resim.setFixedSize(150, 150)
        self.lbl_resim.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_resim.setStyleSheet('border:1px solid #cfcfcf;background:#fafafa;color:#555;font-weight:600;')
        btn_resim = QPushButton('RESİM SEÇ'); btn_resim.setMinimumHeight(34)
        btn_resim.setStyleSheet('background:#8e44ad;color:white;font-weight:bold;border:none;border-radius:0px;padding:6px 10px;')
        btn_resim.clicked.connect(self.resim_sec)
        resim_lay = QVBoxLayout(); resim_lay.setSpacing(8)
        resim_lay.addWidget(self.lbl_resim, 0, Qt.AlignmentFlag.AlignHCenter)
        resim_lay.addWidget(btn_resim); resim_lay.addStretch()
        genel_grid.addLayout(resim_lay, 0, 4, 6, 1)

        self.lbl_kdv_not = QLabel('Alış alanları çift yönlü çalışır: hangisini yazarsan diğeri otomatik hesaplanır.')
        self.lbl_kdv_not.setWordWrap(True)
        self.lbl_kdv_not.setStyleSheet('color:#2c3e50;font-size:11px;font-weight:600;padding:4px 2px;')
        genel_grid.addWidget(self.lbl_kdv_not, 6, 2, 1, 3)

        self.btn_ean13_uret = QPushButton('EAN13 BARKOD')
        self.btn_terazi_uret = QPushButton('TERAZİ BARKODU')
        self.btn_yeni = QPushButton('YENİ')
        self.btn_k = QPushButton('KAYDET')
        self.btn_sil = QPushButton('SİL')
        self.btn_sablon = QPushButton('ŞABLON İNDİR')
        self.btn_a = QPushButton('EXCEL YÜKLE')
        self.btn_disari = QPushButton('DIŞA AKTAR')

        for btn, renk in [(self.btn_ean13_uret,'#2980b9'),(self.btn_terazi_uret,'#16a085'),(self.btn_yeni,'#3498db'),(self.btn_k,'#27ae60'),(self.btn_sil,'#c0392b'),(self.btn_sablon,'#7f8c8d'),(self.btn_a,'#f39c12'),(self.btn_disari,'#2c3e50')]:
            btn.setMinimumHeight(34); btn.setStyleSheet(f'background:{renk};color:white;font-weight:bold;border:none;border-radius:0px;padding:6px 10px;')

        self.btn_ean13_uret.clicked.connect(lambda: self.ins['Barkod'].setText(ultra_next_ean13()))
        self.btn_terazi_uret.clicked.connect(lambda: (self.ins['Barkod'].setText(ultra_next_scale()), self.chk_terazi.setChecked(True)))
        self.btn_yeni.clicked.connect(self.yeni_urun)
        self.btn_k.clicked.connect(self.kaydet)
        self.btn_sil.clicked.connect(self.sil)
        self.btn_sablon.clicked.connect(self.sablon_indir)
        self.btn_a.clicked.connect(self.excel_aktar)
        self.btn_disari.clicked.connect(self.excel_disari_aktar)

        satir1 = QHBoxLayout(); satir1.setSpacing(6); satir1.addWidget(self.btn_ean13_uret); satir1.addWidget(self.btn_terazi_uret)
        satir2 = QHBoxLayout(); satir2.setSpacing(6); satir2.addWidget(self.btn_yeni); satir2.addWidget(self.btn_k); satir2.addWidget(self.btn_sil)
        satir3 = QHBoxLayout(); satir3.setSpacing(6); satir3.addWidget(self.btn_sablon); satir3.addWidget(self.btn_a); satir3.addWidget(self.btn_disari)
        genel_grid.addLayout(satir1, 7, 0, 1, 5)
        genel_grid.addLayout(satir2, 8, 0, 1, 5)
        genel_grid.addLayout(satir3, 9, 0, 1, 5)

        grp_liste = QGroupBox('Ürün Listesi')
        grp_liste.setStyleSheet("QGroupBox{font-weight:bold;font-size:13px;} QGroupBox::title{subcontrol-origin: margin; left: 10px; padding: 0 4px;}")
        liste_lay = QVBoxLayout(grp_liste); liste_lay.setSpacing(6)

        self.ara_kutusu = QLineEdit(); self.ara_kutusu.setPlaceholderText('🔍 Ürünlerde Ara...')
        self.ara_kutusu.setMinimumHeight(34); self.ara_kutusu.setStyleSheet('padding:6px;')
        self.ara_kutusu.textChanged.connect(self.listele)

        self.tablo = QTableWidget(0, 12)
        self.tablo.setHorizontalHeaderLabels(['Barkod','Ürün Adı','Kategori','Birim','Terazi','Alış (KDV Hariç)','Alış (KDV Dahil)','Fiyat-1','Fiyat-2','Stok','KDV %','Resim'])
        self.tablo.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tablo.setAlternatingRowColors(True)
        self.tablo.setStyleSheet('QTableWidget{gridline-color:#dddddd; alternate-background-color:#f8f8f8;}')
        self.tablo.itemClicked.connect(self.bilgileri_doldur)
        self.tablo.itemSelectionChanged.connect(self.secili_satir_resmini_goster)

        liste_lay.addWidget(self.ara_kutusu); liste_lay.addWidget(self.tablo, 1)
        ana.addWidget(grp_genel, 0); ana.addWidget(grp_liste, 1)

        self.ins['Alış'].textChanged.connect(lambda _=None: setattr(self, '_alis_last_source', 'haric'))
        self.ins['Alış'].textChanged.connect(lambda _=None: self.alis_haric_degisti())
        self.ins['Alış KDV Dahil'].textChanged.connect(lambda _=None: setattr(self, '_alis_last_source', 'dahil'))
        self.ins['Alış KDV Dahil'].textChanged.connect(lambda _=None: self.alis_dahil_degisti())
        self.ins['KDV Oranı (%)'].textChanged.connect(lambda _=None: self.kdv_degisti())

        self.temizle(); self.listele()

    def _float_text(self, value):
        try: return f"{float(value):.2f}"
        except Exception: return '0.00'

    def _alis_haric_to_dahil(self, alis, kdv):
        try: return float(alis) * (1.0 + float(kdv) / 100.0)
        except Exception: return 0.0

    def _alis_dahil_to_haric(self, alis_dahil, kdv):
        try:
            katsayi = 1.0 + float(kdv) / 100.0
            if katsayi <= 0: return 0.0
            return float(alis_dahil) / katsayi
        except Exception: return 0.0

    def alis_haric_degisti(self):
        if self._alis_sync_lock: return
        hedef = self.ins.get('Alış KDV Dahil')
        try:
            self._alis_sync_lock = True
            alis = sayi_temizle(self.ins['Alış'].text()); kdv = sayi_temizle(self.ins['KDV Oranı (%)'].text())
            hedef.blockSignals(True); hedef.setText(self._float_text(self._alis_haric_to_dahil(alis, kdv))); hedef.blockSignals(False)
        except Exception:
            try: hedef.blockSignals(False)
            except Exception: pass
        finally: self._alis_sync_lock = False

    def alis_dahil_degisti(self):
        if self._alis_sync_lock: return
        hedef = self.ins.get('Alış')
        try:
            self._alis_sync_lock = True
            alis_dahil = sayi_temizle(self.ins['Alış KDV Dahil'].text()); kdv = sayi_temizle(self.ins['KDV Oranı (%)'].text())
            hedef.blockSignals(True); hedef.setText(self._float_text(self._alis_dahil_to_haric(alis_dahil, kdv))); hedef.blockSignals(False)
        except Exception:
            try: hedef.blockSignals(False)
            except Exception: pass
        finally: self._alis_sync_lock = False

    def kdv_degisti(self):
        if self._alis_sync_lock: return
        if self._alis_last_source == 'dahil': self.alis_dahil_degisti()
        else: self.alis_haric_degisti()

    def yeni_urun(self):
        self.temizle()
        try: self.ins['Barkod'].setFocus()
        except Exception: pass

    def resim_sec(self):
        f, _ = QFileDialog.getOpenFileName(self, 'Resim Seç', '', 'Resimler (*.png *.jpg *.jpeg *.webp *.bmp)')
        if f:
            self.resim_path = ultra_resim_yolu_coz(f) or f
            ultra_label_resim_goster(self.lbl_resim, self.resim_path, 116, 116, 'Resim Önizleme')

    def secili_satir_resmini_goster(self):
        try:
            row = self.tablo.currentRow()
            if row < 0: return
            resim = self.tablo.item(row, 11).text() if self.tablo.item(row, 11) else ''
            self.resim_path = ultra_resim_yolu_coz(resim) or resim
            ultra_label_resim_goster(self.lbl_resim, self.resim_path, 116, 116, 'Resim Önizleme')
        except Exception: pass

    def sablon_indir(self):
        if not _PANDAS_YUKLU:
            QMessageBox.warning(self, 'Uyarı', 'Excel işlemleri için pandas gereklidir.'); return
        path = os.path.join(os.path.expanduser('~'), 'Desktop', 'urun_yukleme_sablonu.xlsx')
        pd.DataFrame(columns=['Barkod','Ürün Adı','Kategori','Birim','Terazi','Alış (KDV Hariç)','Alış (KDV Dahil)','Satış-1','Satış-2','Stok','KDV','Resim']).to_excel(path, index=False)
        QMessageBox.information(self, 'OK', 'Şablon masaüstüne kaydedildi.')

    def bilgileri_doldur(self, item):
        row = item.row()
        barkod = self.tablo.item(row, 0).text() if self.tablo.item(row, 0) else ''
        ad = self.tablo.item(row, 1).text() if self.tablo.item(row, 1) else ''
        kategori = self.tablo.item(row, 2).text() if self.tablo.item(row, 2) else ''
        birim = self.tablo.item(row, 3).text() if self.tablo.item(row, 3) else 'adet'
        terazi = (self.tablo.item(row, 4).text() if self.tablo.item(row, 4) else '0') in ('1', 'True', 'true')
        alis_text = self.tablo.item(row, 5).text() if self.tablo.item(row, 5) else ''
        alis_dahil_text = self.tablo.item(row, 6).text() if self.tablo.item(row, 6) else ''
        satis1 = self.tablo.item(row, 7).text() if self.tablo.item(row, 7) else ''
        satis2 = self.tablo.item(row, 8).text() if self.tablo.item(row, 8) else ''
        stok = self.tablo.item(row, 9).text() if self.tablo.item(row, 9) else ''
        kdv_text = self.tablo.item(row, 10).text() if self.tablo.item(row, 10) else ''
        resim = self.tablo.item(row, 11).text() if self.tablo.item(row, 11) else ''
        self.ins['Barkod'].setText(barkod); self.ins['Ürün Adı'].setText(ad)
        self.ins['Kategori'].setText(kategori); self.cmb_birim.setCurrentText(birim)
        self.chk_terazi.setChecked(terazi); self.ins['Alış'].setText(alis_text)
        self.ins['Satış-1'].setText(satis1); self.ins['Satış-2'].setText(satis2)
        self.ins['Stok'].setText(stok); self.ins['KDV Oranı (%)'].setText(kdv_text)
        try:
            self.ins['Alış KDV Dahil'].blockSignals(True)
            self.ins['Alış KDV Dahil'].setText(alis_dahil_text or self._float_text(self._alis_haric_to_dahil(sayi_temizle(alis_text), sayi_temizle(kdv_text))))
            self.ins['Alış KDV Dahil'].blockSignals(False)
        except Exception:
            try: self.ins['Alış KDV Dahil'].blockSignals(False)
            except Exception: pass
        self.resim_path = ultra_resim_yolu_coz(resim) or resim
        ultra_label_resim_goster(self.lbl_resim, self.resim_path, 116, 116, 'Resim Önizleme')

    def kaydet(self):
        barkod = self.ins['Barkod'].text().strip(); ad = self.ins['Ürün Adı'].text().strip()
        if not barkod or not ad: QMessageBox.warning(self, 'Yok Veri', 'Barkod ve ürün adı boş olamaz.'); return
        kdv = tamsayi_temizle(self.ins['KDV Oranı (%)'].text())
        if self._alis_last_source == 'dahil':
            alis = self._alis_dahil_to_haric(sayi_temizle(self.ins['Alış KDV Dahil'].text()), kdv)
            self.ins['Alış'].blockSignals(True); self.ins['Alış'].setText(self._float_text(alis)); self.ins['Alış'].blockSignals(False)
        else:
            alis = sayi_temizle(self.ins['Alış'].text())
            self.ins['Alış KDV Dahil'].blockSignals(True); self.ins['Alış KDV Dahil'].setText(self._float_text(self._alis_haric_to_dahil(alis, kdv))); self.ins['Alış KDV Dahil'].blockSignals(False)
        satis1 = sayi_temizle(self.ins['Satış-1'].text()); satis2 = sayi_temizle(self.ins['Satış-2'].text())
        stok = sayi_temizle(self.ins['Stok'].text())
        if min(float(alis), float(satis1), float(satis2), float(stok), float(kdv)) < 0:
            QMessageBox.warning(self, 'Hatalı Veri', 'Negatif değer girilemez.'); return
        resim = self.resim_path
        if resim and os.path.exists(resim) and img_dir and not str(resim).startswith(img_dir):
            try: resim = kopyala_resim(resim)
            except Exception: pass
        self.db.cursor.execute('INSERT OR REPLACE INTO urunler (barkod, ad, kategori, birim, terazi, alis, satis1, satis2, stok, kdv, resim_yolu) VALUES (?,?,?,?,?,?,?,?,?,?,?)', (barkod, ad, self.ins['Kategori'].text().strip(), self.cmb_birim.currentText(), 1 if self.chk_terazi.isChecked() else 0, float(alis), float(satis1), float(satis2), float(stok), int(kdv), resim))
        self.db.conn.commit(); self.listele()
        try: self.satis_ekrani.hizli_yukle()
        except Exception: pass
        self.temizle()
        try: getattr(self.window(), 'anlik_ekran_guncelle', lambda: None)()
        except Exception: pass

    def excel_aktar(self):
        if not _PANDAS_YUKLU: QMessageBox.warning(self, 'Uyarı', 'Excel işlemleri için pandas gereklidir.'); return
        f, _ = QFileDialog.getOpenFileName(self, 'Excel Seç', '', 'Excel (*.xlsx *.xls)')
        if not f: return
        try:
            df = pd.read_excel(f, dtype=str); harita = {normalize_header(c): c for c in df.columns}
            synonyms = {'barkod':['barkod','barcode','stokkodu','urunkodu'],'ad':['urunadi','urunad','adi','ad','urunismi','urun'],'kategori':['kategori','grup','category'],'birim':['birim','unit','olcubirimi'],'terazi':['terazi','scale','teraziurunu'],'alis':['alis','alisfiyati','maliyet','alim'],'satis1':['satis1','fiyat1','satisfiyat1','satis'],'satis2':['satis2','fiyat2','satisfiyat2','toptan'],'stok':['stok','miktar','adet','quantity'],'kdv':['kdv','kdvorani','kdvyuzde','vat'],'resim':['resim','resimyolu','gorsel','image','imagepath']}
            bulunan = {}
            for hedef, adaylar in synonyms.items():
                for aday in adaylar:
                    if aday in harita: bulunan[hedef] = harita[aday]; break
            if 'barkod' not in bulunan or 'ad' not in bulunan:
                QMessageBox.critical(self, 'Hata', 'Excel başlıkları tanınmadı. En az Barkod ve Ürün Adı sütunları olmalı.'); return
            sayac = 0
            for _, r in df.iterrows():
                barkod = str(r[bulunan['barkod']]).strip() if bulunan.get('barkod') else ''
                ad = str(r[bulunan['ad']]).strip() if bulunan.get('ad') else ''
                if barkod.lower() == 'nan' or not barkod or ad.lower() == 'nan' or not ad: continue
                kategori = str(r[bulunan['kategori']]).strip() if bulunan.get('kategori') and pd.notna(r[bulunan['kategori']]) else ''
                birim = str(r[bulunan['birim']]).strip() if bulunan.get('birim') and pd.notna(r[bulunan['birim']]) else 'adet'
                terazi = 1 if bulunan.get('terazi') and str(r[bulunan['terazi']]).strip().lower() in ('1','evet','true','yes') else 0
                alis = sayi_temizle(r[bulunan['alis']]) if bulunan.get('alis') else 0
                satis1 = sayi_temizle(r[bulunan['satis1']]) if bulunan.get('satis1') else 0
                satis2 = sayi_temizle(r[bulunan['satis2']]) if bulunan.get('satis2') else satis1
                stok = sayi_temizle(r[bulunan['stok']]) if bulunan.get('stok') else 0
                kdv = tamsayi_temizle(r[bulunan['kdv']]) if bulunan.get('kdv') else 20
                resim = ''
                if bulunan.get('resim') and pd.notna(r[bulunan['resim']]):
                    aday_resim = str(r[bulunan['resim']]).strip()
                    if aday_resim and os.path.exists(aday_resim):
                        try: resim = kopyala_resim(aday_resim)
                        except Exception: resim = aday_resim
                self.db.cursor.execute('INSERT OR REPLACE INTO urunler (barkod, ad, kategori, birim, terazi, alis, satis1, satis2, stok, kdv, resim_yolu) VALUES (?,?,?,?,?,?,?,?,?,?,?)', (barkod, ad, kategori, birim, terazi, alis, satis1, satis2, stok, kdv, resim))
                sayac += 1
            self.db.conn.commit(); self.listele()
            try: self.satis_ekrani.hizli_yukle()
            except Exception: pass
            try: getattr(self.window(), 'anlik_ekran_guncelle', lambda: None)()
            except Exception: pass
            QMessageBox.information(self, 'Tamam', f'{sayac} ürün yüklendi.')
        except Exception as e:
            QMessageBox.critical(self, 'Hata', str(e))

    def excel_disari_aktar(self):
        if not _PANDAS_YUKLU: QMessageBox.warning(self, 'Uyarı', 'Excel işlemleri için pandas gereklidir.'); return
        path, _ = QFileDialog.getSaveFileName(self, 'Ürünleri Excel Olarak Kaydet', 'urunler.xlsx', 'Excel Files (*.xlsx)')
        if not path: return
        try:
            self.db.cursor.execute('SELECT barkod, ad, kategori, birim, terazi, alis, satis1, satis2, stok, kdv, resim_yolu FROM urunler ORDER BY ad')
            veriler = self.db.cursor.fetchall()
            veriler_yeni = []
            for barkod, ad, kategori, birim, terazi, alis, satis1, satis2, stok, kdv, resim_yolu in veriler:
                try: alis_dahil = f"{float(alis) * (1.0 + float(kdv) / 100.0):.2f}"
                except Exception: alis_dahil = ''
                veriler_yeni.append([barkod, ad, kategori, birim, terazi, alis, alis_dahil, satis1, satis2, stok, kdv, resim_yolu])
            df = pd.DataFrame(veriler_yeni, columns=['Barkod','Ürün Adı','Kategori','Birim','Terazi','Alış (KDV Hariç)','Alış (KDV Dahil)','Satış-1','Satış-2','Stok','KDV','Resim'])
            df.to_excel(path, index=False)
            QMessageBox.information(self, 'Başarılı', 'Tüm ürünler Excel dosyasına aktarıldı.')
        except Exception as e:
            QMessageBox.critical(self, 'Hata', str(e))

    def sil(self):
        bk = self.ins['Barkod'].text().strip()
        if not bk: QMessageBox.warning(self, 'Uyarı', 'Silmek için ürün seçin.'); return
        if QMessageBox.question(self, 'SİL', 'Silinsin mi?') == QMessageBox.StandardButton.Yes:
            self.db.cursor.execute('DELETE FROM urunler WHERE barkod=?', (bk,))
            try: self.db.cursor.execute("UPDATE hizli_tuslar SET barkod='', ad='', resim_yolu='' WHERE barkod=?", (bk,))
            except Exception: pass
            self.db.conn.commit(); self.listele()
            try: self.satis_ekrani.hizli_yukle()
            except Exception: pass
            self.temizle()
            try: getattr(self.window(), 'anlik_ekran_guncelle', lambda: None)()
            except Exception: pass

    def temizle(self):
        for k in list(self.ins.keys()): self.ins[k].clear()
        self.cmb_birim.setCurrentText('adet'); self.chk_terazi.setChecked(False)
        self.resim_path = ''; self.lbl_resim.clear(); self.lbl_resim.setText('Resim Önizleme')
        self._alis_last_source = 'haric'
        self.ins['KDV Oranı (%)'].setText('20')
        self.ins['Alış'].setText('0.00'); self.ins['Alış KDV Dahil'].setText('0.00')

    def listele(self):
        txt = self.ara_kutusu.text().strip()
        self.db.cursor.execute('SELECT barkod, ad, kategori, birim, terazi, alis, satis1, satis2, stok, kdv, resim_yolu FROM urunler WHERE ad LIKE ? OR barkod LIKE ? ORDER BY ad', (f'%{txt}%', f'%{txt}%'))
        self.tablo.setRowCount(0)
        for r in self.db.cursor.fetchall():
            barkod, ad, kategori, birim, terazi, alis, satis1, satis2, stok, kdv, resim_yolu = r
            alis = 0 if alis in (None, '') else alis; kdv = 0 if kdv in (None, '') else kdv
            try: alis_dahil_text = f"{float(alis) * (1.0 + float(kdv) / 100.0):.2f}"
            except Exception: alis_dahil_text = ''
            row = self.tablo.rowCount(); self.tablo.insertRow(row)
            values = [barkod, ad, kategori, birim, terazi, alis, alis_dahil_text, satis1, satis2, stok, kdv, resim_yolu]
            for i, v in enumerate(values):
                self.tablo.setItem(row, i, QTableWidgetItem(str(v or '')))
