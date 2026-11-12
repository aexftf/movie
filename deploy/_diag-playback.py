import json, subprocess, sys

data = json.load(open('/var/lib/shortmax/users.json'))
users = {u['id']: u for u in data.get('users', [])}
tokens = data.get('tokens', {})
print('用户总数:', len(users), ' 有效 token 数:', len(tokens))

# 找有会员等级的已启用用户
cands = []
for tok, uid in tokens.items():
    u = users.get(uid)
    if not u or not u.get('enabled', True):
        continue
    lvl = u.get('memberLevel', 'none')
    if lvl != 'none':
        cands.append((lvl, uid, tok))
print('VIP 用户持有 token 数:', len(cands))
for lvl, uid, tok in cands[:5]:
    print('   level=%-10s uid=%s token=%s...' % (lvl, uid, tok[:6]))

# 会员等级分布
from collections import Counter
print('会员等级分布:', Counter(u.get('memberLevel', 'none') for u in users.values()))

# 剧集数据
st = json.load(open('/var/lib/shortmax/drama-state.json'))
dramas = st.get('dramas') or st if isinstance(st, list) else st.get('dramas', [])
if isinstance(dramas, dict):
    dramas = list(dramas.values())
print('剧集数:', len(dramas))
if dramas:
    d0 = dramas[0]
    print('首剧字段:', list(d0.keys()))
    print('  id=%s title=%s isVipOnly=%s' % (d0.get('id'), d0.get('title'), d0.get('isVipOnly')))
    eps = d0.get('episodes') or []
    print('  集数=%d' % len(eps))
    if eps:
        print('  第1集:', json.dumps(eps[0], ensure_ascii=False)[:300])
vip = sum(1 for d in dramas if d.get('isVipOnly'))
print('isVipOnly=true 的剧:', vip, '/', len(dramas))
