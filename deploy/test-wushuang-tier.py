#!/usr/bin/env python3
"""无双会员（¥90000）回归测试。

不依赖服务器、不写任何文件。做法是用 AST 从 upload-server.py / payment_gateway.py 里
**抽取真实的函数与常量**来执行，而不是复制一份逻辑 —— 这样测的是真代码。
前端那一侧则直接读 src/utils/constants.ts 的源码文本，核对「展示数字」与「结算数字」一致。

用法（必须用 Python 3.12，生产代码依赖 cgi）：
  C:/Users/Administrator/AppData/Local/Programs/Python/Python312/python.exe \
    deploy/test-wushuang-tier.py
"""
import ast
import pathlib
import re
import time

HERE = pathlib.Path(__file__).parent
ROOT = HERE.parent
SERVER = HERE / 'upload-server.py'
GATEWAY = HERE / 'payment_gateway.py'
CONSTANTS = ROOT / 'src' / 'utils' / 'constants.ts'

PASS, FAIL = [], []


def check(name, cond, detail=''):
    (PASS if cond else FAIL).append(name)
    print('    %s %s%s' % ('✓' if cond else '✗', name, ('  -> ' + str(detail)) if detail else ''))


def extract(path, funcs, consts, extra_ns=None):
    tree = ast.parse(path.read_text(encoding='utf-8'))
    picked = []
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name) and t.id in consts:
                    picked.append(node)
        elif isinstance(node, ast.FunctionDef) and node.name in funcs:
            picked.append(node)
    ns = dict(extra_ns or {})
    ns.setdefault('time', time)
    exec(compile(ast.Module(body=picked, type_ignores=[]), '<extracted>', 'exec'), ns)
    missing = (set(funcs) | set(consts)) - set(ns)
    if missing:
        raise SystemExit('%s 抽取失败，源码结构变了: %s' % (path.name, sorted(missing)))
    return ns


# ---------------- 抽取真实代码 ----------------
S = extract(SERVER,
            {'settle_daily_referral_rewards', 'calculate_watch_earning'},
            {'DAILY_REFERRAL_REWARDS', 'REFERRAL_EXCLUDED_INVITER_LEVELS', 'DAILY_WATCH_CAPS',
             'WATCH_REWARD_MAX_PER_SETTLEMENT', 'WATCH_REWARD_PER_SETTLEMENT'})
G = extract(GATEWAY, set(), {'PRICES', 'NAMES', 'RANK', 'GATEWAY_AMOUNT_UNAVAILABLE'})

settle = S['settle_daily_referral_rewards']
watch_earning = S['calculate_watch_earning']
RATES = S['DAILY_REFERRAL_REWARDS']
EXCLUDED = S['REFERRAL_EXCLUDED_INVITER_LEVELS']
CAPS = S['DAILY_WATCH_CAPS']
MAXSET = S['WATCH_REWARD_MAX_PER_SETTLEMENT']


# ---------------- 构造数据 ----------------
def u(uid, level, **kw):
    row = {'id': uid, 'memberLevel': level, 'balance': 0.0, 'totalEarnings': 0.0,
           'referralEarnings': 0.0, 'enabled': True}
    row.update(kw)
    return row


def build(*users):
    return {'users': list(users)}


def find(d, uid):
    return next(x for x in d['users'] if x['id'] == uid)


TODAY = '2026-10-16'
YESTERDAY = '2026-10-15'


def watch_user(level, today=0.0, watch=0.0):
    return {'memberLevel': level, 'todayEarnings': today, 'watchEarnings': watch,
            'totalEarnings': watch, 'referralEarnings': 0.0}


# ---------------- 前端源码里的展示数字 ----------------
TS = CONSTANTS.read_text(encoding='utf-8')


def ts_level(key):
    """从 constants.ts 里取出某一档的 {name, multiplier, price, dailyCap}。"""
    m = re.search(r'\b%s:\s*\{([^}]*)\}' % re.escape(key), TS)
    if not m:
        raise SystemExit('constants.ts 里找不到档位 %r' % key)
    body = m.group(1)
    out = {}
    for field in ('name', 'multiplier', 'price', 'dailyCap'):
        mm = re.search(r"%s:\s*'([^']*)'" % field, body) or re.search(r'%s:\s*([\d.]+)' % field, body)
        if not mm:
            raise SystemExit('档位 %r 缺字段 %s' % (key, field))
        out[field] = mm.group(1)
    return out


