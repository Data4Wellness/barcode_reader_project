"""
Satış ile ilgili diyaloglar.

ParcaliOdemeDialog  — parçalı ödeme (nakit + kredi + paket + veresiye)
BekleyenSepetDialog — bekleyen müşteri sepetleri listesi
"""

try:
    from PyQt6.QtCore import Qt, QEvent
    from PyQt6.QtWidgets import (
        QDialog,
        QDialogButtonBox,
        QFormLayout,
        QGridLayout,
        QHBoxLayout,
        QHeaderView,
        QLabel,
        QLineEdit,
        QMessageBox,
        QPushButton,
        QTableWidget,
        QTableWidgetItem,
        QVBoxLayout,
    )
    _PYQT6_YUKLU = True
except ImportError:
    _PYQT6_YUKLU = False
    Qt = QEvent = None
    QDialog = QDialogButtonBox = QFormLayout = QGridLayout = object
    QHBoxLayout = QHeaderView = QLabel = QLineEdit = QMessageBox = object
    QPushButton = QTableWidget = QTableWidgetItem = QVBoxLayout = object


class ParcaliOdemeDialog(QDialog):
    def __init__(self, toplam_tutar, parent=None):
        super().__init__(parent)
        self.toplam_tutar = float(toplam_tutar or 0)
        self.sonuc = None
        self.aktif_giris = None
        self.setWindowTitle('Parçalı Ödeme')
        self.setMinimumWidth(760)
        self.setStyleSheet(
            'QLineEdit{background:white;color:#0f172a;border:2px solid #cbd5e1;border-radius:8px;padding:10px;font-size:22px;font-weight:bold;}'
            'QLineEdit:focus{border:2px solid #2563eb;background:#eff6ff;}'
            'QPushButton#keypad_num{background:white;color:#0f172a;border:1px solid #cbd5e1;border-radius:10px;font-size:20px;font-weight:bold;min-height:52px;}'
            'QPushButton#keypad_num:hover{background:#eff6ff;color:#0f172a;border:1px solid #93c5fd;}'
            'QPushButton#keypad_num:pressed{background:#dbeafe;color:#0f172a;border:1px solid #60a5fa;}'
            'QPushButton#keypad_ok{background:#2563eb;color:white;border:1px solid #1d4ed8;border-radius:10px;font-size:20px;font-weight:bold;min-height:52px;}'
            'QPushButton#keypad_ok:hover{background:#1d4ed8;border:1px solid #1e40af;}'
            'QPushButton#keypad_ok:pressed{background:#1e40af;border:1px solid #1e3a8a;}'
            'QPushButton#keypad_danger{background:#ef4444;color:white;border:1px solid #dc2626;border-radius:10px;font-size:18px;font-weight:bold;min-height:52px;}'
            'QPushButton#keypad_danger:hover{background:#dc2626;border:1px solid #b91c1c;}'
            'QPushButton#keypad_danger:pressed{background:#b91c1c;border:1px solid #991b1b;}'
            'QPushButton#keypad_muted{background:#e2e8f0;color:#334155;border:1px solid #cbd5e1;border-radius:10px;font-size:18px;font-weight:bold;min-height:52px;}'
            'QPushButton#keypad_muted:hover{background:#cbd5e1;color:#0f172a;border:1px solid #94a3b8;}'
            'QPushButton#keypad_muted:pressed{background:#94a3b8;color:#0f172a;border:1px solid #64748b;}'
        )

        ana = QHBoxLayout(self)
        ana.setContentsMargins(12, 12, 12, 12)
        ana.setSpacing(12)

        sol = QVBoxLayout()
        sol.setSpacing(10)
        self.lbl_toplam = QLabel(f"Sepet Toplamı: {self.toplam_tutar:.2f} TL")
        self.lbl_toplam.setStyleSheet('font-size:18px;font-weight:bold;color:#2c3e50;')
        sol.addWidget(self.lbl_toplam)

        form = QFormLayout()
        form.setSpacing(10)
        self.inp_nakit = QLineEdit('0')
        self.inp_kredi = QLineEdit('0')
        self.inp_paket = QLineEdit('0')
        self.inp_veresiye = QLineEdit('0')
        self._odeme_inputlari = [self.inp_nakit, self.inp_kredi, self.inp_paket, self.inp_veresiye]
        for inp in self._odeme_inputlari:
            try:
                inp.setAlignment(Qt.AlignmentFlag.AlignRight)
                inp.installEventFilter(self)
            except Exception:
                pass
            inp.textChanged.connect(self.ozet_guncelle)
        form.addRow('Nakit:', self.inp_nakit)
        form.addRow('Kredi Kartı:', self.inp_kredi)
        form.addRow('Paket:', self.inp_paket)
        form.addRow('Veresiye:', self.inp_veresiye)
        sol.addLayout(form)

        self.lbl_aktif = QLabel('Aktif Alan: Nakit')
        self.lbl_aktif.setStyleSheet('color:#475569;font-weight:bold;')
        sol.addWidget(self.lbl_aktif)

        self.lbl_ozet = QLabel('')
        self.lbl_ozet.setStyleSheet('font-weight:bold;color:#8e44ad;')
        sol.addWidget(self.lbl_ozet)

        btnler = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        btnler.accepted.connect(self.kabul_et)
        btnler.rejected.connect(self.reject)
        sol.addWidget(btnler)
        sol.addStretch(1)
        ana.addLayout(sol, 55)

        sag = QVBoxLayout()
        sag.setSpacing(8)
        lbl_klavye = QLabel('Klavye')
        lbl_klavye.setStyleSheet('font-size:16px;font-weight:bold;color:#1e293b;')
        sag.addWidget(lbl_klavye)

        grid = QGridLayout()
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(8)
        for yazi, rr, cc in [
            ('7', 0, 0), ('8', 0, 1), ('9', 0, 2),
            ('4', 1, 0), ('5', 1, 1), ('6', 1, 2),
            ('1', 2, 0), ('2', 2, 1), ('3', 2, 2),
            ('0', 3, 0), ('00', 3, 1), (',', 3, 2),
        ]:
            btn = QPushButton(yazi)
            btn.setObjectName('keypad_num')
            btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            btn.clicked.connect(lambda _=False, v=yazi: self._keypad_ekle(v))
            grid.addWidget(btn, rr, cc)

        btn_sil = QPushButton('Sil')
        btn_sil.setObjectName('keypad_muted')
        btn_sil.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_sil.clicked.connect(self._keypad_sil)
        grid.addWidget(btn_sil, 4, 0)

        btn_temizle = QPushButton('Temizle')
        btn_temizle.setObjectName('keypad_danger')
        btn_temizle.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_temizle.clicked.connect(self._keypad_temizle)
        grid.addWidget(btn_temizle, 4, 1)

        btn_tamam = QPushButton('Tamam')
        btn_tamam.setObjectName('keypad_ok')
        btn_tamam.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_tamam.clicked.connect(self.kabul_et)
        grid.addWidget(btn_tamam, 4, 2)

        sag.addLayout(grid)
        sag.addStretch(1)
        ana.addLayout(sag, 45)

        self._aktif_giris_ata(self.inp_nakit)
        self.ozet_guncelle()

    def eventFilter(self, obj, event):
        try:
            if obj in getattr(self, '_odeme_inputlari', []):
                et = event.type()
                if et in (
                    QEvent.Type.FocusIn,
                    QEvent.Type.MouseButtonPress,
                    QEvent.Type.MouseButtonDblClick,
                ):
                    self._aktif_giris_ata(obj)
        except Exception:
            pass
        return super().eventFilter(obj, event)

    def _aktif_giris_ata(self, widget):
        self.aktif_giris = widget
        try:
            isim = {
                self.inp_nakit: 'Nakit',
                self.inp_kredi: 'Kredi Kartı',
                self.inp_paket: 'Paket',
                self.inp_veresiye: 'Veresiye',
            }.get(widget, '-')
            self.lbl_aktif.setText(f'Aktif Alan: {isim}')
        except Exception:
            pass
        try:
            widget.setFocus()
        except Exception:
            pass

    def _hedef_input(self):
        try:
            fw = self.focusWidget()
            if fw in getattr(self, '_odeme_inputlari', []):
                self.aktif_giris = fw
                return fw
        except Exception:
            pass
        return self.aktif_giris or self.inp_nakit

    def _keypad_ekle(self, parca):
        hedef = self._hedef_input()
        if hedef is None:
            return
        txt = (hedef.text() or '').strip()
        if parca == ',':
            if ',' in txt or '.' in txt:
                return
            txt = ('0' if not txt else txt) + ','
        else:
            if txt == '0' and parca != '00':
                txt = ''
            txt += str(parca)
        hedef.setText(txt)
        self._aktif_giris_ata(hedef)

    def _keypad_sil(self):
        hedef = self._hedef_input()
        if hedef is None:
            return
        hedef.setText((hedef.text() or '')[:-1])
        self._aktif_giris_ata(hedef)

    def _keypad_temizle(self):
        hedef = self._hedef_input()
        if hedef is None:
            return
        hedef.clear()
        self._aktif_giris_ata(hedef)

    def _deger(self, widget):
        try:
            return float(str(widget.text() or '0').replace(',', '.'))
        except Exception:
            return 0.0

    def ozet_guncelle(self):
        nakit = self._deger(self.inp_nakit)
        kredi = self._deger(self.inp_kredi)
        paket = self._deger(self.inp_paket)
        veresiye = self._deger(self.inp_veresiye)
        toplam = nakit + kredi + paket + veresiye
        kalan = self.toplam_tutar - toplam
        self.lbl_ozet.setText(f'Toplam Ödeme: {toplam:.2f} TL | Kalan: {kalan:.2f} TL')

    def kabul_et(self):
        nakit = self._deger(self.inp_nakit)
        kredi = self._deger(self.inp_kredi)
        paket = self._deger(self.inp_paket)
        veresiye = self._deger(self.inp_veresiye)
        toplam = round(nakit + kredi + paket + veresiye, 2)
        hedef = round(self.toplam_tutar, 2)
        if toplam <= 0:
            QMessageBox.warning(self, 'Uyarı', 'En az bir ödeme tutarı girin.')
            return
        if abs(toplam - hedef) > 0.01:
            QMessageBox.warning(
                self,
                'Uyarı',
                f'Parçalı ödeme toplamı sepet tutarı ile aynı olmalı.\n'
                f'Sepet: {hedef:.2f} TL\nÖdeme: {toplam:.2f} TL',
            )
            return
        self.sonuc = {
            'NAKİT': round(nakit, 2),
            'KREDİ KARTI': round(kredi, 2),
            'PAKET': round(paket, 2),
            'VERESİYE': round(veresiye, 2),
        }
        self.accept()


