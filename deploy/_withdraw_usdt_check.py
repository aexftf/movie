# -*- coding: utf-8 -*-
"""上线核验：抽**服务器上**的 upload-server.py 真实源码，验证 USDT 提现改造已生效。

在服务器上以 www-data 身份运行，只读，不写任何数据。
"""
import ast
import os
import re
import textwrap
import threading

# 服务器上就是 /var/lib/shortmax/upload-server.py；本地自测可用 SM_SRV 覆盖。
SRV = os.environ.get('SM_SRV', '/var/lib/shortmax/upload-server.py')
src = open(SRV, encoding='utf-8').read()
tree = ast.parse(src)
lines = src.splitlines()

ok = []
bad = []


def check(name, cond, extra=''):
    (ok if cond else bad).append(name)
    print('    %s %s %s' % ('✓' if cond else '✗', name, extra))


def const(name):
    ns = {'re': re}
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, 'id', None) == name for t in node.targets):
            exec(compile(ast.get_source_segment(src, node), SRV, 'exec'), ns)
            return ns[name]
    return None


IMAGE_RE = const('WITHDRAW_IMAGE_RE')
TRC20_RE = const('WITHDRAW_TRC20_RE')
check('WITHDRAW_IMAGE_RE 已定义', IMAGE_RE is not None)
check('WITHDRAW_TRC20_RE 已定义', TRC20_RE is not None)

block = None
for node in ast.walk(tree):
    if isinstance(node, ast.If) and (ast.get_source_segment(src, node.test) or '').strip() == "self.path == '/api/withdraw'":
        block = node
        break
check('找到 /api/withdraw 处理块', block is not None)
if block is None:
    raise SystemExit(1)

BLOCK = textwrap.dedent('\n'.join(lines[block.lineno - 1:block.end_lineno]))
check('处理块已改用两个正则', 'WITHDRAW_IMAGE_RE' in BLOCK and 'WITHDRAW_TRC20_RE' in BLOCK)
check('处理块已写 payoutType', "'payoutType': 'image' if is_image else 'usdt'" in BLOCK)
check('旧的单条图片正则已移除', "re.match(r'^/uploads/images/[A-Za-z0-9._/-]+$', qr)" not in BLOCK)


def run(body, authenticated=True, balance=1000.0):
    resp = {}
    store = {'users': [{'id': 'U1', 'balance': balance, 'enabled': True}], 'tokens': {}}
    ledger = []
    ns = {
        're': re, 'json': __import__('json'), 'time': __import__('time'),
        'read_json_body': lambda s, l=None: body,
        'load_users': lambda: store,
        'save_users': lambda d: store.update(d),
        'find_authenticated_user': lambda s, d: (d['users'][0] if authenticated else None),
        'load_withdrawals': lambda: ledger,
        'save_withdrawals': lambda r: ledger.__setitem__(slice(None), r),
        'public_user': lambda u: {'id': u.get('id')},
        'USER_LOCK': threading.Lock(), 'WITHDRAWAL_LOCK': threading.Lock(),
        'WITHDRAW_IMAGE_RE': IMAGE_RE, 'WITHDRAW_TRC20_RE': TRC20_RE,
    }
    exec(compile('def handler(self):\n' + textwrap.indent(BLOCK, '    '), SRV, 'exec'), ns)

    class S:
        path = '/api/withdraw'

        def send_json(self, code, payload):
            resp['code'] = code
            resp['payload'] = payload

    ns['handler'](S())
    return resp, store, ledger


ADDR = 'TNPA5p57ocXN8uBzqcZH5mZoULbR639c8V'
r, st, lg = run({'amount': 100, 'method': 'USDT（U）', 'qrCodeUrl': ADDR})
check('USDT 地址提现 → 201', r['code'] == 201, r['code'])
check('payoutType=usdt 已落库', lg and lg[0].get('payoutType') == 'usdt')
check('扣余额正确 1000→900', st['users'][0]['balance'] == 900.0, st['users'][0]['balance'])

r, _, lg = run({'amount': 50, 'method': '微信收款', 'qrCodeUrl': '/uploads/images/receipt-a1.png'})
check('图片路径提现 → 201', r['code'] == 201, r['code'])
check('payoutType=image 已落库', lg and lg[0].get('payoutType') == 'image')

r, _, _ = run({'amount': 50, 'method': '银行卡', 'qrCodeUrl': ''})
check('空收款信息 → 400', r['code'] == 400, r['code'])

for bad_addr, why in [('0x' + 'a' * 40, 'ERC20'), ('T' + 'a' * 32, '33位'), ('ANPA5p57ocXN8uBzqcZH5mZoULbR639c8V', 'A开头')]:
    r, _, _ = run({'amount': 50, 'method': 'USDT（U）', 'qrCodeUrl': bad_addr})
    check('拒绝%s地址 → 400' % why, r['code'] == 400, r['code'])

r, _, _ = run({'amount': 9, 'method': 'USDT（U）', 'qrCodeUrl': ADDR})
check('金额<10 → 400', r['code'] == 400, r['code'])

r, _, _ = run({'amount': 100, 'method': 'USDT（U）', 'qrCodeUrl': ADDR}, authenticated=False)
check('未登录 → 401', r['code'] == 401, r['code'])

check('TRC20 正则接受真实地址', bool(TRC20_RE.match(ADDR)))

print()
print('    上线核验：通过 %d 项，失败 %d 项' % (len(ok), len(bad)))
if bad:
    for b in bad:
        print('      - ' + b)
    raise SystemExit(1)
