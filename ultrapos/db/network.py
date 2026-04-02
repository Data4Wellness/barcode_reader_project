"""
UltraPOS veritabanı ağ katmanı.

LOCAL / CLIENT / SERVER modlarını destekler:
  - LOCAL: doğrudan SQLite bağlantısı
  - SERVER: _UltraDBTCPServer üzerinden istemcilere SQL sunar
  - CLIENT: _UltraRemoteConnection üzerinden uzak sunucuya bağlanır

Proxy sınıfları (local mod için): _UltraLocalConnectionProxy, _UltraLocalCursorProxy
"""
import json
import logging
import os
import socket
import socketserver
import sqlite3
import threading

from ultrapos.config import (
    db_path,
    _ULTRA_AG_CFG_PATH,
    _ULTRA_DEFAULT_SERVER_PORT,
    _ULTRA_CLIENT_STARTUP_TIMEOUT,
)

_logger = logging.getLogger(__name__)

# ─── Tek örnek kontrolü ────────────────────────────────────────────────────
_ultra_single_instance_socket = None


def _ultra_single_instance_acquire() -> bool:
    """Uygulamanın tek bir instance'ının çalıştığını garanti eder."""
    global _ultra_single_instance_socket
    aday_portlar = [48765, 48766, 48767, 48768, 48769]
    for port in aday_portlar:
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            try:
                s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            except Exception:
                pass
            s.bind(('127.0.0.1', port))
            try:
                s.listen(1)
            except Exception:
                pass
            _ultra_single_instance_socket = s
            return True
        except OSError:
            try:
                s.close()
            except Exception:
                pass
            continue
    return False


# ─── Ağ ayarları ──────────────────────────────────────────────────────────

def _ultra_ag_default_settings() -> dict:
    return {
        'calisma_modu': 'LOCAL',
        'sunucu_ip': '',
        'sunucu_bilgisayar_adi': '',
        'sunucu_port': _ULTRA_DEFAULT_SERVER_PORT,
        'sunucu_otomatik_baglan': 1,
    }


def _ultra_ag_settings_read() -> dict:
    data = dict(_ultra_ag_default_settings())
    try:
        if os.path.exists(_ULTRA_AG_CFG_PATH):
            with open(_ULTRA_AG_CFG_PATH, 'r', encoding='utf-8') as f:
                raw = json.load(f)
            if isinstance(raw, dict):
                data.update(raw)
    except Exception:
        _logger.warning('Ağ ayarları okunamadı: %s', _ULTRA_AG_CFG_PATH)
    mod = str(data.get('calisma_modu', 'LOCAL') or 'LOCAL').strip().upper()
    if mod not in ('LOCAL', 'CLIENT', 'SERVER'):
        mod = 'LOCAL'
    data['calisma_modu'] = mod
    data['sunucu_ip'] = str(data.get('sunucu_ip', '') or '').strip()
    data['sunucu_bilgisayar_adi'] = str(data.get('sunucu_bilgisayar_adi', '') or '').strip()
    try:
        data['sunucu_port'] = int(data.get('sunucu_port') or _ULTRA_DEFAULT_SERVER_PORT)
    except Exception:
        data['sunucu_port'] = _ULTRA_DEFAULT_SERVER_PORT
    data['sunucu_port'] = max(1, min(65535, int(data['sunucu_port'])))
    data['sunucu_otomatik_baglan'] = 1 if int(data.get('sunucu_otomatik_baglan', 1) or 0) else 0
    return data


def _ultra_ag_settings_write(data: dict = None) -> bool:
    payload = dict(_ultra_ag_default_settings())
    if isinstance(data, dict):
        payload.update(data)
    payload = _ultra_ag_settings_read() | payload
    payload['calisma_modu'] = str(payload.get('calisma_modu', 'LOCAL') or 'LOCAL').strip().upper()
    payload['sunucu_ip'] = str(payload.get('sunucu_ip', '') or '').strip()
    payload['sunucu_bilgisayar_adi'] = str(payload.get('sunucu_bilgisayar_adi', '') or '').strip()
    try:
        payload['sunucu_port'] = int(payload.get('sunucu_port') or _ULTRA_DEFAULT_SERVER_PORT)
    except Exception:
        payload['sunucu_port'] = _ULTRA_DEFAULT_SERVER_PORT
    payload['sunucu_port'] = max(1, min(65535, int(payload['sunucu_port'])))
    payload['sunucu_otomatik_baglan'] = 1 if int(payload.get('sunucu_otomatik_baglan', 1) or 0) else 0
    try:
        with open(_ULTRA_AG_CFG_PATH, 'w', encoding='utf-8') as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
        return True
    except Exception:
        _logger.error('Ağ ayarları yazılamadı: %s', _ULTRA_AG_CFG_PATH, exc_info=True)
        return False


