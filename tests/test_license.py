"""Tests for ultrapos.core.license"""
import json
import pytest
import tempfile
from pathlib import Path
from unittest.mock import patch

from ultrapos.core.license import (
    cihaz_id_uret,
    cihaz_eslesir,
    cihaz_id_normalize,
    norm_lisans6,
    demo_durumu_getir,
    demo_gun_sayisi,
    demo_suresi_doldu_mu,
    _mac_hex_duzelt,
    _mac_gorunur_format,
    durum_yukle,
    durum_kaydet,
)


class TestMacHelpers:
    def test_mac_hex_duzelt_valid(self):
        assert _mac_hex_duzelt('AA-BB-CC-DD-EE-FF') == 'AABBCCDDEEFF'

    def test_mac_hex_duzelt_colon_format(self):
        assert _mac_hex_duzelt('aa:bb:cc:dd:ee:ff') == 'AABBCCDDEEFF'

    def test_mac_hex_duzelt_all_zeros_returns_empty(self):
        assert _mac_hex_duzelt('000000000000') == ''

    def test_mac_hex_duzelt_invalid_returns_empty(self):
        assert _mac_hex_duzelt('invalid') == ''
        assert _mac_hex_duzelt('') == ''
        assert _mac_hex_duzelt(None) == ''

    def test_mac_gorunur_format_valid(self):
        result = _mac_gorunur_format('AABBCCDDEEFF')
        assert result == 'AA-BB-CC-DD-EE-FF'

    def test_mac_gorunur_format_invalid_returns_empty(self):
        assert _mac_gorunur_format('') == ''
        assert _mac_gorunur_format(None) == ''


class TestCihazIdNormalize:
    def test_ultra_format_recognized(self):
        cihaz_id = 'ULTRA-ABC123-DEF456-GHI789'
        assert cihaz_id_normalize(cihaz_id) == cihaz_id

    def test_mac_format_recognized(self):
        result = cihaz_id_normalize('AA-BB-CC-DD-EE-FF')
        assert result == 'MAC-AABBCCDDEEFF'

    def test_empty_returns_empty(self):
        assert cihaz_id_normalize('') == ''
        assert cihaz_id_normalize(None) == ''

    def test_unrecognized_returns_empty(self):
        assert cihaz_id_normalize('random-string') == ''

    def test_case_insensitive(self):
        result = cihaz_id_normalize('aa-bb-cc-dd-ee-ff')
        assert result == 'MAC-AABBCCDDEEFF'


class TestCihazIdUret:
    def test_returns_string(self):
        result = cihaz_id_uret()
        assert isinstance(result, str)
        assert len(result) > 0

    def test_stable_across_calls(self):
        id1 = cihaz_id_uret()
        id2 = cihaz_id_uret()
        assert id1 == id2


class TestCihazEslesir:
    def test_matches_current_device(self):
        cihaz_id = cihaz_id_uret()
        assert cihaz_eslesir(cihaz_id, cihaz_id)

    def test_no_match_for_unknown_device(self):
        assert not cihaz_eslesir('ULTRA-000000-000000-000000')

    def test_empty_kayitli_returns_false(self):
        assert not cihaz_eslesir('')
        assert not cihaz_eslesir(None)

    def test_explicit_match(self):
        assert cihaz_eslesir('ULTRA-ABCDEF-123456-789012', 'ULTRA-ABCDEF-123456-789012')


class TestNormLisans6:
    def test_none_returns_empty_tuple(self):
        assert norm_lisans6(None) == ('', '', '', 0, '', '')

    def test_empty_returns_empty_tuple(self):
        assert norm_lisans6(()) == ('', '', '', 0, '', '')

    def test_5_element_pads_to_6(self):
        result = norm_lisans6(('kod', 'bitis', 'cihaz', 1, 'demo'))
        assert len(result) == 6
        assert result[5] == ''

    def test_6_element_unchanged(self):
        input_tuple = ('kod', 'bitis', 'cihaz', 1, 'demo', 'baslangic')
        assert norm_lisans6(input_tuple) == input_tuple

    def test_more_than_6_elements_takes_first_6(self):
        result = norm_lisans6(('a', 'b', 'c', 1, 'd', 'e', 'extra'))
        assert len(result) == 6


class TestDurumYukleSave:
    def test_yukle_returns_dict(self):
        result = durum_yukle()
        assert isinstance(result, dict)

    def test_save_and_load(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            test_path = Path(tmpdir) / 'test_state.json'
            veri = {'test_key': 'test_value', 'sayı': 42}
            # Patch the state file path
            with patch('ultrapos.core.license.lisans_durum_dosyasi', return_value=test_path):
                durum_kaydet(veri)
                yuklu = durum_yukle()
            assert yuklu.get('test_key') == 'test_value'
            assert yuklu.get('sayı') == 42


class TestDemoDurumu:
    def test_returns_dict_with_required_keys(self):
        result = demo_durumu_getir(guncelle=False)
        assert 'cihaz_id' in result
        assert 'demo_baslangic' in result
        assert 'demo_sifirlandi' in result

    def test_demo_baslangic_is_date_string(self):
        result = demo_durumu_getir(guncelle=False)
        baslangic = result['demo_baslangic']
        assert len(baslangic) == 10  # YYYY-MM-DD
        assert baslangic[4] == '-'
        assert baslangic[7] == '-'

    def test_demo_gun_sayisi_returns_int(self):
        days = demo_gun_sayisi('2020-01-01')
        assert isinstance(days, int)
        assert days > 0

    def test_demo_gun_sayisi_invalid_date(self):
        days = demo_gun_sayisi('invalid')
        assert days == 0

    def test_demo_suresi_doldu_old_date(self):
        assert demo_suresi_doldu_mu('2020-01-01')

    def test_demo_suresi_doldu_today(self):
        from ultrapos.core.data_utils import tarih_bugun
        today = tarih_bugun().strftime('%Y-%m-%d')
        assert not demo_suresi_doldu_mu(today)
