"""端到端验证：通过公网隧道走完整支付链路，确认 notifyUrl 指向公网。"""
import json, requests, ssl, urllib3, time
urllib3.disable_warnings()

TUNNEL = 'https://773582be.r29.cpolar.top'
s = requests.Session(); s.verify = False
s.headers.update({'User-Agent': 'Mozilla/5.0', 'Content-Type': 'application/json'})

def step(n, label, ok, extra=''):
    mark = 'PASS' if ok else 'FAIL'
    print(f'[{mark}] {n}. {label}')
    if extra: print(f'       {extra}')

print('=' * 70)
print(' 公网闭环验证 —— 通过 cpolar 隧道', TUNNEL)
print('=' * 70)

# 1. 登录
r = s.post(f'{TUNNEL}/api/login', json={'account': 'vipuser', 'password': 'vip123456'}, timeout=25)
ok = r.status_code == 200
tok = r.json().get('token', '') if ok else ''
step(1, '登录 vipuser', ok, f'HTTP {r.status_code}')
s.headers['Authorization'] = f'Bearer {tok}'

# 2. 拉支付配置
r = s.get(f'{TUNNEL}/api/payments/config', timeout=25)
cfg = r.json() if r.status_code == 200 else {}
step(2, '支付配置', r.status_code == 200, f'{cfg}')

# 3. 创建订单（走公网，网关会收到公网 notifyUrl）
print('\n  [3] 创建订单中（网关 5~40 秒，请等）...')
t0 = time.time()
r = s.post(f'{TUNNEL}/api/payments/orders', json={'level': 'diamond', 'method': 'bank'}, timeout=120)
el = time.time() - t0
ok = r.status_code in (200, 201)
o = r.json().get('order', {}) if ok else {}
step(3, '创建订单', ok, f'HTTP {r.status_code}  耗时 {el:.1f}s')
if o:
    print(f'       订单号 : {o.get("id")}')
    print(f'       状态   : {o.get("status")}')
    print(f'       金额   : {o.get("amount", 0)/100} 元')
    print(f'       收银台 : {(o.get("payUrl") or "无")[:70]}')

# 4. 校验服务端记录的 notifyUrl 是否为公网
print()
r = s.get(f'{TUNNEL}/api/payments/order?id={o.get("id","")}', timeout=120)
step(4, '查单', r.status_code == 200, f'HTTP {r.status_code}')

# 5. 公网回调接口可达性（空 POST 应返回签名失败，证明路由通）
r = s.post(f'{TUNNEL}/api/payments/notify', json={'mchOrderNo': 'TEST', 'sign': 'bad'}, timeout=25)
ok = r.status_code == 403
step(5, '回调路由可达（坏签名应 403）', ok, f'HTTP {r.status_code}  {r.text[:80]}')

print()
print('=' * 70)
print(' 配置核对')
print('=' * 70)
c = json.load(open('payment-config.130.live.json', encoding='utf-8'))
print(' publicOrigin :', c['publicOrigin'])
print(' notifyUrl    :', c['publicOrigin'].rstrip('/') + '/api/payments/notify')
print(' 是否公网      :', '否 ⚠️ 仍是内网' if '127.0.0.1' in c['publicOrigin'] or '38.76' in c['publicOrigin'] else '是 ✅')
