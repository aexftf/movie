#!/usr/bin/env python3
"""邀请每日补贴规则回归测试（2026-10-09 起：取消一次性返现，改为按下级档位每日补贴）。

不依赖服务器、不写任何文件。做法是用 AST 从 upload-server.py 里
**抽取真实的函数与常量**来执行，而不是复制一份逻辑 —— 这样测的是真代码。

用法（必须用 Python 3.12，生产代码依赖 cgi）：
  C:/Users/Administrator/AppData/Local/Programs/Python/Python312/python.exe \
    deploy/test-referral-daily.py
"""
import ast
import pathlib
import time

SOURCE = pathlib.Path(__file__).with_name('upload-server.py')
WANTED_FUNCS = {'settle_daily_referral_rewards'}
WANTED_CONSTS = {'DAILY_REFERRAL_REWARDS', 'REFERRAL_EXCLUDED_INVITER_LEVELS'}


def load_real_logic():
    """从真实源码里抽取常量与函数，不执行模块顶层代码（否则会启服务）。"""
    tree = ast.parse(SOURCE.read_text(encoding='utf-8'))
    picked = []
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name) and t.id in WANTED_CONSTS:
                    picked.append(node)
        elif isinstance(node, ast.FunctionDef) and node.name in WANTED_FUNCS:
            picked.append(node)
    ns = {'time': time}
    exec(compile(ast.Module(body=picked, type_ignores=[]), '<extracted>', 'exec'), ns)
    missing = (WANTED_FUNCS | WANTED_CONSTS) - set(ns)
    if missing:
        raise SystemExit('抽取失败，源码结构变了: %s' % sorted(missing))
    return ns['settle_daily_referral_rewards'], ns['DAILY_REFERRAL_REWARDS'], ns['REFERRAL_EXCLUDED_INVITER_LEVELS']


settle, RATES, EXCLUDED = load_real_logic()

PASS, FAIL = [], []


def check(name, cond, detail=''):
    (PASS if cond else FAIL).append(name)
    print('  %s %s%s' % ('[OK]  ' if cond else '[FAIL]', name, ('   <- ' + detail) if detail else ''))


def u(uid, level='none', **extra):
    item = {'id': uid, 'nickname': uid, 'memberLevel': level,
            'balance': 0.0, 'totalEarnings': 0.0, 'enabled': True}
    item.update(extra)
    return item


def build(*users):
    return {'users': list(users)}


def find(data, uid):
    return next(x for x in data['users'] if x['id'] == uid)


D1, D2 = '2026-10-10', '2026-10-11'


print('\n=== 1. 基础发放 ===')
d = build(u('B', 'gold', inviterId='A'), u('A', 'gold'))
check('1.1 首次调用返回 True（执行了结算）', settle(d, today=D1) is True)
check('1.2 一个黄金下级 -> 邀请人 +20', find(d, 'A')['balance'] == 20, str(find(d, 'A')['balance']))
check('1.3 totalEarnings 同步 +20', find(d, 'A')['totalEarnings'] == 20)
check('1.4 referralEarnings 同步 +20', find(d, 'A')['referralEarnings'] == 20)
check('1.5 referralSettleDay 被写入', d.get('referralSettleDay') == D1, str(d.get('referralSettleDay')))
check('1.6 下级自身余额不变', find(d, 'B')['balance'] == 0)

print('\n=== 2. 叠加（多位下级）===')
d = build(u('B1', 'gold', inviterId='A'), u('B2', 'gold', inviterId='A'), u('B3', 'gold', inviterId='A'), u('A', 'gold'))
settle(d, today=D1)
check('2.1 3 个黄金 -> +60', find(d, 'A')['balance'] == 60, str(find(d, 'A')['balance']))

d = build(u('B1', 'gold', inviterId='A'), u('B2', 'diamond', inviterId='A'), u('B3', 'honor', inviterId='A'), u('A', 'gold'))
settle(d, today=D1)
check('2.2 黄金+钻石+荣耀 -> +160 (20+40+100)', find(d, 'A')['balance'] == 160, str(find(d, 'A')['balance']))

d = build(*[u('B%d' % i, 'gold', inviterId='A') for i in range(10)], u('A', 'gold'))
settle(d, today=D1)
check('2.3 10 个黄金 -> +200（用户确认的算法）', find(d, 'A')['balance'] == 200, str(find(d, 'A')['balance']))

print('\n=== 3. 不产生补贴的档位 ===')
for level, label in (('experience', '体验版'), ('none', '普通')):
    d = build(u('B', level, inviterId='A'), u('A', 'gold'))
    settle(d, today=D1)
    check('3.x %s 下级 -> 不发' % label, find(d, 'A')['balance'] == 0, str(find(d, 'A')['balance']))

print('\n=== 4. 邀请人资格 ===')
d = build(u('B', 'gold', inviterId='A'), u('A', 'experience'))
settle(d, today=D1)
check('4.1 体验版邀请人 -> 不发', find(d, 'A')['balance'] == 0)

d = build(u('B', 'gold', inviterId='A'), u('A', 'none'))
settle(d, today=D1)
check('4.2 普通邀请人 -> 照发（不受限）', find(d, 'A')['balance'] == 20, str(find(d, 'A')['balance']))

d = build(u('B', 'gold', inviterId='A'), u('A', 'gold', enabled=False))
settle(d, today=D1)
check('4.3 邀请人被后台禁用 -> 不发', find(d, 'A')['balance'] == 0)