def _ultra_local_ip() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect(('8.8.8.8', 80))
            return str(s.getsockname()[0] or '127.0.0.1')
        finally:
            try:
                s.close()
            except Exception:
                pass
    except Exception:
        try:
            return str(socket.gethostbyname(socket.gethostname()) or '127.0.0.1')
        except Exception:
            return '127.0.0.1'


def _ultra_server_target_host(cfg: dict = None) -> str:
    cfg = cfg or _ultra_ag_settings_read()
    host = str(cfg.get('sunucu_ip', '') or '').strip()
    if host:
        return host
    host = str(cfg.get('sunucu_bilgisayar_adi', '') or '').strip()
    if host:
        return host
    return '127.0.0.1'


# ─── TCP Sunucu ────────────────────────────────────────────────────────────

class _UltraDBTCPServer(socketserver.ThreadingMixIn, socketserver.TCPServer):
    """Uzak istemcilere SQLite erişimi sağlayan çok iş parçacıklı TCP sunucu."""
    allow_reuse_address = True
    daemon_threads = True


class _UltraDBTCPHandler(socketserver.StreamRequestHandler):
    """Her TCP bağlantısı için SQL komutlarını işler."""

    def _write(self, payload: dict) -> None:
        try:
            self.wfile.write((json.dumps(payload, ensure_ascii=False) + '\n').encode('utf-8'))
            self.wfile.flush()
        except Exception:
            pass

    def handle(self) -> None:
        conn = None
        try:
            conn = sqlite3.connect(db_path, timeout=30, check_same_thread=False)
            try:
                conn.execute('PRAGMA journal_mode=WAL')
                conn.execute('PRAGMA synchronous=NORMAL')
            except Exception:
                pass
            cur = conn.cursor()
            while True:
                line = self.rfile.readline()
                if not line:
                    break
                try:
                    req = json.loads(line.decode('utf-8'))
                except Exception as e:
                    self._write({'ok': False, 'error': str(e), 'error_type': 'JSONError'})
                    continue

                cmd = str(req.get('cmd', '') or '').strip().lower()
                try:
                    if cmd == 'ping':
                        self._write({'ok': True, 'message': 'pong', 'db_path': db_path})
                    elif cmd == 'execute':
                        sql = str(req.get('sql', '') or '')
                        params = req.get('params', [])
                        if isinstance(params, tuple):
                            params = list(params)
                        if not isinstance(params, list):
                            params = [params]
                        cur.execute(sql, tuple(params))
                        desc = [d[0] for d in (cur.description or [])]
                        rows = cur.fetchall() if cur.description else []
                        self._write({
                            'ok': True,
                            'rows': rows,
                            'description': desc,
                            'lastrowid': int(cur.lastrowid or 0),
                            'rowcount': int(cur.rowcount or 0),
                        })
                    elif cmd == 'commit':
                        conn.commit()
                        self._write({'ok': True})
                    elif cmd == 'rollback':
                        conn.rollback()
                        self._write({'ok': True})
                    elif cmd == 'close':
                        try:
                            conn.commit()
                        except Exception:
                            pass
                        self._write({'ok': True})
                        break
                    else:
                        self._write({
                            'ok': False,
                            'error': f'Bilinmeyen komut: {cmd}',
                            'error_type': 'CommandError',
                        })
                except sqlite3.IntegrityError as e:
                    self._write({'ok': False, 'error': str(e), 'error_type': 'IntegrityError'})
                except sqlite3.OperationalError as e:
                    self._write({'ok': False, 'error': str(e), 'error_type': 'OperationalError'})
                except Exception as e:
                    self._write({'ok': False, 'error': str(e), 'error_type': e.__class__.__name__})
        finally:
            try:
                if conn is not None:
                    conn.close()
            except Exception:
                pass


