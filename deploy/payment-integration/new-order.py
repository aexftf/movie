#!/usr/bin/env python3
"""为 vipuser 建一笔全新支付订单并打印实时收银台链接（10 分钟有效）。"""
import json, os, shutil, sys, time, urllib.error, urllib.request

sys.stdout.reconfigure(encoding='utf-8')
HERE = os.path.dirname(os.path.abspath(__file__))
USERS = os.path.join(HERE, 'local-data', 'users.json')
LOCAL = 'http://127.0.0.1:3180'
LEVEL = sys.argv[1] if len(sys.argv) > 1 else 'gold'

# 1) 重置 vipuser：会员降为 none、清掉在途订单，保证 create() 真新建
shutil.copy2(USERS, USERS + '.bak-neworder')
ud = json.load(open(USERS, encoding='utf-8'))
uid = next(u['id'] for u in ud['users'] if u['username'] == 'vipuser')
for u in ud['users']:
    if u['username'] == 'vipuser':
        u['memberLevel'] = 'none'
cleared = [k for k, v in ud['paymentOrders'].items()
           if v['userId'] == uid and v['status'] in ('CREATING', 'PROCESSING', 'UNKNOWN')]
for k in cleared:
    del ud['paymentOrders'][k]
json.dump(ud, open(USERS, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(f'已把 vipuser 重置为 none，清理在途订单 {len(cleared)} 笔')

# 2) 登录
req = urllib.request.Request(LOCAL + '/api/login',
                             data=json.dumps({'account': 'vipuser', 'password': 'vip123456'}).encode(),
                             headers={'Content-Type': 'application/json'})
with urllib.request.urlopen(req, timeout=30) as r:
    token = json.loads(r.read())['token']

# 3) 下单
req = urllib.request.Request(LOCAL + '/api/payments/orders',
                             data=json.dumps({'level': LEVEL, 'method': 'bank'}).encode(),
                             headers={'Content-Type': 'application/json', 'Authorization': 'Bearer ' + token})
with urllib.request.urlopen(req, timeout=90) as r:
    order = json.loads(r.read())['order']

exp = order.get('createdAt', time.time()) + 600
print()
print('=' * 68)
print(f"订单号   {order['id']}")
print(f"会员等级 {order['level']}   应付 ¥{order['amount']/100:.2f}")
print(f"状态     {order['status']}")
print(f"收银台   {order.get('payUrl')}")
print(f"有效期至 {time.strftime('%H:%M:%S', time.localtime(exp))}（10 分钟）")
print('=' * 68)
open(os.path.join(HERE, 'latest-order.txt'), 'w', encoding='utf-8').write(
    f"{order['id']}\n{order.get('payUrl')}\n{time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(exp))}\n")
