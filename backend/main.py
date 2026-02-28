#!/usr/bin/env python3
import sys
import argparse
from typing import Optional
import pathlib as _pathlib

# Ensure repository root (parent of backend/) is importable for `iiko` package
try:
    _ROOT = _pathlib.Path(__file__).resolve().parent  # backend/
    # Check backend/, repo root, and PO/ under root for `iiko`
    for cand in (_ROOT, _ROOT.parent, _ROOT.parent / 'PO'):
        if (cand / 'iiko').exists():
            if str(cand) not in sys.path:
                sys.path.insert(0, str(cand))
            break
except Exception:
    pass

from iiko.http import log
from iiko.auth import get_access_token
from iiko.organizations import get_organizations
from iiko.terminal_groups import get_terminal_groups
from iiko.menu import get_menu
from iiko.tables import get_tables, get_available_sections_tables, find_table_by_number
from iiko.order_types import get_order_types
from iiko.orders import simulate_create_table_order, create_table_order, try_change_table_order_external_data, add_order_payments, close_order


def main(argv):
    parser = argparse.ArgumentParser(description="iiko table-order CLI")
    parser.add_argument("--table-code", default="TBL-001", help="QR code value or table number")
    parser.add_argument("--send", action="store_true", help="Actually create dine-in order (unsafe in prod)")
    parser.add_argument("--terminal-group-id", dest="terminal_group_id", help="Override terminalGroupId")
    parser.add_argument("--table-id", dest="table_id", help="Override tableId (UUID)")
    parser.add_argument("--order-type-id", dest="order_type_id", help="Override orderTypeId (UUID)")
    parser.add_argument("--set-external-comment", dest="external_comment", help="After send, set external comment on the order")
    parser.add_argument("--org-id", dest="org_id_override", help="Explicit organizationId to use")
    parser.add_argument("--serve", action="store_true", help="Run local HTTP server for Front integration")
    parser.add_argument("--port", type=int, default=8000, help="HTTP server port (default 8000)")
    # Create then add flow
    parser.add_argument("--send-then-add", dest="send_then_add", action="store_true", help="Create order, wait POS, then add item")
    parser.add_argument("--after-product-id", dest="after_product_id", help="Product to add after create (UUID)")
    parser.add_argument("--after-amount", dest="after_amount", type=float, default=1.0, help="Amount to add after create")
    parser.add_argument("--after-price", dest="after_price", type=float, help="Explicit price for after-add item")
    parser.add_argument("--after-size-id", dest="after_size_id", help="Explicit productSizeId for after-add item")
    parser.add_argument("--wait-pos", dest="wait_pos", type=int, default=60, help="Seconds to wait for POS confirmation of create")
    # Add-to-existing-order options
    parser.add_argument("--add-to-order-id", dest="add_to_order_id", help="Add items to an existing order (UUID)")
    parser.add_argument("--add-product-id", dest="add_product_id", help="Product ID to add (UUID)")
    parser.add_argument("--add-amount", dest="add_amount", type=float, default=1.0, help="Quantity to add (default 1)")
    parser.add_argument("--add-price", dest="add_price", type=float, help="Explicit price for add item")
    parser.add_argument("--add-size-id", dest="add_size_id", help="Explicit productSizeId for add item")
    parser.add_argument("--poll-command", dest="poll_command", action="store_true", help="Poll command status after add")
    parser.add_argument("--retry-add", dest="retry_add", type=int, default=0, help="Retry add_items for N seconds if POS not yet confirmed")
    parser.add_argument("--retry-interval", dest="retry_interval", type=int, default=5, help="Seconds between retries (default 5)")
    args = parser.parse_args(argv)

    log("=== iiko Table Order Demo ===")
    log(f"[init] Using QR table code: {args.table_code}")

    try:
        if args.serve:
            from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
            from urllib.parse import urlparse, unquote
            import re as _re
            import json as _json
            import os as _os
            from pathlib import Path as _Path
            import re as _re
            from datetime import datetime as _dt

            # --- MySQL connection helpers (env-configured) ---
            def _db_connect():
                try:
                    import pymysql  # type: ignore
                except Exception as e:
                    raise RuntimeError("pymysql is required. Install with: pip install pymysql") from e
                host = _os.environ.get('MYSQL_HOST', '127.0.0.1')
                port = int(_os.environ.get('MYSQL_PORT', '3306'))
                user = _os.environ.get('MYSQL_USER', 'root')
                password = _os.environ.get('MYSQL_PASSWORD', '')
                db = _os.environ.get('MYSQL_DB', 'iiko_pb')
                conn = pymysql.connect(host=host, port=port, user=user, password=password, database=db, autocommit=True, charset='utf8mb4', cursorclass=__import__('pymysql').cursors.DictCursor)
                # noisy but useful while wiring up
                try:
                    log(f"[db] connected host={host} db={db}")
                except Exception:
                    pass
                return conn

            def _db_init_schema():
                try:
                    conn = _db_connect()
                except Exception as e:
                    log(f"[db] connect error: {e}")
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
                    conn.commit()
                    log("[db] schema ok")
                    return True
                except Exception as e:
                    log(f"[db] init schema error: {e}")
                    return False
                finally:
                    try: conn.close()
                    except Exception: pass

            def _slugify(name: str) -> str:
                s = (name or '').strip().lower()
                # rudimentary ru->lat
                tr = {
                    'а':'a','б':'b','в':'v','г':'g','д':'d','е':'e','ё':'e','ж':'zh','з':'z','и':'i','й':'y','к':'k','л':'l','м':'m','н':'n','о':'o','п':'p','р':'r','с':'s','т':'t','у':'u','ф':'f','х':'h','ц':'ts','ч':'ch','ш':'sh','щ':'sch','ъ':'','ы':'y','ь':'','э':'e','ю':'yu','я':'ya'
                }
                s = ''.join(tr.get(ch, ch) for ch in s)
                s = _re.sub(r'[^a-z0-9]+', '-', s)
                s = _re.sub(r'-{2,}', '-', s).strip('-')
                return s or 'org'

            def _org_list():
                if not _db_init_schema():
                    return []
                conn = _db_connect()
                try:
                    with conn.cursor() as cur:
                        cur.execute("SELECT id,name,slug,created_at FROM organizations WHERE deleted_at IS NULL ORDER BY id DESC")
                        rows = list(cur.fetchall())
                        log(f"[org] list count={len(rows)}")
                        return rows
                finally:
                    conn.close()

            def _org_create(name: str):
                if not name or not name.strip():
                    raise RuntimeError('Name is required')
                if not _db_init_schema():
                    raise RuntimeError('DB not available')
                slug = _slugify(name)
                # ensure uniqueness by adding -n
                conn = _db_connect()
                try:
                    with conn.cursor() as cur:
                        # 1) fail fast if name already exists
                        cur.execute("SELECT id FROM organizations WHERE deleted_at IS NULL AND name=%s", (name.strip(),))
                        row_name = cur.fetchone()
                        if row_name:
                            raise RuntimeError("Organization with this name already exists")

                        base = slug
                        n = 0
                        log(f"[org] create name='{name.strip()}' base_slug='{base}'")
                        while True:
                            try_slug = slug if n == 0 else f"{base}-{n}"
                            try:
                                cur.execute("INSERT INTO organizations(name, slug) VALUES(%s,%s)", (name.strip(), try_slug))
                                conn.commit()
                                cur.execute("SELECT id,name,slug FROM organizations WHERE slug=%s", (try_slug,))
                                row = cur.fetchone()
                                log(f"[org] created id={row.get('id')} slug='{row.get('slug')}'")
                                return row
                            except Exception as e:
                                msg = str(e)
                                # Distinguish name vs slug duplicates
                                if ('Duplicate' in msg or 'UNIQUE' in msg):
                                    if 'name' in msg:
                                        # name unique violation — stop immediately
                                        log("[org] duplicate name — abort")
                                        raise RuntimeError("Organization with this name already exists")
                                    # slug collision — try next suffix
                                    log(f"[org] duplicate slug='{try_slug}', retrying...")
                                    n += 1
                                    if n > 50:
                                        raise RuntimeError("Could not allocate unique slug, try a different name")
                                    continue
                                log(f"[org] create error: {e}")
                                raise
                finally:
                    conn.close()

            def _org_delete(org_id: int, secret: str):
                expected = (_os.environ.get('ORG_DELETE_SECRET') or '').strip()
                if not expected:
                    return False, 'ORG_DELETE_SECRET is not configured'
                if secret != expected:
                    return False, 'Invalid secret'
                if not _db_init_schema():
                    return False, 'DB not available'
                conn = _db_connect()
                try:
                    with conn.cursor() as cur:
                        cur.execute("UPDATE organizations SET deleted_at=NOW() WHERE id=%s AND deleted_at IS NULL", (int(org_id),))
                        conn.commit()
                        return (cur.rowcount > 0), None
                finally:
                    conn.close()
            import time as _time

            # In-memory caches and session storage for front
            session_orders = {}
            menu_cache = { 'ts': 0.0, 'org': None, 'data': None }

            def get_menu_cached(tok, org_id, ttl=120.0):
                now = _time.time()
                if menu_cache['data'] is not None and menu_cache['org'] == org_id and (now - menu_cache['ts'] < ttl):
                    return menu_cache['data']
                data = get_menu(tok, org_id)
                menu_cache['ts'] = now; menu_cache['org'] = org_id; menu_cache['data'] = data
                return data

            def _merge_items(dest_items, add_items):
                idx = {it['productId']: it for it in dest_items}
                for it in add_items:
                    pid = it.get('productId'); amt = float(it.get('amount') or 1)
                    price = it.get('price')
                    if pid in idx:
                        idx[pid]['amount'] = float(idx[pid].get('amount') or 0) + amt
                    else:
                        dest_items.append({'productId': pid, 'amount': amt, 'price': price})
                return dest_items

            def _sum_items(items):
                return float(sum((it.get('price') or 0.0) * float(it.get('amount') or 0) for it in items))

            def _cors(h):
                h.send_header('Access-Control-Allow-Origin', '*')
                h.send_header('Access-Control-Allow-Methods', 'GET,POST,DELETE,OPTIONS')
                h.send_header('Access-Control-Allow-Headers', 'Content-Type, X-Admin-Token')

            # Simple content storage (News, Banners) for admin panel
            # Persist content next to this script under backend/content
            _BASE_DIR = _Path(__file__).resolve().parent
            _CONTENT_FILE = _BASE_DIR / 'content' / 'main.json'
            _CONTENT_DIR_ORGS = _BASE_DIR / 'content' / 'orgs'
            _REPO_ROOT = _BASE_DIR.parent

            def _serve_static(self, prefix: str, path: str):
                base = {
                    '/admin-main': _REPO_ROOT / 'admin-main',
                    '/admin-client': _REPO_ROOT / 'admin-client',
                }.get(prefix)
                if not base:
                    return False
                rel = path[len(prefix):]
                if rel == '' or rel == '/':
                    rel = '/index.html'
                target = (base / rel.lstrip('/')).resolve()
                try:
                    if not str(target).startswith(str(base.resolve())):
                        self._json({'error':'Forbidden'}, 403); return True
                    if not target.exists() or not target.is_file():
                        self._json({'error':'Not found'}, 404); return True
                    ct = 'application/octet-stream'
                    if target.suffix in ('.html', '.htm'):
                        ct = 'text/html; charset=utf-8'
                    elif target.suffix == '.js':
                        ct = 'application/javascript; charset=utf-8'
                    elif target.suffix == '.css':
                        ct = 'text/css; charset=utf-8'
                    elif target.suffix == '.svg':
                        ct = 'image/svg+xml'
                    data = target.read_bytes()
                    self.send_response(200)
                    self.send_header('Content-Type', ct)
                    _cors(self)
                    self.end_headers()
                    self.wfile.write(data)
                    return True
                except Exception as e:
                    log(f"[static] {e}")
                    self._json({'error': str(e)}, 500); return True

            def _content_default():
                return {'news': [], 'banners': []}

            def _content_load():
                try:
                    if _CONTENT_FILE.exists():
                        raw = _CONTENT_FILE.read_text('utf-8')
                        if raw.strip():
                            return _json.loads(raw)
                except Exception as e:
                    log(f"[content] load error: {e}")
                return _content_default()

            def _content_save(obj):
                try:
                    _CONTENT_FILE.parent.mkdir(parents=True, exist_ok=True)
                    _CONTENT_FILE.write_text(_json.dumps(obj, ensure_ascii=False, indent=2), encoding='utf-8')
                    return True
                except Exception as e:
                    log(f"[content] save error: {e}")
                    return False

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

            class ApiHandler(BaseHTTPRequestHandler):
                def do_OPTIONS(self):
                    self.send_response(200); _cors(self); self.end_headers()

                def _body(self):
                    ln = int(self.headers.get('Content-Length', '0') or '0')
                    raw = self.rfile.read(ln) if ln>0 else b''
                    try: return _json.loads(raw.decode('utf-8')) if raw else {}
                    except Exception: return {}

                def _json(self, obj, status=200):
                    data = _json.dumps(obj, ensure_ascii=False, default=_json_default).encode('utf-8')
                    self.send_response(status)
                    self.send_header('Content-Type','application/json; charset=utf-8')
                    _cors(self); self.end_headers(); self.wfile.write(data)

                def do_GET(self):
                    try:
                        p = urlparse(self.path)
                        log(f"[serve][GET] {p.path}")
                        # Serve static admin files
                        for pref in ('/admin-main','/admin-client'):
                            if p.path == pref or p.path.startswith(pref + '/'):
                                if self._serve_static(pref, p.path):
                                    return
                        # Admin: list organizations (MySQL)
                        if p.path == '/api/admin/organizations':
                            rows = _org_list()
                            out = []
                            for r in rows:
                                item = {
                                    'id': r.get('id'),
                                    'name': r.get('name'),
                                    'slug': r.get('slug'),
                                    'link': f"http://{r.get('slug')}.client",
                                    'clientAdmin': f"/admin-client/index.html?org={r.get('slug')}"
                                }
                                # include createdAt as ISO if present
                                ca = r.get('created_at')
                                if ca is not None:
                                    try:
                                        item['createdAt'] = _json_default(ca)
                                    except Exception:
                                        pass
                                out.append(item)
                            self._json({'organizations': out}); return
                        # Public content for main page (news, banners)
                        if p.path == '/api/content/main':
                            self._json(_content_load()); return
                        m = _re.match(r"^/api/content/([a-z0-9-]+)/main$", p.path)
                        if m:
                            org = m.group(1)
                            fp = _CONTENT_DIR_ORGS / org / 'main.json'
                            try:
                                if fp.exists():
                                    raw = fp.read_text('utf-8')
                                    data = _json.loads(raw) if raw.strip() else _content_default()
                                else:
                                    data = _content_default()
                            except Exception as e:
                                log(f"[content][org] load error: {e}")
                                data = _content_default()
                            self._json(data); return
                        # Recent orders list
                        if p.path == '/api/orders/recent':
                            lst = []
                            for oid, entry in session_orders.items():
                                lst.append({
                                    'orderId': oid,
                                    'table': entry.get('table'),
                                    'sum': entry.get('sum', 0.0),
                                    'count': int(sum(it.get('amount') or 0 for it in entry.get('items', []))),
                                    'createdAt': entry.get('createdAt')
                                })
                            self._json({'orders': lst}); return
                        m = _re.match(r"^/api/orders/(.+)/total$", p.path)
                        if m:
                            raw = unquote(m.group(1))
                            uu = _re.search(r"[0-9a-fA-F-]{36}", raw)
                            order_id = uu.group(0) if uu else raw.strip()
                            entry = session_orders.get(order_id, {})
                            self._json({'orderId': order_id, 'sum': entry.get('sum', 0.0)}); return
                        m = _re.match(r"^/api/orders/(.+)$", p.path)
                        if m and not p.path.endswith('/total'):
                            raw = unquote(m.group(1))
                            uu = _re.search(r"[0-9a-fA-F-]{36}", raw)
                            order_id = uu.group(0) if uu else raw.strip()
                            entry = session_orders.get(order_id)
                            if not entry:
                                self._json({'error': 'Not found'}, 404); return
                            self._json({'order': entry | {'orderId': order_id}}); return
                        # Command status endpoint for front polling
                        m = _re.match(r"^/api/commands/([0-9a-fA-F-]+)/status$", p.path)
                        if m:
                            corr = m.group(1)
                            tok = get_access_token()
                            orgs = get_organizations(tok)
                            org = orgs[0] if isinstance(orgs, list) and orgs else orgs
                            org_id = org.get('id') if isinstance(org, dict) else org
                            from iiko.orders import get_command_status as _status
                            st = _status(tok, org_id, corr)
                            self._json(st); return
                        if p.path == '/api/menu':
                            tok = get_access_token()
                            orgs = get_organizations(tok)
                            org = orgs[0] if isinstance(orgs, list) and orgs else orgs
                            org_id = org.get('id') if isinstance(org, dict) else org
                            data = get_menu_cached(tok, org_id)
                            out = []
                            for it in (data.get('products') or data.get('items') or []):
                                if it.get('type') == 'modifier':
                                    continue
                                pid = it.get('id'); name = it.get('name')
                                price = None
                                sp = it.get('sizePrices') or []
                                if isinstance(sp, list) and sp:
                                    pick = next((s for s in sp if isinstance(s, dict) and s.get('isDefault')), sp[0])
                                    pr = pick.get('price')
                                    if isinstance(pr, (int,float)): price = float(pr)
                                    elif isinstance(pr, dict):
                                        for k in ('value','currentPrice','amount','price'):
                                            v = pr.get(k)
                                            if isinstance(v,(int,float)): price = float(v); break
                                if price is None:
                                    pr = it.get('price') or it.get('defaultPrice')
                                    if isinstance(pr,(int,float)): price = float(pr)
                                out.append({'id': pid, 'name': name, 'price': price})
                            self._json({'products': out}); return
                        self._json({'error':'Not found'}, 404)
                    except Exception as e:
                        log(f"[serve][GET] {e}"); self._json({'error': str(e)}, 500)

                def do_POST(self):
                    try:
                        p = urlparse(self.path); body = self._body()
                        log(f"[serve][POST] {p.path} body={_json.dumps(body, ensure_ascii=False)}")
                        # Admin: create organization
                        if p.path == '/api/admin/organizations':
                            if not isinstance(body, dict):
                                log("[org] create invalid body (not JSON)")
                                self._json({'error': 'Invalid JSON body'}, 400); return
                            name = (body or {}).get('name')
                            log(f"[org] create request name='{name}'")
                            try:
                                row = _org_create(str(name or ''))
                                self._json({'organization': row | {
                                    'link': f"http://{row['slug']}.client",
                                    'clientAdmin': f"/admin-client/index.html?org={row['slug']}"
                                }}, 201)
                            except Exception as e:
                                log(f"[org] create failed: {e}")
                                self._json({'error': str(e)}, 400)
                            return
                        # Update public content (admin only)
                        if p.path == '/api/content/main':
                            token = self.headers.get('X-Admin-Token') or ''
                            expected = (_os.environ.get('ADMIN_TOKEN') or '').strip()
                            if not expected:
                                self._json({'error': 'ADMIN_TOKEN is not configured'}, 500); return
                            if token != expected:
                                self._json({'error': 'Unauthorized'}, 401); return
                            # Basic validation
                            data = body if isinstance(body, dict) else {}
                            news = data.get('news'); banners = data.get('banners')
                            if not isinstance(news, list) or not isinstance(banners, list):
                                self._json({'error': 'Invalid payload. Expect { news: [], banners: [] }'}, 400); return
                            ok = _content_save({'news': news, 'banners': banners})
                            if not ok:
                                self._json({'error': 'Failed to save'}, 500); return
                            self._json({'ok': True}); return
                        m = _re.match(r"^/api/content/([a-z0-9-]+)/main$", p.path)
                        if m:
                            org = m.group(1)
                            token = self.headers.get('X-Admin-Token') or ''
                            expected = (_os.environ.get('ADMIN_TOKEN') or '').strip()
                            if not expected:
                                self._json({'error': 'ADMIN_TOKEN is not configured'}, 500); return
                            if token != expected:
                                self._json({'error': 'Unauthorized'}, 401); return
                            data = body if isinstance(body, dict) else {}
                            news = data.get('news'); banners = data.get('banners')
                            if not isinstance(news, list) or not isinstance(banners, list):
                                self._json({'error': 'Invalid payload. Expect { news: [], banners: [] }'}, 400); return
                            fp = _CONTENT_DIR_ORGS / org / 'main.json'
                            try:
                                fp.parent.mkdir(parents=True, exist_ok=True)
                                fp.write_text(_json.dumps({'news': news, 'banners': banners}, ensure_ascii=False, indent=2), encoding='utf-8')
                                self._json({'ok': True}); return
                            except Exception as e:
                                self._json({'error': str(e)}, 500); return
                        if p.path == '/api/orders':
                            table = str(body.get('table') or '')
                            items = body.get('items') or []
                            tok = get_access_token()
                            orgs = get_organizations(tok)
                            org = orgs[0] if isinstance(orgs, list) and orgs else orgs
                            org_id = org.get('id') if isinstance(org, dict) else org
                            terms = get_terminal_groups(tok, org_id)
                            tg_id = terms[0].get('id') if terms else None
                            table_obj = None
                            if tg_id:
                                tbs = get_available_sections_tables(tok, org_id, tg_id)
                                table_obj = find_table_by_number(tbs, table)
                            table_id = table_obj.get('id') if table_obj else None
                            if not (tg_id and table_id and items):
                                self._json({'error':'Missing terminalGroupId or tableId or items'}, 400); return
                            prod_ids = [it.get('productId') for it in items if it.get('productId')]
                            types = get_order_types(tok, org_id)
                            # Pick a dine-in type when possible. Prefer names like 'Обычный', 'зал', or 'hall'.
                            type_id = None
                            chosen_name = None
                            def good(nm: str) -> bool:
                                nm = (nm or '').lower()
                                if any(k in nm for k in ['достав', 'курьер', 'самовывоз', 'delivery']):
                                    return False
                                return any(k in nm for k in ['обыч', 'зал', 'hall', 'dine', 'в зале', 'common'])
                            # 1) strong match
                            for t in types:
                                nm = (t.get('name') or '')
                                if good(nm):
                                    type_id = t.get('id'); chosen_name = nm; break
                            # 2) fallback: any non-delivery looking type
                            if not type_id:
                                for t in types:
                                    nm = (t.get('name') or '').lower()
                                    if not any(k in nm for k in ['достав', 'курьер', 'самовывоз', 'delivery']):
                                        type_id = t.get('id'); chosen_name = t.get('name'); break
                            # 3) last resort: first
                            if not type_id and types:
                                type_id = types[0].get('id'); chosen_name = types[0].get('name')
                            log(f"[types] Selected order type: {chosen_name} ({type_id})")
                            oid, corr = create_table_order(tok, org_id, tg_id, type_id, table_id, prod_ids, table)
                            # enrich prices for session totals
                            menu = get_menu_cached(tok, org_id)
                            prods = menu.get('products') or menu.get('items') or []
                            enriched = []
                            for it in items:
                                pid = it.get('productId'); amt=float(it.get('amount') or 1)
                                price = None
                                for p2 in prods:
                                    if p2.get('id')==pid:
                                        sp=p2.get('sizePrices') or []
                                        if isinstance(sp,list) and sp:
                                            pick = next((s for s in sp if isinstance(s,dict) and s.get('isDefault')), sp[0])
                                            pr = pick.get('price')
                                            if isinstance(pr,(int,float)): price=float(pr)
                                            elif isinstance(pr,dict):
                                                for k in ('value','currentPrice','amount','price'):
                                                    v=pr.get(k)
                                                    if isinstance(v,(int,float)): price=float(v); break
                                        if price is None:
                                            pr=p2.get('price') or p2.get('defaultPrice')
                                            if isinstance(pr,(int,float)): price=float(pr)
                                        break
                                enriched.append({'productId': pid,'amount': amt,'price': price or 0.0})
                            session_orders[oid] = {
                                'table': table,
                                'items': enriched,
                                'sum': _sum_items(enriched),
                                'createdAt': int(_time.time()),
                                'createCorrId': corr,
                                'createConfirmed': False
                            }
                            self._json({'orderId': oid, 'correlationId': corr}); return

                        m = _re.match(r"^/api/orders/(.+)/items$", p.path)
                        if m:
                            raw = unquote(m.group(1))
                            uu = _re.search(r"[0-9a-fA-F-]{36}", raw)
                            order_id = uu.group(0) if uu else raw.strip()
                            items = body.get('items') or []
                            tok = get_access_token()
                            orgs = get_organizations(tok)
                            org = orgs[0] if isinstance(orgs, list) and orgs else orgs
                            org_id = org.get('id') if isinstance(org, dict) else org
                            # If order was just created, ensure POS confirmation before trying add
                            entry = session_orders.get(order_id)
                            if entry and not entry.get('createConfirmed') and entry.get('createCorrId'):
                                from iiko.orders import get_command_status as _status
                                log(f"[serve] Waiting POS confirmation for order {order_id} (corr={entry.get('createCorrId')}) before add ...")
                                deadline = _time.time() + 120.0
                                while _time.time() < deadline:
                                    st = _status(tok, org_id, entry.get('createCorrId'))
                                    s = str(st)
                                    if any(k in s for k in ['Completed','Success','Ok']):
                                        entry['createConfirmed'] = True
                                        log(f"[serve] Create confirmed by POS for {order_id}")
                                        break
                                    _time.sleep(2)
                            menu = get_menu_cached(tok, org_id)
                            prods = menu.get('products') or menu.get('items') or []
                            enriched = []
                            for it in items:
                                pid = it.get('productId'); amt=float(it.get('amount') or 1)
                                price = it.get('price'); size_id = it.get('productSizeId')
                                if price is None:
                                    for p2 in prods:
                                        if p2.get('id') == pid:
                                            sp = p2.get('sizePrices') or []
                                            if isinstance(sp, list) and sp:
                                                pick = next((s for s in sp if isinstance(s, dict) and s.get('isDefault')), sp[0])
                                                pr = pick.get('price')
                                                if isinstance(pr,(int,float)): price=float(pr)
                                                elif isinstance(pr,dict):
                                                    for k in ('value','currentPrice','amount','price'):
                                                        v=pr.get(k)
                                                        if isinstance(v,(int,float)): price=float(v); break
                                                if not size_id:
                                                    size_id = pick.get('sizeId') or pick.get('sizeUuid') or (pick.get('size') or {}).get('id')
                                            break
                                item={'type':'Product','productId':pid,'amount':amt,'price':float(price) if price is not None else 0.0}
                                if size_id: item['productSizeId']=size_id
                                enriched.append(item)
                            from iiko.orders import add_order_items as _add
                            # Retry loop to handle POS not confirmed yet
                            retry = float(body.get('retry') or 300)
                            interval = float(body.get('retryInterval') or 5)
                            from time import time as _now, sleep as _sleep
                            deadline = _now() + max(0, retry)
                            last_err = None
                            while True:
                                corr, err = _add(tok, org_id, order_id, enriched)
                                if corr:
                                    # optimistic update
                                    entry = session_orders.setdefault(order_id, {'table': None,'items': [],'sum':0.0,'createdAt': int(_time.time())})
                                    entry['items'] = _merge_items(entry.get('items',[]), enriched)
                                    entry['sum'] = _sum_items(entry['items'])
                                    self._json({'correlationId': corr}); return
                                last_err = err
                                if err == 'TABLE_ORDER_FRONT_ID_ERROR' and _now() < deadline:
                                    _sleep(max(0.5, interval)); continue
                                break
                            self._json({'error': last_err or 'add_items failed'}, 400); return

                        m = _re.match(r"^/api/orders/(.+)/pay$", p.path)
                        if m:
                            raw = unquote(m.group(1))
                            uu = _re.search(r"[0-9a-fA-F-]{36}", raw)
                            order_id = uu.group(0) if uu else raw.strip()
                            tok = get_access_token()
                            orgs = get_organizations(tok)
                            org = orgs[0] if isinstance(orgs, list) and orgs else orgs
                            org_id = org.get('id') if isinstance(org, dict) else org
                            from iiko.payments import get_payment_types
                            paytype_id = body.get('paymentTypeId')
                            if not paytype_id:
                                pts = get_payment_types(tok, org_id)
                                kind=(body.get('kind') or 'Cash').lower()
                                for pt in pts:
                                    k=(pt.get('paymentTypeKind') or pt.get('kind') or '').lower()
                                    if k==kind: paytype_id=pt.get('id'); break
                            # Validate amount vs known total (if есть локальный учёт)
                            sent_sum = float(body.get('sum') or 0)
                            entry = session_orders.get(order_id)
                            if entry and sent_sum < float(entry.get('sum') or 0):
                                self._json({'error':'INSUFFICIENT_AMOUNT','required': float(entry.get('sum') or 0),'sent': sent_sum}, 400); return
                            payment={'paymentTypeId': paytype_id,'paymentTypeKind': body.get('kind') or 'Cash','sum': sent_sum,'isProcessedExternally': False}
                            # Retry if POS not yet confirmed
                            retry = float(body.get('retry') or 300)
                            interval = float(body.get('retryInterval') or 5)
                            from time import time as _now, sleep as _sleep
                            deadline = _now() + max(0, retry)
                            last_err = None
                            while True:
                                corr, err = add_order_payments(tok, org_id, order_id, [payment])
                                if corr:
                                    self._json({'correlationId': corr}); return
                                last_err = err
                                if err == 'TABLE_ORDER_FRONT_ID_ERROR' and _now() < deadline:
                                    _sleep(max(0.5, interval)); continue
                                break
                            self._json({'error': last_err or 'add_payments failed'}, 400); return

                        m = _re.match(r"^/api/orders/(.+)/close$", p.path)
                        if m:
                            raw = unquote(m.group(1))
                            uu = _re.search(r"[0-9a-fA-F-]{36}", raw)
                            order_id = uu.group(0) if uu else raw.strip()
                            tok = get_access_token()
                            orgs = get_organizations(tok)
                            org = orgs[0] if isinstance(orgs, list) and orgs else orgs
                            org_id = org.get('id') if isinstance(org, dict) else org
                            # Retry if POS not yet confirmed
                            retry = float(body.get('retry') or 300)
                            interval = float(body.get('retryInterval') or 5)
                            from time import time as _now, sleep as _sleep
                            deadline = _now() + max(0, retry)
                            last_err = None
                            while True:
                                corr, err = close_order(tok, org_id, order_id, need_receipt=bool(body.get('needReceipt')), email=body.get('email'), phone=body.get('phone'))
                                if corr:
                                    # Remove closed order from recent session list so it disappears on front
                                    try:
                                        session_orders.pop(order_id, None)
                                    except Exception:
                                        pass
                                    self._json({'correlationId': corr, 'status': 'closed'}); return
                                last_err = err
                                if err == 'TABLE_ORDER_FRONT_ID_ERROR' and _now() < deadline:
                                    _sleep(max(0.5, interval)); continue
                                break
                            self._json({'error': last_err or 'close failed'}, 400); return

                        self._json({'error':'Not found'}, 404)
                    except Exception as e:
                        log(f"[serve][POST] {e}"); self._json({'error': str(e)}, 500)
            
                def do_DELETE(self):
                    try:
                        p = urlparse(self.path); body = self._body()
                        log(f"[serve][DELETE] {p.path}")
                        m = _re.match(r"^/api/admin/organizations/(\d+)$", p.path)
                        if m:
                            org_id = int(m.group(1))
                            secret = ''
                            if isinstance(body, dict): secret = str(body.get('secret') or '')
                            ok, err = _org_delete(org_id, secret)
                            if not ok:
                                self._json({'error': err or 'Not found'}, 400 if err else 404); return
                            self._json({'ok': True}); return
                        self._json({'error':'Not found'}, 404)
                    except Exception as e:
                        log(f"[serve][DELETE] {e}"); self._json({'error': str(e)}, 500)

            log(f"[serve] HTTP server on http://localhost:{args.port}")
            httpd = ThreadingHTTPServer(('0.0.0.0', args.port), ApiHandler)
            try:
                httpd.serve_forever()
            except KeyboardInterrupt:
                pass
            finally:
                httpd.server_close()
            return 0
        token = get_access_token()
        orgs = get_organizations(token)
        org = orgs[0] if isinstance(orgs, list) and orgs else orgs
        org_id = args.org_id_override or (org.get("id") if isinstance(org, dict) else org)
        if not org_id:
            raise RuntimeError(f"Unexpected organization format: {org}")
        log(f"[select] Selected organization: {org_id}")

        term_groups = get_terminal_groups(token, org_id)
        tg_id = args.terminal_group_id or (term_groups[0].get("id") if term_groups else None)
        if tg_id:
            log(f"[select] Using terminal group: {tg_id}")
        else:
            log("[warn] No terminal groups returned; proceeding to fetch menu.")

        menu = get_menu(token, org_id)
        products = menu.get("products") or menu.get("items") or []
        sample_item_ids = [p.get("id") for p in products if p.get("type") != "modifier" and p.get("id")][:3]
        log(f"[menu] Sample product ids: {sample_item_ids}")

        # If user requested to add items to an existing order, do it now and exit
        if args.add_to_order_id:
            from iiko.orders import add_order_items, get_command_status
            target_pid = args.add_product_id or (sample_item_ids[0] if sample_item_ids else None)
            if not target_pid:
                raise RuntimeError("No productId available to add. Specify --add-product-id.")
            # Try to enrich item with price and size from menu (per API spec); allow explicit overrides
            price = args.add_price
            size_id = args.add_size_id
            if price is None or not size_id:
                for prod in products:
                    if prod.get("id") == target_pid:
                        size_prices = prod.get("sizePrices") or prod.get("sizeprices")
                        if isinstance(size_prices, list) and size_prices:
                            pick = None
                            for sp in size_prices:
                                if isinstance(sp, dict) and sp.get("isDefault"):
                                    pick = sp
                                    break
                            if not pick:
                                pick = size_prices[0]
                            if price is None:
                                p = pick.get("price")
                                if isinstance(p, (int, float)):
                                    price = float(p)
                                elif isinstance(p, dict):
                                    for key in ("value", "currentPrice", "amount", "price"):
                                        val = p.get(key)
                                        if isinstance(val, (int, float)):
                                            price = float(val)
                                            break
                            if not size_id:
                                size_id = pick.get("sizeId") or pick.get("sizeUuid")
                                if not size_id and isinstance(pick.get("size"), dict):
                                    size_id = pick.get("size", {}).get("id") or pick.get("size", {}).get("uuid")
                        else:
                            if price is None:
                                p = prod.get("price") or prod.get("defaultPrice")
                                if isinstance(p, (int, float)):
                                    price = float(p)
                        break
            # Build item payload; ensure required price present
            item = {"type": "Product", "productId": target_pid, "amount": float(args.add_amount)}
            if price is None:
                raise RuntimeError("Price is required by API for add_items. Specify --add-price or ensure menu provides a price.")
            item["price"] = float(price)
            if size_id:
                item["productSizeId"] = size_id
            # positionId should be unique system-wide
            try:
                import uuid as _uuid
                item["positionId"] = str(_uuid.uuid4())
            except Exception:
                pass
            items = [item]
            start_ts = __import__("time").time()
            last_err = None
            while True:
                corr, err = add_order_items(token, org_id, args.add_to_order_id, items)
                last_err = err
                if corr:
                    if args.poll_command:
                        import time
                        for i in range(10):
                            time.sleep(2)
                            status = get_command_status(token, org_id, corr)
                            s = str(status)
                            if "Completed" in s or "Success" in s or "Ok" in s:
                                log("[add] Command completed ✅")
                                break
                        else:
                            log("[add] Command still in progress or unknown status")
                    break
                # Retry only for POS not confirmed error and if --retry-add > 0
                now = __import__("time").time()
                if err == "TABLE_ORDER_FRONT_ID_ERROR" and args.retry_add > 0 and now - start_ts < args.retry_add:
                    log(f"[add] POS not confirmed yet. Retrying in {args.retry_interval}s...")
                    __import__("time").sleep(max(1, args.retry_interval))
                    continue
                else:
                    break
            if not corr:
                if last_err:
                    log(f"[add] Add-items did not start: {last_err}")
                else:
                    log("[add] Add-items did not start (no correlation id)")
            log("=== Done ===")
            return 0

        table_id = args.table_id
        if not table_id:
            tables = get_tables(token, org_id)
            table = find_table_by_number(tables, args.table_code) if tables else None
            if not table and tg_id:
                sections_tables = get_available_sections_tables(token, org_id, tg_id)
                table = find_table_by_number(sections_tables, args.table_code) if sections_tables else None
            table_id = table.get("id") if table else None
        if table_id:
            log(f"[select] Table matched: number={args.table_code} id={table_id}")
        else:
            log("[warn] Could not resolve table by number; will not send order.")

        dine_in_type_id = args.order_type_id
        if not dine_in_type_id:
            order_types = get_order_types(token, org_id)
            dine_in_type_id = None
            for t in order_types:
                name = (t.get("name") or "").lower()
                if any(k in name for k in ["зал", "hall", "dine", "в зале"]):
                    dine_in_type_id = t.get("id")
                    break
            if not dine_in_type_id and order_types:
                dine_in_type_id = order_types[0].get("id")
        if dine_in_type_id:
            log(f"[select] Using orderTypeId: {dine_in_type_id}")
        else:
            log("[warn] No order type resolved; will not send order.")

        created_order_id: Optional[str] = None
        create_corr_id: Optional[str] = None
        if args.send and tg_id and table_id and dine_in_type_id and sample_item_ids:
            created_order_id, create_corr_id = create_table_order(
                token,
                org_id,
                tg_id,
                dine_in_type_id,
                table_id,
                sample_item_ids,
                args.table_code,
            )
        else:
            simulate_create_table_order(token, org_id, args.table_code, sample_item_ids)

        if args.external_comment and created_order_id:
            log(f"[ext] Setting external comment on order {created_order_id}...")
            external_data = [{"key": "comment", "value": args.external_comment}]
            ok = try_change_table_order_external_data(token, org_id, created_order_id, external_data)
            if ok:
                log("[ext] External data updated ✅")
            else:
                log("[ext] Failed to update external data ❌")

        # If requested, wait for POS confirmation then add item immediately
        if args.send_then_add and created_order_id:
            from iiko.orders import get_command_status, add_order_items
            if create_corr_id:
                log(f"[flow] Waiting up to {args.wait_pos}s for POS to confirm create (corr={create_corr_id})...")
                import time
                end_ts = time.time() + max(1, args.wait_pos)
                while time.time() < end_ts:
                    status = get_command_status(token, org_id, create_corr_id)
                    s = str(status)
                    if any(k in s for k in ["Completed", "Success", "Ok"]):
                        log("[flow] Create confirmed by POS ✅")
                        break
                    time.sleep(2)
                else:
                    log("[flow] Create was not confirmed in time; will still try add with retry")
            # Build add item (reuse logic for price/size)
            target_pid = args.after_product_id or (sample_item_ids[0] if sample_item_ids else None)
            if not target_pid:
                raise RuntimeError("No productId available to add. Specify --after-product-id.")
            # Enrich with price/size (allow overrides)
            price = args.after_price
            size_id = args.after_size_id
            if price is None or not size_id:
                for prod in products:
                    if prod.get("id") == target_pid:
                        size_prices = prod.get("sizePrices") or prod.get("sizeprices")
                        if isinstance(size_prices, list) and size_prices:
                            pick = None
                            for sp in size_prices:
                                if isinstance(sp, dict) and sp.get("isDefault"):
                                    pick = sp
                                    break
                            if not pick:
                                pick = size_prices[0]
                            if price is None:
                                p = pick.get("price")
                                if isinstance(p, (int, float)):
                                    price = float(p)
                                elif isinstance(p, dict):
                                    for key in ("value", "currentPrice", "amount", "price"):
                                        val = p.get(key)
                                        if isinstance(val, (int, float)):
                                            price = float(val)
                                            break
                            if not size_id:
                                size_id = pick.get("sizeId") or pick.get("sizeUuid")
                                if not size_id and isinstance(pick.get("size"), dict):
                                    size_id = pick.get("size", {}).get("id") or pick.get("size", {}).get("uuid")
                        else:
                            if price is None:
                                p = prod.get("price") or prod.get("defaultPrice")
                                if isinstance(p, (int, float)):
                                    price = float(p)
                        break
            item = {"type": "Product", "productId": target_pid, "amount": float(args.after_amount)}
            if price is None:
                raise RuntimeError("Price is required by API for add_items. Specify --after-price or ensure menu provides a price.")
            item["price"] = float(price)
            if size_id:
                item["productSizeId"] = size_id
            try:
                import uuid as _uuid
                item["positionId"] = str(_uuid.uuid4())
            except Exception:
                pass
            # Try add with retries as needed
            from time import time as _now, sleep as _sleep
            start_ts = _now()
            last_err = None
            while True:
                corr, err = add_order_items(token, org_id, created_order_id, [item])
                last_err = err
                if corr:
                    log("[flow] Add-items accepted ✅")
                    break
                if err == "TABLE_ORDER_FRONT_ID_ERROR" and _now() - start_ts < max(1, args.wait_pos):
                    log("[flow] POS not confirmed yet; retrying add in 5s...")
                    _sleep(5)
                    continue
                else:
                    if last_err:
                        log(f"[flow] Add failed: {last_err}")
                    break

        log("=== Done ===")
        return 0
    except Exception as e:
        log(f"[error] {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
