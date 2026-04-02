"""
Resim yükleme, kopyalama ve Qt label gösterimi yardımcıları.
"""
import base64
import os
import shutil
import tempfile
from datetime import datetime

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPixmap

from ultrapos.config import base_dir, img_dir


def kopyala_resim(path: str) -> str:
    """Ürün resmini img_dir altına kopyalar ve yeni yolu döner."""
    if not path or not os.path.exists(path):
        return ''
    ext = os.path.splitext(path)[1]
    yeni = f"img_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}{ext}"
    hedef = os.path.join(img_dir, yeni)
    shutil.copy2(path, hedef)
    return hedef


def ultra_resim_yolu_coz(path: str) -> str:
    """Verilen resim yolunu çeşitli konumlarda arar ve bulunan yolu döner."""
    adaylar = []
    try:
        ham = str(path or '').strip()
    except Exception:
        ham = ''
    if not ham:
        return ''
    adaylar.append(ham)
    try:
        adaylar.append(os.path.normpath(ham))
    except Exception:
        pass
    try:
        if not os.path.isabs(ham):
            adaylar.append(os.path.join(base_dir, ham))
    except Exception:
        pass
    try:
        adaylar.append(os.path.join(img_dir, os.path.basename(ham)))
    except Exception:
        pass
    gorulen: set = set()
    for aday in adaylar:
        if not aday:
            continue
        try:
            norm = os.path.normpath(aday)
        except Exception:
            norm = aday
        if norm in gorulen:
            continue
        gorulen.add(norm)
        try:
            if os.path.exists(norm):
                return norm
        except Exception:
            pass
    return ''


def ultra_label_resim_goster(
    label,
    path: str,
    genislik: int = 116,
    yukseklik: int = 116,
    bos_yazi: str = 'Resim Önizleme',
) -> bool:
    """Resmi Qt label'a ölçekleyerek yükler."""
    try:
        cozulmus = ultra_resim_yolu_coz(path)
        pix = QPixmap()
        if cozulmus:
            if not pix.load(cozulmus):
                try:
                    with open(cozulmus, 'rb') as f:
                        pix.loadFromData(f.read())
                except Exception:
                    pass
        if not pix.isNull():
            label.setText('')
            label.setPixmap(
                pix.scaled(
                    genislik,
                    yukseklik,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
            return True
    except Exception:
        pass
    try:
        label.clear()
        label.setText(bos_yazi)
    except Exception:
        pass
    return False


def _ultra_embedded_icon_hazirla(icon_data: str) -> str:
    """Gömülü base64 ikonu diske yazar ve dosya yolunu döner."""
    hedefler = [
        os.path.join(base_dir, "ultra_barkod_icon.ico"),
        os.path.join(tempfile.gettempdir(), "ultra_barkod_icon.ico"),
    ]
    ikon_bytes = base64.b64decode(icon_data)
    for hedef in hedefler:
        try:
            klasor = os.path.dirname(hedef)
            if klasor:
                os.makedirs(klasor, exist_ok=True)
            if (not os.path.exists(hedef)) or os.path.getsize(hedef) != len(ikon_bytes):
                with open(hedef, "wb") as f:
                    f.write(ikon_bytes)
            return hedef
        except Exception:
            continue
    return hedefler[-1]