# ─── Uzak bağlantı (CLIENT modu) ───────────────────────────────────────────

class _UltraRemoteConnection:
    """Uzak _UltraDBTCPServer'a bağlanan SQLite-uyumlu bağlantı."""

    def __init__(self, host: str, port: int, timeout: float = 8):
        self.host = str(host or '').strip() or '127.0.0.1'
        self.port = int(port or _ULTRA_DEFAULT_SERVER_PORT)
        self.timeout = float(timeout or 8)
        self._sock = socket.create_connection((self.host, self.port), self.timeout)
        self._reader = self._sock.makefile('r', encoding='utf-8')
        self._writer = self._sock.makefile('w', encoding='utf-8')
        self._lock = threading.RLock()
        self._closed = False

    def _send(self, payload: dict) -> dict:
        if self._closed:
            raise sqlite3.OperationalError('Uzak bağlantı kapalı')
        with self._lock:
            try:
                self._writer.write(json.dumps(payload, ensure_ascii=False) + '\n')
                self._writer.flush()
                line = self._reader.readline()
            except Exception as e:
                raise sqlite3.OperationalError(f'Uzak sunucu bağlantı hatası: {e}')
        if not line:
            raise sqlite3.OperationalError('Uzak sunucudan yanıt alınamadı')
        try:
            resp = json.loads(line)
        except Exception as e:
            raise sqlite3.OperationalError(f'Uzak sunucu geçersiz yanıt döndürdü: {e}')
        if not resp.get('ok'):
            msg = str(resp.get('error', 'Bilinmeyen uzak veritabanı hatası'))
            err_type = str(resp.get('error_type', 'OperationalError') or 'OperationalError')
            if err_type == 'IntegrityError':
                raise sqlite3.IntegrityError(msg)
            raise sqlite3.OperationalError(msg)
        return resp

    def cursor(self) -> '_UltraRemoteCursor':
        return _UltraRemoteCursor(self)

    def commit(self) -> None:
        self._send({'cmd': 'commit'})

    def rollback(self) -> None:
        self._send({'cmd': 'rollback'})

    def close(self) -> None:
        if self._closed:
            return
        try:
            self._send({'cmd': 'close'})
        except Exception:
            pass
        for obj in (self._reader, self._writer, self._sock):
            try:
                obj.close()
            except Exception:
                pass
        self._closed = True


class _UltraRemoteCursor:
    """_UltraRemoteConnection için SQLite Cursor arayüzü."""

    def __init__(self, connection: _UltraRemoteConnection):
        self.connection = connection
        self._rows: list = []
        self._index: int = 0
        self.description = None
        self.lastrowid: int = 0
        self.rowcount: int = -1

    def execute(self, sql: str, params=()) -> '_UltraRemoteCursor':
        if params is None:
            params = []
        elif isinstance(params, tuple):
            params = list(params)
        elif not isinstance(params, list):
            params = [params]
        resp = self.connection._send({'cmd': 'execute', 'sql': sql, 'params': params})
        self.description = (
            [(x, None, None, None, None, None, None) for x in (resp.get('description') or [])]
            or None
        )
        self.lastrowid = int(resp.get('lastrowid') or 0)
        self.rowcount = int(resp.get('rowcount') or 0)
        self._rows = [tuple(r) if isinstance(r, list) else r for r in (resp.get('rows') or [])]
        self._index = 0
        return self

    def fetchone(self):
        if self._index >= len(self._rows):
            return None
        row = self._rows[self._index]
        self._index += 1
        return row

    def fetchall(self) -> list:
        if self._index >= len(self._rows):
            return []
        rem = self._rows[self._index:]
        self._index = len(self._rows)
        return rem

    def close(self) -> None:
        self._rows = []
        self._index = 0


# ─── Yerel bağlantı proxy'leri (senkronizasyon takibi için) ───────────────

