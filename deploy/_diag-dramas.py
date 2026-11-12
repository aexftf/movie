import json, collections, os

st = json.load(open('/var/lib/shortmax/drama-state.json'))
ds = st.get('dramas') if isinstance(st, dict) else st
if isinstance(ds, dict):
    ds = list(ds.values())

print('剧集总数:', len(ds))
print('isPublished=false:', sum(1 for d in ds if d.get('isPublished') is False))
print('isVipOnly=true:', sum(1 for d in ds if d.get('isVipOnly')))
print('uploadStatus 分布:', collections.Counter(d.get('uploadStatus') for d in ds))
print()

ROOT = '/data/shortmax-uploads'
eps = 0
missing = 0
empty_url = 0
for d in ds:
    for ep in (d.get('episodes') or []):
        u = ep.get('url') or ''
        if not u:
            empty_url += 1
            continue
        eps += 1
        if not os.path.exists(os.path.join(ROOT, u.replace('/uploads/', '', 1))):
            missing += 1
print('episode 条目:', eps, ' 空 url:', empty_url, ' 磁盘缺失:', missing)
print()

# 最近改动的剧
import datetime
mt = datetime.datetime.fromtimestamp(os.path.getmtime('/var/lib/shortmax/drama-state.json'))
print('drama-state.json 最后修改:', mt)
print()

print('=== 前 5 部剧 ===')
for d in ds[:5]:
    print('  %s  %-28s published=%s vipOnly=%s 集数=%d status=%s' % (
        d.get('id'), (d.get('title') or '(空)')[:28], d.get('isPublished'),
        d.get('isVipOnly'), len(d.get('episodes') or []), d.get('uploadStatus')))
print()
print('=== 标题为空的剧 ===')
blank = [d for d in ds if not (d.get('title') or '').strip()]
print('数量:', len(blank))
for d in blank[:5]:
    print('  ', d.get('id'), repr(d.get('title')), '集数=', len(d.get('episodes') or []))
