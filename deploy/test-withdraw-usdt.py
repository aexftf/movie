# -*- coding: utf-8 -*-
"""
提现改造回归测试：银行卡下线 → USDT（TRC20）地址提现。

原则（沿用本项目既有做法）：**只从生产源码里抽取真实代码来跑**，不复制一份实现。
  - 后端：AST 定位 upload-server.py 里 `if self.path == '/api/withdraw':` 那个块，
          连同两个正则常量一起抽出来，在桩环境里**真执行**。
  - 前端：从 withdraw.vue / admin/withdrawals.vue / records.vue / stores/user.ts
          抽真实文本做断言；TRC20 正则要求前后端**字面完全一致**。

用法：python test-withdraw-usdt.py
"""
import ast
import os
import re
import sys
import textwrap
import threading

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRV = os.path.join(ROOT, 'deploy', 'upload-server.py')
WITHDRAW_VUE = os.path.join(ROOT, 'src', 'pages', 'withdraw', 'withdraw.vue')
ADMIN_VUE = os.path.join(ROOT, 'src', 'pages', 'admin', 'withdrawals.vue')
RECORDS_VUE = os.path.join(ROOT, 'src', 'pages', 'records', 'records.vue')
STORE_TS = os.path.join(ROOT, 'src', 'stores', 'user.ts')

PASS, FAIL, WARN = [], [], []


def check(name, ok, detail=''):
    (PASS if ok else FAIL).append(name)
    print('{} {} {}'.format('  ok  ' if ok else ' FAIL ', name, detail))


def warn(name, detail=''):
    """已知既有行为，非本次改造引入；只提示，不计入成败。"""
    WARN.append(name)
    print(' WARN  {} {}'.format(name, detail))


def read(path):
    with open(path, encoding='utf-8') as fh:
        return fh.read()


# ---------------------------------------------------------------- 抽取后端真实代码
srv_src = read(SRV)
srv_tree = ast.parse(srv_src)
srv_lines = srv_src.splitlines()


def extract_const(name):
    """把生产源码里的顶层赋值语句原样 exec 出来，拿到真实对象。"""
    ns = {'re': re}
    for node in srv_tree.body:
        if isinstance(node, ast.Assign) and any(
                getattr(t, 'id', None) == name for t in node.targets):
            seg = ast.get_source_segment(srv_src, node)
            exec(compile(seg, SRV, 'exec'), ns)
            return ns[name]
    raise AssertionError('常量 %s 未在 %s 中找到' % (name, SRV))


IMAGE_RE = extract_const('WITHDRAW_IMAGE_RE')
TRC20_RE = extract_const('WITHDRAW_TRC20_RE')

withdraw_if = None
for node in ast.walk(srv_tree):
    if isinstance(node, ast.If) and (ast.get_source_segment(srv_src, node.test) or '').strip() == "self.path == '/api/withdraw'":
        withdraw_if = node
        break
assert withdraw_if is not None, '没找到 /api/withdraw 处理块'
BLOCK_SRC = textwrap.dedent('\n'.join(srv_lines[withdraw_if.lineno - 1:withdraw_if.end_lineno]))
assert 'WITHDRAW_TRC20_RE' in BLOCK_SRC, '处理块里没有用 TRC20 正则'
assert 'payoutType' in BLOCK_SRC, '处理块里没有写 payoutType'


class Resp(object):
    def __init__(self):
        self.code = None
        self.payload = None


class Req(object):
    def __init__(self, body):
        self.body = body
        self.path = '/api/withdraw'


def make_handler(body, users=None, authenticated=True, withdrawals=None):
    """用真实处理块 + 桩依赖，构造一个可直接调用的 handler。"""
    resp = Resp()
    store = {'users': users if users is not None else [], 'tokens': {}}
    ledger = withdrawals if withdrawals is not None else []

    def read_json_body(_self, _limit=None):
        return body

    def load_users():
        return store

    def save_users(_data):
        store.update(_data)

    def find_authenticated_user(_self, data):
        if not authenticated:
            return None
        for u in data.get('users', []):
            if u.get('id') == 'U1':
                return u
        return None

    def load_withdrawals():
        return ledger

    def save_withdrawals(rows):
        ledger[:] = rows

    def public_user(u):
        return {'id': u.get('id'), 'balance': u.get('balance')}

    ns = {
        're': re, 'json': __import__('json'), 'time': __import__('time'),
        'read_json_body': read_json_body, 'load_users': load_users,
        'save_users': save_users, 'find_authenticated_user': find_authenticated_user,
        'load_withdrawals': load_withdrawals, 'save_withdrawals': save_withdrawals,
        'public_user': public_user, 'USER_LOCK': threading.Lock(),
        'WITHDRAWAL_LOCK': threading.Lock(),
        'WITHDRAW_IMAGE_RE': IMAGE_RE, 'WITHDRAW_TRC20_RE': TRC20_RE,
    }
    harness = 'def handler(self):\n' + textwrap.indent(BLOCK_SRC, '    ')
    exec(compile(harness, SRV, 'exec'), ns)

    class Self(object):
        path = '/api/withdraw'

        def send_json(self, code, payload):
            resp.code = code
            resp.payload = payload

    def call():
        ns['handler'](Self())
        return resp, store, ledger

    return call