class _UltraLocalCursorProxy:
    """Yerel SQLite cursor'unu sarar; yazma işlemlerini 'kirli' olarak işaretler."""

    def __init__(self, raw_cursor, conn_proxy):
        self._cur = raw_cursor
        self._conn = conn_proxy
        self._ultra_v83_proxy = True

    def execute(self, sql: str, params=()):
        result = self._cur.execute(sql, params)
        if _is_write_sql(sql):
            self._conn._dirty = True
        return result

    def executemany(self, sql: str, seq):
        result = self._cur.executemany(sql, seq)
        if _is_write_sql(sql):
            self._conn._dirty = True
        return result

    def executescript(self, sql_script: str):
        result = self._cur.executescript(sql_script)
        self._conn._dirty = True
        return result

    def __getattr__(self, name):
        return getattr(self._cur, name)


class _UltraLocalConnectionProxy:
    """Yerel SQLite bağlantısını sarar; commit'lerde senkronizasyon versiyonunu artırır."""

    def __init__(self, raw_conn):
        self._conn = raw_conn
        self._dirty = False
        self._ultra_v83_proxy = True

    def cursor(self) -> _UltraLocalCursorProxy:
        return _UltraLocalCursorProxy(self._conn.cursor(), self)

    def commit(self) -> None:
        self._conn.commit()
        if self._dirty:
            try:
                _increment_sync_version(self._conn)
            except Exception:
                pass
            self._dirty = False

    def rollback(self) -> None:
        self._conn.rollback()
        self._dirty = False

    def close(self) -> None:
        self._conn.close()

    def __getattr__(self, name):
        return getattr(self._conn, name)


def _is_write_sql(sql: str) -> bool:
    try:
        s = str(sql or '').strip().lower()
    except Exception:
        s = ''
    if not s:
        return False
    ilk = s.split(None, 1)[0] if s.split(None, 1) else ''
    return ilk in {'insert', 'update', 'delete', 'replace', 'alter', 'create', 'drop', 'reindex'}


def _increment_sync_version(conn) -> None:
    try:
        conn.execute(
            "UPDATE ultra_sync_meta SET deger=COALESCE(deger,0)+1 WHERE anahtar='local_version'"
        )
    except Exception:
        pass


# ─── Sunucu yönetimi ───────────────────────────────────────────────────────

_ULTRA_REMOTE_SERVER = None
_ULTRA_REMOTE_SERVER_THREAD = None
_ULTRA_REMOTE_SERVER_PORT = None


def _ultra_server_start(port: int = None) -> tuple:
    global _ULTRA_REMOTE_SERVER, _ULTRA_REMOTE_SERVER_THREAD, _ULTRA_REMOTE_SERVER_PORT
    try:
        port = int(port or _ULTRA_DEFAULT_SERVER_PORT)
    except Exception:
        port = _ULTRA_DEFAULT_SERVER_PORT
    port = max(1, min(65535, port))
    if _ULTRA_REMOTE_SERVER is not None and int(_ULTRA_REMOTE_SERVER_PORT or 0) == port:
        return True, f'Sunucu zaten aktif ({_ultra_local_ip()}:{port})'
    if _ULTRA_REMOTE_SERVER is not None:
        _ultra_server_stop()
    try:
        srv = _UltraDBTCPServer(('0.0.0.0', port), _UltraDBTCPHandler)
        th = threading.Thread(target=srv.serve_forever, daemon=True)
        th.start()
        _ULTRA_REMOTE_SERVER = srv
        _ULTRA_REMOTE_SERVER_THREAD = th
        _ULTRA_REMOTE_SERVER_PORT = port
        return True, f'Server aktif: {_ultra_local_ip()}:{port}'
    except Exception as e:
        _ULTRA_REMOTE_SERVER = None
        _ULTRA_REMOTE_SERVER_THREAD = None
        _ULTRA_REMOTE_SERVER_PORT = None
        _logger.error('TCP sunucu başlatılamadı: port=%d', port, exc_info=True)
        return False, str(e)


def _ultra_server_stop() -> None:
    global _ULTRA_REMOTE_SERVER, _ULTRA_REMOTE_SERVER_THREAD, _ULTRA_REMOTE_SERVER_PORT
    if _ULTRA_REMOTE_SERVER is not None:
        try:
            _ULTRA_REMOTE_SERVER.shutdown()
        except Exception:
            pass
        try:
            _ULTRA_REMOTE_SERVER.server_close()
        except Exception:
            pass
    _ULTRA_REMOTE_SERVER = None
    _ULTRA_REMOTE_SERVER_THREAD = None
    _ULTRA_REMOTE_SERVER_PORT = None