print('\n  【一】补贴档位表')
check("DAILY_REFERRAL_REWARDS['wushuang'] == 600", RATES.get('wushuang') == 600, RATES)
check('原有档位未被改动 (gold20/diamond40/honor100/supreme300)',
      (RATES.get('gold'), RATES.get('diamond'), RATES.get('honor'), RATES.get('supreme'))
      == (20, 40, 100, 300), RATES)
check('体验版与普通档位仍不在表内（不产生补贴）',
      'experience' not in RATES and 'none' not in RATES, sorted(RATES))

print('\n  【二】拉到一个无双下级 → 上一级每天多 600')
d = build(u('A', 'gold'), u('B', 'wushuang', inviterId='A'))
settle(d, TODAY)
check('★ 邀请人当天 +600', find(d, 'A')['balance'] == 600.0, find(d, 'A')['balance'])
check('  同时计入累计收益', find(d, 'A')['totalEarnings'] == 600.0, find(d, 'A')['totalEarnings'])
check('  同时计入邀请收益', find(d, 'A')['referralEarnings'] == 600.0, find(d, 'A')['referralEarnings'])

print('\n  【三】可叠加：无双 + 至尊 = 900')
d = build(u('A', 'gold'), u('B', 'wushuang', inviterId='A'), u('C', 'supreme', inviterId='A'))
settle(d, TODAY)
check('★ 600 + 300 = 900', find(d, 'A')['balance'] == 900.0, find(d, 'A')['balance'])

print('\n  【四】两个无双下级 = 1200')
d = build(u('A', 'gold'), u('B', 'wushuang', inviterId='A'), u('C', 'wushuang', inviterId='A'))
settle(d, TODAY)
check('★ 600 × 2 = 1200', find(d, 'A')['balance'] == 1200.0, find(d, 'A')['balance'])

print('\n  【五】停发规则')
d = build(u('A', 'gold'), u('B', 'wushuang', inviterId='A', memberExpire=YESTERDAY))
settle(d, TODAY)
check('下级昨天到期 → 今天停发', find(d, 'A')['balance'] == 0.0, find(d, 'A')['balance'])
d = build(u('A', 'gold'), u('B', 'wushuang', inviterId='A', memberExpire=TODAY))
settle(d, TODAY)
check('到期日当天仍发 600', find(d, 'A')['balance'] == 600.0, find(d, 'A')['balance'])
d = build(u('A', 'gold'), u('B', 'wushuang', inviterId='A', memberExpire=''))
settle(d, TODAY)
check('到期日为空 → 视为长期有效，照发', find(d, 'A')['balance'] == 600.0, find(d, 'A')['balance'])

print('\n  【六】邀请人自身资格')
d = build(u('A', 'experience'), u('B', 'wushuang', inviterId='A'))
settle(d, TODAY)
check('邀请人是体验版 → 不发（沿用原规则）', find(d, 'A')['balance'] == 0.0, find(d, 'A')['balance'])
check('★ 无双不在「邀请人排除档位」里（无双可以拿补贴）', 'wushuang' not in EXCLUDED, EXCLUDED)
d = build(u('A', 'wushuang'), u('B', 'wushuang', inviterId='A'))
settle(d, TODAY)
check('无双邀请无双 → 照发 600', find(d, 'A')['balance'] == 600.0, find(d, 'A')['balance'])
# 注意：源码判的是「邀请人」自己的 enabled，不是下级的。
d = build(u('A', 'gold', enabled=False), u('B', 'wushuang', inviterId='A'))
settle(d, TODAY)
check('邀请人被禁用 → 不发', find(d, 'A')['balance'] == 0.0, find(d, 'A')['balance'])

print('\n  【七】幂等（同一天只发一次）')
d = build(u('A', 'gold'), u('B', 'wushuang', inviterId='A'))
settle(d, TODAY)
again = settle(d, TODAY)
check('★ 第二次调用不再发钱', find(d, 'A')['balance'] == 600.0 and again is False,
      (find(d, 'A')['balance'], again))