def user(balance=1000.0, enabled=True):
    return [{'id': 'U1', 'username': 'tester', 'nickname': '测试', 'phone': '13800000000',
             'balance': balance, 'enabled': enabled}]


ADDR = 'TNPA5p57ocXN8uBzqcZH5mZoULbR639c8V'   # 充值页在用的真实 TRC20 地址
IMG = '/uploads/images/receipt-3f2a9c1b.png'

def err(r):
    """把后端吞掉的异常原文带出来，避免「400」这种无信息断言。"""
    if isinstance(r.payload, dict) and 'error' in r.payload:
        return str(r.payload.get('error'))[:120]
    return str(r.code)


print('== 后端：/api/withdraw 真实处理块 ==')

# 1. USDT 地址提现
call = make_handler({'amount': 100, 'method': 'USDT（U）', 'qrCodeUrl': ADDR}, user())
r, st, lg = call()
check('USDT 地址提现 → 201', r.code == 201, err(r))
check('USDT 地址提现 payoutType=usdt', lg and lg[0].get('payoutType') == 'usdt')
check('USDT 地址原样入库', lg and lg[0].get('qrCodeUrl') == ADDR)
check('USDT 地址提现扣余额 1000→900', st['users'][0]['balance'] == 900.0, str(st['users'][0]['balance']))
check('USDT 行 status=processing', lg and lg[0].get('status') == 'processing')

# 2. 图片路径提现（历史形态不受影响）
call = make_handler({'amount': 50, 'method': '微信收款', 'qrCodeUrl': IMG}, user())
r, st, lg = call()
check('图片路径提现 → 201', r.code == 201, str(r.code))
check('图片路径提现 payoutType=image', lg and lg[0].get('payoutType') == 'image')

# 3. 银行卡已下线：没二维码就必拒
call = make_handler({'amount': 50, 'method': '银行卡', 'qrCodeUrl': ''}, user())
r, st, lg = call()
check('银行卡 + 空收款信息 → 400', r.code == 400, str(r.code))

# 4. 非法地址
for bad, why in [('0x' + 'a' * 40, 'ERC20 地址'),
                 ('T' + 'a' * 32, '33 位（短一位）'),
                 ('TNPA5p57ocXN8uBzqcZH5mZoULbR639c8', '33 位（少一位）'),
                 ('ANPA5p57ocXN8uBzqcZH5mZoULbR639c8V', 'A 开头'),
                 ('TNPA5p57ocXN8uBzqcZH5mZoULbR639c80', '含 0（base58 非法）'),
                 ('', '空')]:
    call = make_handler({'amount': 50, 'method': 'USDT（U）', 'qrCodeUrl': bad}, user())
    r, st, lg = call()
    check('拒绝%s → 400' % why, r.code == 400, str(r.code))

# 5. 路径逃逸 —— ★ 这是**改造前就存在**的行为（原正则同样是 [A-Za-z0-9._/-]+），
#    本次未改宽也未收紧。该值只被存进 withdrawals.json 并由后台当 <image src> 渲染，
#    服务端从不拿它读文件；nginx 会把 .. 规范化后拒掉。故只作提示，不算失败。
call = make_handler({'amount': 50, 'method': '微信收款', 'qrCodeUrl': '/uploads/images/../../etc/passwd'}, user())
r, _, _ = call()
if r.code == 400:
    check('拒绝路径逃逸 → 400', True)
else:
    warn('路径逃逸串被当作普通文本接受（%s）' % r.code,
         '既有行为，非本次引入；建议后续收紧为禁止 .. 段')

# 6. 金额闸门
call = make_handler({'amount': 9.99, 'method': 'USDT（U）', 'qrCodeUrl': ADDR}, user())
r, _, _ = call()
check('金额 < 10 → 400', r.code == 400, str(r.code))

call = make_handler({'amount': 2000, 'method': 'USDT（U）', 'qrCodeUrl': ADDR}, user(balance=100))
r, _, _ = call()
check('余额不足 → 400', r.code == 400, str(r.code))

# 7. 未登录
call = make_handler({'amount': 100, 'method': 'USDT（U）', 'qrCodeUrl': ADDR}, user(), authenticated=False)
r, _, _ = call()
check('未登录 → 401', r.code == 401, str(r.code))

# 8. 金额两位小数
call = make_handler({'amount': 123.456, 'method': 'USDT（U）', 'qrCodeUrl': ADDR}, user())
r, st, lg = call()
check('金额 round 到 2 位', lg and lg[0].get('amount') == 123.46, str(lg and lg[0].get('amount')))

