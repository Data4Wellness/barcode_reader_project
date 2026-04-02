"""
Barkod / etiket ekranı — ürün etiket tasarımı, önizleme ve yazdırma.
"""
try:
    from PyQt6.QtCore import Qt
    from PyQt6.QtGui import (
        QColor,
        QFont,
        QPainter,
        QPen,
        QPixmap,
    )
    try:
        from PyQt6.QtCore import QRectF, QSizeF
    except ImportError:
        from PyQt6.QtGui import QRectF, QSizeF
    from PyQt6.QtWidgets import (
        QWidget,
        QHBoxLayout,
        QVBoxLayout,
        QGridLayout,
        QLabel,
        QPushButton,
        QLineEdit,
        QComboBox,
        QTableWidget,
        QTableWidgetItem,
        QHeaderView,
        QFrame,
        QMessageBox,
        QRadioButton,
    )
    try:
        from PyQt6.QtPrintSupport import QPrinter, QPrinterInfo
        from PyQt6.QtGui import QPageLayout, QPageSize, QMarginsF
        _PRINT_YUKLU = True
    except ImportError:
        QPrinter = QPrinterInfo = None
        QPageLayout = QPageSize = QMarginsF = None
        _PRINT_YUKLU = False
    _PYQT6_YUKLU = True
except ImportError:
    _PYQT6_YUKLU = False
    Qt = None
    QColor = QFont = QPainter = QPen = QPixmap = QRectF = QSizeF = None
    QWidget = QHBoxLayout = QVBoxLayout = QGridLayout = object
    QLabel = QPushButton = QLineEdit = QComboBox = object
    QTableWidget = QTableWidgetItem = QHeaderView = QFrame = object
    QMessageBox = QRadioButton = object
    QPrinter = QPrinterInfo = QPageLayout = QPageSize = QMarginsF = None
    _PRINT_YUKLU = False

try:
    from reportlab.graphics.barcode import code128
    _REPORTLAB_YUKLU = True
except ImportError:
    code128 = None
    _REPORTLAB_YUKLU = False

try:
    from ultrapos.core.barcode_utils import _ultra_ean13_bilgisi_hesapla
except Exception:
    _ultra_ean13_bilgisi_hesapla = None

try:
    from ultrapos.core.data_utils import sayi_temizle
except Exception:
    def sayi_temizle(metin) -> float:
        try:
            return float(str(metin).replace(',', '.').replace(' ', ''))
        except Exception:
            return 0.0


