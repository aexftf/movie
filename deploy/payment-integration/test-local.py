"""Drive the local payment server end to end (bypasses the sandbox HTTP proxy).

Usage: python test-local.py
"""
import json
import sys
import time
import urllib.error
import urllib.request

BASE = 'http://127.0.0.1:3180'
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # no proxy


def call(path, method='GET', body=None, token=None, timeout=90, tries=3):
    """Returns (status, parsed_body). Non-JSON bodies come back as {'_text': ...}."""
    last = None
    for i in range(tries):
        headers = {'Content-Type': 'application/json'}
        if token:
            headers['Authorization'] = 'Bearer ' + token
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(BASE + path, data=data, method=method, headers=headers)
        try:
            with OPENER.open(req, timeout=timeout) as r:
                raw = r.read(262144).decode('utf-8', 'replace')
                try:
                    return r.status, json.loads(raw)
                except Exception:
                    # /api/payments/notify intentionally returns plain-text SUCCESS
                    return r.status, {'_text': raw}
        except urllib.error.HTTPError as e:
            raw = e.read(65536).decode('utf-8', 'replace')
            try:
                return e.code, json.loads(raw)
            except Exception:
                return e.code, {'_text': raw}
        except Exception as e:
            last = f'{type(e).__name__}: {e}'
            if i < tries - 1:
                time.sleep(2)
    return None, {'_error': last}


print('=' * 60)
print(' 本地支付流程测试')
print('=' * 60)

st, r = call('/api/payments/config')
print(f'\n[1] 支付配置  HTTP {st}')
print(f'    {json.dumps(r, ensure_ascii=False)}')

st, r = call('/api/login', 'POST', {'account': 'tester', 'password': 'test1234'})
print(f'\n[2] 登录  HTTP {st}')
if st != 200:
    print(f'    失败: {r}')
    sys.exit(1)
token = r['token']
print(f"    用户={r['user']['username']} 会员={r['user']['memberLevel']} id={r['user']['id']}")

print('\n[3] 创建订单（黄金会员 / bank=9999 / 3000元）')
st, r = call('/api/payments/orders', 'POST', {'level': 'gold', 'method': 'bank'}, token)
print(f'    HTTP {st}')
print(f'    {json.dumps(r, ensure_ascii=False)[:500]}')
if st != 201 or 'order' not in r:
    print('    下单失败')
    sys.exit(1)
order = r['order']
oid = order['id']
print(f"\n    >>> 订单 {oid}")
print(f"        金额={order['amount']}分 状态={order['status']}")
if order.get('payUrl'):
    print(f"        收银台={order['payUrl']}")

print('\n[4] 查询订单')
st, r = call(f'/api/payments/order?id={oid}', token=token)
print(f'    HTTP {st}')
print(f"    {json.dumps(r.get('order', r), ensure_ascii=False)[:400]}")

print('\n[5] 重复下单（应复用同一待付订单，不重复创建）')
st, r = call('/api/payments/orders', 'POST', {'level': 'gold', 'method': 'bank'}, token)
same = r.get('order', {}).get('id') == oid
print(f"    HTTP {st}  复用同一订单={'是' if same else '否'}")

print('\n[6] 篡改签名回调（必须被拒绝 403）')
import hashlib
sys.path.insert(0, '..')
from payment_gateway import sign  # noqa: E402
cfg = json.load(open('payment-config.130.live.json', encoding='utf-8'))
payload = {'mchKey': '130', 'mchOrderNo': oid, 'serialOrderNo': 'FAKE' + str(int(time.time())),
           'nonce': 'x' * 16, 'payStatus': 'SUCCESS', 'amount': 300000, 'realAmount': 300000,
           'timestamp': str(int(time.time() * 1000))}
bad = dict(payload, sign='0' * 32)
st, r = call('/api/payments/notify', 'POST', bad)
print(f'    错误签名 -> HTTP {st} {json.dumps(r, ensure_ascii=False)[:120]}')
rejected = st == 403

print('\n[7] 正确签名但金额不符的回调（必须被拒绝）')
tampered = dict(payload, amount=1, realAmount=1)
tampered['sign'] = sign(tampered, cfg['secret'])
st, r = call('/api/payments/notify', 'POST', tampered)
print(f'    金额篡改 -> HTTP {st} {json.dumps(r, ensure_ascii=False)[:120]}')

print('\n[8] 正确签名成功回调（应开通会员）')
real_serial = json.load(open('local-data/users.json', encoding='utf-8')
                        )['paymentOrders'][oid]['serialOrderNo']
good = dict(payload, serialOrderNo=real_serial)
good['sign'] = sign(good, cfg['secret'])
st, r = call('/api/payments/notify', 'POST', good)
print(f'    流水号={real_serial}')
print(f'    HTTP {st}  响应={json.dumps(r, ensure_ascii=False)}')
acked = st == 200 and r.get('_text', '').strip() == 'SUCCESS'
print(f"    返回大写 SUCCESS 确认={'✅' if acked else '❌'}（平台要求）")

print('\n[8b] 重放同一回调（不得重复开通/重复发奖）')
st, r = call('/api/payments/notify', 'POST', good)
print(f'    HTTP {st}  响应={json.dumps(r, ensure_ascii=False)}')

print('\n[8c] 会员开通后再次下单（应被拒绝，无需重复充值）')
st, r = call('/api/payments/orders', 'POST', {'level': 'gold', 'method': 'bank'}, token)
print(f'    HTTP {st}  {json.dumps(r, ensure_ascii=False)[:150]}')
downgrade_blocked = st != 201

print('\n[9] 复核订单与会员状态')
st, r = call(f'/api/payments/order?id={oid}', token=token)
o = r.get('order', {})
print(f"    订单状态={o.get('status')} 已支付={bool(o.get('paidAt'))}")
st, r = call('/api/login', 'POST', {'account': 'tester', 'password': 'test1234'})
print(f"    会员等级={r.get('user', {}).get('memberLevel')} 到期={r.get('user', {}).get('memberExpire')}")

print('\n' + '=' * 60)
print(f" 回调返回 SUCCESS : {'✅' if acked else '❌'}")
print(f" 篡改签名被拒     : {'✅' if rejected else '❌'}")
print(f" 会员已开通       : {'✅' if r.get('user', {}).get('memberLevel') == 'gold' else '❌'}")
print('=' * 60)