class BekleyenSepetDialog(QDialog):
    def __init__(self, bekleyenler, parent=None):
        super().__init__(parent)
        self.setWindowTitle('Bekleyen Müşteriler')
        self.resize(700, 420)
        self.secili_index = None
        self.bekleyenler = bekleyenler

        lay = QVBoxLayout(self)
        lbl = QLabel('Bekleyen müşteriler listesi — çift tıklayınca satış ekranına aktarılır')
        lbl.setStyleSheet('font-size:14px;font-weight:bold;')
        lay.addWidget(lbl)

        self.tablo = QTableWidget(0, 3)
        self.tablo.setHorizontalHeaderLabels(['No', 'Müşteri / Sepet Adı', 'Ürün Sayısı'])
        self.tablo.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tablo.setAlternatingRowColors(True)
        self.tablo.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tablo.doubleClicked.connect(self.sec_ve_kapat)
        lay.addWidget(self.tablo)

        alt = QHBoxLayout()
        self.btn_aktar = QPushButton('↩ SATIŞA AKTAR')
        self.btn_sil = QPushButton('🗑️ SEÇİLİYİ SİL')
        self.btn_kapat = QPushButton('KAPAT')
        self.btn_aktar.clicked.connect(self.sec_ve_kapat)
        self.btn_sil.clicked.connect(self.seciliyi_sil)
        self.btn_kapat.clicked.connect(self.reject)
        alt.addWidget(self.btn_aktar)
        alt.addWidget(self.btn_sil)
        alt.addStretch(1)
        alt.addWidget(self.btn_kapat)
        lay.addLayout(alt)

        self.listele()

    def listele(self):
        self.tablo.setRowCount(0)
        for i, kayit in enumerate(self.bekleyenler, start=1):
            row = self.tablo.rowCount()
            self.tablo.insertRow(row)
            self.tablo.setItem(row, 0, QTableWidgetItem(str(i)))
            self.tablo.setItem(row, 1, QTableWidgetItem(str(kayit.get('ad', 'Bekleyen'))))
            self.tablo.setItem(row, 2, QTableWidgetItem(str(len(kayit.get('sepet', [])))))

    def sec_ve_kapat(self):
        row = self.tablo.currentRow()
        if row < 0:
            QMessageBox.warning(self, 'Uyarı', 'Lütfen bekleyen müşteri seçin.')
            return
        self.secili_index = row
        self.accept()

    def seciliyi_sil(self):
        row = self.tablo.currentRow()
        if row < 0:
            QMessageBox.warning(self, 'Uyarı', 'Silmek için seçim yapın.')
            return
        if (
            QMessageBox.question(self, 'Sil', 'Seçili bekleyen kayıt silinsin mi?')
            != QMessageBox.StandardButton.Yes
        ):
            return
        self.bekleyenler.pop(row)
        self.listele()
