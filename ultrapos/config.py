"""
UltraPOS konfigürasyonu — tüm sabit değerler, yollar ve gizli anahtarlar.

Gizli değerler (ADMIN_KASA_SIFRE, LISANS_GIZLI_ANAHTAR) ortam değişkenlerinden
okunur; ayarlanmamışsa mevcut varsayılan değerler kullanılır.
Örnek: export ULTRA_ADMIN_PIN=yeni_sifre
"""
import os
import sys

# ─── Çalışma dizini (PyInstaller .exe veya normal Python) ──────────────────
if getattr(sys, 'frozen', False):
    # PyInstaller ile derlenmişse .exe'nin bulunduğu dizin
    base_dir = os.path.dirname(sys.executable)
else:
    # Normal Python: bu dosya ultrapos/ altında, bir üst dizin proje köküdür
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# ─── Veritabanı ve dizin yolları ───────────────────────────────────────────
db_path    = os.path.join(base_dir, "vt.db")
img_dir    = os.path.join(base_dir, "urun_resimleri")
backup_dir = os.path.join(base_dir, "yedekler")

os.makedirs(img_dir, exist_ok=True)
os.makedirs(backup_dir, exist_ok=True)

# ─── Gizli değerler — üretimde ortam değişkeni kullanın ────────────────────
ADMIN_KASA_SIFRE = os.environ.get('ULTRA_ADMIN_PIN', '963671')
LISANS_GIZLI_ANAHTAR = os.environ.get(
    'ULTRA_LICENSE_KEY', 'UltraBarkod_ULTRAPOS_2026_Omer_Ceviker'
)

# ─── Uygulama sabitleri ────────────────────────────────────────────────────
ADMIN_UYARI_METNI = (
    "Kasa kapanışları için lütfen şifre isteyiniz.\n\nDestek: 0507 597 92 54"
)
DENEME_SURESI_GUN = 30
_ULTRA_KULLANICI_OTURUM_TIMEOUT_SANIYE = 120

# ─── Ağ / TCP sunucu sabitleri ─────────────────────────────────────────────
_ULTRA_AG_CFG_PATH           = os.path.join(base_dir, 'ultrapos_client_server.json')
_ULTRA_DEFAULT_SERVER_PORT   = 5050
_ULTRA_CLIENT_STARTUP_TIMEOUT = 1.5
_ULTRA_SERVER_PID_PATH       = os.path.join(base_dir, 'ultrapos_db_server.pid')
_ULTRA_SERVER_AUTOSTART_PATH = os.path.join(base_dir, 'UltraPOS_Server_AutoStart.cmd')
_ULTRA_SYNC_POLL_MS          = 1500
