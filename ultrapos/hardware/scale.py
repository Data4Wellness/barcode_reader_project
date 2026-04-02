"""
UltraPOS terazi (baskül) donanım katmanı.

TeraziManager: RS-232 bağlantısı, ağırlık okuma, kararlılık tespiti ve
otomatik port keşfi. Hem CAS, DIGI, TEM, BIZERBA, TOLEDO, JADEVER hem de
jenerik protokolleri destekler.
"""

import logging
import re
import threading
import time
from collections import deque

_logger = logging.getLogger(__name__)

try:
    import serial
    from serial.tools import list_ports
except ImportError:
    serial = None      # pyserial isteğe bağlı
    list_ports = None

# ---------------------------------------------------------------------------
# Desteklenen model profilleri
# ---------------------------------------------------------------------------

TERAZI_MODELLERI = {
    'GENERIC': {'baud': 9600, 'parity': 'N', 'stopbits': 1, 'bytesize': 8},
    'CAS':     {'baud': 9600, 'parity': 'N', 'stopbits': 1, 'bytesize': 8},
    'DIGI':    {'baud': 9600, 'parity': 'N', 'stopbits': 1, 'bytesize': 8},
    'TEM':     {'baud': 9600, 'parity': 'N', 'stopbits': 1, 'bytesize': 8},
    'BIZERBA': {'baud': 9600, 'parity': 'E', 'stopbits': 1, 'bytesize': 7},
    'TOLEDO':  {'baud': 9600, 'parity': 'E', 'stopbits': 1, 'bytesize': 7},
    'JADEVER': {'baud': 9600, 'parity': 'N', 'stopbits': 1, 'bytesize': 8},
}

_PARITY_MAP = {'N': 'PARITY_NONE', 'E': 'PARITY_EVEN', 'O': 'PARITY_ODD'}
_STOP_MAP   = {1: 'STOPBITS_ONE', 2: 'STOPBITS_TWO'}


# ---------------------------------------------------------------------------
# TeraziManager
# ---------------------------------------------------------------------------

