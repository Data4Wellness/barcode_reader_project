"""
Rapor ekranı — satış raporları, gün sonu, PDF/Excel export.
"""
from datetime import datetime

try:
    import pandas as pd
    _PANDAS_YUKLU = True
except ImportError:
    pd = None
    _PANDAS_YUKLU = False

try:
    from PyQt6.QtCore import Qt, QDate
    from PyQt6.QtWidgets import (
        QWidget,
        QVBoxLayout,
        QHBoxLayout,
        QLabel,
        QPushButton,
        QLineEdit,
        QComboBox,
        QTableWidget,
        QTableWidgetItem,
        QHeaderView,
        QFrame,
        QFileDialog,
        QInputDialog,
        QMessageBox,
        QMenu,
        QDateEdit,
    )
    try:
        from PyQt6.QtPrintSupport import QPrinter, QPrinterInfo
        from PyQt6.QtGui import QTextDocument, QPageLayout, QPageSize, QMarginsF
        try:
            from PyQt6.QtCore import QSizeF
        except ImportError:
            from PyQt6.QtGui import QSizeF
        _PRINT_YUKLU = True
    except ImportError:
        QPrinter = QPrinterInfo = None
        QTextDocument = QPageLayout = QPageSize = QMarginsF = QSizeF = None
        _PRINT_YUKLU = False
    _PYQT6_YUKLU = True
except ImportError:
    _PYQT6_YUKLU = False
    Qt = QDate = None
    QWidget = QVBoxLayout = QHBoxLayout = object
    QLabel = QPushButton = QLineEdit = QComboBox = object
    QTableWidget = QTableWidgetItem = QHeaderView = QFrame = object
    QFileDialog = QInputDialog = QMessageBox = QMenu = QDateEdit = object
    QPrinter = QPrinterInfo = QTextDocument = QPageLayout = QPageSize = QMarginsF = QSizeF = None
    _PRINT_YUKLU = False

try:
    from ultrapos.core.data_utils import _ultra_guvenli_widget_text
except Exception:
    def _ultra_guvenli_widget_text(widget, default=''):
        try:
            return widget.text().strip() if widget else default
        except Exception:
            return default


