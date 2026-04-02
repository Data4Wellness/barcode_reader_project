"""Tests for ultrapos.hardware.scale.TeraziManager"""
import pytest
from ultrapos.hardware.scale import TeraziManager, TERAZI_MODELLERI


class TestTeraziManagerInit:
    def test_default_weight_zero(self):
        tm = TeraziManager()
        assert tm.get_weight() == 0.0

    def test_default_ayarlar(self):
        tm = TeraziManager()
        assert tm.ayarlar['terazi_aktif'] == 0
        assert tm.ayarlar['terazi_model'] == 'GENERIC'
        assert tm.ayarlar['terazi_port'] == ''
        assert tm.ayarlar['terazi_baud'] == 9600
        assert tm.ayarlar['terazi_otomatik_port'] == 1
        assert tm.ayarlar['terazi_stabil_ornek'] == 4

    def test_not_connected_without_db(self):
        tm = TeraziManager()
        assert tm.ser is None
        assert not tm.running

    def test_all_model_profiles_exist(self):
        for model in ['GENERIC', 'CAS', 'DIGI', 'TEM', 'BIZERBA', 'TOLEDO', 'JADEVER']:
            assert model in TERAZI_MODELLERI


class TestTeraziManagerAyarlar:
    def test_ayarlari_uygula_pasif(self):
        tm = TeraziManager()
        ok, msg = tm.ayarlari_uygula(aktif=False, auto_connect=False)
        assert not ok
        assert 'pasif' in msg.lower()

    def test_ayarlari_uygula_updates_dict(self):
        tm = TeraziManager()
        tm.ayarlari_uygula(aktif=True, model='CAS', port='COM3', baud=4800,
                           otomatik_port=False, min_agirlik=0.01, stabil_ornek=6,
                           auto_connect=False)
        assert tm.ayarlar['terazi_model'] == 'CAS'
        assert tm.ayarlar['terazi_baud'] == 4800
        assert tm.ayarlar['terazi_otomatik_port'] == 0
        assert tm.ayarlar['terazi_min_agirlik'] == 0.01
        assert tm.ayarlar['terazi_stabil_ornek'] == 6

    def test_stabil_ornek_minimum_2(self):
        tm = TeraziManager()
        tm.ayarlari_uygula(stabil_ornek=0, auto_connect=False)
        assert tm.ayarlar['terazi_stabil_ornek'] >= 2


class TestParseWeight:
    def _tm(self, model='GENERIC'):
        tm = TeraziManager()
        tm.ayarlar['terazi_model'] = model
        return tm

    def test_generic_kg(self):
        tm = self._tm('GENERIC')
        assert tm.parse_weight('1.234 KG') == pytest.approx(1.234)

    def test_generic_grams(self):
        tm = self._tm('GENERIC')
        val = tm.parse_weight('500 G')
        assert val == pytest.approx(0.5)

    def test_cas_format(self):
        tm = self._tm('CAS')
        val = tm.parse_weight('1.500 KG')
        assert val == pytest.approx(1.5)

    def test_digi_net_format(self):
        tm = self._tm('DIGI')
        val = tm.parse_weight('NET: 2.250 KG')
        assert val == pytest.approx(2.25)

    def test_err_returns_none(self):
        tm = self._tm('GENERIC')
        assert tm.parse_weight('ERR') is None

    def test_over_returns_none(self):
        tm = self._tm('GENERIC')
        assert tm.parse_weight('OVER') is None

    def test_empty_returns_none(self):
        tm = self._tm('GENERIC')
        assert tm.parse_weight('') is None
        assert tm.parse_weight(None) is None

    def test_tem_format(self):
        tm = self._tm('TEM')
        val = tm.parse_weight('0.780')
        assert val == pytest.approx(0.78)


class TestStability:
    def test_not_stable_without_enough_readings(self):
        tm = TeraziManager()
        tm.ayarlar['terazi_stabil_ornek'] = 4
        tm.weight_history.append(1.0)
        tm._refresh_stability()
        assert not tm.is_stable()

    def test_stable_with_consistent_readings(self):
        tm = TeraziManager()
        tm.ayarlar['terazi_stabil_ornek'] = 4
        tm.ayarlar['terazi_min_agirlik'] = 0.005
        for _ in range(5):
            tm.weight_history.append(1.234)
        tm._refresh_stability()
        assert tm.is_stable()
        assert tm.get_stable_weight() == pytest.approx(1.234)

    def test_not_stable_with_varying_readings(self):
        tm = TeraziManager()
        tm.ayarlar['terazi_stabil_ornek'] = 4
        tm.ayarlar['terazi_min_agirlik'] = 0.005
        for v in [1.0, 1.1, 1.2, 1.3]:
            tm.weight_history.append(v)
        tm._refresh_stability()
        assert not tm.is_stable()

    def test_not_stable_below_min_agirlik(self):
        tm = TeraziManager()
        tm.ayarlar['terazi_stabil_ornek'] = 4
        tm.ayarlar['terazi_min_agirlik'] = 0.1
        for _ in range(5):
            tm.weight_history.append(0.001)
        tm._refresh_stability()
        assert not tm.is_stable()

    def test_get_weight_if_stable_zero_when_unstable(self):
        tm = TeraziManager()
        assert tm.get_weight_if_stable() == 0.0

    def test_weight_text_format(self):
        tm = TeraziManager()
        txt = tm.weight_text()
        assert 'KG' in txt
        assert '.' in txt


class TestListPorts:
    def test_list_ports_returns_list(self):
        tm = TeraziManager()
        ports = tm.list_ports()
        assert isinstance(ports, list)
        assert len(ports) > 0
