"""上线后核验：从**服务器上真实的源码**里抽出函数与常量来跑，不是复制逻辑。

只读，不写任何文件、不改任何数据。
"""
import ast
import pathlib
import sys
import time

# 默认跑服务器上的真实源码；传两个参数可指向本地文件做预演。
_DEFAULT = '/var/lib/shortmax'
SERVER = sys.argv[1] if len(sys.argv) > 1 else _DEFAULT + '/upload-server.py'
GATEWAY = sys.argv[2] if len(sys.argv) > 2 else _DEFAULT + '/payment_gateway.py'

PASS, FAIL = [], []


def check(name, cond, detail=''):
    (PASS if cond else FAIL).append(name)
    print('      %s %s%s' % ('✓' if cond else '✗', name, ('  -> ' + str(detail)) if detail else ''))


def extract(path, funcs, consts):
    tree = ast.parse(open(path, encoding='utf-8').read())
    picked = []
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name) and t.id in consts:
                    picked.append(node)
        elif isinstance(node, ast.FunctionDef) and node.name in funcs:
            picked.append(node)
    ns = {'time': time}
    exec(compile(ast.Module(body=picked, type_ignores=[]), '<extracted>', 'exec'), ns)
    missing = (set(funcs) | set(consts)) - set(ns)
    if missing:
        raise SystemExit('抽取失败，源码结构变了: %s' % sorted(missing))
    return ns


S = extract(SERVER,
            {'settle_daily_referral_rewards', 'calculate_watch_earning'},
            {'DAILY_REFERRAL_REWARDS', 'DAILY_WATCH_CAPS', 'REFERRAL_EXCLUDED_INVITER_LEVELS',
             'WATCH_REWARD_MAX_PER_SETTLEMENT', 'WATCH_REWARD_PER_SETTLEMENT'})
G = extract(GATEWAY, set(), {'PRICES', 'NAMES', 'RANK', 'GATEWAY_AMOUNT_UNAVAILABLE'})

settle = S['settle_daily_referral_rewards']
watch = S['calculate_watch_earning']
RATES = S['DAILY_REFERRAL_REWARDS']

print('      [补贴档位]', RATES)
check('supreme = 300', RATES.get('supreme') == 300)
check('原档位未变 (20/40/100)', (RATES.get('gold'), RATES.get('diamond'), RATES.get('honor')) == (20, 40, 100))


def u(uid, level, **kw):
    row = {'id': uid, 'memberLevel': level, 'balance': 0.0, 'totalEarnings': 0.0,
           'referralEarnings': 0.0, 'enabled': True}
    row.update(kw)
    return row


def bal(d, uid):
    return next(x for x in d['users'] if x['id'] == uid)['balance']


# 拉到一个至尊下级 → 上一级 +300
d = {'users': [u('A', 'gold'), u('B', 'supreme', inviterId='A')]}
settle(d, '2026-10-15')
check('★ 拉到一个至尊下级 → 上一级当天 +300', bal(d, 'A') == 300.0, bal(d, 'A'))

# 两个至尊 = 600
d = {'users': [u('A', 'gold'), u('B', 'supreme', inviterId='A'), u('C', 'supreme', inviterId='A')]}
settle(d, '2026-10-15')
check('★ 两个至尊下级 → +600（可叠加）', bal(d, 'A') == 600.0, bal(d, 'A'))

# 至尊 + 荣耀 = 400
d = {'users': [u('A', 'gold'), u('B', 'supreme', inviterId='A'), u('C', 'honor', inviterId='A')]}
settle(d, '2026-10-15')
check('至尊 + 荣耀 → 300+100 = 400', bal(d, 'A') == 400.0, bal(d, 'A'))

# 到期停发
d = {'users': [u('A', 'gold'), u('B', 'supreme', inviterId='A', memberExpire='2026-10-14')]}
settle(d, '2026-10-15')
check('至尊下级昨天到期 → 停发', bal(d, 'A') == 0.0, bal(d, 'A'))

# 幂等
d = {'users': [u('A', 'gold'), u('B', 'supreme', inviterId='A')]}
settle(d, '2026-10-15')
settle(d, '2026-10-15')
check('同一天只发一次（幂等）', bal(d, 'A') == 300.0, bal(d, 'A'))


def wu(level, today=0.0):
    return {'memberLevel': level, 'todayEarnings': today, 'watchEarnings': 0.0,
            'totalEarnings': 0.0, 'referralEarnings': 0.0}


print('      [观看上限]', S['DAILY_WATCH_CAPS'].get('supreme'), '/ 单次上限',
      S['WATCH_REWARD_MAX_PER_SETTLEMENT'].get('supreme'))
check('★ 至尊请求 15 → 放行 15', watch(wu('supreme'), 15)[0] == 15, watch(wu('supreme'), 15)[0])
check('至尊请求 100 → 砍到 15', watch(wu('supreme'), 100)[0] == 15)
check('至尊已赚 1495 → 只剩 5', watch(wu('supreme', 1495), 15)[0] == 5)
check('至尊日上限 1500 已满 → 归零', watch(wu('supreme', 1500), 15)[0] == 0)
check('荣耀仍为 5（未带坏）', watch(wu('honor'), 100)[0] == 5)
check('黄金仍为 1（未带坏）', watch(wu('gold'), 100)[0] == 1)

print('      [支付网关]', G['PRICES'].get('supreme'), G['NAMES'].get('supreme'))
check('PRICES 至尊 = 4500000 分', G['PRICES'].get('supreme') == 4500000)
check('NAMES 至尊 = 至尊会员', G['NAMES'].get('supreme') == '至尊会员')
check('RANK 至尊 > 荣耀', G['RANK'].get('supreme', -1) > G['RANK'].get('honor', -1))
check('610 已归入明确拒绝', '610' in G['GATEWAY_AMOUNT_UNAVAILABLE'])
check('原档位金额未变', (G['PRICES'].get('experience'), G['PRICES'].get('gold'),
                    G['PRICES'].get('diamond'), G['PRICES'].get('honor')) ==
      (30000, 300000, 600000, 1500000))

print()
print('      上线核验：通过 %d 项，失败 %d 项' % (len(PASS), len(FAIL)))
if FAIL:
    for n in FAIL:
        print('        - ' + n)
raise SystemExit(1 if FAIL else 0)