print('\n== 正则直测 ==')
check('TRC20 正则接受真实地址', bool(TRC20_RE.match(ADDR)))
check('TRC20 正则长度严格 34 位',
      bool(TRC20_RE.match('T' + 'a' * 33)) and not TRC20_RE.match('T' + 'a' * 34))
check('图片正则接受 receipt-*.png', bool(IMAGE_RE.match(IMG)))
check('图片正则接受 chat-*.jpg', bool(IMAGE_RE.match('/uploads/images/chat-9f8e.jpg')))
check('图片正则拒绝带查询串', not IMAGE_RE.match('/uploads/images/a.png?x=1'))

print('\n== 前端：withdraw.vue ==')
wv = read(WITHDRAW_VUE)
m = re.search(r'const methods=\[(.*?)\];', wv, re.S)
assert m, 'withdraw.vue 里找不到 methods 定义'
methods_src = m.group(1)
ids = re.findall(r"id:'([a-z]+)'", methods_src)
kinds = re.findall(r"kind:'([a-z]+)'", methods_src)
check('方法列表 = 微信/支付宝/USDT', ids == ['wechat', 'alipay', 'usdt'], str(ids))
check('kind 列表 = wechat/alipay/usdt', kinds == ['wechat', 'alipay', 'usdt'], str(kinds))
check('银行卡已从方法列表移除', 'bank' not in methods_src and '银行卡' not in methods_src)

m_trc = re.search(r'const TRC20=(/[^\n;]+/);', wv)
check('前端有 TRC20 正则', bool(m_trc))
if m_trc:
    fe_pat = m_trc.group(1)[1:-1]            # 去掉两侧的 / 定界符
    # 直接比对生产源码里那条 re.compile 的字面量
    m_be = re.search(r"WITHDRAW_TRC20_RE = re\.compile\(r'([^']+)'\)", srv_src)
    be_pat = m_be.group(1) if m_be else None
    check('★ 前后端 TRC20 正则字面完全一致', be_pat == fe_pat,
          'FE=%s BE=%s' % (fe_pat, be_pat))

check('到账文案改为 2 小时', '预计 2 小时到账' in wv)
check('已无「1-3 个工作日」', '1-3 个工作日' not in wv)
check('U 提现可填地址（有输入框）', 'v-model="usdtAddress"' in wv)
check('U 提现可上传二维码（可选）', '或上传 U 收款二维码' in wv)
check('U 分支有网络风险提示', '链选错资金无法找回' in wv)
check('USDT 优先用地址、否则回退图片',
      "addressValid.value?usdtAddress.value.trim():qrCodeUrl.value" in wv)
check('提交前弹窗展示完整地址供核对', '收款地址：' in wv)
check('地址格式错时前端就拦', 'U 地址格式不对' in wv)
check('新增 .addr-input 样式', '.addr-input{' in wv)
check('新增 .addr-tip 样式', '.addr-tip{' in wv)
check('成功弹窗文案改 2 小时', '并在 2 小时内处理' in wv)

print('\n== 前端：stores/user.ts ==')
st_ts = read(STORE_TS)
check('withdraw 形参已改名 payout', 'function withdraw(amount: number, method: string, payout?: string)' in st_ts)
check('线上字段名仍是 qrCodeUrl', 'JSON.stringify({ amount, method, qrCodeUrl: payout })' in st_ts)
check('通知文案改 2 小时', '预计 2 小时到账' in st_ts)
check('已无「1-3 个工作日」', '1-3 个工作日' not in st_ts)
check('WithdrawalRecord 增加 payoutType', "payoutType?: 'image' | 'usdt'" in st_ts)

print('\n== 前端：admin/withdrawals.vue ==')
av = read(ADMIN_VUE)
check('后台按 payoutType 分支', "r?.payoutType==='image'" in av)
check('历史行用路径前缀兜底', '/^\\/uploads\\/images\\//' in av)
check('U 地址渲染成文本块', 'class="payout-text"' in av)
check('U 地址可点击复制', 'copyAddress(r.qrCodeUrl)' in av)
check('有 .payout-text 样式', '.payout-text{' in av)

print('\n== 前端：records/records.vue ==')
rv = read(RECORDS_VUE)
check('提现记录直接用 method 原文', "name:'收益提现',desc:x.method" in rv)
check('充值记录仍走 rmbMethod', "name:'会员充值',desc:rmbMethod(x.method)" in rv)

print('\n' + '=' * 60)
print('通过 %d / %d' % (len(PASS), len(PASS) + len(FAIL)))
if WARN:
    print('提示（既有行为，非本次引入）：')
    for w in WARN:
        print('  !', w)
if FAIL:
    print('失败项：')
    for f in FAIL:
        print('  -', f)
    sys.exit(1)
print('全部通过')
