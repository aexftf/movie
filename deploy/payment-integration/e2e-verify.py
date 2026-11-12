#!/usr/bin/env python3
"""端到端验证（带重试）。cpolar 免费版数据通道有波动，回调只需成功一次即可。"""
import hashlib, json, os, re, secrets, shutil, ssl, sys, time, urllib.error, urllib.request

sys.stdout.reconfigure(encoding='utf-8')
ctx = ssl.create_default_context(); ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
HERE = os.path.dirname(os.path.abspath(__file__))
CFG = json.load(open(os.path.join(HERE, 'payment-config.130.live.json'), encoding='utf-8'))
BASE = CFG['publicOrigin']
LOCAL = 'http://127.0.0.1:3180'
SECRET = CFG['secret']
RESULTS = []


def show(name, ok, detail=''):
    RESULTS.append(bool(ok))
    print(f'[{"PASS" if ok else "FAIL"}] {name}' + (f'   {detail}' if detail else ''))


def call(method, url, body=None, token=None, timeout=25, attempts=6):
    """带重试的请求；返回 (status, payload, seconds, attempts_used)。"""
    h = {'Content-Type': 'application/json', 'User-Agent': 'Mozilla/5.0 ShortMax/1.0'}
    if token:
        h['Authorization'] = 'Bearer ' + token
    data = json.dumps(body).encode() if body is not None else None
    last = None
    for i in range(attempts):
        t0 = time.time()
        try:
            with urllib.request.urlopen(urllib.request.Request(url, data=data, method=method, headers=h),
                                        timeout=timeout, context=ctx) as r:
                raw = r.read().decode('utf-8', 'ignore')
                return r.status, (json.loads(raw) if raw.strip().startswith(('{', '[')) else raw), time.time()-t0, i+1
        except urllib.error.HTTPError as e:
            raw = e.read().decode('utf-8', 'ignore')
            try: payload = json.loads(raw)
            except Exception: payload = {'raw': raw[:200]}
            return e.code, payload, time.time()-t0, i+1
        except Exception as e:
            last = f'{type(e).__name__}: {str(e)[:60]}'
            time.sleep(1.5)
    return None, {'error': last}, 0, attempts


print('=' * 70)
print(f'端到端验证   隧道: {BASE}')
print('=' * 70)

# ---- 1 公网登录 ----
st, d, el, n = call('POST', BASE + '/api/login', {'account': 'vipuser', 'password': 'vip123456'})
token = d.get('token') if isinstance(d, dict) else None
show('1. 公网登录 vipuser', st == 200 and bool(token), f'HTTP {st} 第{n}次成功 {el:.1f}s')
if not token:
    print('\n登录失败，终止'); print(f'通过 {sum(RESULTS)}/{len(RESULTS)}'); sys.exit(1)

# ---- 2 支付配置 ----
st, d, el, n = call('GET', BASE + '/api/payments/config')
show('2. 读取支付配置', st == 200 and d.get('enabled'), f'HTTP {st} enabled={d.get("enabled")} 通道={d.get("methods")}')

# ---- 3 前端权限接口 ----
st, d, el, n = call('POST', BASE + '/api/access/action', {'permission': 'app.member'}, token)
show('3. 前端权限 /api/access/action', st == 200, f'HTTP {st} granted={d.get("granted")}')

# ---- 4 创建订单（先降级 vipuser）----
bak = os.path.join(HERE, 'local-data/users.json.bak-e2e')
shutil.copy2(os.path.join(HERE, 'local-data/users.json'), bak)
ud = json.load(open(os.path.join(HERE, 'local-data/users.json'), encoding='utf-8'))
uid = next(u['id'] for u in ud['users'] if u['username'] == 'vipuser')
for u in ud['users']:
    if u['username'] == 'vipuser':
        u['memberLevel'] = 'none'
# 清掉在途订单，保证 create() 真正新建
for oid in [k for k, v in ud['paymentOrders'].items() if v['userId'] == uid and v['status'] in ('CREATING','PROCESSING','UNKNOWN')]:
    del ud['paymentOrders'][oid]
