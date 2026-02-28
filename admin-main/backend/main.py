#!/usr/bin/env python3
import sys
import argparse
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse
from pathlib import Path
import json as _json
import os as _os
import re as _re

def log(msg: str):
    try:
        print(msg, flush=True)
    except Exception:
        pass

def _json_default(o):
    try:
        import datetime as _dtm
        import decimal as _dec
        if isinstance(o, (_dtm.datetime, _dtm.date, _dtm.time)):
            return o.isoformat()
        if isinstance(o, _dec.Decimal):
            return float(o)
    except Exception:
        pass
    return str(o)

def run_server(port: int):
    BASE = Path(__file__).resolve().parent
    REPO_ROOT = BASE.parent.parent  # admin-main/

    # DB helpers
    def _db_connect():
        try:
            import pymysql  # type: ignore
        except Exception as e:
            raise RuntimeError("pymysql is required. Install with: pip install pymysql") from e
        host = _os.environ.get('MYSQL_HOST', '127.0.0.1')
        port_v = int(_os.environ.get('MYSQL_PORT', '3306'))
        user = _os.environ.get('MYSQL_USER', 'root')
        password = _os.environ.get('MYSQL_PASSWORD', '')
        db = _os.environ.get('MYSQL_DB', 'iiko_pb')
        conn = __import__('pymysql').connect(host=host, port=port_v, user=user, password=password, database=db,
                                             autocommit=True, charset='utf8mb4',
                                             cursorclass=__import__('pymysql').cursors.DictCursor)
        log(f"[admin-db] connected host={host} db={db}")
        return conn

    def _db_init_schema():
        try:
            conn = _db_connect()
        except Exception as e:
            log(f"[admin-db] connect error: {e}")
            return False
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS organizations (
                      id BIGINT PRIMARY KEY AUTO_INCREMENT,
                      name VARCHAR(255) NOT NULL UNIQUE,
                      slug VARCHAR(255) NOT NULL UNIQUE,
                      created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                      deleted_at TIMESTAMP NULL DEFAULT NULL
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
                    """
                )
            conn.commit(); log("[admin-db] schema ok"); return True
        except Exception as e:
            log(f"[admin-db] init schema error: {e}"); return False
        finally:
            try: conn.close()
            except Exception: pass

    def _slugify(name: str) -> str:
        s = (name or '').strip().lower()
        tr = {'а':'a','б':'b','в':'v','г':'g','д':'d','е':'e','ё':'e','ж':'zh','з':'z','и':'i','й':'y','к':'k','л':'l','м':'m','н':'n','о':'o','п':'p','р':'r','с':'s','т':'t','у':'u','ф':'f','х':'h','ц':'ts','ч':'ch','ш':'sh','щ':'sch','ъ':'','ы':'y','ь':'','э':'e','ю':'yu','я':'ya'}
        s = ''.join(tr.get(ch, ch) for ch in s)
        s = _re.sub(r'[^a-z0-9]+', '-', s)
        s = _re.sub(r'-{2,}', '-', s).strip('-')
        return s or 'org'

    CONTENT_DIR = BASE / 'content'
    ORG_CONTENT_DIR = CONTENT_DIR / 'orgs'
    CONTENT_DIR.mkdir(parents=True, exist_ok=True)

    class Handler(BaseHTTPRequestHandler):
        def do_OPTIONS(self):
            self.send_response(200); self._cors(); self.end_headers()

        def _cors(self):
            self.send_header('Access-Control-Allow-Origin', '*')
            self.send_header('Access-Control-Allow-Methods', 'GET,POST,DELETE,OPTIONS')
            self.send_header('Access-Control-Allow-Headers', 'Content-Type, X-Admin-Token')

        def _json(self, obj, status=200):
            data = _json.dumps(obj, ensure_ascii=False, default=_json_default).encode('utf-8')
            self.send_response(status); self.send_header('Content-Type','application/json; charset=utf-8'); self._cors(); self.end_headers(); self.wfile.write(data)

        def _body(self):
            ln = int(self.headers.get('Content-Length','0') or '0')
            raw = self.rfile.read(ln) if ln>0 else b''
            try:
                return _json.loads(raw.decode('utf-8')) if raw else {}
            except Exception:
                return {}

        def _serve_static(self, prefix: str, path: str):
            base = {'/admin-main': REPO_ROOT / 'admin-main', '/admin-client': REPO_ROOT / 'admin-client'}.get(prefix)
            if not base: return False
            rel = path[len(prefix):] or '/index.html'
            target = (base / rel.lstrip('/')).resolve()
            try:
                if not str(target).startswith(str(base.resolve())):
                    self._json({'error':'Forbidden'}, 403); return True
                if not target.exists() or not target.is_file():
                    self._json({'error':'Not found'}, 404); return True
                ct = 'application/octet-stream'
                if target.suffix in ('.html','.htm'): ct='text/html; charset=utf-8'
                elif target.suffix=='.js': ct='application/javascript; charset=utf-8'
                elif target.suffix=='.css': ct='text/css; charset=utf-8'
                elif target.suffix=='.svg': ct='image/svg+xml'
                data = target.read_bytes()
                self.send_response(200); self.send_header('Content-Type', ct); self._cors(); self.end_headers(); self.wfile.write(data)
                return True
            except Exception as e:
                log(f"[admin-static] {e}"); self._json({'error': str(e)}, 500); return True

        def do_GET(self):
            p = urlparse(self.path)
            log(f"[admin][GET] {p.path}")
            # static
            for pref in ('/admin-main','/admin-client'):
                if p.path == pref or p.path.startswith(pref + '/'):
                    if self._serve_static(pref, p.path): return

            if p.path == '/api/admin/organizations':
                if not _db_init_schema():
                    self._json({'organizations': []}); return
                conn = _db_connect()
                try:
                    with conn.cursor() as cur:
                        cur.execute("SELECT id,name,slug,created_at FROM organizations WHERE deleted_at IS NULL ORDER BY id DESC")
                        rows = list(cur.fetchall())
                    out = []
                    for r in rows:
                        item = {
                            'id': r.get('id'), 'name': r.get('name'), 'slug': r.get('slug'),
                            'createdAt': _json_default(r.get('created_at')),
                            'link': f"http://{r.get('slug')}.client",
                        }
                        out.append(item)
                    self._json({'organizations': out}); return
                finally:
                    conn.close()

            if p.path == '/api/content/main':
                fp = CONTENT_DIR / 'main.json'
                try:
                    data = _json.loads(fp.read_text('utf-8')) if fp.exists() else {'news': [], 'banners': []}
                except Exception:
                    data = {'news': [], 'banners': []}
                self._json(data); return

            m = _re.match(r"^/api/content/([a-z0-9-]+)/main$", p.path)
            if m:
                org = m.group(1)
                fp = ORG_CONTENT_DIR / org / 'main.json'
                try:
                    data = _json.loads(fp.read_text('utf-8')) if fp.exists() else {'news': [], 'banners': []}
                except Exception:
                    data = {'news': [], 'banners': []}
                self._json(data); return

            self._json({'error': 'Not found'}, 404)

        def do_POST(self):
            p = urlparse(self.path); body = self._body()
            log(f"[admin][POST] {p.path} body={_json.dumps(body, ensure_ascii=False)}")
            if p.path == '/api/admin/organizations':
                if not isinstance(body, dict):
                    self._json({'error': 'Invalid JSON body'}, 400); return
                name = str(body.get('name') or '').strip()
                if not name:
                    self._json({'error': 'Name is required'}, 400); return
                slug = _slugify(name)
                if not _db_init_schema():
                    self._json({'error': 'DB not available'}, 500); return
                conn = _db_connect()
                try:
                    with conn.cursor() as cur:
                        # Early check for duplicate name
                        cur.execute("SELECT id FROM organizations WHERE deleted_at IS NULL AND name=%s", (name,))
                        if cur.fetchone():
                            self._json({'error': 'Organization with this name already exists'}, 400); return
                        base = slug; n = 0
                        while True:
                            try_slug = slug if n == 0 else f"{base}-{n}"
                            try:
                                cur.execute("INSERT INTO organizations(name, slug) VALUES(%s,%s)", (name, try_slug))
                                conn.commit()
                                cur.execute("SELECT id,name,slug FROM organizations WHERE slug=%s", (try_slug,))
                                row = cur.fetchone()
                                out = {'id': row['id'], 'name': row['name'], 'slug': row['slug'], 'link': f"http://{row['slug']}.client"}
                                self._json({'organization': out}, 201); return
                            except Exception as e:
                                msg = str(e)
                                if 'Duplicate' in msg or 'UNIQUE' in msg:
                                    if 'name' in msg:
                                        self._json({'error': 'Organization with this name already exists'}, 400); return
                                    n += 1
                                    if n > 50:
                                        self._json({'error': 'Could not allocate unique slug, try another name'}, 400); return
                                    continue
                                self._json({'error': msg}, 400); return
                finally:
                    conn.close()

            if p.path == '/api/content/main':
                token = self.headers.get('X-Admin-Token') or ''
                expected = (_os.environ.get('ADMIN_TOKEN') or '').strip()
                if not expected:
                    self._json({'error': 'ADMIN_TOKEN is not configured'}, 500); return
                if token != expected:
                    self._json({'error': 'Unauthorized'}, 401); return
                news = body.get('news'); banners = body.get('banners')
                if not isinstance(news, list) or not isinstance(banners, list):
                    self._json({'error': 'Invalid payload. Expect { news: [], banners: [] }'}, 400); return
                fp = CONTENT_DIR / 'main.json'
                fp.parent.mkdir(parents=True, exist_ok=True)
                fp.write_text(_json.dumps({'news': news, 'banners': banners}, ensure_ascii=False, indent=2), encoding='utf-8')
                self._json({'ok': True}); return

            m = _re.match(r"^/api/content/([a-z0-9-]+)/main$", p.path)
            if m:
                token = self.headers.get('X-Admin-Token') or ''
                expected = (_os.environ.get('ADMIN_TOKEN') or '').strip()
                if not expected:
                    self._json({'error': 'ADMIN_TOKEN is not configured'}, 500); return
                if token != expected:
                    self._json({'error': 'Unauthorized'}, 401); return
                org = m.group(1)
                news = body.get('news'); banners = body.get('banners')
                if not isinstance(news, list) or not isinstance(banners, list):
                    self._json({'error': 'Invalid payload. Expect { news: [], banners: [] }'}, 400); return
                fp = ORG_CONTENT_DIR / org / 'main.json'
                fp.parent.mkdir(parents=True, exist_ok=True)
                fp.write_text(_json.dumps({'news': news, 'banners': banners}, ensure_ascii=False, indent=2), encoding='utf-8')
                self._json({'ok': True}); return

            self._json({'error': 'Not found'}, 404)

        def do_DELETE(self):
            p = urlparse(self.path)
            log(f"[admin][DELETE] {p.path}")
            m = _re.match(r"^/api/admin/organizations/(\d+)$", p.path)
            if m:
                secret = ''
                try:
                    body = self._body()
                    secret = str(body.get('secret') or '')
                except Exception:
                    pass
                expected = (_os.environ.get('ORG_DELETE_SECRET') or '').strip()
                if not expected:
                    self._json({'error': 'ORG_DELETE_SECRET is not configured'}, 500); return
                if secret != expected:
                    self._json({'error': 'Invalid secret'}, 400); return
                if not _db_init_schema():
                    self._json({'error': 'DB not available'}, 500); return
                conn = _db_connect()
                ok = False
                try:
                    with conn.cursor() as cur:
                        cur.execute("UPDATE organizations SET deleted_at=NOW() WHERE id=%s AND deleted_at IS NULL", (int(m.group(1)),))
                        conn.commit(); ok = cur.rowcount > 0
                finally:
                    conn.close()
                if not ok:
                    self._json({'error': 'Not found'}, 404); return
                self._json({'ok': True}); return

            self._json({'error': 'Not found'}, 404)

    httpd = ThreadingHTTPServer(('0.0.0.0', port), Handler)
    log(f"[admin] HTTP server on http://localhost:{port}")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close(); log("[admin] server closed")


def main(argv):
    ap = argparse.ArgumentParser(description='Admin backend server')
    ap.add_argument('--port', type=int, default=8100, help='HTTP port (default 8100)')
    args = ap.parse_args(argv)
    run_server(args.port)

if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
