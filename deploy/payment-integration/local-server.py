"""Local test server: runs the REAL payment stack on Windows for手动联调.

Why this file exists
--------------------
`upload-server.py` hardcodes Linux paths (/var/lib/shortmax, /data) and calls
`assert_storage()` at import, which checks a block device by UUID. It therefore
cannot run directly on Windows.

This runner reuses the production modules *unmodified* — `payment_gateway.py`
is imported exactly as in production, so what you test here is the same code
that will run on the server. Only two things are shimmed:

  1. Hardcoded absolute paths are redirected to a local directory.
  2. `assert_storage()` is replaced with a no-op (no video disk on a laptop).

Business logic, signature verification, amount checks, replay protection and
membership fulfilment all come from the real modules.

Usage:
    python local-server.py            # http://127.0.0.1:3180
    python local-server.py --port 3181
"""
import argparse
import json
import os
import secrets
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEPLOY = HERE.parent

# Production modules live in deploy/; make them importable before anything else.
sys.path.insert(0, str(DEPLOY))

# ---------------------------------------------------------------------------
# 1. Redirect the hardcoded Linux paths to a local sandbox directory.
# ---------------------------------------------------------------------------
DATA = HERE / 'local-data'
DATA.mkdir(exist_ok=True)
USERS_FILE = DATA / 'users.json'

# payment_gateway.config() reads this env var (default is the Linux path).
os.environ['SHORTMAX_PAYMENT_CONFIG'] = str(HERE / 'payment-config.130.live.json')

# --- storage_guard: neutralise the block-device assertion -------------------
import storage_guard  # noqa: E402

storage_guard.CONFIG = DATA / 'storage-config.json'
storage_guard.STATE = DATA / 'drama-state.json'
storage_guard.assert_storage = lambda: {'ok': True, 'totalBytes': 0, 'availableBytes': 0}
storage_guard.guard = lambda method: method


def _noop_backup():
    return None


storage_guard.backup_catalog = _noop_backup

# --- a minimal handler that carries ONLY the payment + auth plumbing --------
# We cannot import upload-server.py (it executes assert_storage() and binds a
# socket at import time), so we provide the same namespace contract that
# payment_gateway.install() expects, plus a real user store.

USER_LOCK = threading.RLock()

# Mirrors src/utils/access.ts `appPages`. Local testing grants all of them so
# the global onShow permission hook never bounces a page.
ALL_APPS = ['app.browse', 'app.watch', 'app.member', 'app.wallet', 'app.history',
            'app.favorite', 'app.withdraw', 'app.invite', 'app.chat',
            'app.settings', 'app.notifications']


def load_users():
    try:
        with open(USERS_FILE, encoding='utf-8') as fh:
            data = json.load(fh)
        return data if isinstance(data, dict) else {'users': [], 'tokens': {}}
    except (FileNotFoundError, json.JSONDecodeError):
        return {'users': [], 'tokens': {}}


def save_users(data):
    tmp = str(USERS_FILE) + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
    os.replace(tmp, USERS_FILE)


def bearer_token(handler):
    value = handler.headers.get('Authorization', '')
    return value[7:].strip() if value.startswith('Bearer ') else ''


def find_authenticated_user(handler, data):
    uid = data.get('tokens', {}).get(bearer_token(handler))
    return next((u for u in data.get('users', []) if u.get('id') == uid), None)


def read_json_body(handler, limit=1024 * 1024):
    length = int(handler.headers.get('content-length', '0'))
    if length <= 0 or length > limit:
        raise ValueError('invalid request size')
    return json.loads(handler.rfile.read(length).decode('utf-8'))


def credit_referral_reward(data, member):
    """Mirror of the production reward rule (200 fen per first upgrade)."""
    inviter_id = str(member.get('inviterId') or '')
    if not inviter_id:
        return
    inviter = next((u for u in data['users'] if str(u.get('id')) == inviter_id), None)
    if not inviter or inviter.get('referralRewardedFor') == member.get('id'):
        return
    inviter['balance'] = round(float(inviter.get('balance', 0)) + 2.0, 2)
    inviter['totalEarnings'] = round(float(inviter.get('totalEarnings', 0)) + 2.0, 2)
    inviter['referralEarnings'] = round(float(inviter.get('referralEarnings', 0)) + 2.0, 2)
    inviter['referralRewardedFor'] = member.get('id')


def public_user(user):
    return {k: v for k, v in user.items() if k not in ('passwordHash', 'passwordSalt')}


