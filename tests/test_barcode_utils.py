"""ultrapos.core.barcode_utils birim testleri."""
import pytest
from ultrapos.core.barcode_utils import (
    _ultra_ean13_bilgisi_hesapla,
    terazi_barkod_coz_basit,
)


class TestEAN13:
    def test_12_haneli_gecerli(self):
        bilgi = _ultra_ean13_bilgisi_hesapla("590123412345")
        assert len(bilgi["full"]) == 13
        assert bilgi["full"] == "5901234123457"

    def test_13_haneli_dogru_kontrol(self):
        bilgi = _ultra_ean13_bilgisi_hesapla("5901234123457")
        assert bilgi["corrected"] is False

    def test_13_haneli_yanlis_kontrol(self):
        # Kontrol hanesi yanlış ama strict=False olduğu için düzeltilir
        bilgi = _ultra_ean13_bilgisi_hesapla("5901234123450")
        assert bilgi["corrected"] is True
        assert bilgi["full"] == "5901234123457"

    def test_strict_yanlis_kontrol(self):
        with pytest.raises(ValueError):
            _ultra_ean13_bilgisi_hesapla("5901234123450", strict=True)

    def test_gecersiz_uzunluk(self):
        with pytest.raises(ValueError):
            _ultra_ean13_bilgisi_hesapla("123")

    def test_harf_iceren_barkod(self):
        # Harfler filtrelenip sadece rakamlar kalır
        bilgi = _ultra_ean13_bilgisi_hesapla("590123412345x")
        assert bilgi["full"] == "5901234123457"


class TestTeraziBarkodCozBasit:
    def test_gecerli_kilo_barkodu(self):
        # Ön ek 21, ürün kodu 12345, ağırlık 1.250 kg
        barkod = "2112345012500"
        urun_kod, agirlik = terazi_barkod_coz_basit(barkod)
        assert urun_kod == "12345"
        assert agirlik == pytest.approx(1.25, abs=0.001)

    def test_gecersiz_barkod(self):
        urun_kod, agirlik = terazi_barkod_coz_basit("1234567890123")
        assert urun_kod is None
        assert agirlik is None

    def test_kisa_barkod(self):
        urun_kod, agirlik = terazi_barkod_coz_basit("123")
        assert urun_kod is None
