"""Create a fresh order and immediately open its cashier page.

Cashier links expire fast (~30 min per the gateway's `expire` field, and test
links appear shorter-lived), so this creates and inspects in one shot.
"""
import json
import re
import sys
import time
import urllib.error
import urllib.request

BASE = 'http://127.0.0.1:3180'
OP = urllib.request.build_opener(urllib.request.ProxyHandler({}))
UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                    '(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'}


def call(path, method='GET', body=None, token=None, timeout=90):
    h = {'Content-Type': 'application/json'}
    if token:
        h['Authorization'] = 'Bearer ' + token
    req = urllib.request.Request(BASE + path,
                                 data=json.dumps(body).encode() if body else None,
                                 method=method, headers=h)
    try:
        with OP.open(req, timeout=timeout) as r:
            raw = r.read(262144).decode('utf-8', 'replace')
            try:
                return r.status, json.loads(raw)
            except Exception:
                return r.status, {'_text': raw}
    except urllib.error.HTTPError as e:
        return e.code, {'_text': e.read(65536).decode('utf-8', 'replace')}


st, r = call('/api/login', 'POST', {'account': 'tester', 'password': 'test1234'})
if st != 200:
    # account may already be upgraded in a previous run; fresh users file needed
    print('登录失败:', r)
    print('提示: 若之前已开通会员，先删除 local-data/users.json 并重启服务')
    sys.exit(1)
token = r['token']
print(f"登录 OK 会员={r['user']['memberLevel']}")

lvl = sys.argv[1] if len(sys.argv) > 1 else 'gold'
# Order creation can return status UNKNOWN when the gateway is slow: the order
# IS created upstream, we just did not get the payUrl back in time. Querying it
# back recovers the cashier link.
for attempt in range(4):
    st, r = call('/api/payments/orders', 'POST', {'level': lvl, 'method': 'bank'}, token)
    if st != 201:
        print(f'下单失败 HTTP {st}: {json.dumps(r, ensure_ascii=False)}')
        sys.exit(1)
    o = r['order']
    print(f"下单 OK  {o['id']}  {o['amount']}分  状态={o['status']}")

    if not o.get('payUrl'):
        print('  未返回收银台，回查订单…')
        st2, r2 = call(f"/api/payments/order?id={o['id']}", token=token)
        o = r2.get('order', o)
        print(f"  回查后状态={o.get('status')} 收银台={'有' if o.get('payUrl') else '无'}")
    if o.get('payUrl'):
        break
    time.sleep(3)

if not o.get('payUrl'):
    print('\n仍未取得收银台链接（网关持续超时）。稍后可用查单接口重试。')
    sys.exit(0)

print(f"收银台: {o['payUrl']}")

# Open the cashier immediately, before the link expires.
req = urllib.request.Request(o['payUrl'], headers=UA)
try:
    with OP.open(req, timeout=30) as resp:
        html = resp.read(65536).decode('utf-8', 'replace')
    print(f'\n收银台 HTTP {resp.status}  长度={len(html)}')
    m = re.search(r'<title>(.*?)</title>', html, re.S | re.I)
    title = m.group(1).strip() if m else '(无标题)'
    print(f'  页面标题: {title}')
    # The cashier first renders a "loading" shell and fills in via JS, so the
    # expiry notice is only meaningful when there is no real checkout markup.
    real_checkout = any(k in html for k in ('收银台', '扫码', 'pay.css', '支付'))
    if real_checkout:
        print('  >>> 收银台页面已加载（真实收银台）')
    elif '订单已过期' in html:
        print('  >>> 订单已过期')
    else:
        print('  >>> 未知页面')
except Exception as e:
    print(f'\n收银台访问异常: {type(e).__name__}: {e}')