USER_NS = {
    'USER_LOCK': USER_LOCK,
    'load_users': load_users,
    'save_users': save_users,
    'find_authenticated_user': find_authenticated_user,
    'read_json_body': read_json_body,
    'credit_referral_reward': credit_referral_reward,
    'public_user': public_user,
}


class Handler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def send_json(self, status, data):
        payload = json.dumps(data, ensure_ascii=False).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(payload)))
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type,Authorization')
        self.send_header('Access-Control-Allow-Methods', 'GET,POST,OPTIONS')
        self.end_headers()
        self.wfile.write(payload)

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type,Authorization')
        self.send_header('Access-Control-Allow-Methods', 'GET,POST,OPTIONS')
        self.send_header('Content-Length', '0')
        self.end_headers()

    def do_GET(self):
        self.send_json(404, {'error': 'not found'})

    def do_POST(self):
        self.send_json(404, {'error': 'not found'})


def seed_user():
    """Create a test account if the store is empty; return (account, password)."""
    with USER_LOCK:
        data = load_users()
        if not data['users']:
            import hashlib

            def pw_hash(pw, salt):
                return hashlib.sha256((pw + salt).encode('utf-8')).hexdigest()

            salt = secrets.token_hex(16)
            uid = 'U' + str(int(time.time() * 1000))
            data['users'].append({
                'id': uid, 'username': 'tester', 'phone': '13800000000',
                'nickname': '测试用户', 'passwordSalt': salt,
                'passwordHash': pw_hash('test1234', salt),
                'createdAt': time.strftime('%Y-%m-%d %H:%M:%S'),
                'enabled': True, 'memberLevel': 'none', 'memberExpire': '',
                'balance': 0, 'totalEarnings': 0, 'todayEarnings': 0,
                'earningsDay': time.strftime('%Y-%m-%d'), 'inviterId': '',
                'inviteCode': 'SMTEST01',
            })
            save_users(data)
    return 'tester', 'test1234'