class BarkodEkrani(QWidget):
    SABLONLAR = {
        "Raf Etiketi Büyük Fiyat": {"w": 100, "h": 50, "kolon": 1, "tip": "shelf", "barcode": "EAN13", "printer_mode": "ETIKET"},
        "Küçük Ürün Etiketi": {"w": 40, "h": 30, "kolon": 1, "tip": "small", "barcode": "EAN13", "printer_mode": "ETIKET"},
        "Zebra / TSC 58x40": {"w": 58, "h": 40, "kolon": 1, "tip": "normal", "barcode": "EAN13", "printer_mode": "ETIKET"},
        "Zebra / TSC 80x50": {"w": 80, "h": 50, "kolon": 1, "tip": "normal", "barcode": "EAN13", "printer_mode": "ETIKET"},
        "Çift Kolon 40x30": {"w": 40, "h": 30, "kolon": 2, "tip": "small", "barcode": "EAN13", "printer_mode": "ETIKET"},
        "A4 3x8 Küçük Etiket": {"w": 40, "h": 30, "kolon": 3, "tip": "small", "barcode": "EAN13", "printer_mode": "A4", "rows": 8},
        "A4 2x6 Raf Etiketi": {"w": 90, "h": 48, "kolon": 2, "tip": "shelf", "barcode": "EAN13", "printer_mode": "A4", "rows": 6},
    }

    def __init__(self, db):
        super().__init__()
        self.db = db
        self.secili_urun = None
        self.sablon_tipi = "normal"
        self.kolon_sayisi = 1
        self.satir_sayisi = 1

        ana = QHBoxLayout(self)
        ana.setContentsMargins(12, 12, 12, 12)
        ana.setSpacing(12)

        sol = QFrame()
        sol.setStyleSheet("""
            QFrame{background:white;border:1px solid #d9e2ec;border-radius:4px;}
            QLabel{font-weight:bold;color:#2c3e50;border:none;}
            QLineEdit,QComboBox,QTableWidget{background:white;color:#2c3e50;border:1px solid #c7ced6;padding:6px;}
            QPushButton{background:#34495e;color:white;font-weight:bold;border:none;padding:10px 12px;border-radius:0px;}
            QPushButton:hover{background:#2c3e50;}
            QRadioButton{font-weight:bold;color:#2c3e50;}
        """)
        sol_lay = QVBoxLayout(sol)
        sol_lay.setContentsMargins(14, 14, 14, 14)
        sol_lay.setSpacing(10)

        baslik = QLabel("BARKOD-ETİKET")
        baslik.setStyleSheet("font-size:22px;font-weight:bold;color:#1f2d3d;border:none;")
        sol_lay.addWidget(baslik)

        info = QLabel("Market tipi raf etiketi, küçük ürün etiketi, etiket yazıcı modu ve A4 çoklu etiket desteği")
        info.setWordWrap(True)
        info.setStyleSheet("font-size:12px;color:#5f6b77;border:none;font-weight:normal;")
        sol_lay.addWidget(info)

        mod_lay = QHBoxLayout()
        self.rb_etiket = QRadioButton("Etiket Yazıcı Modu")
        self.rb_a4 = QRadioButton("A4 Çoklu Etiket")
        self.rb_etiket.setChecked(True)
        self.rb_etiket.toggled.connect(self.mod_degisti)
        self.rb_a4.toggled.connect(self.mod_degisti)
        mod_lay.addWidget(self.rb_etiket)
        mod_lay.addWidget(self.rb_a4)
        mod_lay.addStretch(1)
        sol_lay.addLayout(mod_lay)

        sablon_lay = QHBoxLayout()
        self.cmb_sablon = QComboBox()
        self.cmb_sablon.addItems(list(self.SABLONLAR.keys()))
        self.cmb_sablon.currentTextChanged.connect(self.sablon_degisti)
        sablon_lay.addWidget(QLabel("Şablon"))
        sablon_lay.addWidget(self.cmb_sablon, 1)
        sol_lay.addLayout(sablon_lay)

        ara_lay = QHBoxLayout()
        self.inp_ara = QLineEdit()
        self.inp_ara.setPlaceholderText("Ürün ara: barkod / ad")
        self.inp_ara.textChanged.connect(self.urunleri_listele)
        btn_yenile = QPushButton("YENİLE")
        btn_yenile.clicked.connect(self.urunleri_listele)
        ara_lay.addWidget(self.inp_ara, 1)
        ara_lay.addWidget(btn_yenile)
        sol_lay.addLayout(ara_lay)

        self.tbl_urun = QTableWidget(0, 5)
        self.tbl_urun.setHorizontalHeaderLabels(["Barkod", "Ürün", "Fiyat", "Birim", "Stok"])
        self.tbl_urun.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tbl_urun.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tbl_urun.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tbl_urun.setAlternatingRowColors(True)
        self.tbl_urun.cellClicked.connect(self.urun_sec_satirdan)
        self.tbl_urun.doubleClicked.connect(self.tek_tik_yazdir)
        sol_lay.addWidget(self.tbl_urun, 1)

        form = QGridLayout()
        form.setHorizontalSpacing(8)
        form.setVerticalSpacing(8)

        self.cmb_barkod_tipi = QComboBox()
        self.cmb_barkod_tipi.addItems(["EAN13", "EAN8", "UPCA", "Code128", "Code39", "Extended39", "QR"])
        self.cmb_barkod_tipi.currentTextChanged.connect(lambda _=None: self.onizleme_guncelle())

        self.cmb_yazici = QComboBox()
        self.yazicilari_yukle()

        self.cmb_yazici_modu = QComboBox()
        self.cmb_yazici_modu.addItems(["Zebra / TSC Etiket", "Windows Genel Etiket", "A4 Çoklu Etiket"])
        self.cmb_yazici_modu.currentTextChanged.connect(lambda _=None: self.onizleme_guncelle())

        self.inp_genislik = QLineEdit("58")
        self.inp_yukseklik = QLineEdit("40")
        self.inp_kopya = QLineEdit("1")
        self.inp_kolon = QLineEdit("1")
        self.inp_satir = QLineEdit("1")
        self.inp_yatay_bosluk = QLineEdit("2")
        self.inp_dikey_bosluk = QLineEdit("2")
        self.inp_yazi1 = QLineEdit()
        self.inp_yazi2 = QLineEdit()

        for w in [self.inp_genislik, self.inp_yukseklik, self.inp_kopya, self.inp_kolon, self.inp_satir,
                  self.inp_yatay_bosluk, self.inp_dikey_bosluk, self.inp_yazi1, self.inp_yazi2]:
            w.textChanged.connect(lambda _=None: self.onizleme_guncelle())

        form.addWidget(QLabel("Barkod Tipi"), 0, 0)
        form.addWidget(self.cmb_barkod_tipi, 0, 1)
        form.addWidget(QLabel("Yazıcı"), 1, 0)
        form.addWidget(self.cmb_yazici, 1, 1)
        form.addWidget(QLabel("Yazıcı Modu"), 2, 0)
        form.addWidget(self.cmb_yazici_modu, 2, 1)
        form.addWidget(QLabel("Etiket Genişliği (mm)"), 3, 0)
        form.addWidget(self.inp_genislik, 3, 1)
        form.addWidget(QLabel("Etiket Yüksekliği (mm)"), 4, 0)
        form.addWidget(self.inp_yukseklik, 4, 1)
        form.addWidget(QLabel("Kolon"), 5, 0)
        form.addWidget(self.inp_kolon, 5, 1)
        form.addWidget(QLabel("Satır"), 6, 0)
        form.addWidget(self.inp_satir, 6, 1)
        form.addWidget(QLabel("Yatay Boşluk (mm)"), 7, 0)
        form.addWidget(self.inp_yatay_bosluk, 7, 1)
        form.addWidget(QLabel("Dikey Boşluk (mm)"), 8, 0)
        form.addWidget(self.inp_dikey_bosluk, 8, 1)
        form.addWidget(QLabel("Kopya"), 9, 0)
        form.addWidget(self.inp_kopya, 9, 1)
        form.addWidget(QLabel("Üst Yazı"), 10, 0)
        form.addWidget(self.inp_yazi1, 10, 1)
        form.addWidget(QLabel("Alt Yazı"), 11, 0)
        form.addWidget(self.inp_yazi2, 11, 1)
        sol_lay.addLayout(form)

        hazir_lay = QHBoxLayout()
        for etiket in ["RAF", "KÜÇÜK", "58x40", "80x50", "ÇİFT 40x30", "A4 3x8", "A4 2x6"]:
            btn = QPushButton(etiket)
            btn.clicked.connect(lambda _, e=etiket: self.kisa_sablon_sec(e))
            hazir_lay.addWidget(btn)
        sol_lay.addLayout(hazir_lay)

        btn_lay = QHBoxLayout()
        self.btn_onizle = QPushButton("ÖNİZLE")
        self.btn_onizle.clicked.connect(self.onizleme_guncelle)
        self.btn_yazdir = QPushButton("YAZDIR")
        self.btn_yazdir.clicked.connect(self.yazdir)
        self.btn_tek = QPushButton("TEK TIK YAZDIR")
        self.btn_tek.clicked.connect(self.tek_tik_yazdir)
        btn_lay.addWidget(self.btn_onizle)
        btn_lay.addWidget(self.btn_yazdir)
        btn_lay.addWidget(self.btn_tek)
        sol_lay.addLayout(btn_lay)

        sag = QFrame()
        sag.setStyleSheet("QFrame{background:white;border:1px solid #d9e2ec;border-radius:4px;} QLabel{border:none;}")
        sag_lay = QVBoxLayout(sag)
        sag_lay.setContentsMargins(14, 14, 14, 14)
        sag_lay.setSpacing(10)

        lbl_prev = QLabel("ETİKET ÖNİZLEME")
        lbl_prev.setStyleSheet("font-size:18px;font-weight:bold;color:#1f2d3d;")
        sag_lay.addWidget(lbl_prev)

        self.lbl_secili = QLabel("Seçili ürün: -")
        self.lbl_secili.setStyleSheet("font-size:13px;color:#5f6b77;")
        sag_lay.addWidget(self.lbl_secili)

        self.lbl_onizleme = QLabel()
        self.lbl_onizleme.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_onizleme.setMinimumSize(460, 520)
        self.lbl_onizleme.setStyleSheet("background:#f8fafc;border:1px dashed #b0bec5;")
        sag_lay.addWidget(self.lbl_onizleme, 1)

        self.lbl_ipucu = QLabel("Hazır şablonlar: raf etiketi, küçük ürün etiketi, Zebra/TSC etiket modu, A4 çoklu etiket.")
        self.lbl_ipucu.setWordWrap(True)
        self.lbl_ipucu.setStyleSheet("font-size:12px;color:#5f6b77;")
        sag_lay.addWidget(self.lbl_ipucu)

        ana.addWidget(sol, 5)
        ana.addWidget(sag, 4)

        self.sablon_degisti(self.cmb_sablon.currentText())
        self.urunleri_listele()

    def mm_to_px(self, mm, ratio=12):
        return max(1, int(round(float(mm) * ratio)))

    def yazicilari_yukle(self):
        self.cmb_yazici.clear()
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
        if self.cmb_yazici.count() == 0:
            self.cmb_yazici.addItem("Varsayılan Yazıcı", "")

    def mod_degisti(self):
        if self.rb_a4.isChecked():
            self.cmb_yazici_modu.setCurrentText("A4 Çoklu Etiket")
            if "A4" not in self.cmb_sablon.currentText():
                self.cmb_sablon.setCurrentText("A4 3x8 Küçük Etiket")
        else:
            if self.cmb_yazici_modu.currentText() == "A4 Çoklu Etiket":
                self.cmb_yazici_modu.setCurrentText("Zebra / TSC Etiket")
            if "A4" in self.cmb_sablon.currentText():
                self.cmb_sablon.setCurrentText("Zebra / TSC 58x40")
        self.onizleme_guncelle()

    def kisa_sablon_sec(self, etiket):
        mapping = {
            "RAF": "Raf Etiketi Büyük Fiyat",
            "KÜÇÜK": "Küçük Ürün Etiketi",
            "58x40": "Zebra / TSC 58x40",
            "80x50": "Zebra / TSC 80x50",
            "ÇİFT 40x30": "Çift Kolon 40x30",
            "A4 3x8": "A4 3x8 Küçük Etiket",
            "A4 2x6": "A4 2x6 Raf Etiketi",
        }
        hedef = mapping.get(etiket)
        if hedef:
            self.cmb_sablon.setCurrentText(hedef)

    def sablon_degisti(self, sablon):
        cfg = self.SABLONLAR.get(sablon, self.SABLONLAR["Zebra / TSC 58x40"])
        self.sablon_tipi = cfg["tip"]
        self.kolon_sayisi = int(cfg["kolon"])
        self.satir_sayisi = int(cfg.get("rows", 1))
        self.inp_genislik.setText(str(cfg["w"]))
        self.inp_yukseklik.setText(str(cfg["h"]))
        self.inp_kolon.setText(str(cfg["kolon"]))
        self.inp_satir.setText(str(self.satir_sayisi))
        self.cmb_barkod_tipi.setCurrentText(cfg.get("barcode", "EAN13"))
        if cfg.get("printer_mode") == "A4":
            self.rb_a4.setChecked(True)
            self.cmb_yazici_modu.setCurrentText("A4 Çoklu Etiket")
        else:
            self.rb_etiket.setChecked(True)
            self.cmb_yazici_modu.setCurrentText("Zebra / TSC Etiket")
        if self.secili_urun:
            self.inp_yazi1.setText(self.secili_urun["ad"])
            self.inp_yazi2.setText(self.varsayilan_alt_yazi())
        self.onizleme_guncelle()

    def varsayilan_alt_yazi(self):
        if not self.secili_urun:
            return ""
        fiyat = float(self.secili_urun.get("fiyat", 0) or 0)
        return f"{fiyat:.2f} TL" if self.sablon_tipi == "shelf" else f"Fiyat: {fiyat:.2f} TL"

    def urunleri_listele(self):
        ara = self.inp_ara.text().strip()
        like = f"%{ara}%"
        self.db.cursor.execute(
            "SELECT barkod, ad, COALESCE(satis1,0), COALESCE(birim,'adet'), COALESCE(stok,0) "
            "FROM urunler WHERE barkod LIKE ? OR ad LIKE ? ORDER BY ad",
            (like, like)
        )
        kayitlar = self.db.cursor.fetchall()
        self.tbl_urun.setRowCount(0)
        for r in kayitlar:
            row = self.tbl_urun.rowCount()
            self.tbl_urun.insertRow(row)
            vals = [str(r[0] or ''), str(r[1] or ''), f"{float(r[2] or 0):.2f} TL", str(r[3] or ''), str(r[4] or 0)]
            for i, v in enumerate(vals):
                self.tbl_urun.setItem(row, i, QTableWidgetItem(v))

    # alias for MarketApp.anlik_ekran_guncelle compatibility
    def listele(self):
        self.urunleri_listele()

    def urun_sec_satirdan(self, row, col=0):
        barkod = self.tbl_urun.item(row, 0).text().strip()
        ad = self.tbl_urun.item(row, 1).text().strip()
        fiyat = sayi_temizle(self.tbl_urun.item(row, 2).text())
        self.secili_urun = {"barkod": barkod, "ad": ad, "fiyat": float(fiyat or 0)}
        self.lbl_secili.setText(f"Seçili ürün: {ad} | Barkod: {barkod}")
        self.inp_yazi1.setText(ad)
        self.inp_yazi2.setText(self.varsayilan_alt_yazi())
        self.onizleme_guncelle()

    def barkod_pattern_getir(self, barkod_tipi, barkod_degeri):
        barkod_degeri = str(barkod_degeri or '').strip()
        if barkod_tipi == 'EAN13':
            if _ultra_ean13_bilgisi_hesapla is None:
                raise ValueError("EAN13 modülü yüklü değil.")
            ean = _ultra_ean13_bilgisi_hesapla(barkod_degeri)
            widget = ean['widget']
            s = ean['full']
            lquiet = widget._calc_quiet(widget.lquiet)
            rquiet = widget._calc_quiet(widget.rquiet)
            bits = [lquiet * '0', widget._tail]
            widget._encode_left(s, bits.append)
            bits.append(widget._sep)
            z = ord('0')
            for c in s[widget._start_right:]:
                bits.append(widget._right[ord(c) - z])
            bits.append(widget._tail)
            bits.append(rquiet * '0')
            return {"type": "ean13", "pattern": ''.join(bits), "text": s}
        else:
            if not barkod_degeri:
                raise ValueError("Code128 barkod değeri boş olamaz.")
            if code128 is None:
                raise ValueError("reportlab kütüphanesi yüklü değil.")
            bc = code128.Code128(barkod_degeri)
            bc.validate()
            bc.encode()
            dec = bc.decompose()
            if not dec:
                raise ValueError("Code128 barkod oluşturulamadı.")
            return {"type": "code128", "pattern": dec, "text": barkod_degeri}

    def barkod_pixmap_uret(self, barkod_tipi, barkod_degeri, hedef_w, hedef_h):
        info = self.barkod_pattern_getir(barkod_tipi, barkod_degeri)
        pix = QPixmap(max(200, int(hedef_w)), max(80, int(hedef_h)))
        pix.fill(Qt.GlobalColor.white)

        painter = QPainter(pix)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("black"))

        margin_x = 10
        top_y = 4
        text_h = max(18, min(28, int(round(pix.height() * 0.24))))
        bar_h = max(28, pix.height() - text_h - 8)

        if info["type"] == "ean13":
            bits = info["pattern"]
            available_w = max(60, pix.width() - margin_x * 2)
            module_w = max(1, int(available_w / len(bits)))
            total_w = len(bits) * module_w
            x = (pix.width() - total_w) // 2
            for idx, ch in enumerate(bits):
                if ch == '1':
                    long_bar = (idx < 3) or (45 <= idx <= 49) or (idx >= len(bits) - 3)
                    extra = 8 if long_bar else 0
                    painter.drawRect(x, top_y, module_w, bar_h + extra)
                x += module_w
            painter.setPen(QColor("black"))
            f = QFont("Arial")
            f.setBold(True)
            f.setPixelSize(max(12, min(22, int(round(text_h * 0.95)))))
            painter.setFont(f)
            painter.drawText(0, pix.height() - text_h + 2, pix.width(), text_h, int(Qt.AlignmentFlag.AlignCenter | Qt.AlignmentFlag.AlignVCenter), info["text"])
        else:
            dec = info["pattern"]
            oa = ord('a') - 1
            oA = ord('A') - 1
            units = 0
            for c in dec:
                oc = ord(c)
                if 'a' <= c <= 'z':
                    units += (oc - oa)
                elif 'A' <= c <= 'Z':
                    units += (oc - oA)
            available_w = max(60, pix.width() - margin_x * 2)
            unit_w = max(1, int(available_w / max(1, units)))
            total_w = units * unit_w
            x = (pix.width() - total_w) // 2
            for c in dec:
                oc = ord(c)
                if 'a' <= c <= 'z':
                    x += (oc - oa) * unit_w
                elif 'A' <= c <= 'Z':
                    w = (oc - oA) * unit_w
                    painter.drawRect(x, top_y, w, bar_h)
                    x += w
            painter.setPen(QColor("black"))
            f = QFont("Arial")
            f.setBold(True)
            f.setPixelSize(max(11, min(20, int(round(text_h * 0.88)))))
            painter.setFont(f)
            painter.drawText(0, pix.height() - text_h + 2, pix.width(), text_h, int(Qt.AlignmentFlag.AlignCenter | Qt.AlignmentFlag.AlignVCenter), info["text"])

        painter.end()
        return pix

    def etiket_pixmap_tek(self):
        if not self.secili_urun:
            raise ValueError("Önce bir ürün seçin.")
        gen = max(25, int(float(sayi_temizle(self.inp_genislik.text()) or 58)))
        yuk = max(18, int(float(sayi_temizle(self.inp_yukseklik.text()) or 40)))
        barkod_tipi = self.cmb_barkod_tipi.currentText()
        barkod = self.secili_urun['barkod']
        yazi1 = self.inp_yazi1.text().strip() or self.secili_urun['ad']
        yazi2 = self.inp_yazi2.text().strip() or self.varsayilan_alt_yazi()

        px_w = self.mm_to_px(gen, 10)
        px_h = self.mm_to_px(yuk, 10)
        pix = QPixmap(px_w, px_h)
        pix.fill(Qt.GlobalColor.white)
        p = QPainter(pix)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setPen(QPen(QColor("#666"), 1))
        p.drawRect(0, 0, px_w - 1, px_h - 1)

        if self.sablon_tipi == "shelf":
            title_h = int(px_h * 0.20)
            price_h = int(px_h * 0.24)
            barcode_h = max(40, px_h - title_h - price_h - 20)
            title_font = QFont("Arial", max(9, int(px_h / 14)))
            title_font.setBold(True)
            p.setFont(title_font)
            p.setPen(QColor("black"))
            p.drawText(QRectF(8, 4, px_w - 16, title_h), int(Qt.AlignmentFlag.AlignCenter | Qt.AlignmentFlag.AlignVCenter | Qt.TextFlag.TextWordWrap), yazi1)

            b_pix = self.barkod_pixmap_uret(barkod_tipi, barkod, px_w - 24, barcode_h)
            bx = (px_w - b_pix.width()) // 2
            by = title_h + 2
            p.drawPixmap(bx, by, b_pix)

            pf = QFont("Arial", max(14, int(px_h / 8)))
            pf.setBold(True)
            p.setFont(pf)
            p.drawText(QRectF(8, px_h - price_h - 3, px_w - 16, price_h), int(Qt.AlignmentFlag.AlignCenter | Qt.AlignmentFlag.AlignVCenter), yazi2)

        elif self.sablon_tipi == "small":
            title_h = int(px_h * 0.20)
            footer_h = int(px_h * 0.15)
            barcode_h = max(34, px_h - title_h - footer_h - 14)
            tf = QFont("Arial", max(7, int(px_h / 18)))
            tf.setBold(True)
            p.setFont(tf)
            p.drawText(QRectF(6, 4, px_w - 12, title_h), int(Qt.AlignmentFlag.AlignCenter | Qt.AlignmentFlag.AlignVCenter | Qt.TextFlag.TextWordWrap), yazi1)

            b_pix = self.barkod_pixmap_uret(barkod_tipi, barkod, px_w - 14, barcode_h)
            bx = (px_w - b_pix.width()) // 2
            by = title_h + 2
            p.drawPixmap(bx, by, b_pix)

            ff = QFont("Arial", max(6, int(px_h / 22)))
            p.setFont(ff)
            p.drawText(QRectF(5, px_h - footer_h - 2, px_w - 10, footer_h), int(Qt.AlignmentFlag.AlignCenter | Qt.AlignmentFlag.AlignVCenter | Qt.TextFlag.TextWordWrap), yazi2)

        else:
            title_h = int(px_h * 0.18)
            footer_h = int(px_h * 0.14)
            barcode_h = max(36, px_h - title_h - footer_h - 18)

            tf = QFont("Arial", max(8, int(px_h / 16)))
            tf.setBold(True)
            p.setFont(tf)
            p.drawText(QRectF(8, 4, px_w - 16, title_h), int(Qt.AlignmentFlag.AlignCenter | Qt.AlignmentFlag.AlignVCenter | Qt.TextFlag.TextWordWrap), yazi1)

            b_pix = self.barkod_pixmap_uret(barkod_tipi, barkod, px_w - 20, barcode_h)
            bx = (px_w - b_pix.width()) // 2
            by = title_h + 4
            p.drawPixmap(bx, by, b_pix)

            ff = QFont("Arial", max(7, int(px_h / 20)))
            p.setFont(ff)
            p.drawText(QRectF(8, px_h - footer_h - 4, px_w - 16, footer_h), int(Qt.AlignmentFlag.AlignCenter | Qt.AlignmentFlag.AlignVCenter), yazi2)

        p.end()
        return pix, gen, yuk

    def sayfa_pixmap_olustur(self, onizleme=False):
        tek, gen, yuk = self.etiket_pixmap_tek()
        kolon = max(1, int(sayi_temizle(self.inp_kolon.text()) or self.kolon_sayisi or 1))
        satir = max(1, int(sayi_temizle(self.inp_satir.text()) or self.satir_sayisi or 1))
        yatay_gap_mm = max(0, sayi_temizle(self.inp_yatay_bosluk.text()) or 0)
        dikey_gap_mm = max(0, sayi_temizle(self.inp_dikey_bosluk.text()) or 0)
        gap_x = 18 if onizleme else self.mm_to_px(yatay_gap_mm, 8)
        gap_y = 18 if onizleme else self.mm_to_px(dikey_gap_mm, 8)

        px_w = tek.width() * kolon + gap_x * (kolon - 1) + 20
        px_h = tek.height() * satir + gap_y * (satir - 1) + 20

        sayfa = QPixmap(px_w, px_h)
        sayfa.fill(Qt.GlobalColor.white)
        p = QPainter(sayfa)
        p.fillRect(0, 0, px_w, px_h, QColor("white"))

        for r in range(satir):
            for c in range(kolon):
                x = 10 + c * (tek.width() + gap_x)
                y = 10 + r * (tek.height() + gap_y)
                p.drawPixmap(x, y, tek)

        p.end()
        return sayfa, gen, yuk, kolon, satir

    def onizleme_guncelle(self):
        try:
            sayfa, gen, yuk, kolon, satir = self.sayfa_pixmap_olustur(onizleme=True)
            hedef_w = max(420, self.lbl_onizleme.width() - 10)
            hedef_h = max(520, self.lbl_onizleme.height() - 10)
            scaled = sayfa.scaled(hedef_w, hedef_h, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            self.lbl_onizleme.setText("")
            self.lbl_onizleme.setPixmap(scaled)
        except Exception as e:
            self.lbl_onizleme.setPixmap(QPixmap())
            self.lbl_onizleme.setText(str(e))

    def yazdir(self):
        if not _PRINT_YUKLU:
            QMessageBox.warning(self, "Uyarı", "Yazdırma modülü yüklü değil.")
            return
        try:
            sayfa, gen, yuk, kolon, satir = self.sayfa_pixmap_olustur(onizleme=False)
        except Exception as e:
            QMessageBox.warning(self, "Uyarı", str(e))
            return

        kopya = max(1, int(sayi_temizle(self.inp_kopya.text()) or 1))
        printer = QPrinter(QPrinter.PrinterMode.HighResolution)
        printer.setOutputFormat(QPrinter.OutputFormat.NativeFormat)

        secili_yazici = self.cmb_yazici.currentData()
        if secili_yazici:
            printer.setPrinterName(str(secili_yazici))

        yatay_gap_mm = max(0, sayi_temizle(self.inp_yatay_bosluk.text()) or 0)
        dikey_gap_mm = max(0, sayi_temizle(self.inp_dikey_bosluk.text()) or 0)

        if self.rb_a4.isChecked() or self.cmb_yazici_modu.currentText() == "A4 Çoklu Etiket":
            page_w_mm = 210
            page_h_mm = 297
            margins = QMarginsF(6, 6, 6, 6)
        else:
            page_w_mm = gen * kolon + max(0, kolon - 1) * yatay_gap_mm + 4
            page_h_mm = yuk * satir + max(0, satir - 1) * dikey_gap_mm + 4
            if "Zebra / TSC" in self.cmb_yazici_modu.currentText():
                margins = QMarginsF(1, 1, 1, 1)
            else:
                margins = QMarginsF(2, 2, 2, 2)

        try:
            printer.setPageLayout(QPageLayout(
                QPageSize(QSizeF(page_w_mm, page_h_mm), QPageSize.Unit.Millimeter),
                QPageLayout.Orientation.Portrait,
                margins
            ))
        except Exception:
            pass

        painter = QPainter()
        if not painter.begin(printer):
            QMessageBox.warning(self, "Uyarı", "Yazıcı başlatılamadı.")
            return

        try:
            page_rect = printer.pageRect(QPrinter.Unit.DevicePixel)
            pw = int(page_rect.width())
            ph = int(page_rect.height())
            px = int(page_rect.x())
            py = int(page_rect.y())

            for i in range(kopya):
                if i > 0:
                    printer.newPage()
                scaled = sayfa.scaled(pw, ph, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                x = px + (pw - scaled.width()) // 2
                y = py + (ph - scaled.height()) // 2
                painter.drawPixmap(x, y, scaled)
        finally:
            painter.end()

        QMessageBox.information(self, "Başarılı", f"{kopya} adet etiket yazdırıldı.")

    def tek_tik_yazdir(self, *args):
        if not self.secili_urun:
            row = self.tbl_urun.currentRow()
            if row >= 0:
                self.urun_sec_satirdan(row)
        if not self.secili_urun:
            QMessageBox.warning(self, "Uyarı", "Önce bir ürün seçin.")
            return
        self.inp_kopya.setText("1")
        self.inp_satir.setText("1")
        self.yazdir()