json.dump(ud, open(os.path.join(HERE, 'local-data/users.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

st, d, el, n = call('POST', LOCAL + '/api/payments/orders', {'level': 'diamond', 'method': 'bank'}, token, timeout=70, attempts=2)
order = (d or {}).get('order') or {}
oid = order.get('id')
show('4. 创建支付订单', st in (200, 201) and bool(oid), f'HTTP {st} {el:.1f}s id={oid} 状态={order.get("status")}')
if not oid:
    print('  响应:', json.dumps(d, ensure_ascii=False)[:250]); print(f'通过 {sum(RESULTS)}/{len(RESULTS)}'); sys.exit(1)
print(f'      金额 ¥{order.get("amount",0)/100:.2f}   收银台 {order.get("payUrl")}')

# ---- 5 收银台链接有效性 ----
# 注意：正常收银台页面的 JS 里也含 "订单已过期，请重新提交订单" 的倒计时文案，
# 直接做子串匹配会误判。真正过期时页面标题是「错误页面」。
pay_url = order.get('payUrl')
if pay_url:
    try:
        req = urllib.request.Request(pay_url, headers={'User-Agent': 'Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X)'})
        with urllib.request.urlopen(req, timeout=30, context=ctx) as r:
            body = r.read().decode('utf-8', 'ignore')
        title = re.search(r'<title>(.*?)</title>', body, re.S)
        title = title.group(1).strip() if title else '?'
        expired = ('错误页面' in title) or ('订单已过期' in body and len(body) < 2000)
        show('5. 收银台链接可打开', not expired, f'HTTP {r.status} 标题=「{title}」 长度={len(body)}')
    except Exception as e:
        show('5. 收银台链接可打开', False, f'{type(e).__name__}: {str(e)[:60]}')
else:
    show('5. 收银台链接可打开', False, '无 payUrl（网关可能异常）')

# ---- 6 回调地址可达 + 错签名被拒 ----
st, d, el, n = call('POST', BASE + '/api/payments/notify', {'mchOrderNo': oid, 'sign': 'deadbeef'})
show('6. 回调可达 & 拒错签名', st == 403, f'HTTP {st} {d.get("error","")}')

# ---- 7 合法签名回调 ----
# serialOrderNo 必须与网关建单时下发的真实流水号一致，否则 apply_result 会
# 以「支付流水号校验失败」拒绝（这是一道防伪造的防线，属预期行为）。
def sign(p):
    items = sorted([(k, v) for k, v in p.items() if k != 'sign' and v not in (None, '')], key=lambda x: x[0])
    return hashlib.md5(('&'.join(f'{k}={v}' for k, v in items) + SECRET).encode()).hexdigest()

_ud = json.load(open(os.path.join(HERE, 'local-data/users.json'), encoding='utf-8'))
real_serial = _ud['paymentOrders'][oid].get('serialOrderNo')
notify = {'mchKey': CFG['mchKey'], 'mchOrderNo': oid, 'serialOrderNo': real_serial,
          'amount': order.get('amount'), 'realAmount': order.get('amount'),
          'product': CFG['channels']['bank'], 'mchUserId': str(uid), 'payStatus': 'SUCCESS',
          'payTime': time.strftime('%Y-%m-%d %H:%M:%S'),
          'nonce': secrets.token_hex(8), 'timestamp': str(int(time.time() * 1000))}
notify['sign'] = sign(notify)
st, d, el, n = call('POST', BASE + '/api/payments/notify', notify)
show('7. 合法签名回调', st in (200, 204), f'HTTP {st} 流水号={real_serial} {d if isinstance(d,str) else d.get("error","")}')

# ---- 8 会员自动升级 ----
ud = json.load(open(os.path.join(HERE, 'local-data/users.json'), encoding='utf-8'))
vu = next(u for u in ud['users'] if u['username'] == 'vipuser')
o = ud['paymentOrders'].get(oid, {})
show('8. 会员自动升级', vu.get('memberLevel') == 'diamond' and o.get('status') == 'SUCCESS',
     f'会员={vu.get("memberLevel")} 到期={vu.get("memberExpire")} 订单={o.get("status")}')

print('=' * 70)
print(f'通过 {sum(RESULTS)}/{len(RESULTS)}')
print('=' * 70)