settle(d, '2026-10-17')
check('次日再发一次', find(d, 'A')['balance'] == 1200.0, find(d, 'A')['balance'])

print('\n  【八】观看收益：每 10 秒 30 元 / 每日上限 3000 元')
check("WATCH_REWARD_MAX_PER_SETTLEMENT['wushuang'] == 30",
      MAXSET.get('wushuang') == 30, MAXSET)
check("DAILY_WATCH_CAPS['wushuang'] == 3000", CAPS.get('wushuang') == 3000, CAPS)
check('★ 无双请求 30 → 放行 30（不配这一项会被砍成 1）',
      watch_earning(watch_user('wushuang'), 30)[0] == 30, watch_earning(watch_user('wushuang'), 30)[0])
check('无双请求 100 → 砍到 30', watch_earning(watch_user('wushuang'), 100)[0] == 30,
      watch_earning(watch_user('wushuang'), 100)[0])
check('无双已赚 2975 → 只剩 25', watch_earning(watch_user('wushuang', today=2975), 30)[0] == 25,
      watch_earning(watch_user('wushuang', today=2975), 30)[0])
check('无双已赚 3000 → 归零', watch_earning(watch_user('wushuang', today=3000), 30)[0] == 0,
      watch_earning(watch_user('wushuang', today=3000), 30)[0])
check('30 元档位下 3000/30 = 100 次结算 ≈ 17 分钟达上限（与卡片文案一致）',
      CAPS.get('wushuang', 0) / MAXSET.get('wushuang', 1) == 100.0)
check('至尊仍是 15（没被带坏）', watch_earning(watch_user('supreme'), 100)[0] == 15,
      watch_earning(watch_user('supreme'), 100)[0])
check('荣耀仍是 5（没被带坏）', watch_earning(watch_user('honor'), 100)[0] == 5,
      watch_earning(watch_user('honor'), 100)[0])
check('黄金仍是 1（没被带坏）', watch_earning(watch_user('gold'), 100)[0] == 1,
      watch_earning(watch_user('gold'), 100)[0])
check('普通会员仍是 0.5 累计上限', watch_earning(watch_user('none'), 5)[0] == 0.5,
      watch_earning(watch_user('none'), 5)[0])

print('\n  【九】支付网关档位')
check("PRICES['wushuang'] == 9000000 分（= ¥90000）", G['PRICES'].get('wushuang') == 9000000,
      G['PRICES'].get('wushuang'))
check("NAMES['wushuang'] == '无双会员'", G['NAMES'].get('wushuang') == '无双会员',
      G['NAMES'].get('wushuang'))
check('RANK 里无双高于至尊（防降级判定正确）',
      G['RANK'].get('wushuang', -1) > G['RANK'].get('supreme', -1),
      dict(G['RANK']))
check('★ RANK 全序正确 none<experience<gold<diamond<honor<supreme<wushuang',
      [G['RANK'].get(k, -1) for k in ('none', 'experience', 'gold', 'diamond', 'honor', 'supreme', 'wushuang')]
      == list(range(7)), dict(G['RANK']))
check('原档位金额未被改动',
      (G['PRICES'].get('experience'), G['PRICES'].get('gold'), G['PRICES'].get('diamond'),
       G['PRICES'].get('honor'), G['PRICES'].get('supreme')) == (30000, 300000, 600000, 1500000, 4500000),
      G['PRICES'])
check('★ ¥90000 超出上游声明区间 ¥100~¥20000 → 只能走 U 充值 / 人工开通（已知限制）',
      G['PRICES'].get('wushuang', 0) / 100 > 20000)

print('\n  【十】服务端两处等级白名单都含 wushuang')
tree = ast.parse(SERVER.read_text(encoding='utf-8'))
whitelists = []
for node in ast.walk(tree):
    if isinstance(node, ast.Tuple) and node.elts and all(isinstance(e, ast.Constant) for e in node.elts):
        vals = [e.value for e in node.elts]
        if 'supreme' in vals:
            whitelists.append(vals)
check('★ 找到 2 处含 supreme 的白名单（/api/member 与 PATCH /api/users）',
      len(whitelists) == 2, whitelists)
