"""
Kasa ekranı ve kasa oturumları diyaloğu.

KasaOturumlariDialog — kasa açılış/kapanış kayıtları, iptal
KasaEkrani            — günlük kasa hareketleri, özet, bilgisayar bazlı özet
"""
import html as _html_mod

try:
    import pandas as pd
    _PANDAS_YUKLU = True
except ImportError:
    pd = None
    _PANDAS_YUKLU = False

try:
    from PyQt6.QtCore import Qt, QDate
    from PyQt6.QtGui import QFont, QTextDocument
    from PyQt6.QtWidgets import (
        QWidget,
        QDialog,
        QVBoxLayout,
        QHBoxLayout,
        QGridLayout,
        QLabel,
        QPushButton,
        QLineEdit,
        QComboBox,
        QTableWidget,
        QTableWidgetItem,
        QHeaderView,
        QFrame,
        QTabWidget,
        QFileDialog,
        QInputDialog,
        QMessageBox,
        QDateEdit,
        QMenu,
    )
    try:
        from PyQt6.QtPrintSupport import QPrinter, QPrinterInfo
        from PyQt6.QtGui import QPageSize, QPageLayout
        try:
            from PyQt6.QtCore import QMarginsF
        except ImportError:
            from PyQt6.QtGui import QMarginsF
        _PRINT_YUKLU = True
    except ImportError:
        QPrinter = QPrinterInfo = QPageSize = QPageLayout = QMarginsF = None
        _PRINT_YUKLU = False
    _PYQT6_YUKLU = True
except ImportError:
    _PYQT6_YUKLU = False
    Qt = QDate = QFont = QTextDocument = None
    QWidget = QDialog = QVBoxLayout = QHBoxLayout = QGridLayout = object
    QLabel = QPushButton = QLineEdit = QComboBox = object
    QTableWidget = QTableWidgetItem = QHeaderView = object
    QFrame = QTabWidget = QFileDialog = QInputDialog = QMessageBox = object
    QDateEdit = QMenu = object
    QPrinter = QPrinterInfo = QPageSize = QPageLayout = QMarginsF = None
    _PRINT_YUKLU = False

from datetime import datetime

try:
    from ultrapos.config import ADMIN_KASA_SIFRE, ADMIN_UYARI_METNI
except Exception:
    ADMIN_KASA_SIFRE = '963671'
    ADMIN_UYARI_METNI = 'Yönetici şifresi gereklidir.'

try:
    from ultrapos.core.data_utils import sayi_temizle
except Exception:
    def sayi_temizle(v):
        try:
            return float(str(v or '0').replace(',', '.'))
        except Exception:
            return 0.0