class RaporEkrani(QWidget):

    def __init__(self, db):
        super().__init__()
        self.db = db
        lay = QVBoxLayout(self)

        self.setStyleSheet("""
            QFrame#kart{background:#f8fafc;border:1px solid #d9e2ec;}
            QLabel#kartBaslik{color:#5b6b7a;font-size:12px;font-weight:bold;}
            QHeaderView::section{background:#34495e;color:white;font-weight:bold;padding:6px;border:none;}
        """)

        ust = QHBoxLayout()
        self.d1 = QDateEdit()
        self.d1.setDate(QDate.currentDate())
        self.d1.setCalendarPopup(True)
        self.d2 = QDateEdit()
        self.d2.setDate(QDate.currentDate())
        self.d2.setCalendarPopup(True)
        self.combo_odeme = QComboBox()
        self.combo_odeme.addItems(['HEPSİ', 'NAKİT', 'KREDİ KARTI', 'PAKET', 'VERESİYE'])
        self.combo_kullanici = QComboBox()
        self.combo_kullanici.addItem('TÜM KULLANICILAR')
        self.combo_donem = QComboBox()
        self.combo_donem.addItems(['Özel Aralık', 'Bugün', 'Bu Ay', 'Bu Yıl', 'Son 3 Ay', 'Son 6 Ay'])
        self.combo_donem.currentTextChanged.connect(self.donem_degisti)
        self.combo_kullanici.currentTextChanged.connect(lambda _=None: self.listele())
        self.combo_odeme.currentTextChanged.connect(lambda _=None: self.listele())
        btn_rapor = QPushButton('📊 RAPORLA')
        btn_rapor.clicked.connect(self.listele)
        self.btn_gun_sonu = QPushButton('🌙 GÜN SONU RAPORU')
        self.btn_gun_sonu.clicked.connect(self.gun_sonu_raporu)
        self.btn_gun_sonu_yazdir = QPushButton('🖨 GÜN SONU YAZDIR')
        self.btn_gun_sonu_yazdir.clicked.connect(self.gun_sonu_yazdir)
        self.btn_excel = QPushButton('📁 EXCEL')
        self.btn_excel.clicked.connect(self.excel_aktar)
        self.btn_pdf = QPushButton('📕 PDF')
        self.btn_pdf.clicked.connect(self.pdf_aktar)
        ust.addWidget(QLabel('Dönem:'))
        ust.addWidget(self.combo_donem)
        ust.addWidget(QLabel('Tarih:'))
        ust.addWidget(self.d1)
        ust.addWidget(self.d2)
        ust.addWidget(QLabel('Ödeme:'))
        ust.addWidget(self.combo_odeme)
        ust.addWidget(QLabel('Kullanıcı:'))
        ust.addWidget(self.combo_kullanici)
        ust.addWidget(btn_rapor)
        ust.addWidget(self.btn_gun_sonu)
        ust.addWidget(self.btn_gun_sonu_yazdir)
        ust.addWidget(self.btn_excel)
        ust.addWidget(self.btn_pdf)
        lay.addLayout(ust)

        kart_lay = QHBoxLayout()
        self.kart_ciro = self.kart_olustur('TOPLAM CIRO', '0.00 TL')
        self.kart_kar = self.kart_olustur('TOPLAM KAR', '0.00 TL')
        self.kart_adet = self.kart_olustur('TOPLAM MİKTAR', '0')
        self.kart_ortalama = self.kart_olustur('ORT. SEPET', '0.00 TL')
        self.lbl_ciro = self.kart_ciro.findChild(QLabel, 'deger')
        self.lbl_kar = self.kart_kar.findChild(QLabel, 'deger')
        self.lbl_adet = self.kart_adet.findChild(QLabel, 'deger')
        self.lbl_ortalama = self.kart_ortalama.findChild(QLabel, 'deger')
        for kart in [self.kart_ciro, self.kart_kar, self.kart_adet, self.kart_ortalama]:
            kart_lay.addWidget(kart)
        lay.addLayout(kart_lay)

        dagilim = QHBoxLayout()
        self.kart_nakit = self.kart_olustur('NAKİT', '0.00 TL', min_h=82)
        self.kart_kredi = self.kart_olustur('KREDİ KARTI', '0.00 TL', min_h=82)
        self.kart_paket = self.kart_olustur('PAKET', '0.00 TL', min_h=82)
        self.kart_veresiye = self.kart_olustur('VERESİYE', '0.00 TL', min_h=82)
        self.lbl_nakit = self.kart_nakit.findChild(QLabel, 'deger')
        self.lbl_kredi = self.kart_kredi.findChild(QLabel, 'deger')
        self.lbl_paket = self.kart_paket.findChild(QLabel, 'deger')
        self.lbl_veresiye = self.kart_veresiye.findChild(QLabel, 'deger')
        for kart in [self.kart_nakit, self.kart_kredi, self.kart_paket, self.kart_veresiye]:
            dagilim.addWidget(kart)
        lay.addLayout(dagilim)

        analiz = QHBoxLayout()
        self.lbl_ozet = QLabel('Özet: -')
        self.lbl_ozet.setStyleSheet('color:#34495e;font-weight:bold;padding:4px 0;')
        analiz.addWidget(self.lbl_ozet, 2)

        self.kart_cok_satan = self.kart_olustur('EN ÇOK SATAN', '-')
        self.kart_cok_kar = self.kart_olustur('EN ÇOK KAR', '-')
        self.lbl_cok_satan = self.kart_cok_satan.findChild(QLabel, 'deger')
        self.lbl_cok_kar = self.kart_cok_kar.findChild(QLabel, 'deger')
        self.lbl_cok_satan.setStyleSheet('color:#1f2d3d;font-size:16px;font-weight:bold;')
        self.lbl_cok_kar.setStyleSheet('color:#1f2d3d;font-size:16px;font-weight:bold;')
        analiz.addWidget(self.kart_cok_satan, 1)
        analiz.addWidget(self.kart_cok_kar, 1)
        lay.addLayout(analiz)

        gun_sonu_box = QHBoxLayout()
        gun_sonu_box.addWidget(QLabel('Gün Sonu Notu:'))
        self.inp_gun_sonu_not = QLineEdit()
        self.inp_gun_sonu_not.setPlaceholderText('Gün sonu raporuna eklenecek not...')
        gun_sonu_box.addWidget(self.inp_gun_sonu_not)
        lay.addLayout(gun_sonu_box)

        self.tablo = QTableWidget(0, 9)
        self.tablo.setHorizontalHeaderLabels(['Tarih', 'Ürün', 'Adet', 'Toplam', 'Kar', 'Ödeme', 'Müşteri', 'Barkod', 'Kullanıcı'])
        self.tablo.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tablo.setAlternatingRowColors(True)
        self.tablo.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tablo.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tablo.customContextMenuRequested.connect(self.rapor_sag_menu)
        self.tablo.doubleClicked.connect(self.satis_sil)
        self.rapor_kayit_ids = []
        lay.addWidget(self.tablo)

        self.donem_degisti(self.combo_donem.currentText())
        self.kullanicilari_yukle()
        self.listele()

    def kullanicilari_yukle(self):
        try:
            mevcut = self.combo_kullanici.currentText() if hasattr(self, 'combo_kullanici') else 'TÜM KULLANICILAR'
            self.combo_kullanici.blockSignals(True)
            self.combo_kullanici.clear()
            self.combo_kullanici.addItem('TÜM KULLANICILAR')
            self.db.cursor.execute("SELECT DISTINCT TRIM(COALESCE(kullanici_adi,'')) FROM satislar WHERE TRIM(COALESCE(kullanici_adi,''))<>'' ORDER BY kullanici_adi")
            for (ad,) in self.db.cursor.fetchall():
                self.combo_kullanici.addItem(str(ad))
            idx = self.combo_kullanici.findText(mevcut)
            self.combo_kullanici.setCurrentIndex(idx if idx >= 0 else 0)
            self.combo_kullanici.blockSignals(False)
        except Exception:
            pass

    def kart_olustur(self, baslik, deger, min_h=95):
        kart = QFrame()
        kart.setObjectName('kart')
        kart.setMinimumHeight(min_h)
        v = QVBoxLayout(kart)
        ust = QLabel(baslik)
        ust.setObjectName('kartBaslik')
        alt = QLabel(deger)
        alt.setObjectName('deger')
        alt.setStyleSheet('color:#1f2d3d;font-size:24px;font-weight:bold;')
        v.addWidget(ust)
        v.addWidget(alt)
        return kart

    def donem_degisti(self, secim):
        bugun = QDate.currentDate()
        if secim == 'Bugün':
            self.d1.setDate(bugun)
            self.d2.setDate(bugun)
        elif secim == 'Bu Ay':
            self.d1.setDate(QDate(bugun.year(), bugun.month(), 1))
            self.d2.setDate(bugun)
        elif secim == 'Bu Yıl':
            self.d1.setDate(QDate(bugun.year(), 1, 1))
            self.d2.setDate(bugun)
        elif secim == 'Son 3 Ay':
            self.d1.setDate(bugun.addMonths(-3))
            self.d2.setDate(bugun)
        elif secim == 'Son 6 Ay':
            self.d1.setDate(bugun.addMonths(-6))
            self.d2.setDate(bugun)

    def veri_getir(self):
        s = self.d1.date().toString('yyyy-MM-dd') + ' 00:00:00'
        e = self.d2.date().toString('yyyy-MM-dd') + ' 23:59:59'
        sec = self.combo_odeme.currentText()
        sec_kullanici = self.combo_kullanici.currentText() if hasattr(self, 'combo_kullanici') else 'TÜM KULLANICILAR'
        q = "SELECT id, tarih, urun_adi, adet, toplam, kar, odeme_turu, musteri_adi, barkod, COALESCE(kullanici_adi,'') FROM satislar WHERE tarih BETWEEN ? AND ?"
        p = [s, e]
        if sec != 'HEPSİ':
            q += ' AND odeme_turu=?'
            p.append(sec)
        if sec_kullanici != 'TÜM KULLANICILAR':
            q += " AND COALESCE(kullanici_adi,'')=?"
            p.append(sec_kullanici)
        q += ' ORDER BY tarih DESC, id DESC'
        self.db.cursor.execute(q, p)
        return self.db.cursor.fetchall()

    def listele(self):
        data = self.veri_getir()

        self.tablo.setRowCount(0)
        tc = 0.0
        tk = 0.0
        ta = 0.0
        tislem = 0
        dagilim = {'NAKİT': 0.0, 'KREDİ KARTI': 0.0, 'PAKET': 0.0, 'VERESİYE': 0.0}
        urun_adet = {}
        urun_kar = {}

        self.rapor_kayit_ids = []
        for r in data:
            row = self.tablo.rowCount()
            self.tablo.insertRow(row)
            self.rapor_kayit_ids.append(int(r[0]))
            row_vals = [r[1], r[2], r[3], r[4], r[5], r[6], r[7], r[8], r[9]]
            for i, v in enumerate(row_vals):
                self.tablo.setItem(row, i, QTableWidgetItem(str(v)))
            tc += float(r[4] or 0)
            tk += float(r[5] or 0)
            ta += float(r[3] or 0)
            tislem += 1
            urun_ad = str(r[2])
            urun_adet[urun_ad] = urun_adet.get(urun_ad, 0.0) + float(r[3] or 0)
            urun_kar[urun_ad] = urun_kar.get(urun_ad, 0.0) + float(r[5] or 0)
            if str(r[6]) in dagilim:
                dagilim[str(r[6])] += float(r[4] or 0)

        self.lbl_ciro.setText(f'{tc:.2f} TL')
        self.lbl_kar.setText(f'{tk:.2f} TL')
        self.lbl_adet.setText(f'{ta:.3f}'.rstrip('0').rstrip('.'))
        self.lbl_ortalama.setText(f'{(tc / tislem) if tislem else 0:.2f} TL')
        self.lbl_nakit.setText(f"{dagilim['NAKİT']:.2f} TL")
        self.lbl_kredi.setText(f"{dagilim['KREDİ KARTI']:.2f} TL")
        self.lbl_paket.setText(f"{dagilim['PAKET']:.2f} TL")
        self.lbl_veresiye.setText(f"{dagilim['VERESİYE']:.2f} TL")

        oran = (tk / tc * 100.0) if tc > 0 else 0.0
        self.lbl_ozet.setText(f'Özet: Kar Oranı {oran:.2f}% | Ortalama Sepet {(tc / tislem) if tislem else 0:.2f} TL | Dönem {self.combo_donem.currentText()}')

        if urun_adet:
            cok_satan = max(urun_adet.items(), key=lambda x: x[1])
            self.lbl_cok_satan.setText((f"{cok_satan[0][:18]}\n{cok_satan[1]:.3f}").rstrip('0').rstrip('.'))
        else:
            self.lbl_cok_satan.setText('-')

        if urun_kar:
            cok_kar = max(urun_kar.items(), key=lambda x: x[1])
            self.lbl_cok_kar.setText(f"{cok_kar[0][:18]}\n{cok_kar[1]:.2f} TL")
        else:
            self.lbl_cok_kar.setText('-')

    def gun_sonu_yazdir(self):
        if not _PRINT_YUKLU:
            QMessageBox.warning(self, 'Uyarı', 'Yazdırma modülü yüklü değil.')
            return
        onceki = self.combo_donem.currentText()
        self.combo_donem.setCurrentText('Bugün')
        self.listele()

        secim, ok = QInputDialog.getItem(
            self,
            'Yazdır',
            'Yazıcı Tipi:',
            ['80mm Fiş Yazıcı', 'A4 Yazıcı'],
            0,
            False
        )

        if not ok:
            self.combo_donem.setCurrentText(onceki)
            self.listele()
            return

        printer = QPrinter(QPrinter.PrinterMode.HighResolution)

        if secim == '80mm Fiş Yazıcı':
            printer.setPageSize(QPageSize(QPageSize.PageSizeId.Custom))
            try:
                printer.setPageLayout(QPageLayout(QPageSize(QSizeF(80, 180), QPageSize.Unit.Millimeter), QPageLayout.Orientation.Portrait, QMarginsF(2, 2, 2, 2)))
            except Exception:
                pass

            html = f"""
            <div style='font-family:Arial; width:76mm; margin:0 auto; color:#000;'>
                <div style='text-align:center; font-size:18px; font-weight:bold;'>GÜN SONU RAPORU</div>
                <div style='text-align:center; font-size:12px; margin-top:4px; margin-bottom:6px;'>{QDate.currentDate().toString('dd.MM.yyyy')}</div>
                <hr>
                <table style='width:100%; font-size:14px; border-collapse:collapse;'>
                    <tr><td><b>Ciro</b></td><td align='right'><b>{self.lbl_ciro.text()}</b></td></tr>
                    <tr><td><b>Kar</b></td><td align='right'><b>{self.lbl_kar.text()}</b></td></tr>
                    <tr><td><b>Miktar</b></td><td align='right'><b>{self.lbl_adet.text()}</b></td></tr>
                    <tr><td><b>Ort. Sepet</b></td><td align='right'><b>{self.lbl_ortalama.text()}</b></td></tr>
                </table>
                <hr>
                <div style='font-size:15px; font-weight:bold; margin-bottom:4px;'>ÖDEME DAĞILIMI</div>
                <table style='width:100%; font-size:14px; border-collapse:collapse;'>
                    <tr><td>Nakit</td><td align='right'>{self.lbl_nakit.text()}</td></tr>
                    <tr><td>Kart</td><td align='right'>{self.lbl_kredi.text()}</td></tr>
                    <tr><td>Paket</td><td align='right'>{self.lbl_paket.text()}</td></tr>
                    <tr><td>Veresiye</td><td align='right'>{self.lbl_veresiye.text()}</td></tr>
                </table>
                <hr>
                <div style='font-size:15px; font-weight:bold;'>EN ÇOK SATAN</div>
                <div style='font-size:14px; margin-top:3px; margin-bottom:6px;'>{self.lbl_cok_satan.text().replace(chr(10), '<br>')}</div>
                <div style='font-size:15px; font-weight:bold;'>EN ÇOK KAR</div>
                <div style='font-size:14px; margin-top:3px; margin-bottom:6px;'>{self.lbl_cok_kar.text().replace(chr(10), '<br>')}</div>
                <hr>
                <div style='font-size:15px; font-weight:bold;'>NOT</div>
                <div style='font-size:14px; margin-top:3px;'>{_ultra_guvenli_widget_text(getattr(self, 'inp_gun_sonu_not', None)) or '-'}</div>
            </div>
            """
        else:
            html = f"""
            <div style='font-family:Arial;font-size:14px'>
            <h2>GÜN SONU RAPORU</h2>
            <hr>
            <p><b>Toplam Ciro:</b> {self.lbl_ciro.text()}<br>
            <b>Toplam Kar:</b> {self.lbl_kar.text()}<br>
            <b>Toplam Miktar:</b> {self.lbl_adet.text()}<br>
            <b>Ortalama Sepet:</b> {self.lbl_ortalama.text()}</p>

            <h3>Ödeme Dağılımı</h3>
            <p>Nakit: {self.lbl_nakit.text()}<br>
            Kredi Kartı: {self.lbl_kredi.text()}<br>
            Paket: {self.lbl_paket.text()}<br>
            Veresiye: {self.lbl_veresiye.text()}</p>

            <h3>Analiz</h3>
            <p>En Çok Satan: {self.lbl_cok_satan.text().replace(chr(10), ' - ')}<br>
            En Çok Kar: {self.lbl_cok_kar.text().replace(chr(10), ' - ')}</p>

            <h3>Gün Sonu Notu</h3>
            <p>{_ultra_guvenli_widget_text(getattr(self, 'inp_gun_sonu_not', None)) or '-'}</p>
            </div>
            """

        doc = QTextDocument()
        doc.setHtml(html)
        doc.print(printer)

        self.combo_donem.setCurrentText(onceki)
        self.listele()

    def gun_sonu_raporu(self):
        onceki = self.combo_donem.currentText()
        self.combo_donem.setCurrentText('Bugün')
        self.listele()
        not_metin = _ultra_guvenli_widget_text(getattr(self, 'inp_gun_sonu_not', None))
        mesaj = (
            f"GÜN SONU RAPORU\n\n"
            f"Toplam Ciro: {self.lbl_ciro.text()}\n"
            f"Toplam Kar: {self.lbl_kar.text()}\n"
            f"Toplam Miktar: {self.lbl_adet.text()}\n"
            f"Ort. Sepet: {self.lbl_ortalama.text()}\n"
            f"Nakit: {self.lbl_nakit.text()}\n"
            f"Kredi Kartı: {self.lbl_kredi.text()}\n"
            f"Paket: {self.lbl_paket.text()}\n"
            f"Veresiye: {self.lbl_veresiye.text()}\n\n"
            f"En Çok Satan: {self.lbl_cok_satan.text()}\n"
            f"En Çok Kar: {self.lbl_cok_kar.text()}"
        )
        if not_metin:
            mesaj += f"\n\nGün Sonu Notu:\n{not_metin}"
        QMessageBox.information(self, 'Gün Sonu Raporu', mesaj)
        self.combo_donem.setCurrentText(onceki)
        self.listele()

    def excel_aktar(self):
        if not _PANDAS_YUKLU:
            QMessageBox.warning(self, 'Uyarı', 'Pandas kütüphanesi yüklü değil.')
            return
        path, _ = QFileDialog.getSaveFileName(self, 'Kaydet', 'Rapor.xlsx', 'Excel Files (*.xlsx)')
        if path:
            data = [[self.tablo.item(r, c).text() if self.tablo.item(r, c) else '' for c in range(self.tablo.columnCount())] for r in range(self.tablo.rowCount())]
            pd.DataFrame(data, columns=['Tarih', 'Ürün', 'Adet', 'Toplam', 'Kar', 'Ödeme', 'Müşteri', 'Barkod', 'Kullanıcı']).to_excel(path, index=False)
            QMessageBox.information(self, 'Başarılı', 'Excel kaydedildi.')

    def pdf_aktar(self):
        if not _PRINT_YUKLU:
            QMessageBox.warning(self, 'Uyarı', 'Yazdırma modülü yüklü değil.')
            return
        path, _ = QFileDialog.getSaveFileName(self, 'Kaydet', 'Rapor.pdf', 'PDF Files (*.pdf)')
        if not path:
            return
        printer = QPrinter(QPrinter.PrinterMode.HighResolution)
        printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
        printer.setOutputFileName(path)
        html = "<h1>SATIŞ RAPORU</h1>"
        html += f"<h3>Toplam Ciro: {self.lbl_ciro.text()} | Toplam Kar: {self.lbl_kar.text()} | Toplam Miktar: {self.lbl_adet.text()} | Ort. Sepet: {self.lbl_ortalama.text()}</h3>"
        html += f"<h4>Nakit: {self.lbl_nakit.text()} | Kredi Kartı: {self.lbl_kredi.text()} | Paket: {self.lbl_paket.text()} | Veresiye: {self.lbl_veresiye.text()}</h4>"
        html += f"<p>{self.lbl_ozet.text()}</p>"
        html += f"<p>En Çok Satan: {self.lbl_cok_satan.text().replace(chr(10), ' - ')} | En Çok Kar: {self.lbl_cok_kar.text().replace(chr(10), ' - ')}</p>"
        if _ultra_guvenli_widget_text(getattr(self, 'inp_gun_sonu_not', None)):
            html += f"<p>Gün Sonu Notu: {_ultra_guvenli_widget_text(getattr(self, 'inp_gun_sonu_not', None))}</p>"
        html += "<table border='1' width='100%'><tr>"
        for c in range(self.tablo.columnCount()):
            html += f"<th>{self.tablo.horizontalHeaderItem(c).text()}</th>"
        html += '</tr>'
        for r in range(self.tablo.rowCount()):
            html += '<tr>'
            for c in range(self.tablo.columnCount()):
                html += f"<td>{self.tablo.item(r, c).text() if self.tablo.item(r, c) else ''}</td>"
            html += '</tr>'
        html += "</table>"
        doc = QTextDocument()
        doc.setHtml(html)
        doc.print(printer)
        QMessageBox.information(self, 'Başarılı', 'PDF oluşturuldu.')

    def rapor_sag_menu(self, pos):
        row = self.tablo.rowAt(pos.y())
        if row < 0:
            return
        self.tablo.selectRow(row)
        menu = QMenu(self)
        sil_aksiyon = menu.addAction('🗑️ Satışı Sil')
        secilen = menu.exec(self.tablo.viewport().mapToGlobal(pos))
        if secilen == sil_aksiyon:
            self.satis_sil(row)

    def satis_sil_onayli(self, row):
        if row < 0 or row >= self.tablo.rowCount() or row >= len(self.rapor_kayit_ids):
            QMessageBox.warning(self, 'Uyarı', 'Silinecek satış bulunamadı.')
            return

        kayit_id = int(self.rapor_kayit_ids[row] or 0)
        silen_kullanici = ''
        try:
            pencere = self.window()
            silen_kullanici = str(getattr(pencere, 'aktif_kullanici', '') or '')
        except Exception:
            pass

        self.db.cursor.execute(
            "SELECT id, COALESCE(tarih,''), COALESCE(urun_adi,''), COALESCE(barkod,''), COALESCE(adet,0), COALESCE(toplam,0), COALESCE(odeme_turu,''), COALESCE(musteri_adi,''), COALESCE(kullanici_adi,'') FROM satislar WHERE id=?",
            (kayit_id,)
        )
        kayit = self.db.cursor.fetchone()
        if not kayit:
            QMessageBox.warning(self, 'Uyarı', 'Satış kaydı veritabanında bulunamadı.')
            return

        _, tarih, urun, barkod, adt, toplam, odeme_turu, musteri, kayit_kullanici = kayit
        tarih = str(tarih or '').strip()
        urun = str(urun or '').strip()
        barkod = str(barkod or '').strip()
        odeme_turu = str(odeme_turu or '').strip()
        toplam = float(toplam or 0)
        adt = float(adt or 0)

        if QMessageBox.question(self, 'Satışı Sil', f'{urun} satışı silinsin mi?') != QMessageBox.StandardButton.Yes:
            return
        if QMessageBox.question(self, 'Son Uyarı', 'Bu işlem geri alınamaz. Emin misiniz?') != QMessageBox.StandardButton.Yes:
            return

        try:
            try:
                self.db.cursor.execute(
                    "INSERT INTO silinen_satislar (silme_tarihi, satis_id, orijinal_tarih, urun_adi, barkod, adet, toplam, odeme_turu, musteri_adi, kullanici_adi, silen_kullanici, aciklama) "
                    "SELECT ?, id, tarih, urun_adi, barkod, adet, toplam, odeme_turu, musteri_adi, kullanici_adi, ?, ? FROM satislar WHERE id=?",
                    (datetime.now().strftime('%Y-%m-%d %H:%M:%S'), silen_kullanici, 'Rapor ekranından satış silindi', kayit_id)
                )
            except Exception:
                pass

            if barkod and barkod != 'None':
                self.db.cursor.execute("UPDATE urunler SET stok = stok + ? WHERE barkod=?", (adt, barkod))

            kasa_islem_yapildi = False
            if odeme_turu and odeme_turu.upper() != 'VERESİYE':
                self.db.cursor.execute("DELETE FROM kasa_hareketleri WHERE tur='SATIS' AND referans_id=?", (kayit_id,))
                kasa_islem_yapildi = int(self.db.cursor.rowcount or 0) > 0

                if not kasa_islem_yapildi:
                    self.db.cursor.execute(
                        "SELECT id, COALESCE(tutar,0) FROM kasa_hareketleri "
                        "WHERE tur='SATIS' AND substr(tarih,1,19)=substr(?,1,19) "
                        "AND UPPER(COALESCE(odeme_turu,''))=UPPER(?) AND ROUND(tutar,2)=ROUND(?,2) "
                        "ORDER BY id DESC LIMIT 1",
                        (tarih, odeme_turu, toplam)
                    )
                    hareket = self.db.cursor.fetchone()
                    if hareket:
                        self.db.cursor.execute("DELETE FROM kasa_hareketleri WHERE id=?", (int(hareket[0]),))
                        kasa_islem_yapildi = True

                if not kasa_islem_yapildi:
                    self.db.cursor.execute(
                        "SELECT id, COALESCE(tutar,0) FROM kasa_hareketleri "
                        "WHERE tur='SATIS' AND substr(tarih,1,19)=substr(?,1,19) "
                        "AND UPPER(COALESCE(odeme_turu,''))=UPPER(?) AND COALESCE(tutar,0) >= ? "
                        "ORDER BY id DESC LIMIT 1",
                        (tarih, odeme_turu, float(toplam or 0))
                    )
                    hareket = self.db.cursor.fetchone()
                    if hareket:
                        hareket_id = int(hareket[0])
                        hareket_tutar = float(hareket[1] or 0)
                        kalan = round(hareket_tutar - float(toplam or 0), 2)
                        if kalan <= 0.009:
                            self.db.cursor.execute("DELETE FROM kasa_hareketleri WHERE id=?", (hareket_id,))
                        else:
                            self.db.cursor.execute("UPDATE kasa_hareketleri SET tutar=? WHERE id=?", (kalan, hareket_id))
                        kasa_islem_yapildi = True

            self.db.cursor.execute("DELETE FROM satislar WHERE id=?", (kayit_id,))
            self.db.conn.commit()

            self.kullanicilari_yukle()
            self.listele()

            try:
                pencere = self.window()
                if hasattr(pencere, 'kasa_ekrani') and hasattr(pencere.kasa_ekrani, 'listele'):
                    pencere.kasa_ekrani.listele()
                if hasattr(pencere, 'satis_ekrani') and hasattr(pencere.satis_ekrani, 'kasa_durumunu_yukle'):
                    pencere.satis_ekrani.kasa_durumunu_yukle()
                if hasattr(pencere, 'anlik_ekran_guncelle'):
                    pencere.anlik_ekran_guncelle()
            except Exception:
                pass

            QMessageBox.information(self, 'Başarılı', 'Satış silindi ve bağlı kasa ödemesi güncellendi.')
        except Exception as e:
            self.db.conn.rollback()
            QMessageBox.critical(self, 'Hata', f'Satış silinemedi: {e}')

    def satis_sil(self, index):
        row = index.row() if hasattr(index, 'row') else int(index)
        self.satis_sil_onayli(row)
