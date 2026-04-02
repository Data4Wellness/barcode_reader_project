"""
UltraPOS merkezi loglama yapılandırması.

Kullanım:
    from ultrapos.logging_setup import setup_logging
    setup_logging()   # uygulama başlangıcında bir kez çağrılır

Çıktılar:
  • {base_dir}/ultrapos.log — DEBUG ve üstü (maks 5 MB × 3 yedek)
  • Konsol (stderr)         — WARNING ve üstü
"""
import logging
import os
from logging.handlers import RotatingFileHandler


def setup_logging() -> None:
    """Log sistemini başlatır. İkinci kez çağrılırsa hiçbir şey yapmaz."""
    root = logging.getLogger()
    if root.handlers:
        return  # Zaten yapılandırılmış

    root.setLevel(logging.DEBUG)

    fmt = logging.Formatter(
        '%(asctime)s [%(levelname)s] %(name)s: %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S',
    )

    # Dosya handler — hata durumunda sessizce geç
    try:
        from ultrapos.config import base_dir
        log_path = os.path.join(base_dir, 'ultrapos.log')
    except Exception:
        log_path = 'ultrapos.log'

    try:
        fh = RotatingFileHandler(
            log_path,
            maxBytes=5 * 1024 * 1024,
            backupCount=3,
            encoding='utf-8',
        )
        fh.setLevel(logging.DEBUG)
        fh.setFormatter(fmt)
        root.addHandler(fh)
    except Exception:
        pass

    # Konsol handler — yalnızca WARNING ve üstü
    sh = logging.StreamHandler()
    sh.setLevel(logging.WARNING)
    sh.setFormatter(fmt)
    root.addHandler(sh)