class KasaOturumlariDialog(QDialog):
    def __init__(self, db, tarih_str=None, parent=None):
        super().__init__(parent)
        self.db = db
        self.tarih_str = tarih_str
        self.setWindowTitle('Kasa Açılış / Kapanış Kayıtları')
        self.resize(1050, 520)
        lay = QVBoxLayout(self)
        bilgi = QLabel('Her kasa açılış ve kapanış işlemi ayrı oturum olarak tutulur.')
        bilgi.setStyleSheet('font-weight:bold;color:#2c3e50;padding:6px;')
        lay.addWidget(bilgi)
        self.tablo = QTableWidget(0, 8)
        self.tablo.setHorizontalHeaderLabels(['ID', 'Açılış', 'Kapanış', 'Açılış Tutarı', 'Kapanış Tutarı', 'Açan', 'Kapatan', 'Durum'])
        self.tablo.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tablo.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tablo.customContextMenuRequested.connect(self.sag_tik_menu)
        lay.addWidget(self.tablo)
        self.listele()

    def listele(self):
        sql = "SELECT id, acilis_tarih, kapanis_tarih, acilis_tutar, kapanis_tutar, acan_kullanici, kapatan_kullanici, durum FROM kasa_oturumlari"
        params = []
        if self.tarih_str:
            sql += " WHERE substr(acilis_tarih,1,10)=?"
            params.append(self.tarih_str)
        sql += " ORDER BY id DESC"
        self.db.cursor.execute(sql, tuple(params))
        kayitlar = self.db.cursor.fetchall()
        self.tablo.setRowCount(0)
        for kayit in kayitlar:
            row = self.tablo.rowCount()
            self.tablo.insertRow(row)
            for i, v in enumerate(kayit):
                yazi = f"{float(v or 0):.2f}" if i in (3, 4) else str(v or '')
                self.tablo.setItem(row, i, QTableWidgetItem(yazi))

    def sag_tik_menu(self, pos):
        row = self.tablo.rowAt(pos.y())
        if row < 0:
            return
        self.tablo.selectRow(row)
        menu = QMenu(self)
        act_iptal = menu.addAction('Yönetici Şifresi ile Açılış/Kapanışı İptal Et')
        secim = menu.exec(self.tablo.viewport().mapToGlobal(pos))
        if secim == act_iptal:
            self.oturum_iptal_et(row)

    def yonetici_sifre_dogrula(self):
        QMessageBox.warning(self, 'Yönetici Şifresi', ADMIN_UYARI_METNI)
        sifre, ok = QInputDialog.getText(self, 'Yönetici Şifresi', 'Yönetici şifresi:', QLineEdit.EchoMode.Password)
        if not ok:
            return False
        if sifre != ADMIN_KASA_SIFRE:
            QMessageBox.critical(self, 'Hata', 'Şifre hatalı.')
            return False
        return True

    def oturum_iptal_et(self, row):
        id_item = self.tablo.item(row, 0)
        if not id_item:
            return
        oturum_id = int(id_item.text())
        if not self.yonetici_sifre_dogrula():
            return
        if QMessageBox.question(self, 'İptal Onayı', 'Bu açılış/kapanış kaydı iptal edilecek. Emin misiniz?') != QMessageBox.StandardButton.Yes:
            return
        if QMessageBox.question(self, 'Son Onay', 'Bu işlem geri alınamaz. Devam edilsin mi?') != QMessageBox.StandardButton.Yes:
            return
        ok, msg = self.db.kasa_oturumu_iptal_et(oturum_id)
        if ok:
            self.listele()
            parent = self.parent()
            if parent and hasattr(parent, 'listele'):
                parent.listele()
            pencere = self.window()
            if pencere and hasattr(pencere, 'satis_ekrani'):
                pencere.satis_ekrani.kasa_durumunu_yukle()
            QMessageBox.information(self, 'Başarılı', msg)
        else:
            QMessageBox.warning(self, 'Uyarı', msg)