class TeraziManager:
    """
    RS-232 terazi yöneticisi.

    Özellikleri:
    - Ağırlık okuma döngüsü (ayrı daemon thread)
    - Kararlılık tespiti (son N okuma varyansı ≤ 5 g)
    - Otomatik port keşfi
    - Tüm ayarlar DB'den yüklenir; DB olmadan da çalışır
    """

    def __init__(self, db=None):
        self.db = db
        self.ser = None
        self.running = False
        self.weight = 0.0
        self.stable_weight = 0.0
        self.last_stable = False
        self.last_raw = ''
        self.last_error = ''
        self.last_port_scan = []
        self.weight_history = deque(maxlen=8)
        self._lock = threading.Lock()

        self.ayarlar = {
            'terazi_aktif': 0,
            'terazi_model': 'GENERIC',
            'terazi_port': '',
            'terazi_baud': 9600,
            'terazi_otomatik_port': 1,
            'terazi_otomatik_tartim': 1,
            'terazi_min_agirlik': 0.005,
            'terazi_stabil_ornek': 4,
        }
        self._yukle_ayarlardan()

    # ------------------------------------------------------------------
    # Ayar yükleme
    # ------------------------------------------------------------------

    def _yukle_ayarlardan(self):
        if not self.db:
            return
        try:
            self.db.cursor.execute(
                "SELECT terazi_aktif, terazi_model, terazi_port, terazi_baud, "
                "terazi_otomatik_port, terazi_otomatik_tartim, "
                "terazi_min_agirlik, terazi_stabil_ornek "
                "FROM ayarlar WHERE id=1"
            )
            row = self.db.cursor.fetchone()
            if row:
                self.ayarlar.update({
                    'terazi_aktif':          int(row[0] if row[0] is not None else 0),
                    'terazi_model':          str(row[1] or 'GENERIC'),
                    'terazi_port':           str(row[2] or ''),
                    'terazi_baud':           int(row[3] or 9600),
                    'terazi_otomatik_port':  int(row[4] if row[4] is not None else 1),
                    'terazi_otomatik_tartim':int(row[5] if row[5] is not None else 1),
                    'terazi_min_agirlik':    float(row[6] if row[6] is not None else 0.005),
                    'terazi_stabil_ornek':   int(row[7] if row[7] is not None else 4),
                })
        except Exception:
            _logger.exception("Terazi ayarları DB'den yüklenemedi")

    def ayarlari_uygula(
        self, aktif=False, model='GENERIC', port='', baud=9600, auto_connect=True,
        otomatik_port=True, otomatik_tartim=True, min_agirlik=0.005, stabil_ornek=4
    ):
        self.ayarlar = {
            'terazi_aktif':          1 if aktif else 0,
            'terazi_model':          model or 'GENERIC',
            'terazi_port':           port or '',
            'terazi_baud':           int(baud or 9600),
            'terazi_otomatik_port':  1 if otomatik_port else 0,
            'terazi_otomatik_tartim':1 if otomatik_tartim else 0,
            'terazi_min_agirlik':    max(0.0, float(min_agirlik or 0.0)),
            'terazi_stabil_ornek':   max(2, int(stabil_ornek or 4)),
        }
        if auto_connect and aktif:
            return self.connect()
        self.disconnect()
        return False, 'Terazi pasif' if not aktif else 'Bağlantı bekleniyor'

    # ------------------------------------------------------------------
    # Bağlantı
    # ------------------------------------------------------------------

    def _serial_params(self):
        if serial is None:
            return None
        model = self.ayarlar.get('terazi_model', 'GENERIC')
        profil = TERAZI_MODELLERI.get(model, TERAZI_MODELLERI['GENERIC'])
        baud = int(self.ayarlar.get('terazi_baud') or profil.get('baud', 9600))
        parity = getattr(serial, _PARITY_MAP.get(profil.get('parity', 'N'), 'PARITY_NONE'))
        stopbits = getattr(serial, _STOP_MAP.get(int(profil.get('stopbits', 1)), 'STOPBITS_ONE'))
        return dict(
            baudrate=baud,
            bytesize=int(profil.get('bytesize', 8)),
            parity=parity,
            stopbits=stopbits,
            timeout=0.4,
        )

    def connect(self):
        self.disconnect()
        if serial is None:
            self.last_error = 'pyserial kurulu değil'
            return False, self.last_error
        port = (self.ayarlar.get('terazi_port') or '').strip()
        if not port and self.ayarlar.get('terazi_otomatik_port', 1):
            for aday in self.auto_detect_port():
                ok, _ = self.test_port(aday)
                if ok:
                    self.ayarlar['terazi_port'] = aday
                    port = aday
                    break
        if not port:
            self.last_error = 'COM port seçilmedi'
            return False, self.last_error
        params = self._serial_params()
        try:
            self.ser = serial.Serial(port=port, **params)
            self.running = True
            self.last_error = ''
            threading.Thread(target=self._read_loop, daemon=True).start()
            return True, f'{port} bağlı'
        except Exception as exc:
            self.ser = None
            self.running = False
            self.last_error = str(exc)
            _logger.warning("Terazi bağlantı hatası %s: %s", port, exc)
            return False, str(exc)

    def disconnect(self):
        self.running = False
        try:
            if self.ser:
                self.ser.close()
        except Exception:
            pass
        self.ser = None

    def try_auto_connect(self):
        if not self.ayarlar.get('terazi_aktif'):
            return False, 'Terazi pasif'
        port = (self.ayarlar.get('terazi_port') or '').strip()
        if port:
            ok, msg = self.connect()
            if ok:
                return ok, msg
        if not self.ayarlar.get('terazi_otomatik_port', 1):
            return False, 'COM port seçilmedi'
        for aday in self.auto_detect_port():
            ok, _ = self.test_port(aday)
            if ok:
                self.ayarlar['terazi_port'] = aday
                return self.connect()
        return False, 'Uygun terazi portu bulunamadı'

    # ------------------------------------------------------------------
    # Okuma döngüsü
    # ------------------------------------------------------------------

    def _read_loop(self):
        while self.running and self.ser:
            try:
                raw = self.ser.readline()
                if not raw:
                    continue
                text = raw.decode('latin1', errors='ignore').strip()
                if not text:
                    continue
                weight = self.parse_weight(text)
                self.last_raw = text
                if weight is not None:
                    weight = max(0.0, float(weight))
                    with self._lock:
                        self.weight = weight
                        self.weight_history.append(weight)
                        self._refresh_stability()
            except Exception as exc:
                self.last_error = str(exc)
                time.sleep(0.2)

    def _refresh_stability(self):
        history = list(self.weight_history)
        min_ag = max(0.0, float(self.ayarlar.get('terazi_min_agirlik', 0.005) or 0.0))
        ornek = max(2, int(self.ayarlar.get('terazi_stabil_ornek', 4) or 4))
        if len(history) < ornek:
            self.last_stable = False
            return
        son = history[-ornek:]
        if any(v < min_ag for v in son):
            self.last_stable = False
            return
        fark = max(son) - min(son)
        self.last_stable = fark <= 0.005
        if self.last_stable:
            self.stable_weight = round(sum(son) / len(son), 3)

    # ------------------------------------------------------------------
    # Ağırlık ayrıştırma
    # ------------------------------------------------------------------

    def parse_weight(self, data):
        text = str(data or '').strip()
        if not text:
            return None
        upper = text.upper().replace(',', '.')
        if any(tok in upper for tok in ['ERR', 'OVER', 'UNSTAB']):
            return None
        model = self.ayarlar.get('terazi_model', 'GENERIC').upper()

        if model == 'CAS':
            m = re.search(r'([+-]?\d+(?:\.\d+)?)\s*(?:KG|G)?',
                          upper.replace('ST,GS,', ' ').replace('ST,NT,', ' '))
            if m:
                val = float(m.group(1))
                return val / 1000.0 if 'G' in upper and 'KG' not in upper and val > 10 else val

        elif model == 'DIGI':
            m = re.search(r'(?:WT:|NET:|GS:)?\s*([+-]?\d+(?:\.\d+)?)\s*(KG|G)?', upper)
            if m:
                val = float(m.group(1))
                unit = m.group(2) or 'KG'
                return val / 1000.0 if unit == 'G' else val

        elif model == 'TEM':
            m = re.search(r'([+-]?\d+(?:\.\d+)?)', upper.replace('+', ''))
            if m:
                return float(m.group(1))

        elif model in ('BIZERBA', 'TOLEDO', 'JADEVER'):
            m = re.search(r'([+-]?\d+(?:\.\d+)?)\s*(KG|G)?', upper)
            if m:
                val = float(m.group(1))
                unit = m.group(2) or 'KG'
                return val / 1000.0 if unit == 'G' else val

        # GENERIC fallback
        m = re.search(r'([+-]?\d+(?:\.\d+)?)\s*(KG|G)?', upper)
        if m:
            val = float(m.group(1))
            unit = m.group(2) or 'KG'
            return val / 1000.0 if unit == 'G' else val
        return None

    # ------------------------------------------------------------------
    # Okuma sonuçları
    # ------------------------------------------------------------------

    def get_weight(self):
        with self._lock:
            return float(self.weight or 0.0)

    def weight_text(self):
        return f'{self.get_weight():.3f} KG'

    def is_stable(self):
        return bool(self.last_stable)

    def get_stable_weight(self):
        return float(self.stable_weight or 0.0)

    def get_weight_if_stable(self):
        return self.get_stable_weight() if self.is_stable() else 0.0

    # ------------------------------------------------------------------
    # Port keşfi
    # ------------------------------------------------------------------

    def list_ports(self):
        ports = []
        if list_ports is not None:
            try:
                for p in list_ports.comports():
                    ports.append(p.device)
            except Exception:
                pass
        if not ports:
            ports = [f'COM{i}' for i in range(1, 17)]
        return ports

    def auto_detect_port(self):
        adaylar = list(dict.fromkeys(self.list_ports()))
        oncelikli, diger = [], []
        if list_ports is not None:
            try:
                for p in list_ports.comports():
                    item = (p.device or '').strip()
                    info = f'{getattr(p, "description", "")} {getattr(p, "manufacturer", "")}'.upper()
                    if item in adaylar:
                        if any(k in info for k in ['USB', 'SERIAL', 'SCALE', 'RS232', 'CH340', 'FTDI', 'PROLIFIC']):
                            oncelikli.append(item)
                        else:
                            diger.append(item)
            except Exception:
                pass
        sirali = list(dict.fromkeys(oncelikli + adaylar + diger))
        self.last_port_scan = sirali[:]
        return sirali

    def test_port(self, port):
        if serial is None:
            return False, 'pyserial kurulu değil'
        params = self._serial_params()
        probe = None
        try:
            probe = serial.Serial(port=port, timeout=0.35, **{k: v for k, v in params.items() if k != 'timeout'})
            time.sleep(0.15)
            ham = probe.readline()
            text = ham.decode('latin1', errors='ignore').strip() if ham else ''
            if text and self.parse_weight(text) is not None:
                return True, text
            return True, 'port açıldı'
        except Exception as exc:
            return False, str(exc)
        finally:
            try:
                if probe:
                    probe.close()
            except Exception:
                pass