print('\n=== 5. 到期 / 降级停发 ===')
d = build(u('B', 'gold', inviterId='A', memberExpire='2026-10-09'), u('A', 'gold'))
settle(d, today=D1)
check('5.1 到期日已过 -> 停发', find(d, 'A')['balance'] == 0)

d = build(u('B', 'gold', inviterId='A', memberExpire=D1), u('A', 'gold'))
settle(d, today=D1)
check('5.2 到期日 = 当天 -> 仍发（边界）', find(d, 'A')['balance'] == 20, str(find(d, 'A')['balance']))

d = build(u('B', 'gold', inviterId='A', memberExpire=D2), u('A', 'gold'))
settle(d, today=D1)
check('5.3 到期日在未来 -> 发', find(d, 'A')['balance'] == 20)

d = build(u('B', 'gold', inviterId='A'), u('A', 'gold'))
settle(d, today=D1)
check('5.4 无 memberExpire 字段 -> 视为长期有效，发', find(d, 'A')['balance'] == 20)

d = build(u('B', 'gold', inviterId='A', memberExpire=''), u('A', 'gold'))
settle(d, today=D1)
check('5.5 memberExpire 为空串 -> 视为长期有效，发', find(d, 'A')['balance'] == 20)

print('\n=== 6. 幂等（同一天绝不重复发）===')
d = build(u('B', 'gold', inviterId='A'), u('A', 'gold'))
first = settle(d, today=D1)
second = settle(d, today=D1)
check('6.1 第一次返回 True', first is True)
check('6.2 第二次返回 False（已结算过）', second is False)
check('6.3 金额没有翻倍', find(d, 'A')['balance'] == 20, str(find(d, 'A')['balance']))
third = settle(d, today=D1)
check('6.4 第三次仍然 False', third is False)
check('6.5 金额仍是 20', find(d, 'A')['balance'] == 20)

print('\n=== 7. 跨天继续发 ===')
d = build(u('B', 'gold', inviterId='A'), u('A', 'gold'))
settle(d, today=D1)
settle(d, today=D2)
check('7.1 两天累计 +40', find(d, 'A')['balance'] == 40, str(find(d, 'A')['balance']))
check('7.2 settleDay 更新为第二天', d['referralSettleDay'] == D2)

print('\n=== 8. 不追回（降级后已发的保留）===')
d = build(u('B', 'gold', inviterId='A'), u('A', 'gold'))
settle(d, today=D1)
check('8.1 第一天发了 20', find(d, 'A')['balance'] == 20)
find(d, 'B')['memberLevel'] = 'none'          # 下级降级
settle(d, today=D2)
check('8.2 降级后次日起停发，金额仍是 20', find(d, 'A')['balance'] == 20, str(find(d, 'A')['balance']))
check('8.3 referralEarnings 未被回滚', find(d, 'A')['referralEarnings'] == 20)

print('\n=== 9. 无效邀请关系 ===')
d = build(u('B', 'gold'), u('A', 'gold'))
settle(d, today=D1)
check('9.1 下级没有 inviterId -> 不发', find(d, 'A')['balance'] == 0)

d = build(u('B', 'gold', inviterId='GHOST'), u('A', 'gold'))
settle(d, today=D1)
check('9.2 inviterId 指向不存在的用户 -> 不报错、不发', find(d, 'A')['balance'] == 0)

d = build(u('A', 'gold', inviterId='A'))
settle(d, today=D1)
check('9.3 自己邀请自己 -> 跳过（防自刷）', find(d, 'A')['balance'] == 0, str(find(d, 'A')['balance']))

print('\n=== 10. 多邀请人互不影响 ===')
d = build(u('B1', 'gold', inviterId='A'), u('B2', 'diamond', inviterId='C'), u('A', 'gold'), u('C', 'gold'))
settle(d, today=D1)
check('10.1 A 得 20', find(d, 'A')['balance'] == 20)
check('10.2 C 得 40', find(d, 'C')['balance'] == 40)

print('\n=== 11. 边界与健壮性 ===')
d = {'users': []}
check('11.1 空用户列表不报错', settle(d, today=D1) is True)
check('11.2 空列表也写入 settleDay', d.get('referralSettleDay') == D1)

d = build(u('B', 'gold', inviterId='A'), u('A', 'gold'))
settle(d, today=D1)
find(d, 'B')['memberLevel'] = 'honor'          # 下级升级
settle(d, today=D2)
check('11.3 下级升级后按新档位发（20 + 100 = 120）', find(d, 'A')['balance'] == 120, str(find(d, 'A')['balance']))

print('\n=== 12. 常量表 ===')
check('12.1 黄金 = 20', RATES.get('gold') == 20, str(RATES.get('gold')))
check('12.2 钻石 = 40', RATES.get('diamond') == 40, str(RATES.get('diamond')))
check('12.3 荣耀 = 100', RATES.get('honor') == 100, str(RATES.get('honor')))
check('12.4 体验版不在表内', 'experience' not in RATES)
check('12.5 普通不在表内', 'none' not in RATES)
check('12.6 邀请人排除名单 = 体验版', tuple(EXCLUDED) == ('experience',), str(EXCLUDED))

print('\n' + '=' * 60)
print('通过 %d 项，失败 %d 项' % (len(PASS), len(FAIL)))
if FAIL:
    print('失败用例：')
    for name in FAIL:
        print('  - ' + name)
    raise SystemExit(1)
print('全部通过')
