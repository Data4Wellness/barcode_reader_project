"""
UltraPOS tablo yardımcı bileşenleri.

Sütun başlığına arama/filtreleme kutuları ekler.
PyQt6 gerektirir (çalışma zamanında içe aktarılır).
"""

import logging

_logger = logging.getLogger(__name__)

try:
    from PyQt6.QtWidgets import (
        QHeaderView, QLineEdit, QTextEdit, QLabel, QComboBox, QCheckBox,
        QTableWidget, QObject,
    )
    from PyQt6.QtCore import Qt, QEvent, QRect
    from PyQt6.QtGui import QColor
    _PYQT6_YUKLU = True
except ImportError:
    _PYQT6_YUKLU = False
    QHeaderView = object
    QObject = object


if _PYQT6_YUKLU:

    class UltraKolonFiltreHeader(QHeaderView):
        """
        QTableWidget için hem başlık hem de sütun bazlı arama kutusu içeren
        özel yatay başlık görünümü.
        """

        def __init__(self, tablo):
            super().__init__(Qt.Orientation.Horizontal, tablo)
            self._tablo = tablo
            self._editler = {}
            self._filtre_yukseklik = 30
            self._baslik_yukseklik = 28
            self.setMinimumSectionSize(40)
            self.sectionResized.connect(self._editleri_yerlestir)
            self.sectionMoved.connect(self._editleri_yerlestir)
            try:
                self.geometriesChanged.connect(self._editleri_yerlestir)
            except Exception:
                pass
            try:
                self.sortIndicatorChanged.connect(self._editleri_yerlestir)
            except Exception:
                pass
            self._editleri_olustur()

        def _kolon_etiketi(self, kolon):
            try:
                item = self._tablo.horizontalHeaderItem(kolon)
                if item is not None and item.text().strip():
                    return item.text().strip()
            except Exception:
                pass
            try:
                model = self._tablo.model()
                val = model.headerData(kolon, Qt.Orientation.Horizontal)
                if val is not None and str(val).strip():
                    return str(val).strip()
            except Exception:
                pass
            return f'Sütun {kolon + 1}'

        def _edit_text_degisti(self, *args):
            try:
                yardimci = getattr(self._tablo, '_ultra_kolon_filtre_yardimci', None)
                if yardimci is not None:
                    yardimci.filtreyi_uygula()
            except Exception:
                pass

        def _editleri_temizle(self):
            for edit in list(self._editler.values()):
                try:
                    edit.deleteLater()
                except Exception:
                    pass
            self._editler = {}

        def _editleri_olustur(self):
            self._editleri_temizle()
            try:
                kolon_sayisi = int(self._tablo.columnCount())
            except Exception:
                kolon_sayisi = 0
            for kolon in range(kolon_sayisi):
                edit = QLineEdit(self.viewport())
                edit.setClearButtonEnabled(True)
                edit.setPlaceholderText(self._kolon_etiketi(kolon))
                edit.setProperty('_ultra_filtre_kolon', kolon)
                edit.setAlignment(Qt.AlignmentFlag.AlignLeft)
                edit.textChanged.connect(self._edit_text_degisti)
                edit.setStyleSheet(
                    'padding:4px 6px;background:white;border:1px solid #c7d1dc;'
                    'border-radius:0px;font-size:11px;'
                )
                self._editler[kolon] = edit
            self._editleri_yerlestir()
            self.viewport().update()
            self.updateGeometry()

        def filtre_metni(self, kolon):
            try:
                return self._editler.get(kolon).text().strip()
            except Exception:
                return ''

        def filtreleri_temizle(self):
            for edit in self._editler.values():
                try:
                    edit.blockSignals(True)
                    edit.clear()
                    edit.blockSignals(False)
                except Exception:
                    pass
            self._edit_text_degisti()

        def sizeHint(self):
            sh = super().sizeHint()
            baslik_h = max(self._baslik_yukseklik, sh.height())
            sh.setHeight(baslik_h + self._filtre_yukseklik + 6)
            return sh

        def updateGeometries(self):
            super().updateGeometries()
            self._editleri_yerlestir()

        def resizeEvent(self, event):
            super().resizeEvent(event)
            self._editleri_yerlestir()

        def showEvent(self, event):
            super().showEvent(event)
            self._editleri_yerlestir()

        def paintSection(self, painter, rect, logicalIndex):
            if not rect.isValid():
                return
            ust = QRect(rect)
            ust.setHeight(max(24, self._baslik_yukseklik))
            super().paintSection(painter, ust, logicalIndex)
            alt = QRect(rect)
            alt.setTop(ust.bottom() + 1)
            painter.save()
            try:
                painter.fillRect(alt, self.palette().window())
                painter.setPen(QColor('#d6dde5'))
                painter.drawLine(alt.left(), alt.top(), alt.right(), alt.top())
                painter.drawLine(alt.left(), alt.bottom(), alt.right(), alt.bottom())
            finally:
                painter.restore()

        def _editleri_yerlestir(self, *args):
            y = max(24, self._baslik_yukseklik) + 3
            h = max(22, self._filtre_yukseklik - 6)
            for kolon, edit in list(self._editler.items()):
                try:
                    if self.isSectionHidden(kolon):
                        edit.hide()
                        continue
                    x = self.sectionViewportPosition(kolon) + 1
                    w = max(24, self.sectionSize(kolon) - 2)
                    edit.setGeometry(int(x), int(y), int(w), int(h))
                    edit.show()
                except Exception:
                    try:
                        edit.hide()
                    except Exception:
                        pass

    # Eski ad (geriye dönük uyumluluk)
    _UltraKolonFiltreHeader = UltraKolonFiltreHeader


    class UltraKolonFiltreYardimcisi:
        """
        Tablo ile filtre başlığını birbirine bağlar;
        tablo içeriği değiştiğinde filtreyi yeniden uygular.
        """

        def __init__(self, tablo, header):
            self.tablo = tablo
            self.header = header
            self._model = None
            self._sinyalleri_bagla()

        def _sinyalleri_bagla(self):
            try:
                self.tablo.horizontalScrollBar().valueChanged.connect(
                    self.header._editleri_yerlestir
                )
            except Exception:
                pass
            try:
                self.tablo.itemChanged.connect(lambda *args: self.filtreyi_uygula())
            except Exception:
                pass
            try:
                model = self.tablo.model()
                self._model = model
                model.rowsInserted.connect(lambda *args: self.filtreyi_uygula())
                model.rowsRemoved.connect(lambda *args: self.filtreyi_uygula())
                model.columnsInserted.connect(lambda *args: self._kolonlar_degisti())
                model.columnsRemoved.connect(lambda *args: self._kolonlar_degisti())
                model.modelReset.connect(lambda *args: self._kolonlar_degisti())
                model.layoutChanged.connect(lambda *args: self.filtreyi_uygula())
                model.dataChanged.connect(lambda *args: self.filtreyi_uygula())
                try:
                    model.headerDataChanged.connect(lambda *args: self._kolonlar_degisti())
                except Exception:
                    pass
            except Exception:
                pass

        def _kolonlar_degisti(self):
            try:
                self.header._editleri_olustur()
            except Exception:
                pass
            self.filtreyi_uygula()

        def _hucre_metin(self, satir, kolon):
            try:
                item = self.tablo.item(satir, kolon)
                if item is not None:
                    return str(item.text() or '')
            except Exception:
                pass
            try:
                widget = self.tablo.cellWidget(satir, kolon)
                if isinstance(widget, QLineEdit):
                    return str(widget.text() or '')
                if isinstance(widget, QTextEdit):
                    return str(widget.toPlainText() or '')
                if isinstance(widget, QLabel):
                    return str(widget.text() or '')
                if isinstance(widget, QComboBox):
                    return str(widget.currentText() or '')
                if isinstance(widget, QCheckBox):
                    return '1' if widget.isChecked() else '0'
            except Exception:
                pass
            try:
                model = self.tablo.model()
                idx = model.index(satir, kolon)
                val = model.data(idx)
                return '' if val is None else str(val)
            except Exception:
                return ''

        def filtreyi_uygula(self):
            filtreler = {}
            for kolon in range(int(self.tablo.columnCount())):
                try:
                    metin = self.header.filtre_metni(kolon)
                except Exception:
                    metin = ''
                metin = str(metin or '').strip().casefold()
                if metin:
                    filtreler[kolon] = metin
            satir_sayisi = int(self.tablo.rowCount())
            if not filtreler:
                for satir in range(satir_sayisi):
                    try:
                        self.tablo.setRowHidden(satir, False)
                    except Exception:
                        pass
                return
            for satir in range(satir_sayisi):
                gorunsun = True
                for kolon, aranan in filtreler.items():
                    deger = self._hucre_metin(satir, kolon).casefold()
                    if aranan not in deger:
                        gorunsun = False
                        break
                try:
                    self.tablo.setRowHidden(satir, not gorunsun)
                except Exception:
                    pass

    # Eski ad
    _UltraKolonFiltreYardimcisi = UltraKolonFiltreYardimcisi


    class UltraKolonFiltreKurucu(QObject):
        """
        Uygulama genelinde QTableWidget'lere otomatik filtre başlığı ekler.
        QApplication.installEventFilter ile kurulur.
        Belirli tabloları atlamak için exclusion_checker callable'ı verilebilir.
        """

        def __init__(self, app, exclusion_checker=None):
            super().__init__(app)
            self._app = app
            self._exclusion_checker = exclusion_checker  # callable(tablo) -> bool

        def eventFilter(self, obj, event):
            try:
                etip = event.type()
                if etip in (QEvent.Type.Show, QEvent.Type.Polish) and isinstance(obj, QTableWidget):
                    kolon_filtre_tak(obj, exclusion_checker=self._exclusion_checker)
            except Exception:
                pass
            return False

    # Eski ad
    _UltraKolonFiltreKurucu = UltraKolonFiltreKurucu


    def kolon_filtre_tak(tablo, exclusion_checker=None):
        """
        Verilen QTableWidget'a sütun filtresi ekler.
        exclusion_checker(tablo) callable'ı True döndürürse atlar.
        Zaten takılıysa atlar.
        """
        if tablo is None:
            return False
        try:
            if getattr(tablo, '_ultra_kolon_filtre_takili', False):
                return False
        except Exception:
            pass
        try:
            if int(tablo.columnCount()) <= 0:
                return False
        except Exception:
            return False
        if exclusion_checker is not None:
            try:
                if exclusion_checker(tablo):
                    return False
            except Exception:
                pass
        try:
            eski_header = tablo.horizontalHeader()
        except Exception:
            eski_header = None
        try:
            resize_mode_map = {}
            if eski_header is not None:
                for kolon in range(int(tablo.columnCount())):
                    try:
                        resize_mode_map[kolon] = eski_header.sectionResizeMode(kolon)
                    except Exception:
                        pass
            yeni_header = UltraKolonFiltreHeader(tablo)
            if eski_header is not None:
                try:
                    yeni_header.setSectionsMovable(eski_header.sectionsMovable())
                    yeni_header.setHighlightSections(eski_header.highlightSections())
                    yeni_header.setStretchLastSection(eski_header.stretchLastSection())
                    yeni_header.setSectionsClickable(eski_header.sectionsClickable())
                except Exception:
                    pass
                for attr in ('setDefaultAlignment', 'setSortIndicatorShown',
                             'setDefaultSectionSize'):
                    try:
                        getter = attr.replace('set', 'get' if 'get' in attr else '', 1)
                        # Use direct attribute approach
                    except Exception:
                        pass
                try:
                    yeni_header.setDefaultAlignment(eski_header.defaultAlignment())
                except Exception:
                    pass
                try:
                    yeni_header.setSortIndicatorShown(eski_header.isSortIndicatorShown())
                except Exception:
                    pass
                try:
                    yeni_header.setDefaultSectionSize(eski_header.defaultSectionSize())
                except Exception:
                    pass
            tablo.setHorizontalHeader(yeni_header)
            for kolon, mode in resize_mode_map.items():
                try:
                    yeni_header.setSectionResizeMode(kolon, mode)
                except Exception:
                    pass
            yardimci = UltraKolonFiltreYardimcisi(tablo, yeni_header)
            setattr(tablo, '_ultra_kolon_filtre_yardimci', yardimci)
            setattr(tablo, '_ultra_kolon_filtre_takili', True)
            try:
                tablo.setProperty('_ultra_kolon_filtre_takili', True)
            except Exception:
                pass
            try:
                yeni_header._editleri_yerlestir()
            except Exception:
                pass
            try:
                yardimci.filtreyi_uygula()
            except Exception:
                pass
            return True
        except Exception:
            _logger.exception("kolon_filtre_tak başarısız")
            return False

    # Eski ad
    _ultra_kolon_filtre_tak = kolon_filtre_tak


    def kolon_filtreleri_baslat(app, exclusion_checker=None):
        """
        QApplication'a UltraKolonFiltreKurucu event filtresi kurar.
        İkinci çağrılarda mevcut kurucuyu döner (tekrar kurmaz).
        """
        try:
            mevcut = getattr(app, '_ultra_kolon_filtre_kurucu', None)
            if mevcut is not None:
                return mevcut
        except Exception:
            pass
        try:
            kurucu = UltraKolonFiltreKurucu(app, exclusion_checker=exclusion_checker)
            app.installEventFilter(kurucu)
            setattr(app, '_ultra_kolon_filtre_kurucu', kurucu)
            return kurucu
        except Exception:
            _logger.exception("kolon_filtreleri_baslat başarısız")
            return None

    # Eski ad
    _ultra_kolon_filtreleri_baslat = kolon_filtreleri_baslat

else:
    # PyQt6 yoksa boş stub'lar
    class UltraKolonFiltreHeader:
        pass

    class UltraKolonFiltreYardimcisi:
        pass

    class UltraKolonFiltreKurucu:
        pass

    _UltraKolonFiltreHeader = UltraKolonFiltreHeader
    _UltraKolonFiltreYardimcisi = UltraKolonFiltreYardimcisi
    _UltraKolonFiltreKurucu = UltraKolonFiltreKurucu

    def kolon_filtre_tak(tablo, exclusion_checker=None):
        return False

    def kolon_filtreleri_baslat(app, exclusion_checker=None):
        return None

    _ultra_kolon_filtre_tak = kolon_filtre_tak
    _ultra_kolon_filtreleri_baslat = kolon_filtreleri_baslat
