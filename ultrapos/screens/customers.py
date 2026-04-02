"""
Cari / veresiye ekranı ve ilgili diyaloglar.

CariFormDialog  — yeni/düzenle cari formu
CariDetayDialog — cari hareketleri & ekstre görüntüleyici
CariEkrani      — ana cari listesi ekranı (QWidget sekmesi)
"""

import html
import sqlite3
from datetime import datetime

try:
    from PyQt6.QtCore import Qt
    from PyQt6.QtGui import QTextDocument
    from PyQt6.QtPrintSupport import QPrinter
    from PyQt6.QtWidgets import (
        QDialog,
        QDialogButtonBox,
        QFileDialog,
        QFormLayout,
        QHBoxLayout,
        QHeaderView,
        QInputDialog,
        QLabel,
        QLineEdit,
        QMessageBox,
        QPushButton,
        QTabWidget,
        QTableWidget,
        QTableWidgetItem,
        QVBoxLayout,
        QWidget,
    )
    try:
        from PyQt6.QtGui import QPageLayout, QPageSize
        from PyQt6.QtCore import QMarginsF
    except ImportError:
        QPageLayout = QPageSize = QMarginsF = None
    _PYQT6_YUKLU = True
except ImportError:
    _PYQT6_YUKLU = False
    Qt = QTextDocument = QPrinter = None
    QPageLayout = QPageSize = QMarginsF = None
    QDialog = QDialogButtonBox = QFileDialog = QFormLayout = object
    QHBoxLayout = QHeaderView = QInputDialog = QLabel = QLineEdit = object
    QMessageBox = QPushButton = QTabWidget = QTableWidget = object
    QTableWidgetItem = QVBoxLayout = QWidget = object

from ultrapos.core.data_utils import sayi_temizle


class CariFormDialog(QDialog):
    def __init__(self, parent=None, veri=None):
        super().__init__(parent)
        self.setWindowTitle('Cari / Veresiye Kartı')
        self.resize(560, 420)
        veri = veri or {}
        lay = QVBoxLayout(self)
        form = QFormLayout()

        self.inp_tc = QLineEdit(str(veri.get('tc_kimlik_no', '')))
        self.inp_vergi = QLineEdit(str(veri.get('vergi_no', '')))
        self.inp_adres = QLineEdit(str(veri.get('adres', '')))
        self.inp_telefon = QLineEdit(str(veri.get('telefon', '')))
        self.inp_ad_soyad = QLineEdit(str(veri.get('ad_soyad', '')))
        self.inp_firma = QLineEdit(str(veri.get('firma_ismi', '')))
        self.inp_dogum = QLineEdit(str(veri.get('dogum_tarihi', '')))
        self.inp_limit = QLineEdit(
            f"{float(veri.get('islem_limiti', 0) or 0):.2f}"
            if veri.get('islem_limiti') not in (None, '')
            else '0.00'
        )

        form.addRow('TC Kimlik No:', self.inp_tc)
        form.addRow('Vergi No:', self.inp_vergi)
        form.addRow('Adres:', self.inp_adres)
        form.addRow('Telefon:', self.inp_telefon)
        form.addRow('İsim Soyisim:', self.inp_ad_soyad)
        form.addRow('Firma İsmi:', self.inp_firma)
        form.addRow('Doğum Tarihi:', self.inp_dogum)
        form.addRow('İşlem Limiti:', self.inp_limit)
        lay.addLayout(form)

        btns = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        lay.addWidget(btns)

    def veriler(self):
        return {
            'tc_kimlik_no': self.inp_tc.text().strip(),
            'vergi_no': self.inp_vergi.text().strip(),
            'adres': self.inp_adres.text().strip(),
            'telefon': self.inp_telefon.text().strip(),
            'ad_soyad': self.inp_ad_soyad.text().strip().upper(),
            'firma_ismi': self.inp_firma.text().strip(),
            'dogum_tarihi': self.inp_dogum.text().strip(),
            'islem_limiti': sayi_temizle(self.inp_limit.text()),
        }


