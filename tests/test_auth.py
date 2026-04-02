"""ultrapos.core.auth birim testleri."""
from ultrapos.core.auth import (
    cihaz_id_uret,
    ultra_oturum_terminal_adi,
    ultra_oturum_token_uret,
    lisans_kodu_uret,
    lisans_kodu_gecerli_mi,
    hash_sifre,
    sifre_dogrula,
)


class TestCihazId:
    def test_format(self):
        cid = cihaz_id_uret()
        parcalar = cid.split('-')
        assert parcalar[0] == 'ULTRA'
        assert len(parcalar) == 4
        assert all(len(p) == 6 for p in parcalar[1:])

    def test_tekrar_uretim(self):
        # Aynı makinede iki kez çağrılınca aynı sonuç üretmeli
        assert cihaz_id_uret() == cihaz_id_uret()


class TestLisans:
    def test_uret_ve_dogrula(self):
        cid = "ULTRA-AAAAAA-BBBBBB-CCCCCC"
        bitis = "2026-12-31"
        kod = lisans_kodu_uret(cid, bitis)
        assert lisans_kodu_gecerli_mi(cid, bitis, kod)

    def test_yanlis_kod(self):
        assert not lisans_kodu_gecerli_mi("X", "2026-01-01", "YANLIS-KOD")

    def test_format(self):
        kod = lisans_kodu_uret("ULTRA-111111-222222-333333", "2026-06-01")
        assert kod.startswith("ULTRAPOS-20260601-")
        assert len(kod) == len("ULTRAPOS-20260601-") + 12


class TestSifreHashleme:
    def test_hash_uzunlugu(self):
        assert len(hash_sifre("963671")) == 64  # SHA-256 hex = 64 karakter

    def test_dogrulama_basarili(self):
        assert sifre_dogrula("963671", hash_sifre("963671"))

    def test_yanlis_sifre(self):
        assert not sifre_dogrula("yanlis", hash_sifre("963671"))

    def test_bos_sifre(self):
        assert sifre_dogrula("", hash_sifre(""))

    def test_tekrar_uretim(self):
        # Aynı şifre hep aynı hash'i üretmeli
        assert hash_sifre("abc") == hash_sifre("abc")


class TestOturum:
    def test_token_uzunlugu(self):
        tok = ultra_oturum_token_uret("ultra")
        assert len(tok) == 32

    def test_token_benzersizligi(self):
        t1 = ultra_oturum_token_uret("ultra")
        t2 = ultra_oturum_token_uret("ultra")
        assert t1 != t2  # time.time_ns() farkı yeterli

    def test_terminal_adi_dolu(self):
        assert len(ultra_oturum_terminal_adi()) > 0
