"""
Ürün ile ilgili diyalog sınıfları.

YeniUrunDialog  — yeni ürün ekleme / düzenleme formu
UrunAramaDialog — barkod / isim ile ürün arama
"""

import re

try:
    from PyQt6.QtCore import Qt
    from PyQt6.QtGui import QPixmap
    from PyQt6.QtWidgets import (
        QCheckBox,
        QComboBox,
        QDialog,
        QDialogButtonBox,
        QFileDialog,
        QFormLayout,
        QHBoxLayout,
        QHeaderView,
        QLabel,
        QLineEdit,
        QPushButton,
        QTableWidget,
        QTableWidgetItem,
        QVBoxLayout,
    )
    _PYQT6_YUKLU = True
except ImportError:
    _PYQT6_YUKLU = False
    Qt = QPixmap = None
    QDialog = QCheckBox = QComboBox = QDialogButtonBox = QFileDialog = object
    QFormLayout = QHBoxLayout = QHeaderView = QLabel = QLineEdit = object
    QPushButton = QTableWidget = QTableWidgetItem = QVBoxLayout = object

from ultrapos.db.database import ultra_next_ean13, ultra_next_scale


class YeniUrunDialog(QDialog):
    def __init__(self, barkod=''):
        super().__init__()
        self.setWindowTitle('Yeni Ürün Ekle')
        self.setMinimumWidth(420)
        self.resim_yolu = ''
        lay = QVBoxLayout(self)
        form = QFormLayout()
        self.inp_barkod = QLineEdit(barkod)
        self.inp_ad = QLineEdit()
        self.inp_kategori = QLineEdit()
        self.inp_birim = QComboBox()
        self.inp_birim.addItems(['adet', 'kg', 'lt', 'paket', 'kutu', 'metre'])
        self.chk_terazi = QCheckBox('Terazi ürünü')
        self.inp_alis = QLineEdit('0')
        self.inp_satis1 = QLineEdit('0')
        self.inp_satis2 = QLineEdit('0')
        self.inp_stok = QLineEdit('0')
        self.inp_kdv = QLineEdit('20')
        form.addRow('Barkod:', self.inp_barkod)
        barkod_btn_lay = QHBoxLayout()
        self.btn_ean13_uret = QPushButton('EAN13 BARKOD OLUŞTUR')
        self.btn_terazi_uret = QPushButton('TERAZİ BARKODU OLUŞTUR')
        self.btn_ean13_uret.setMinimumHeight(36)
        self.btn_terazi_uret.setMinimumHeight(36)
        self.btn_ean13_uret.setStyleSheet(
            'background:#2980b9;color:white;font-weight:bold;border:none;'
            'border-radius:0px;padding:6px 10px;'
        )
        self.btn_terazi_uret.setStyleSheet(
            'background:#16a085;color:white;font-weight:bold;border:none;'
            'border-radius:0px;padding:6px 10px;'
        )
        self.btn_ean13_uret.clicked.connect(
            lambda: self.inp_barkod.setText(ultra_next_ean13())
        )
        self.btn_terazi_uret.clicked.connect(
            lambda: (
                self.inp_barkod.setText(ultra_next_scale()),
                self.chk_terazi.setChecked(True),
            )
        )
        barkod_btn_lay.addWidget(self.btn_ean13_uret)
        barkod_btn_lay.addWidget(self.btn_terazi_uret)
        form.addRow('', barkod_btn_lay)
        form.addRow('Ürün Adı:', self.inp_ad)
        form.addRow('Kategori:', self.inp_kategori)
        form.addRow('Birim:', self.inp_birim)
        form.addRow('', self.chk_terazi)
        form.addRow('Alış (KDV Hariç):', self.inp_alis)
        self.inp_alis_kdvdahil = QLineEdit('0')
        form.addRow('Alış (KDV Dahil):', self.inp_alis_kdvdahil)
        form.addRow('Satış-1:', self.inp_satis1)
        form.addRow('Satış-2:', self.inp_satis2)
        form.addRow('Stok:', self.inp_stok)
        form.addRow('KDV:', self.inp_kdv)

        self._alis_sync_lock = False
        self._alis_last_source = 'haric'
        self.inp_alis.textChanged.connect(
            lambda _=None: setattr(self, '_alis_last_source', 'haric')
        )
        self.inp_alis.textChanged.connect(self.alis_haric_degisti)
        self.inp_alis_kdvdahil.textChanged.connect(
            lambda _=None: setattr(self, '_alis_last_source', 'dahil')
        )
        self.inp_alis_kdvdahil.textChanged.connect(self.alis_dahil_degisti)
        self.inp_kdv.textChanged.connect(self.kdv_degisti)

        lay.addLayout(form)
        rlay = QHBoxLayout()
        self.lbl = QLabel('Resim Yok')
        self.lbl.setFixedSize(100, 100)
        self.lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl.setStyleSheet('border:1px solid gray;')
        btn = QPushButton('Resim Seç')
        btn.clicked.connect(self.resim_sec)
        rlay.addWidget(self.lbl)
        rlay.addWidget(btn)
        rlay.addStretch()
        lay.addLayout(rlay)
        box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        lay.addWidget(box)

    def yeni_urun(self):
        self.temizle()
        try:
            self.ins['Barkod'].setFocus()
        except Exception:
            pass

    def _dialog_float(self, value):
        try:
            return float(str(value).replace(',', '.').strip() or 0)
        except Exception:
            return 0.0

    def alis_haric_degisti(self):
        if getattr(self, '_alis_sync_lock', False):
            return
        try:
            self._alis_sync_lock = True
            alis = self._dialog_float(self.inp_alis.text())
            kdv = self._dialog_float(self.inp_kdv.text())
            dahil = alis * (1.0 + kdv / 100.0)
            self.inp_alis_kdvdahil.blockSignals(True)
            self.inp_alis_kdvdahil.setText(f"{dahil:.2f}")
            self.inp_alis_kdvdahil.blockSignals(False)
        except Exception:
            try:
                self.inp_alis_kdvdahil.blockSignals(False)
            except Exception:
                pass
        finally:
            self._alis_sync_lock = False

    def alis_dahil_degisti(self):
        if getattr(self, '_alis_sync_lock', False):
            return
        try:
            self._alis_sync_lock = True
            dahil = self._dialog_float(self.inp_alis_kdvdahil.text())
            kdv = self._dialog_float(self.inp_kdv.text())
            katsayi = 1.0 + kdv / 100.0
            haric = (dahil / katsayi) if katsayi > 0 else 0.0
            self.inp_alis.blockSignals(True)
            self.inp_alis.setText(f"{haric:.2f}")
            self.inp_alis.blockSignals(False)
        except Exception:
            try:
                self.inp_alis.blockSignals(False)
            except Exception:
                pass
        finally:
            self._alis_sync_lock = False

    def kdv_degisti(self):
        try:
            if getattr(self, '_alis_last_source', 'haric') == 'dahil':
                self.alis_dahil_degisti()
            else:
                self.alis_haric_degisti()
        except Exception:
            pass

    def resim_sec(self):
        f, _ = QFileDialog.getOpenFileName(
            self, 'Resim Seç', '', 'Resimler (*.png *.jpg *.jpeg *.webp)'
        )
        if f:
            self.resim_yolu = f
            self.lbl.setPixmap(
                QPixmap(f).scaled(
                    96, 96,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )


class UrunAramaDialog(QDialog):
    def __init__(self, db, parent=None):
        super().__init__(parent)
        self.db = db
        self.secili_barkod = None
        self.setWindowTitle('Ürün Ara')
        self.resize(900, 520)

        lay = QVBoxLayout(self)
        ust = QHBoxLayout()
        self.inp_ara = QLineEdit()
        self.inp_ara.setPlaceholderText('Ürün adı veya barkod ile ara...')
        self.inp_ara.textChanged.connect(self.listele)
        btn_sec = QPushButton('SEÇ')
        btn_sec.clicked.connect(self.sec)
        ust.addWidget(self.inp_ara, 1)
        ust.addWidget(btn_sec)
        lay.addLayout(ust)

        self.tablo = QTableWidget(0, 6)
        self.tablo.setHorizontalHeaderLabels(
            ['Barkod', 'Ürün Adı', 'Kategori', 'Birim', 'Fiyat-1', 'Stok']
        )
        self.tablo.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tablo.setAlternatingRowColors(True)
        self.tablo.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tablo.doubleClicked.connect(self.sec)
        self.urun_barkodlari = []
        lay.addWidget(self.tablo)

        alt = QHBoxLayout()
        btn_kapat = QPushButton('KAPAT')
        btn_kapat.clicked.connect(self.kapat_tiklandi)
        alt.addStretch(1)
        alt.addWidget(btn_kapat)
        lay.addLayout(alt)

        self.listele()
        self.inp_ara.setFocus()

    def listele(self):
        ara = self.inp_ara.text().strip()
        parcalar = [x for x in re.split(r'\s+', ara) if x]
        q = "SELECT barkod, ad, kategori, birim, satis1, stok FROM urunler WHERE 1=1"
        p = []
        for parc in parcalar:
            like = f'%{parc}%'
            q += " AND (barkod LIKE ? OR ad LIKE ? OR kategori LIKE ?)"
            p.extend([like, like, like])
        q += (
            " ORDER BY CASE WHEN barkod=? THEN 0 WHEN barkod LIKE ? THEN 1 "
            "WHEN ad LIKE ? THEN 2 ELSE 3 END, ad LIMIT 300"
        )
        p.extend([ara, f'{ara}%', f'%{ara}%'])
        self.db.cursor.execute(q, p)
        kayitlar = self.db.cursor.fetchall()
        self.tablo.setRowCount(0)
        self.urun_barkodlari = []
        for r in kayitlar:
            row = self.tablo.rowCount()
            self.tablo.insertRow(row)
            self.urun_barkodlari.append(str(r[0]))
            for i, v in enumerate(r):
                if i == 4:
                    val = f"{float(v or 0):.2f}"
                elif i == 5:
                    val = f"{float(v or 0):.3f}".rstrip('0').rstrip('.')
                else:
                    val = str(v or '')
                self.tablo.setItem(row, i, QTableWidgetItem(val))

    def sec(self, *_):
        row = self.tablo.currentRow()
        if row < 0 and self.tablo.rowCount() > 0:
            row = 0
            self.tablo.selectRow(0)
        if row < 0:
            return
        item = self.tablo.item(row, 0)
        if not item:
            return
        self.secili_barkod = item.text()
        self.accept()

    def kapat_tiklandi(self):
        self.reject()
