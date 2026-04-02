"""ultrapos.core.data_utils birim testleri."""
import pytest
from ultrapos.core.data_utils import (
    sayi_temizle, tamsayi_temizle, normalize_header,
    tarih_bugun, tarih_parse, _safe_float_text, _ultra_bugun_str,
)
from datetime import date


class TestSayiTemizle:
    def test_nokta_virgul(self):
        assert sayi_temizle("1.234,56") == 1234.56

    def test_sadece_virgul(self):
        assert sayi_temizle("1234,56") == 1234.56

    def test_sadece_nokta(self):
        assert sayi_temizle("1234.56") == 1234.56

    def test_tl_sembol(self):
        assert sayi_temizle("100₺") == 100.0

    def test_bos(self):
        assert sayi_temizle("") == 0.0

    def test_none(self):
        assert sayi_temizle(None) == 0.0

    def test_nan(self):
        assert sayi_temizle("nan") == 0.0

    def test_sayi(self):
        assert sayi_temizle(42) == 42.0

    def test_negatif(self):
        assert sayi_temizle("-15,5") == -15.5


class TestTamsayiTemizle:
    def test_yuvarla(self):
        assert tamsayi_temizle("3,7") == 4

    def test_tam_sayi(self):
        assert tamsayi_temizle("10") == 10


class TestNormalizeHeader:
    def test_turkce_harfler(self):
        assert normalize_header("Ürün Adı") == "urunadi"

    def test_bosluk(self):
        assert normalize_header("Stok Adedi") == "stokadedi"

    def test_kucuk(self):
        assert normalize_header("KDV") == "kdv"


class TestTarihFonksiyonlari:
    def test_tarih_bugun(self):
        assert tarih_bugun() == date.today()

    def test_tarih_parse(self):
        assert tarih_parse("2026-03-31") == date(2026, 3, 31)

    def test_ultra_bugun_str(self):
        assert _ultra_bugun_str() == date.today().strftime('%Y-%m-%d')


class TestSafeFloatText:
    def test_normal(self):
        assert _safe_float_text("3.14") == 3.14

    def test_virgullu(self):
        assert _safe_float_text("3,14") == 3.14

    def test_tl(self):
        assert _safe_float_text("50TL") == 50.0

    def test_bos(self):
        assert _safe_float_text("") == 0.0