def install_auth_routes():
    """Register/login/profile so the frontend and payment endpoints both work."""
    import hashlib

    def pw_hash(pw, salt):
        return hashlib.sha256((pw + salt).encode('utf-8')).hexdigest()

    original_get = Handler.do_GET
    original_post = Handler.do_POST

    def issue_token(user, data):
        token = secrets.token_urlsafe(32)
        data.setdefault('tokens', {})[token] = user['id']
        return token

    def do_post(self):
        path = self.path.split('?', 1)[0]
        if path == '/api/login':
            try:
                body = read_json_body(self)
                account = str(body.get('account') or '').strip()
                password = str(body.get('password') or '')
                with USER_LOCK:
                    data = load_users()
                    user = next((u for u in data['users']
                                 if u.get('username') == account or u.get('phone') == account), None)
                    ok = user and user.get('passwordHash') == pw_hash(password, str(user.get('passwordSalt', '')))
                    if not ok:
                        self.send_json(401, {'error': '账号或密码错误'})
                        return
                    token = issue_token(user, data)
                    save_users(data)
                self.send_json(200, {'token': token, 'user': public_user(user)})
            except Exception as exc:
                self.send_json(400, {'error': str(exc)})
            return

        if path == '/api/register':
            try:
                body = read_json_body(self)
                name = str(body.get('username') or '').strip()
                phone = str(body.get('phone') or '').strip()
                pw = str(body.get('password') or '')
                if not name or len(pw) < 6:
                    self.send_json(400, {'error': '用户名不能为空，密码至少6位'})
                    return
                with USER_LOCK:
                    data = load_users()
                    if any(u.get('username') == name or (phone and u.get('phone') == phone)
                           for u in data['users']):
                        self.send_json(409, {'error': '该用户名或手机号已注册'})
                        return
                    salt = secrets.token_hex(16)
                    user = {
                        'id': 'U' + str(int(time.time() * 1000)), 'username': name,
                        'phone': phone, 'nickname': name, 'passwordSalt': salt,
                        'passwordHash': pw_hash(pw, salt),
                        'createdAt': time.strftime('%Y-%m-%d %H:%M:%S'), 'enabled': True,
                        'memberLevel': 'none', 'memberExpire': '', 'balance': 0,
                        'totalEarnings': 0, 'todayEarnings': 0,
                        'earningsDay': time.strftime('%Y-%m-%d'), 'inviterId': '',
                        'inviteCode': 'SM' + secrets.token_hex(3).upper(),
                    }
                    data['users'].append(user)
                    token = issue_token(user, data)
                    save_users(data)
                self.send_json(201, {'token': token, 'user': public_user(user)})
            except Exception as exc:
                self.send_json(400, {'error': str(exc)})
            return

        if path == '/api/access/action':
            # The frontend's global onShow hook calls this before every page
            # render (see src/main.ts). In production it returns the caller's
            # permission list; a denial triggers uni.reLaunch back to /profile.
            # Local testing grants everything so no page gets bounced.
            try:
                body = read_json_body(self)
            except Exception:
                body = {}
            with USER_LOCK:
                data = load_users()
                user = find_authenticated_user(self, data)
            if not user:
                self.send_json(401, {'error': '请重新登录'})
                return
            permission = str(body.get('permission') or '')
            self.send_json(200, {'permissions': [permission] if permission else [],
                                 'granted': True,
                                 'apps': ALL_APPS})
            return

        if path == '/api/access/me':
            self.send_json(200, {'staff': None})
            return

        if path in ('/api/access/login', '/api/access/logout'):
            # Admin-console endpoints; the app itself never calls them.
            self.send_json(200, {'staff': None, 'token': ''})
            return

        return original_post(self)

    def do_get(self):
        parsed = self.path.split('?', 1)[0]
        if parsed == '/api/profile':
            with USER_LOCK:
                data = load_users()
                user = find_authenticated_user(self, data)
            if not user:
                self.send_json(401, {'error': '请重新登录'})
                return
            self.send_json(200, {'user': public_user(user)})
            return
        if parsed == '/api/withdrawals':
            self.send_json(200, {'withdrawals': []})
            return
        if parsed == '/api/access/me':
            self.send_json(200, {'staff': None})
            return
        if parsed == '/api/config':
            self.send_json(200, {'announcements': ['本地联调环境 · 支付已接通'],
                                 'announcementsEnabled': True})
            return
        return original_get(self)

    Handler.do_POST = do_post
    Handler.do_GET = do_get
    return original_get, original_post


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--port', type=int, default=3180)
    args = ap.parse_args()

    sys.path.insert(0, str(DEPLOY))
    install_auth_routes()

    # Install the REAL payment module onto our handler — same code as prod.
    import payment_gateway
    from payment_gateway import install as install_payments

    # --- 本地测试价覆盖（仅本地进程，生产源码零改动）---------------------
    # 测试通道 P0000 的金额范围是 ¥1.00 ~ ¥2000.00，而生产档位最低是 ¥300。
    # 设 SHORTMAX_TEST_PRICE_FEN=100 可把 experience 档临时压到 ¥1，用于
    # 小额联调；不设该环境变量时行为与生产完全一致。
    _test_fen = os.environ.get('SHORTMAX_TEST_PRICE_FEN')
    if _test_fen and _test_fen.isdigit():
        payment_gateway.PRICES['experience'] = int(_test_fen)
        print(f'  [本地覆盖] experience 档价格 = {int(_test_fen)/100:.2f} 元')

    install_payments(Handler, USER_NS)

    account, password = seed_user()
    cfg_path = HERE / 'payment-config.130.live.json'
    # Point config() at the local live config (default is the Linux path).
    os.environ['SHORTMAX_PAYMENT_CONFIG'] = str(cfg_path)

    print('=' * 68)
    print(' 四方支付本地联调服务（复用生产 payment_gateway.py 源码）')
    print('=' * 68)
    print(f'  监听      : http://127.0.0.1:{args.port}')
    print(f'  数据目录  : {DATA}')
    print(f'  支付配置  : {cfg_path.name}')
    print(f'  测试账号  : {account} / {password}')
    print()
    print('  可用接口:')
    print(f'    POST /api/login                  {{"account":"{account}","password":"{password}"}}')
    print('    GET  /api/payments/config')
    print('    POST /api/payments/orders        {"level":"gold","method":"bank"}')
    print('    GET  /api/payments/order?id=SM...')
    print('    POST /api/payments/notify        (回调，需正确签名)')
    print()
    print('  说明: 会员等级 gold=300000分(3000元), diamond=6000元, honor=15000元')
    print('  测试下单会调用真实网关。要付款需走真实收银台。')
    print('=' * 68, flush=True)

    ThreadingHTTPServer(('127.0.0.1', args.port), Handler).serve_forever()


if __name__ == '__main__':
    main()
