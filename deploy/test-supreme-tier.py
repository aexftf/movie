#!/usr/bin/env python3
"""至尊会员（¥45000）回归测试。

不依赖服务器、不写任何文件。做法是用 AST 从 upload-server.py / payment_gateway.py 里
**抽取真实的函数与常量**来执行，而不是复制一份逻辑 —— 这样测的是真代码。

用法（必须用 Python 3.12，生产代码依赖 cgi）：
  C:/Users/Administrator/AppData/Local/Programs/Python/Python312/python.exe \
    deploy/test-supreme-tier.py
"""
import ast
import pathlib
import time

HERE = pathlib.Path(__file__).parent
SERVER = HERE / 'upload-server.py'
GATEWAY = HERE / 'payment_gateway.py'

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


TODAY = '2026-10-15'
YESTERDAY = '2026-10-14'


def watch_user(level, today=0.0, watch=0.0):
    return {'memberLevel': level, 'todayEarnings': today, 'watchEarnings': watch,
            'totalEarnings': watch, 'referralEarnings': 0.0}


print('\n  【一】补贴档位表')
check("DAILY_REFERRAL_REWARDS['supreme'] == 300", RATES.get('supreme') == 300, RATES)
check('原有档位未被改动 (gold20/diamond40/honor100)',
      (RATES.get('gold'), RATES.get('diamond'), RATES.get('honor')) == (20, 40, 100), RATES)
check('体验版与普通档位仍不在表内（不产生补贴）',
      'experience' not in RATES and 'none' not in RATES, sorted(RATES))

print('\n  【二】拉到一个至尊下级 → 上一级每天多 300')
d = build(u('A', 'gold'), u('B', 'supreme', inviterId='A'))
settle(d, TODAY)
check('★ 邀请人当天 +300', find(d, 'A')['balance'] == 300.0, find(d, 'A')['balance'])
check('  同时计入累计收益', find(d, 'A')['totalEarnings'] == 300.0, find(d, 'A')['totalEarnings'])
check('  同时计入邀请收益', find(d, 'A')['referralEarnings'] == 300.0, find(d, 'A')['referralEarnings'])

print('\n  【三】可叠加：至尊 + 荣耀 = 400')
d = build(u('A', 'gold'), u('B', 'supreme', inviterId='A'), u('C', 'honor', inviterId='A'))
settle(d, TODAY)
check('★ 300 + 100 = 400', find(d, 'A')['balance'] == 400.0, find(d, 'A')['balance'])

print('\n  【四】两个至尊下级 = 600')
d = build(u('A', 'gold'), u('B', 'supreme', inviterId='A'), u('C', 'supreme', inviterId='A'))
settle(d, TODAY)
check('★ 300 × 2 = 600', find(d, 'A')['balance'] == 600.0, find(d, 'A')['balance'])

print('\n  【五】停发规则')
d = build(u('A', 'gold'), u('B', 'supreme', inviterId='A', memberExpire=YESTERDAY))
settle(d, TODAY)
check('下级昨天到期 → 今天停发', find(d, 'A')['balance'] == 0.0, find(d, 'A')['balance'])
d = build(u('A', 'gold'), u('B', 'supreme', inviterId='A', memberExpire=TODAY))
settle(d, TODAY)
check('到期日当天仍发 300', find(d, 'A')['balance'] == 300.0, find(d, 'A')['balance'])
d = build(u('A', 'gold'), u('B', 'supreme', inviterId='A', memberExpire=''))
settle(d, TODAY)
check('到期日为空 → 视为长期有效，照发', find(d, 'A')['balance'] == 300.0, find(d, 'A')['balance'])

print('\n  【六】邀请人自身资格')
d = build(u('A', 'experience'), u('B', 'supreme', inviterId='A'))
settle(d, TODAY)
check('邀请人是体验版 → 不发（沿用原规则）', find(d, 'A')['balance'] == 0.0, find(d, 'A')['balance'])
check('★ 至尊不在「邀请人排除档位」里（至尊可以拿补贴）', 'supreme' not in EXCLUDED, EXCLUDED)
d = build(u('A', 'supreme'), u('B', 'supreme', inviterId='A'))
settle(d, TODAY)
check('至尊邀请至尊 → 照发 300', find(d, 'A')['balance'] == 300.0, find(d, 'A')['balance'])
# 注意：源码判的是「邀请人」自己的 enabled，不是下级的。
d = build(u('A', 'gold', enabled=False), u('B', 'supreme', inviterId='A'))
settle(d, TODAY)
check('邀请人被禁用 → 不发', find(d, 'A')['balance'] == 0.0, find(d, 'A')['balance'])
# 这是沿用已久的既有行为（本次未改动），显式记录下来以免以后被当成新 bug。
d = build(u('A', 'gold'), u('B', 'supreme', inviterId='A', enabled=False))
settle(d, TODAY)
check('下级被禁用仍照发 300（既有行为，本次未改）',
      find(d, 'A')['balance'] == 300.0, find(d, 'A')['balance'])