class CariDetayDialog(QDialog):
    def __init__(self, db, musteri, parent=None):
        super().__init__(parent)
        self.db = db
        self.musteri = musteri
        self.setWindowTitle(f"Cari Hareketleri - {musteri.get('ad_soyad','')}")
        self.resize(1100, 700)

        lay = QVBoxLayout(self)
        ust_bilgi = QLabel(
            f"<b>{html.escape(str(musteri.get('ad_soyad','')))}</b>"
            f" &nbsp;|&nbsp; Firma: {html.escape(str(musteri.get('firma_ismi','')))}"
            f" &nbsp;|&nbsp; Telefon: {html.escape(str(musteri.get('telefon','')))}"
            f" &nbsp;|&nbsp; Borç: {float(musteri.get('borc',0) or 0):.2f} TL"
            f" &nbsp;|&nbsp; Limit: {float(musteri.get('islem_limiti',0) or 0):.2f} TL"
        )
        ust_bilgi.setStyleSheet('font-size:14px;font-weight:bold;padding:6px;')
        lay.addWidget(ust_bilgi)

        self.tablar = QTabWidget()
        self.tbl_satislar = QTableWidget(0, 6)
        self.tbl_satislar.setHorizontalHeaderLabels(
            ['Tarih', 'Ürün', 'Adet', 'Toplam', 'Ödeme', 'Kullanıcı']
        )
        self.tbl_satislar.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tbl_hareketler = QTableWidget(0, 6)
        self.tbl_hareketler.setHorizontalHeaderLabels(
            ['Tarih', 'Tür', 'Tutar', 'Ödeme Yöntemi', 'Açıklama', 'Kullanıcı']
        )
        self.tbl_hareketler.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tbl_hareketler.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tbl_hareketler.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tbl_hareketler.doubleClicked.connect(self.hareket_sil_cift_tikla)
        self.tablar.addTab(self.tbl_satislar, 'Aldığı Ürünler')
        self.tablar.addTab(self.tbl_hareketler, 'Ödemeler / Hareketler')
        lay.addWidget(self.tablar)

        alt = QHBoxLayout()
        btn_pdf = QPushButton('PDF İNDİR')
        btn_ekstre = QPushButton('EKSTRE İNDİR')
        btn_kapat = QPushButton('KAPAT')
        btn_pdf.clicked.connect(self.pdf_indir)
        btn_ekstre.clicked.connect(self.ekstre_indir)
        btn_kapat.clicked.connect(self.reject)
        alt.addWidget(btn_pdf)
        alt.addWidget(btn_ekstre)
        alt.addStretch(1)
        alt.addWidget(btn_kapat)
        lay.addLayout(alt)
        self.listele()

    def listele(self):
        ad = str(self.musteri.get('ad_soyad', ''))
        mid = int(self.musteri.get('id', 0) or 0)
        self.db.cursor.execute(
            "SELECT tarih, urun_adi, adet, toplam, odeme_turu, COALESCE(kullanici_adi,'') "
            "FROM satislar WHERE musteri_adi=? ORDER BY tarih DESC",
            (ad,)
        )
        satislar = self.db.cursor.fetchall()
        self.tbl_satislar.setRowCount(0)
        for r in satislar:
            row = self.tbl_satislar.rowCount()
            self.tbl_satislar.insertRow(row)
            vals = [
                str(r[0] or ''), str(r[1] or ''), str(r[2] or ''),
                f"{float(r[3] or 0):.2f} TL", str(r[4] or ''), str(r[5] or ''),
            ]
            for i, v in enumerate(vals):
                self.tbl_satislar.setItem(row, i, QTableWidgetItem(v))

        self.db.cursor.execute(
            "SELECT id, tarih, tur, tutar, COALESCE(odeme_turu,''), aciklama, "
            "COALESCE(kullanici_adi,'') FROM cari_hareketleri "
            "WHERE musteri_id=? ORDER BY tarih DESC, id DESC",
            (mid,)
        )
        hareketler = self.db.cursor.fetchall()
        self.tbl_hareketler.setRowCount(0)
        for r in hareketler:
            row = self.tbl_hareketler.rowCount()
            self.tbl_hareketler.insertRow(row)
            vals = [
                str(r[1] or ''), str(r[2] or ''), f"{float(r[3] or 0):.2f} TL",
                str(r[4] or ''), str(r[5] or ''), str(r[6] or ''),
            ]
            for i, v in enumerate(vals):
                item = QTableWidgetItem(v)
                if i == 0:
                    item.setData(Qt.ItemDataRole.UserRole, int(r[0] or 0))
                self.tbl_hareketler.setItem(row, i, item)

    def hareket_sil_cift_tikla(self):
        row = self.tbl_hareketler.currentRow()
        if row < 0:
            return
        ilk_item = self.tbl_hareketler.item(row, 0)
        hareket_id = int(ilk_item.data(Qt.ItemDataRole.UserRole) or 0) if ilk_item else 0
        if hareket_id <= 0:
            QMessageBox.warning(self, 'Hata', 'Silinecek hareket bulunamadı.')
            return

        self.db.cursor.execute(
            "SELECT id, tur, tutar, COALESCE(referans_id,0), COALESCE(odeme_turu,'') "
            "FROM cari_hareketleri WHERE id=?",
            (hareket_id,)
        )
        hareket_row = self.db.cursor.fetchone()
        if not hareket_row:
            QMessageBox.warning(self, 'Hata', 'Cari hareket kaydı bulunamadı.')
            return

        _, tur, db_tutar, referans_id, hareket_odeme_turu = hareket_row
        tur = str(tur or '').strip().upper()
        tutar = abs(float(db_tutar or 0))
        referans_id = int(referans_id or 0)

        if (
            QMessageBox.question(self, 'Hareket Sil', 'Seçili cari hareketi silinsin mi?')
            != QMessageBox.StandardButton.Yes
        ):
            return
        if (
            QMessageBox.question(
                self,
                'Emin misiniz?',
                'Bu işlem geri alınamaz. Cari hareket kaydı silinecek. Emin misiniz?',
            )
            != QMessageBox.StandardButton.Yes
        ):
            return

        self.db.cursor.execute(
            "SELECT id, borc FROM musteriler WHERE id=?",
            (int(self.musteri.get('id', 0) or 0),)
        )
        musteri_row = self.db.cursor.fetchone()
        if not musteri_row:
            QMessageBox.warning(self, 'Hata', 'Cari bulunamadı.')
            return

        mevcut_borc = float(musteri_row[1] or 0)
        yeni_borc = mevcut_borc

        try:
            if tur == 'TAHSILAT':
                yeni_borc = mevcut_borc + tutar
                self.db.cursor.execute(
                    "UPDATE musteriler SET borc=? WHERE id=?",
                    (yeni_borc, int(self.musteri.get('id', 0) or 0))
                )
                self.db.cursor.execute(
                    "DELETE FROM kasa_hareketleri WHERE referans_id=? AND tur IN ('TAHSILAT','GELIR')",
                    (hareket_id,)
                )
            elif tur == 'BORCLANMA':
                yeni_borc = max(0.0, mevcut_borc - tutar)
                self.db.cursor.execute(
                    "UPDATE musteriler SET borc=? WHERE id=?",
                    (yeni_borc, int(self.musteri.get('id', 0) or 0))
                )
                if referans_id > 0:
                    self.db.cursor.execute("DELETE FROM satislar WHERE id=?", (referans_id,))
                    self.db.cursor.execute(
                        "DELETE FROM kasa_hareketleri WHERE tur='SATIS' AND referans_id=?",
                        (referans_id,)
                    )

            self.db.cursor.execute("DELETE FROM cari_hareketleri WHERE id=?", (hareket_id,))
            self.db.conn.commit()
        except Exception as e:
            self.db.conn.rollback()
            QMessageBox.critical(self, 'Hata', f'Cari hareket silinemedi.\n{e}')
            return

        self.musteri['borc'] = yeni_borc
        QMessageBox.information(self, 'Tamam', 'Cari hareket kaydı silindi. Bağlantılı tutarlar da güncellendi.')
        self.listele()
        parent = self.parent()
        if parent and hasattr(parent, 'listele'):
            parent.listele()
        if parent and hasattr(parent, 'ana_pencereyi_yenile'):
            parent.ana_pencereyi_yenile()

    def rapor_html(self):
        musteri = self.musteri
        html_out = [
            "<html><head><meta charset='utf-8'></head>"
            "<body style='font-family:Arial'>",
            f"<h2>Cari Ekstresi - {html.escape(str(musteri.get('ad_soyad','')))}</h2>",
            f"<p><b>Firma:</b> {html.escape(str(musteri.get('firma_ismi','')))}<br>",
            f"<b>Telefon:</b> {html.escape(str(musteri.get('telefon','')))}<br>",
            f"<b>Adres:</b> {html.escape(str(musteri.get('adres','')))}<br>",
            f"<b>TC:</b> {html.escape(str(musteri.get('tc_kimlik_no','')))} "
            f"&nbsp; <b>Vergi No:</b> {html.escape(str(musteri.get('vergi_no','')))}<br>",
            f"<b>Doğum Tarihi:</b> {html.escape(str(musteri.get('dogum_tarihi','')))} "
            f"&nbsp; <b>İşlem Limiti:</b> {float(musteri.get('islem_limiti',0) or 0):.2f} TL<br>",
            f"<b>Güncel Borç:</b> {float(musteri.get('borc',0) or 0):.2f} TL</p>",
            "<h3>Aldığı Ürünler</h3>"
            "<table border='1' cellspacing='0' cellpadding='4' width='100%'>"
            "<tr><th>Tarih</th><th>Ürün</th><th>Adet</th>"
            "<th>Toplam</th><th>Ödeme</th><th>Kullanıcı</th></tr>",
        ]
        for row in range(self.tbl_satislar.rowCount()):
            html_out.append(
                '<tr>'
                + ''.join(
                    f"<td>{html.escape(self.tbl_satislar.item(row, c).text() if self.tbl_satislar.item(row, c) else '')}</td>"
                    for c in range(self.tbl_satislar.columnCount())
                )
                + '</tr>'
            )
        html_out.append(
            "</table><h3>Ödemeler / Hareketler</h3>"
            "<table border='1' cellspacing='0' cellpadding='4' width='100%'>"
            "<tr><th>Tarih</th><th>Tür</th><th>Tutar</th>"
            "<th>Açıklama</th><th>Kullanıcı</th></tr>"
        )
        for row in range(self.tbl_hareketler.rowCount()):
            html_out.append(
                '<tr>'
                + ''.join(
                    f"<td>{html.escape(self.tbl_hareketler.item(row, c).text() if self.tbl_hareketler.item(row, c) else '')}</td>"
                    for c in range(self.tbl_hareketler.columnCount())
                )
                + '</tr>'
            )
        html_out.append("</table></body></html>")
        return ''.join(html_out)

    def pdf_indir(self):
        try:
            dosya, _ = QFileDialog.getSaveFileName(
                self,
                'Cari PDF Kaydet',
                f"{self.musteri.get('ad_soyad','cari')}_ekstre.pdf",
                'PDF Dosyası (*.pdf)',
            )
            if not dosya:
                return
            if not dosya.lower().endswith('.pdf'):
                dosya += '.pdf'
            doc = QTextDocument()
            doc.setHtml(self.rapor_html())
            printer = QPrinter(QPrinter.PrinterMode.HighResolution)
            printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
            printer.setOutputFileName(dosya)
            if QPageSize is not None:
                printer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
            if QMarginsF is not None and QPageLayout is not None:
                printer.setPageMargins(
                    QMarginsF(10, 10, 10, 10), QPageLayout.Unit.Millimeter
                )
            doc.print(printer)
            QMessageBox.information(self, 'Tamam', 'PDF oluşturuldu.\n\n' + dosya)
        except Exception as e:
            QMessageBox.critical(self, 'PDF Hatası', 'PDF oluşturulurken hata oluştu:\n' + str(e))

    def ekstre_indir(self):
        try:
            dosya, _ = QFileDialog.getSaveFileName(
                self,
                'Cari Ekstre Kaydet',
                f"{self.musteri.get('ad_soyad','cari')}_ekstre.txt",
                'Metin Dosyası (*.txt)',
            )
            if not dosya:
                return
            if not dosya.lower().endswith('.txt'):
                dosya += '.txt'
            satirlar = [
                f"Cari Ekstresi - {self.musteri.get('ad_soyad','')}",
                f"Firma: {self.musteri.get('firma_ismi','')}",
                f"Telefon: {self.musteri.get('telefon','')}",
                f"Adres: {self.musteri.get('adres','')}",
                f"TC: {self.musteri.get('tc_kimlik_no','')} | Vergi No: {self.musteri.get('vergi_no','')}",
                f"Doğum Tarihi: {self.musteri.get('dogum_tarihi','')}",
                f"İşlem Limiti: {float(self.musteri.get('islem_limiti',0) or 0):.2f} TL | "
                f"Güncel Borç: {float(self.musteri.get('borc',0) or 0):.2f} TL",
                '',
                'ALDIĞI ÜRÜNLER:',
            ]
            for row in range(self.tbl_satislar.rowCount()):
                vals = [
                    self.tbl_satislar.item(row, c).text()
                    if self.tbl_satislar.item(row, c)
                    else ''
                    for c in range(self.tbl_satislar.columnCount())
                ]
                satirlar.append(' | '.join(vals))
            satirlar.append('')
            satirlar.append('ÖDEMELER / HAREKETLER:')
            for row in range(self.tbl_hareketler.rowCount()):
                vals = [
                    self.tbl_hareketler.item(row, c).text()
                    if self.tbl_hareketler.item(row, c)
                    else ''
                    for c in range(self.tbl_hareketler.columnCount())
                ]
                satirlar.append(' | '.join(vals))
            with open(dosya, 'w', encoding='utf-8') as f:
                f.write('\n'.join(satirlar))
            QMessageBox.information(self, 'Tamam', 'Ekstre oluşturuldu.\n\n' + dosya)
        except Exception as e:
            QMessageBox.critical(
                self, 'Ekstre Hatası', 'Ekstre oluşturulurken hata oluştu:\n' + str(e)
            )