for i, wl in enumerate(whitelists):
    check('  第 %d 处白名单已含 wushuang' % (i + 1), 'wushuang' in wl, wl)

print('\n  【十一】前端展示数字与后端结算数字一致')
wu = ts_level('wushuang')
check("constants.ts 无双 name = '无双会员'", wu['name'] == '无双会员', wu['name'])
check('constants.ts 无双 price = 90000', wu['price'] == '90000', wu['price'])
check('constants.ts 无双 multiplier = 30', wu['multiplier'] == '30', wu['multiplier'])
check('constants.ts 无双 dailyCap = 3000', wu['dailyCap'] == '3000', wu['dailyCap'])
# 不变式：每日补贴 = 每日收益上限 / 5（gold 100/5=20、diamond 200/5=40、honor 500/5=100、
# supreme 1500/5=300、wushuang 3000/5=600）。任一侧改错都会在这里被抓住。
for key in ('gold', 'diamond', 'honor', 'supreme', 'wushuang'):
    cap = float(ts_level(key)['dailyCap'])
    check('  %s: 展示上限 %g ÷ 5 == 结算补贴 %g' % (key, cap, RATES.get(key, -1)),
          cap / 5 == RATES.get(key))
# 前端播放页用 multiplier 作为「每 10 秒收益」，必须与后端单次上限一致
for key in ('honor', 'supreme', 'wushuang'):
    check('  %s: 展示每10秒 %s 元 == 后端单次上限 %s' % (key, ts_level(key)['multiplier'], MAXSET.get(key)),
          float(ts_level(key)['multiplier']) == float(MAXSET.get(key)))
check('★ MemberLevel 类型已含 wushuang',
      re.search(r"MemberLevel = [^\n]*'wushuang'", TS) is not None)

print('\n  【十二】前端各档位列表都已含 wushuang')
VIP = (ROOT / 'src' / 'pages' / 'vip' / 'vip.vue').read_text(encoding='utf-8')
ADMIN_USERS = (ROOT / 'src' / 'pages' / 'admin' / 'users.vue').read_text(encoding='utf-8')
INVITE = (ROOT / 'src' / 'pages' / 'invite' / 'invite.vue').read_text(encoding='utf-8')
STORE = (ROOT / 'src' / 'stores' / 'user.ts').read_text(encoding='utf-8')
check("vip.vue 卡片列表含 'wushuang' 且排在 'supreme' 之后",
      "'supreme','wushuang'" in VIP.replace(' ', ''))
check('vip.vue 规则条/FAQ 提到「无双会员充值 90000 元」', VIP.count('无双会员充值 90000 元') >= 2,
      VIP.count('无双会员充值 90000 元'))
check('vip.vue FAQ 提到「无双会员 600 元/天」', '无双会员 600 元/天' in VIP)
check("admin/users.vue 筛选含无双", "value:'wushuang' as const" in ADMIN_USERS and "label:'无双会员'" in ADMIN_USERS)
check('admin/users.vue 升级项含「升级无双会员（90000元）」', '升级无双会员（90000元）' in ADMIN_USERS)
check('admin/users.vue 规则面板含「无双 600 元」', '无双 600 元' in ADMIN_USERS)
check('admin/users.vue 无双标签样式已定义', '.member-tag.wushuang' in ADMIN_USERS)
check('invite.vue memberName 认识 wushuang', "level==='wushuang'?'无双会员'" in INVITE.replace(' ', ''))
check('invite.vue 类型含 wushuang', "'wushuang'" in INVITE)
check('invite.vue 补贴文案含「无双 600 元」', '无双 600 元' in INVITE)
check('invite.vue 活动规则含「无双会员 600 元/天」', '无双会员 600 元/天' in INVITE)
check('invite.vue 无双标签样式已定义', 'small.wushuang' in INVITE)
check('stores/user.ts 公告含「无双会员 600 元/天」', STORE.count('无双会员 600 元/天') == 2,
      STORE.count('无双会员 600 元/天'))

print()
print('  无双会员回归测试：通过 %d 项，失败 %d 项' % (len(PASS), len(FAIL)))
if FAIL:
    print('  失败项：')
    for name in FAIL:
        print('    - ' + name)
raise SystemExit(1 if FAIL else 0)
