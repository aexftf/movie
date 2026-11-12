#!/usr/bin/env python3
"""只读模拟：在内存副本上跑一次结算，预览「上线后每天会发多少钱」。

★ 全程只操作 copy.deepcopy 出来的副本，绝不写盘、绝不碰真实数据。
"""
import ast
import copy
import json
import time

BASE = '/var/lib/shortmax'
WANTED_CONSTS = ('DAILY_REFERRAL_REWARDS', 'REFERRAL_EXCLUDED_INVITER_LEVELS')

src = open(BASE + '/upload-server.py', encoding='utf-8').read()
tree = ast.parse(src)
picked = []
for node in tree.body:
    if isinstance(node, ast.Assign):
        for t in node.targets:
            if isinstance(t, ast.Name) and t.id in WANTED_CONSTS:
                picked.append(node)
    elif isinstance(node, ast.FunctionDef) and node.name == 'settle_daily_referral_rewards':
        picked.append(node)
ns = {'time': time}
exec(compile(ast.Module(body=picked, type_ignores=[]), '<x>', 'exec'), ns)
settle = ns['settle_daily_referral_rewards']
table = ns['DAILY_REFERRAL_REWARDS']

data = json.load(open(BASE + '/users.json', encoding='utf-8'))
users = data.get('users', [])
print('  真实数据：用户 %d 人，referralSettleDay = %r' % (len(users), data.get('referralSettleDay')))
print('  补贴标准：', table)

probe = copy.deepcopy(data)
probe['referralSettleDay'] = '2000-01-01'          # 强制允许结算（仅副本）
before = {str(u.get('id')): float(u.get('referralEarnings', 0) or 0) for u in probe['users']}
settle(probe, today='2026-10-10')

rows = []
for u in probe['users']:
    delta = round(float(u.get('referralEarnings', 0) or 0) - before.get(str(u.get('id')), 0), 2)
    if delta:
        rows.append((u.get('nickname') or u.get('username'), u.get('memberLevel'), delta))
rows.sort(key=lambda r: -r[2])

print()
print('  ★ 单日结算：发给 %d 位邀请人，合计 ¥%.2f' % (len(rows), sum(r[2] for r in rows)))
for name, level, delta in rows[:15]:
    print('      %-16s %-10s +¥%.2f' % (str(name)[:16], level, delta))
if len(rows) > 15:
    print('      ... 其余 %d 人' % (len(rows) - 15))

print()
contrib = {}
expired = 0
for m in probe['users']:
    amt = table.get(m.get('memberLevel', 'none'))
    if not amt:
        continue
    expire = str(m.get('memberExpire') or '')
    if expire and expire < '2026-10-10':
        expired += 1
        continue
    contrib[m.get('memberLevel')] = contrib.get(m.get('memberLevel'), 0) + 1
print('  贡献补贴的下级（按档位计数）：', contrib)
print('  其中因会员已到期被跳过的：%d 人' % expired)

orphan = sum(1 for m in probe['users'] if table.get(m.get('memberLevel', 'none'))
             and not any(str(x.get('id')) == str(m.get('inviterId') or '') for x in probe['users']))
print('  有补贴档位但邀请人不存在（不发）：%d 人' % orphan)
print()
print('  （本脚本只读，未修改任何线上数据）')
