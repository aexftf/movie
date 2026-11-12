import json, os, datetime, collections

P = '/var/lib/shortmax/users.json'
print('users.json 最后修改:', datetime.datetime.fromtimestamp(os.path.getmtime(P)))
print('大小:', os.path.getsize(P), '字节')
print()

d = json.load(open(P))
us = d.get('users', [])
tok = d.get('tokens', {})
print('用户数:', len(us))
print('token 数:', len(tok))
print('会员等级分布:', collections.Counter(u.get('memberLevel', 'none') for u in us))
print('禁用账号:', sum(1 for u in us if not u.get('enabled', True)))
print()

# 最近注册
recent = sorted([u for u in us if u.get('createdAt')], key=lambda u: u['createdAt'])[-8:]
print('=== 最近注册的 8 个用户 ===')
for u in recent:
    print('  %s  %-14s 等级=%-8s 注册=%s' % (u.get('id'), (u.get('username') or '')[:14],
          u.get('memberLevel', 'none'), u.get('createdAt')))
print()

# 会员到期
print('=== 付费会员的 memberExpire ===')
for u in us:
    lvl = u.get('memberLevel', 'none')
    if lvl != 'none':
        print('  %-10s %-8s expire=%r' % ((u.get('username') or '')[:10], lvl, u.get('memberExpire')))