class KasaEkrani(QWidget):
    def __init__(self, db):
        super().__init__()
        self.db = db
        lay = QVBoxLayout(self)

        ust = QHBoxLayout()
        self.lbl_durum = QLabel('Kasa Durumu: -')
        self.lbl_durum.setStyleSheet('font-size:15px;font-weight:bold;color:#2c3e50;')
        self.lbl_ozet = QLabel('Nakit: 0.00 TL | Genel: 0.00 TL')
        self.lbl_ozet.setStyleSheet('font-size:15px;font-weight:bold;color:#16a085;')
        ust.addWidget(self.lbl_durum)
        ust.addStretch(1)
        ust.addWidget(self.lbl_ozet)
        lay.addLayout(ust)

        filtre = QHBoxLayout()
        self.dt_rapor = QDateEdit()
        self.dt_rapor.setCalendarPopup(True)
        self.dt_rapor.setDate(QDate.currentDate())
        self.btn_gunluk = QPushButton('GÜNLÜK GÖSTER')
        self.btn_gunluk.clicked.connect(self.listele)
        self.btn_oturumlar = QPushButton('AÇILIŞ / KAPANIŞ KAYITLARI')
        self.btn_oturumlar.clicked.connect(self.oturumlari_goster)
        self.btn_pdf = QPushButton('GÜNLÜK PDF')
        self.btn_pdf.clicked.connect(self.gunluk_pdf_aktar)
        self.btn_excel = QPushButton('GÜNLÜK EXCEL')
        self.btn_excel.clicked.connect(self.excel_aktar)
        filtre.addWidget(QLabel('Rapor Tarihi:'))
        filtre.addWidget(self.dt_rapor)
        filtre.addWidget(self.btn_gunluk)
        filtre.addWidget(self.btn_oturumlar)
        filtre.addStretch(1)
        filtre.addWidget(self.btn_excel)
        filtre.addWidget(self.btn_pdf)
        lay.addLayout(filtre)

        kartlar = QHBoxLayout()
        kartlar.setSpacing(8)
        self.kart_nakit = QLabel('0.00 TL')
        self.kart_diger = QLabel('0.00 TL')
        self.kart_genel = QLabel('0.00 TL')
        kart_tanimlari = [
            ('NAKİT KASA', self.kart_nakit, '#39b75b', '#0f2740'),
            ('DİĞER ÖDEMELER', self.kart_diger, '#f3ab06', '#0f2740'),
            ('GENEL TOPLAM', self.kart_genel, '#9552c9', '#0f2740')
        ]
        for baslik, lbl, arka_renk, deger_renk in kart_tanimlari:
            kutu = QFrame()
            kutu.setStyleSheet(
                f'QFrame{{background:{arka_renk};border:1px solid {arka_renk};border-radius:0px;}}'
            )
            kutu.setMinimumHeight(82)
            kutu.setMaximumHeight(82)
            v = QVBoxLayout(kutu)
            v.setContentsMargins(14, 10, 14, 8)
            v.setSpacing(4)
            u = QLabel(baslik)
            u.setStyleSheet('font-size:11px;font-weight:800;color:white;letter-spacing:0.1px;')
            lbl.setStyleSheet(f'font-size:18px;font-weight:900;color:{deger_renk};')
            lbl.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            v.addWidget(u)
            v.addStretch(1)
            v.addWidget(lbl)
            kartlar.addWidget(kutu)
        lay.addLayout(kartlar)

        islem_box = QFrame()
        islem_box.setStyleSheet('QFrame{background:#ffffff;border:1px solid #dfe6e9;border-radius:8px;}')
        islem_lay = QVBoxLayout(islem_box)
        ust_form = QHBoxLayout()
        self.cmb_islem = QComboBox()
        self.cmb_islem.addItems(['GELIR', 'GIDER'])
        self.cmb_islem_odeme = QComboBox()
        self.cmb_islem_odeme.addItems(['NAKİT', 'KREDİ KARTI', 'PAKET'])
        self.inp_tutar = QLineEdit()
        self.inp_tutar.setPlaceholderText('Tutar')
        self.inp_aciklama = QLineEdit()
        self.inp_aciklama.setPlaceholderText('Açıklama / not')
        self.btn_islem_ekle = QPushButton('KASA HAREKETİ EKLE')
        self.btn_islem_ekle.clicked.connect(self.kasa_islemi_ekle)
        ust_form.addWidget(QLabel('İşlem Türü:'))
        ust_form.addWidget(self.cmb_islem)
        ust_form.addWidget(QLabel('Ödeme Türü:'))
        ust_form.addWidget(self.cmb_islem_odeme)
        ust_form.addWidget(QLabel('Tutar:'))
        ust_form.addWidget(self.inp_tutar)
        ust_form.addWidget(QLabel('Açıklama:'))
        ust_form.addWidget(self.inp_aciklama, 1)
        ust_form.addWidget(self.btn_islem_ekle)
        islem_lay.addLayout(ust_form)
        lay.addWidget(islem_box)

        self.tab = QTabWidget()
        self.tablo = QTableWidget(0, 9)
        self.tablo.setHorizontalHeaderLabels(['ID', 'Tarih', 'Tür', 'Ödeme', 'Tutar', 'Açıklama', 'Kullanıcı', 'Ref', 'Oturum'])
        self.tablo.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tablo.setAlternatingRowColors(True)
        self.tablo.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tablo.customContextMenuRequested.connect(self.sag_tik_menu)
        self.tablo.setColumnHidden(0, True)
        self.tab.addTab(self.tablo, 'Günlük Kasa Hareketleri')

        self.rapor = QLabel('Kasa raporu hazırlanıyor...')
        self.rapor.setWordWrap(True)
        self.rapor.setStyleSheet('padding:12px;font-size:14px;')
        rapor_wrap = QWidget()
        rapor_lay = QVBoxLayout(rapor_wrap)
        rapor_lay.addWidget(self.rapor)
        self.tab.addTab(rapor_wrap, 'Günlük Kasa Özeti')

        self.tablo_bilgisayar = QTableWidget(0, 10)
        self.tablo_bilgisayar.setHorizontalHeaderLabels(['Bilgisayar', 'Nakit Satış', 'Kart Satış', 'Paket Satış', 'Veresiye', 'Gelir', 'Gider', 'Nakit Fark', 'Diğer Fark', 'Toplam'])
        self.tablo_bilgisayar.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tablo_bilgisayar.setAlternatingRowColors(True)
        self.tablo_bilgisayar.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tab.addTab(self.tablo_bilgisayar, 'Bilgisayar Bazlı')
        lay.addWidget(self.tab)
        self.listele()

    def durum_bilgisi(self):
        try:
            self.db.cursor.execute("SELECT kasa_acik, kasa_acilis, kasa_kapanis, kasa_acilis_tutar, kasa_kapanis_not, kasa_devir_tutar, son_kasa_toplam, COALESCE(aktif_kasa_oturum_id,0) FROM ayarlar WHERE id=1")
            sonuc = self.db.cursor.fetchone()
            if sonuc:
                return int(sonuc[0] or 0), str(sonuc[1] or ''), str(sonuc[2] or ''), float(sonuc[3] or 0), str(sonuc[4] or ''), float(sonuc[5] or 0), float(sonuc[6] or 0), int(sonuc[7] or 0)
        except Exception:
            pass
        return 1, '', '', 0.0, '', 0.0, 0.0, 0

    def secili_tarih_str(self):
        return self.dt_rapor.date().toString('yyyy-MM-dd')

    def listele(self):
        secili_tarih = self.secili_tarih_str()
        top = self.db.kasa_toplamlarini_getir(tarih_str=secili_tarih)
        acik, acilis, kapanis, acilis_tutar, kapanis_not, devir_tutar, son_kasa_toplam, aktif_oturum_id = self.durum_bilgisi()
        self.lbl_durum.setText((f"🟢 Kasa açık | Açılış: {acilis} | Açılış/Devir: {acilis_tutar:.2f} TL | Aktif Oturum: {aktif_oturum_id}") if acik else (f"🔴 Kasa kapalı | Son kapanış: {kapanis} | Son toplam: {son_kasa_toplam:.2f} TL"))
        self.lbl_ozet.setText(f"{secili_tarih} | Nakit: {top['nakit']:.2f} TL | Kart: {top['kredi']:.2f} TL | Paket: {top['paket']:.2f} TL | Veresiye Satış: {top['veresiye']:.2f} TL | Nakit Farkı: {top['nakit_fark']:+.2f} TL | Diğer Farkı: {top['diger_fark']:+.2f} TL | Kasa Geneli: {top['genel']:.2f} TL")
        self.kart_nakit.setText(f"{top['nakit']:.2f} TL")
        diger = top['kredi'] + top['paket']
        self.kart_diger.setText(f"{diger:.2f} TL")
        self.kart_genel.setText(f"{top['genel']:.2f} TL")

        self.db.cursor.execute("SELECT id, tarih, tur, odeme_turu, tutar, aciklama, kullanici_adi, referans_id, kasa_oturum_id FROM kasa_hareketleri WHERE substr(tarih,1,10)=? ORDER BY id DESC", (secili_tarih,))
        kayitlar = self.db.cursor.fetchall()
        self.tablo.setRowCount(0)
        for r in kayitlar:
            row = self.tablo.rowCount()
            self.tablo.insertRow(row)
            for i, v in enumerate(r):
                yazi = f"{float(v or 0):.2f}" if i == 4 else str(v or '')
                self.tablo.setItem(row, i, QTableWidgetItem(yazi))

        self.db.cursor.execute("SELECT COUNT(*), COALESCE(SUM(tutar),0) FROM kasa_hareketleri WHERE substr(tarih,1,10)=? AND tur='GIDER'", (secili_tarih,))
        gider_adet, gider_toplam = self.db.cursor.fetchone() or (0, 0)
        self.db.cursor.execute("SELECT COUNT(*), COALESCE(SUM(tutar),0) FROM kasa_hareketleri WHERE substr(tarih,1,10)=? AND tur='GELIR'", (secili_tarih,))
        gelir_adet, gelir_toplam = self.db.cursor.fetchone() or (0, 0)
        self.db.cursor.execute("SELECT COUNT(*) FROM kasa_oturumlari WHERE substr(acilis_tarih,1,10)=?", (secili_tarih,))
        oturum_sayisi = int((self.db.cursor.fetchone() or [0])[0] or 0)

        self.rapor.setText(
            f"Tarih: {secili_tarih}\n"
            f"Aynı tabloda açılış / kapanış / kasa farkı kayıtları listelenir.\n"
            f"Gün içi kasa açılışları: {oturum_sayisi}\n"
            f"Açılış / devir toplamı: {top['acilis']:.2f} TL\n"
            f"Günlük gelir hareketleri: {int(gelir_adet or 0)} adet / {float(gelir_toplam or 0):.2f} TL\n"
            f"Günlük gider hareketleri: {int(gider_adet or 0)} adet / {float(gider_toplam or 0):.2f} TL\n"
            f"Nakit kasa: {top['nakit']:.2f} TL\n"
            f"Kredi kartı satışları: {top['kredi']:.2f} TL\n"
            f"Paket satışları: {top['paket']:.2f} TL\n"
            f"Veresiye satışları (kasa dışı): {top['veresiye']:.2f} TL\n"
            f"Nakit kasa farkı: {top['nakit_fark']:+.2f} TL\n"
            f"Diğer ödemeler farkı: {top['diger_fark']:+.2f} TL\n"
            f"Genel toplam: {top['genel']:.2f} TL\n"
            f"Not: Tüm açılış ve kapanış işlemleri ayrı oturum kayıtları içinde saklanır."
        )

        try:
            self.bilgisayar_bazli_ozet_yukle(secili_tarih)
        except Exception:
            pass

    def bilgisayar_bazli_ozet_yukle(self, tarih_str):
        try:
            tarih_str = str(tarih_str or '').strip()[:10]
        except Exception:
            tarih_str = ''
        if not tarih_str:
            try:
                tarih_str = self.secili_tarih_str()
            except Exception:
                tarih_str = ''

        satis_map = {}
        try:
            self.db.cursor.execute(
                "SELECT COALESCE(NULLIF(TRIM(COALESCE(terminal_adi,'')),''),'BILGISAYAR') AS terminal, "
                "COALESCE(SUM(CASE WHEN odeme_turu='NAKİT' THEN toplam ELSE 0 END),0), "
                "COALESCE(SUM(CASE WHEN odeme_turu='KREDİ KARTI' THEN toplam ELSE 0 END),0), "
                "COALESCE(SUM(CASE WHEN odeme_turu='PAKET' THEN toplam ELSE 0 END),0), "
                "COALESCE(SUM(CASE WHEN odeme_turu='VERESİYE' THEN toplam ELSE 0 END),0) "
                "FROM satislar WHERE substr(tarih,1,10)=? GROUP BY terminal",
                (tarih_str,)
            )
            for term, nakit, kart, paket, veresiye in (self.db.cursor.fetchall() or []):
                satis_map[str(term or 'BILGISAYAR')] = {
                    'nakit': float(nakit or 0),
                    'kart': float(kart or 0),
                    'paket': float(paket or 0),
                    'veresiye': float(veresiye or 0)
                }
        except Exception:
            satis_map = {}

        kasa_map = {}
        try:
            self.db.cursor.execute(
                "SELECT COALESCE(NULLIF(TRIM(COALESCE(terminal_adi,'')),''),'BILGISAYAR') AS terminal, "
                "COALESCE(SUM(CASE WHEN tur='GELIR' THEN tutar ELSE 0 END),0), "
                "COALESCE(SUM(CASE WHEN tur='GIDER' THEN tutar ELSE 0 END),0), "
                "COALESCE(SUM(CASE WHEN tur='KASA_FARKI' THEN tutar ELSE 0 END),0), "
                "COALESCE(SUM(CASE WHEN tur='KASA_FARKI_DIGER' THEN tutar ELSE 0 END),0) "
                "FROM kasa_hareketleri WHERE substr(tarih,1,10)=? GROUP BY terminal",
                (tarih_str,)
            )
            for term, gelir, gider, nakit_fark, diger_fark in (self.db.cursor.fetchall() or []):
                kasa_map[str(term or 'BILGISAYAR')] = {
                    'gelir': float(gelir or 0),
                    'gider': float(gider or 0),
                    'nakit_fark': float(nakit_fark or 0),
                    'diger_fark': float(diger_fark or 0)
                }
        except Exception:
            kasa_map = {}

        tum_terminaller = sorted(set(list(satis_map.keys()) + list(kasa_map.keys())))
        rows = []
        for term in tum_terminaller:
            s = satis_map.get(term, {})
            k = kasa_map.get(term, {})
            nakit = float(s.get('nakit', 0))
            kart = float(s.get('kart', 0))
            paket = float(s.get('paket', 0))
            ver = float(s.get('veresiye', 0))
            gelir = float(k.get('gelir', 0))
            gider = float(k.get('gider', 0))
            nf = float(k.get('nakit_fark', 0))
            df = float(k.get('diger_fark', 0))
            toplam = (nakit + kart + paket + gelir - gider + nf + df)
            rows.append((term, nakit, kart, paket, ver, gelir, gider, nf, df, toplam))

        rows.sort(key=lambda x: float(x[-1] or 0), reverse=True)

        try:
            self.tablo_bilgisayar.setRowCount(0)
        except Exception:
            return

        t_nakit = t_kart = t_paket = t_ver = t_gelir = t_gider = t_nf = t_df = t_top = 0.0
        for term, nakit, kart, paket, ver, gelir, gider, nf, df, toplam in rows:
            row = self.tablo_bilgisayar.rowCount()
            self.tablo_bilgisayar.insertRow(row)
            vals = [
                str(term),
                f"{float(nakit):.2f}",
                f"{float(kart):.2f}",
                f"{float(paket):.2f}",
                f"{float(ver):.2f}",
                f"{float(gelir):.2f}",
                f"{float(gider):.2f}",
                f"{float(nf):+.2f}",
                f"{float(df):+.2f}",
                f"{float(toplam):.2f}"
            ]
            for i, v in enumerate(vals):
                self.tablo_bilgisayar.setItem(row, i, QTableWidgetItem(v))
            t_nakit += float(nakit); t_kart += float(kart); t_paket += float(paket); t_ver += float(ver)
            t_gelir += float(gelir); t_gider += float(gider); t_nf += float(nf); t_df += float(df); t_top += float(toplam)

        if rows:
            row = self.tablo_bilgisayar.rowCount()
            self.tablo_bilgisayar.insertRow(row)
            toplam_vals = [
                'GENEL TOPLAM',
                f"{t_nakit:.2f}",
                f"{t_kart:.2f}",
                f"{t_paket:.2f}",
                f"{t_ver:.2f}",
                f"{t_gelir:.2f}",
                f"{t_gider:.2f}",
                f"{t_nf:+.2f}",
                f"{t_df:+.2f}",
                f"{t_top:.2f}"
            ]
            for i, v in enumerate(toplam_vals):
                it = QTableWidgetItem(str(v))
                try:
                    it.setFont(QFont('Arial', 10, QFont.Weight.Bold))
                except Exception:
                    pass
                self.tablo_bilgisayar.setItem(row, i, it)

    def oturumlari_goster(self):
        dlg = KasaOturumlariDialog(self.db, self.secili_tarih_str(), self)
        dlg.exec()

    def sag_tik_menu(self, pos):
        row = self.tablo.rowAt(pos.y())
        if row < 0:
            return
        self.tablo.selectRow(row)
        tur_item = self.tablo.item(row, 2)
        tur = tur_item.text().strip().upper() if tur_item else ''
        menu = QMenu(self)
        act_sil = menu.addAction('Satırı Sil / İptal Et')
        if tur not in ('GELIR', 'GIDER', 'KASA_FARKI', 'KASA_FARKI_DIGER'):
            act_sil.setEnabled(False)
            act_sil.setText('Sadece gelir / gider / kasa farkı satırları silinebilir')
        secim = menu.exec(self.tablo.viewport().mapToGlobal(pos))
        if secim == act_sil and act_sil.isEnabled():
            self.kasa_satiri_sil(row)

    def kasa_satiri_sil(self, row):
        id_item = self.tablo.item(row, 0)
        tur_item = self.tablo.item(row, 2)
        if not id_item or not tur_item:
            QMessageBox.warning(self, 'Uyarı', 'Silinecek hareket bulunamadı.')
            return
        hareket_id = int(id_item.text())
        tur = tur_item.text().strip().upper()
        if tur not in ('GELIR', 'GIDER', 'KASA_FARKI', 'KASA_FARKI_DIGER'):
            QMessageBox.warning(self, 'Uyarı', 'Sadece gelir / gider / kasa farkı kayıtları silinebilir.')
            return
        if QMessageBox.question(self, 'Onay', f'{tur} kaydı iptal edilsin mi?') != QMessageBox.StandardButton.Yes:
            return
        if QMessageBox.question(self, 'Son Onay', 'Bu işlem geri alınamaz. Emin misiniz?') != QMessageBox.StandardButton.Yes:
            return
        self.db.kasa_hareket_sil(hareket_id)
        self.listele()
        pencere = self.window()
        if hasattr(pencere, 'satis_ekrani'):
            pencere.satis_ekrani.kasa_durumunu_yukle()
        QMessageBox.information(self, 'Başarılı', 'Gelir / gider kaydı iptal edildi.')

    def kasa_islemi_ekle(self):
        tur = self.cmb_islem.currentText()
        odeme_turu = self.cmb_islem_odeme.currentText() if hasattr(self, 'cmb_islem_odeme') else 'NAKİT'
        tutar = sayi_temizle(self.inp_tutar.text())
        aciklama = self.inp_aciklama.text().strip()
        if tutar <= 0:
            QMessageBox.warning(self, 'Uyarı', 'Geçerli bir tutar girin.')
            return
        pencere = self.window()
        kullanici = getattr(pencere, 'aktif_kullanici', '') if pencere else ''
        top = self.db.kasa_toplamlarini_getir()

        if tur == 'GIDER':
            mevcut = top['nakit']
            if odeme_turu == 'KREDİ KARTI':
                mevcut = top['kredi']
            elif odeme_turu == 'PAKET':
                mevcut = top['paket']
            if tutar > mevcut:
                QMessageBox.warning(self, 'Uyarı', f'Seçilen ödeme türündeki mevcut bakiyeden büyük gider girilemez.\nMevcut: {mevcut:.2f} TL')
                return

        self.db.kasa_hareket_ekle(tur, tutar, odeme_turu, aciklama, kullanici)
        self.inp_tutar.clear()
        self.inp_aciklama.clear()
        self.listele()
        if hasattr(pencere, 'satis_ekrani'):
            pencere.satis_ekrani.kasa_durumunu_yukle()
        QMessageBox.information(self, 'Başarılı', 'Kasa hareketi kaydedildi.')

    def _rapor_html(self):
        import html
        secili_tarih = self.secili_tarih_str()
        satirlar = []
        for r in range(self.tablo.rowCount()):
            satirlar.append(
                "<tr>" + "".join(f"<td>{html.escape(self.tablo.item(r, c).text() if self.tablo.item(r, c) else '')}</td>" for c in range(self.tablo.columnCount())) + "</tr>"
            )
        return f"""
        <h2>ULTRAPOS Günlük Kasa Raporu</h2>
        <p><b>Tarih:</b> {secili_tarih}</p>
        <pre>{html.escape(self.rapor.text())}</pre>
        <table border='1' cellspacing='0' cellpadding='4' width='100%'>
            <tr><th>ID</th><th>Tarih</th><th>Tür</th><th>Ödeme</th><th>Tutar</th><th>Açıklama</th><th>Kullanıcı</th><th>Ref</th><th>Oturum</th></tr>
            {''.join(satirlar)}
        </table>
        """

    def gunluk_pdf_aktar(self):
        if not _PRINT_YUKLU:
            QMessageBox.warning(self, 'Uyarı', 'PDF yazdırma için QtPrintSupport gereklidir.')
            return
        tarih_label = self.dt_rapor.date().toString('dd.MM.yyyy')
        path, _ = QFileDialog.getSaveFileName(self, 'Günlük Kasa PDF Kaydet', f'kasa_raporu_{tarih_label}.pdf', 'PDF Files (*.pdf)')
        if not path:
            return
        printer = QPrinter(QPrinter.PrinterMode.HighResolution)
        printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
        printer.setOutputFileName(path)
        printer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
        printer.setPageMargins(QMarginsF(10, 10, 10, 10), QPageLayout.Unit.Millimeter)
        doc = QTextDocument()
        doc.setHtml(self._rapor_html())
        doc.print(printer)
        QMessageBox.information(self, 'Başarılı', 'Günlük kasa raporu PDF olarak kaydedildi.')

    def excel_aktar(self):
        if not _PANDAS_YUKLU:
            QMessageBox.warning(self, 'Uyarı', 'Excel aktarımı için pandas gereklidir.')
            return
        tarih_label = self.dt_rapor.date().toString('dd.MM.yyyy')
        path, _ = QFileDialog.getSaveFileName(self, 'Kasa Raporunu Kaydet', f'kasa_raporu_{tarih_label}.xlsx', 'Excel Files (*.xlsx)')
        if not path:
            return
        data = []
        for r in range(self.tablo.rowCount()):
            data.append([self.tablo.item(r, c).text() if self.tablo.item(r, c) else '' for c in range(self.tablo.columnCount())])
        pd.DataFrame(data, columns=['Tarih', 'Tür', 'Ödeme', 'Tutar', 'Açıklama', 'Kullanıcı', 'Ref', 'Oturum']).to_excel(path, index=False)
        QMessageBox.information(self, 'Başarılı', 'Günlük kasa raporu Excel olarak kaydedildi.')
