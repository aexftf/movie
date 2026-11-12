"""上线后核验：从**服务器上真实的源码**里抽出函数与常量来跑，不是复制逻辑。

只读，不写任何文件、不改任何数据。
默认跑 /var/lib/shortmax/ 下的生产源码；传两个参数可指向本地文件做预演。
"""
import ast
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
EXCLUDED = S['REFERRAL_EXCLUDED_INVITER_LEVELS']

print('      [补贴档位]', RATES)
check('★ wushuang = 600', RATES.get('wushuang') == 600)
check('原档位未变 (20/40/100/300)',
      (RATES.get('gold'), RATES.get('diamond'), RATES.get('honor'), RATES.get('supreme'))
      == (20, 40, 100, 300))
check('无双不在「邀请人排除档位」里', 'wushuang' not in EXCLUDED)


def u(uid, level, **kw):
    row = {'id': uid, 'memberLevel': level, 'balance': 0.0, 'totalEarnings': 0.0,
           'referralEarnings': 0.0, 'enabled': True}
    row.update(kw)
    return row


def bal(d, uid):
    return next(x for x in d['users'] if x['id'] == uid)['balance']


# 拉到一个无双下级 → 上一级 +600
d = {'users': [u('A', 'gold'), u('B', 'wushuang', inviterId='A')]}
settle(d, '2026-10-16')
check('★ 拉到一个无双下级 → 上一级当天 +600', bal(d, 'A') == 600.0, bal(d, 'A'))

# 两个无双 = 1200
d = {'users': [u('A', 'gold'), u('B', 'wushuang', inviterId='A'), u('C', 'wushuang', inviterId='A')]}
settle(d, '2026-10-16')
check('★ 两个无双下级 → +1200（可叠加）', bal(d, 'A') == 1200.0, bal(d, 'A'))

# 无双 + 至尊 = 900
d = {'users': [u('A', 'gold'), u('B', 'wushuang', inviterId='A'), u('C', 'supreme', inviterId='A')]}
settle(d, '2026-10-16')
check('无双 + 至尊 → 600+300 = 900', bal(d, 'A') == 900.0, bal(d, 'A'))

# 到期停发
d = {'users': [u('A', 'gold'), u('B', 'wushuang', inviterId='A', memberExpire='2026-10-15')]}
settle(d, '2026-10-16')
check('无双下级昨天到期 → 停发', bal(d, 'A') == 0.0, bal(d, 'A'))

# 幂等
d = {'users': [u('A', 'gold'), u('B', 'wushuang', inviterId='A')]}
settle(d, '2026-10-16')
settle(d, '2026-10-16')
check('同一天只发一次（幂等）', bal(d, 'A') == 600.0, bal(d, 'A'))


def wu(level, today=0.0):
    return {'memberLevel': level, 'todayEarnings': today, 'watchEarnings': 0.0,
            'totalEarnings': 0.0, 'referralEarnings': 0.0}


print('      [观看上限]', S['DAILY_WATCH_CAPS'].get('wushuang'), '/ 单次上限',
      S['WATCH_REWARD_MAX_PER_SETTLEMENT'].get('wushuang'))
check('★ 无双请求 30 → 放行 30', watch(wu('wushuang'), 30)[0] == 30, watch(wu('wushuang'), 30)[0])
check('无双请求 100 → 砍到 30', watch(wu('wushuang'), 100)[0] == 30)
check('无双已赚 2975 → 只剩 25', watch(wu('wushuang', 2975), 30)[0] == 25)
check('无双日上限 3000 已满 → 归零', watch(wu('wushuang', 3000), 30)[0] == 0)
check('至尊仍为 15（未带坏）', watch(wu('supreme'), 100)[0] == 15)
check('荣耀仍为 5（未带坏）', watch(wu('honor'), 100)[0] == 5)
check('黄金仍为 1（未带坏）', watch(wu('gold'), 100)[0] == 1)

print('      [支付网关]', G['PRICES'].get('wushuang'), G['NAMES'].get('wushuang'))
check('PRICES 无双 = 9000000 分（= ¥90000）', G['PRICES'].get('wushuang') == 9000000)
check('NAMES 无双 = 无双会员', G['NAMES'].get('wushuang') == '无双会员')
check('RANK 无双 > 至尊 > 荣耀',
      G['RANK'].get('wushuang', -1) > G['RANK'].get('supreme', -1) > G['RANK'].get('honor', -1))
check('RANK 全序正确',
      [G['RANK'].get(k, -1) for k in ('none', 'experience', 'gold', 'diamond', 'honor', 'supreme', 'wushuang')]
      == list(range(7)), dict(G['RANK']))
check('原档位金额未变', (G['PRICES'].get('experience'), G['PRICES'].get('gold'),
                   G['PRICES'].get('diamond'), G['PRICES'].get('honor'), G['PRICES'].get('supreme')) ==
      (30000, 300000, 600000, 1500000, 4500000))

# 两处等级白名单（/api/member 与 PATCH /api/users）
tree = ast.parse(open(SERVER, encoding='utf-8').read())
wls = []
for node in ast.walk(tree):
    if isinstance(node, ast.Tuple) and node.elts and all(isinstance(e, ast.Constant) for e in node.elts):
        vals = [e.value for e in node.elts]
        if 'supreme' in vals:
            wls.append(vals)
check('★ 两处等级白名单都含 wushuang', len(wls) == 2 and all('wushuang' in w for w in wls), wls)

print()
print('      上线核验：通过 %d 项，失败 %d 项' % (len(PASS), len(FAIL)))
if FAIL:
    for n in FAIL:
        print('        - ' + n)
raise SystemExit(1 if FAIL else 0)