class CariEkrani(QWidget):
    def __init__(self, db):
        super().__init__()
        self.db = db
        lay = QVBoxLayout(self)

        ust = QHBoxLayout()
        self.ara = QLineEdit()
        self.ara.setPlaceholderText('Cari / veresiye ara...')
        self.ara.textChanged.connect(self.listele)
        btn_ekle = QPushButton('👤 CARİ EKLE')
        btn_ekle.clicked.connect(self.ekle)
        btn_guncelle = QPushButton('✏️ GÜNCELLE')
        btn_guncelle.clicked.connect(self.guncelle)
        btn_gecmis = QPushButton('🧾 HAREKETLERİ GÖR')
        btn_gecmis.clicked.connect(self.satis_gecmisi)
        ust.addWidget(self.ara)
        ust.addWidget(btn_ekle)
        ust.addWidget(btn_guncelle)
        ust.addWidget(btn_gecmis)
        lay.addLayout(ust)

        self.tablo = QTableWidget(0, 10)
        self.tablo.setHorizontalHeaderLabels([
            'ID', 'İsim Soyisim', 'Firma İsmi', 'Telefon',
            'TC Kimlik No', 'Vergi No', 'Doğum Tarihi',
            'İşlem Limiti', 'Borç', 'Adres',
        ])
        self.tablo.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tablo.setAlternatingRowColors(True)
        self.tablo.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        lay.addWidget(self.tablo)

        alt = QHBoxLayout()
        btn_odeme = QPushButton('💵 ÖDEME AL (BORÇTAN DÜŞ)')
        btn_odeme.clicked.connect(self.odeme_al)
        btn_sil = QPushButton('🗑️ CARİ SİL')
        btn_sil.clicked.connect(self.sil)
        alt.addWidget(btn_odeme)
        alt.addWidget(btn_sil)
        lay.addLayout(alt)

        self.lbl_bilgi = QLabel(
            'İpucu: Cari kartını açıp aldığı ürünleri, ödemeleri, PDF ve ekstre çıktısını alabilirsin.'
        )
        self.lbl_bilgi.setStyleSheet('color:#34495e; font-size:12px;')
        lay.addWidget(self.lbl_bilgi)

        self.tablo.doubleClicked.connect(self.satis_gecmisi)
        self.listele()

    def ana_pencereyi_yenile(self):
        try:
            pencere = self.window()
            if hasattr(pencere, 'anlik_ekran_guncelle'):
                pencere.anlik_ekran_guncelle()
        except Exception:
            pass

    def yenile(self):
        self.listele()

    def secili_musteri_id(self):
        row = self.tablo.currentRow()
        if row < 0:
            return None
        item = self.tablo.item(row, 0)
        return int(item.text()) if item and item.text().strip() else None

    def secili_musteri_bilgisi(self):
        mid = self.secili_musteri_id()
        if mid is None:
            return None
        self.db.cursor.execute(
            "SELECT id, ad_soyad, telefon, adres, borc, "
            "COALESCE(tc_kimlik_no,''), COALESCE(vergi_no,''), "
            "COALESCE(firma_ismi,''), COALESCE(dogum_tarihi,''), "
            "COALESCE(islem_limiti,0) FROM musteriler WHERE id=?",
            (mid,)
        )
        r = self.db.cursor.fetchone()
        if not r:
            return None
        return {
            'id': int(r[0]),
            'ad_soyad': str(r[1] or ''),
            'telefon': str(r[2] or ''),
            'adres': str(r[3] or ''),
            'borc': float(r[4] or 0),
            'tc_kimlik_no': str(r[5] or ''),
            'vergi_no': str(r[6] or ''),
            'firma_ismi': str(r[7] or ''),
            'dogum_tarihi': str(r[8] or ''),
            'islem_limiti': float(r[9] or 0),
        }

    def listele(self):
        txt = self.ara.text().strip()
        like = f'%{txt}%'
        self.db.cursor.execute(
            "SELECT id, ad_soyad, COALESCE(firma_ismi,''), COALESCE(telefon,''), "
            "COALESCE(tc_kimlik_no,''), COALESCE(vergi_no,''), "
            "COALESCE(dogum_tarihi,''), COALESCE(islem_limiti,0), "
            "COALESCE(borc,0), COALESCE(adres,'') "
            "FROM musteriler WHERE ad_soyad LIKE ? OR telefon LIKE ? "
            "OR adres LIKE ? OR firma_ismi LIKE ? "
            "OR tc_kimlik_no LIKE ? OR vergi_no LIKE ? ORDER BY ad_soyad",
            (like, like, like, like, like, like),
        )
        self.tablo.setRowCount(0)
        for r in self.db.cursor.fetchall():
            row = self.tablo.rowCount()
            self.tablo.insertRow(row)
            vals = [
                str(r[0]), str(r[1] or ''), str(r[2] or ''), str(r[3] or ''),
                str(r[4] or ''), str(r[5] or ''), str(r[6] or ''),
                f"{float(r[7] or 0):.2f} TL", f"{float(r[8] or 0):.2f} TL",
                str(r[9] or ''),
            ]
            for i, v in enumerate(vals):
                self.tablo.setItem(row, i, QTableWidgetItem(v))

    def ekle(self):
        dlg = CariFormDialog(self, {'ad_soyad': self.ara.text().strip().upper()})
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        veri = dlg.veriler()
        if not veri['ad_soyad']:
            QMessageBox.warning(self, 'Uyarı', 'İsim soyisim boş olamaz.')
            return
        try:
            self.db.cursor.execute(
                "INSERT INTO musteriler "
                "(ad_soyad, telefon, adres, tc_kimlik_no, vergi_no, "
                "firma_ismi, dogum_tarihi, islem_limiti) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    veri['ad_soyad'], veri['telefon'], veri['adres'],
                    veri['tc_kimlik_no'], veri['vergi_no'],
                    veri['firma_ismi'], veri['dogum_tarihi'], veri['islem_limiti'],
                ),
            )
            self.db.conn.commit()
            self.listele()
            self.ara.clear()
            self.ana_pencereyi_yenile()
        except sqlite3.IntegrityError:
            QMessageBox.warning(self, 'Hata', 'Bu isimde cari zaten kayıtlı.')

    def guncelle(self):
        mevcut = self.secili_musteri_bilgisi()
        if not mevcut:
            QMessageBox.warning(self, 'Uyarı', 'Lütfen cari seçin.')
            return
        dlg = CariFormDialog(self, mevcut)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        veri = dlg.veriler()
        if not veri['ad_soyad']:
            return
        try:
            self.db.cursor.execute(
                "UPDATE musteriler SET ad_soyad=?, telefon=?, adres=?, "
                "tc_kimlik_no=?, vergi_no=?, firma_ismi=?, dogum_tarihi=?, "
                "islem_limiti=? WHERE id=?",
                (
                    veri['ad_soyad'], veri['telefon'], veri['adres'],
                    veri['tc_kimlik_no'], veri['vergi_no'],
                    veri['firma_ismi'], veri['dogum_tarihi'],
                    veri['islem_limiti'], mevcut['id'],
                ),
            )
            self.db.conn.commit()
            self.listele()
            self.ana_pencereyi_yenile()
        except sqlite3.IntegrityError:
            QMessageBox.warning(self, 'Hata', 'Bu isimde başka cari kayıtlı.')

    def sil(self):
        musteri = self.secili_musteri_bilgisi()
        if not musteri:
            QMessageBox.warning(self, 'Uyarı', 'Lütfen cari seçin.')
            return
        if (
            QMessageBox.question(self, 'Sil', 'Seçili cari silinsin mi?')
            != QMessageBox.StandardButton.Yes
        ):
            return
        self.db.cursor.execute("DELETE FROM musteriler WHERE id=?", (musteri['id'],))
        self.db.conn.commit()
        self.listele()
        self.ana_pencereyi_yenile()

    def odeme_al(self):
        musteri = self.secili_musteri_bilgisi()
        if not musteri:
            QMessageBox.warning(self, 'Uyarı', 'Lütfen cari seçin.')
            return
        borc = float(musteri['borc'] or 0)
        if borc <= 0:
            QMessageBox.information(self, 'Bilgi', 'Bu carinin borcu yok.')
            return
        tutar, ok = QInputDialog.getDouble(self, 'Ödeme', 'Alınan Tutar:', 0, 0, 1000000, 2)
        if not ok or tutar <= 0:
            return
        yeni_borc = max(0, borc - tutar)
        aciklama, _ = QInputDialog.getText(
            self, 'Açıklama', 'Ödeme açıklaması:', text='Cari ödeme / tahsilat'
        )
        kullanici = getattr(self.window(), 'aktif_kullanici', '') if self.window() else ''
        self.db.cursor.execute(
            "UPDATE musteriler SET borc=? WHERE id=?", (yeni_borc, musteri['id'])
        )
        tahsilat_tarihi = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        odeme_turleri = ['NAKİT', 'KREDİ KARTI', 'PAKET']
        odeme_turu, ok_odeme = QInputDialog.getItem(
            self, 'Ödeme Yöntemi', 'Tahsilat ödeme yöntemi:', odeme_turleri, 0, False
        )
        if not ok_odeme or not str(odeme_turu).strip():
            return
        odeme_turu = str(odeme_turu).strip()
        self.db.cursor.execute(
            "INSERT INTO cari_hareketleri "
            "(tarih, musteri_id, musteri_adi, tur, tutar, odeme_turu, aciklama, kullanici_adi, referans_id) "
            "VALUES (?,?,?,?,?,?,?,?,?)",
            (
                tahsilat_tarihi, musteri['id'], musteri['ad_soyad'],
                'TAHSILAT', float(tutar), odeme_turu,
                aciklama.strip(), kullanici, 0,
            ),
        )
        hareket_id = int(self.db.cursor.lastrowid or 0)
        try:
            self.db.kasa_hareket_ekle(
                'TAHSILAT', float(tutar), odeme_turu,
                f"Cari tahsilat - {musteri['ad_soyad']}",
                kullanici, hareket_id, tahsilat_tarihi,
            )
        except Exception:
            pass
        self.db.conn.commit()
        self.listele()
        self.ana_pencereyi_yenile()

    def satis_gecmisi(self):
        musteri = self.secili_musteri_bilgisi()
        if not musteri:
            QMessageBox.warning(self, 'Uyarı', 'Lütfen cari seçin.')
            return
        dlg = CariDetayDialog(self.db, musteri, self)
        dlg.exec()