print('\n  【七】幂等（同一天只发一次）')
d = build(u('A', 'gold'), u('B', 'supreme', inviterId='A'))
settle(d, TODAY)
again = settle(d, TODAY)
check('★ 第二次调用不再发钱', find(d, 'A')['balance'] == 300.0 and again is False,
      (find(d, 'A')['balance'], again))
settle(d, '2026-10-16')
check('次日再发一次', find(d, 'A')['balance'] == 600.0, find(d, 'A')['balance'])

print('\n  【八】观看收益：每 10 秒 15 元 / 每日上限 1500 元')
check("WATCH_REWARD_MAX_PER_SETTLEMENT['supreme'] == 15",
      S['WATCH_REWARD_MAX_PER_SETTLEMENT'].get('supreme') == 15, S['WATCH_REWARD_MAX_PER_SETTLEMENT'])
check("DAILY_WATCH_CAPS['supreme'] == 1500", CAPS.get('supreme') == 1500, CAPS)
check('★ 至尊请求 15 → 放行 15（旧代码会被砍成 1）',
      watch_earning(watch_user('supreme'), 15)[0] == 15, watch_earning(watch_user('supreme'), 15)[0])
check('至尊请求 100 → 砍到 15', watch_earning(watch_user('supreme'), 100)[0] == 15,
      watch_earning(watch_user('supreme'), 100)[0])
check('至尊已赚 1495 → 只剩 5', watch_earning(watch_user('supreme', today=1495), 15)[0] == 5,
      watch_earning(watch_user('supreme', today=1495), 15)[0])
check('至尊已赚 1500 → 归零', watch_earning(watch_user('supreme', today=1500), 15)[0] == 0,
      watch_earning(watch_user('supreme', today=1500), 15)[0])
check('荣耀仍是 5（没被带坏）', watch_earning(watch_user('honor'), 100)[0] == 5,
      watch_earning(watch_user('honor'), 100)[0])
check('黄金仍是 1（没被带坏）', watch_earning(watch_user('gold'), 100)[0] == 1,
      watch_earning(watch_user('gold'), 100)[0])
check('普通会员仍是 0.5 累计上限', watch_earning(watch_user('none'), 5)[0] == 0.5,
      watch_earning(watch_user('none'), 5)[0])

print('\n  【九】支付网关档位')
check("PRICES['supreme'] == 4500000 分（= ¥45000）", G['PRICES'].get('supreme') == 4500000,
      G['PRICES'].get('supreme'))
check("NAMES['supreme'] == '至尊会员'", G['NAMES'].get('supreme') == '至尊会员', G['NAMES'].get('supreme'))
check('RANK 里至尊高于荣耀（防降级判定正确）',
      G['RANK'].get('supreme', -1) > G['RANK'].get('honor', -1),
      {k: v for k, v in G['RANK'].items()})
check("★ 610 已归入「金额不可用」明确拒绝（否则会误报成「请稍后查询」）",
      '610' in G['GATEWAY_AMOUNT_UNAVAILABLE'] and '608' in G['GATEWAY_AMOUNT_UNAVAILABLE'],
      G['GATEWAY_AMOUNT_UNAVAILABLE'])
check('原档位金额未被改动',
      (G['PRICES'].get('experience'), G['PRICES'].get('gold'), G['PRICES'].get('diamond'),
       G['PRICES'].get('honor')) == (30000, 300000, 600000, 1500000), G['PRICES'])

print()
print('  至尊会员回归测试：通过 %d 项，失败 %d 项' % (len(PASS), len(FAIL)))
if FAIL:
    print('  失败项：')
    for name in FAIL:
        print('    - ' + name)
raise SystemExit(1 if FAIL else 0)
