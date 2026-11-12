import json, os, collections

st = json.load(open('/var/lib/shortmax/drama-state.json'))
dramas = st.get('dramas') if isinstance(st, dict) else st
if isinstance(dramas, dict):
    dramas = list(dramas.values())

ROOT = '/data/shortmax-uploads'
missing = []
present = 0
by_drama = []
for d in dramas:
    miss = 0
    tot = 0
    for ep in (d.get('episodes') or []):
        u = ep.get('url') or ''
        if not u:
            continue
        tot += 1
        p = os.path.join(ROOT, u.replace('/uploads/', '', 1))
        if os.path.exists(p):
            present += 1
        else:
            miss += 1
            if len(missing) < 15:
                missing.append((d.get('id'), d.get('title'), ep.get('id'), u))
    if miss:
        by_drama.append((d.get('id'), d.get('title'), d.get('isPublished'), miss, tot))

print('剧集总数:', len(dramas))
print('episode 条目数:', present + len(missing))
print('  文件存在:', present)
print('  文件缺失:', len(missing) if len(missing) < 15 else '见下方统计')
print()

# 完整统计
total_missing = 0
dramas_fully_missing = 0
dramas_partial = 0
for d in dramas:
    tot = 0; miss = 0
    for ep in (d.get('episodes') or []):
        u = ep.get('url') or ''
        if not u:
            continue
        tot += 1
        p = os.path.join(ROOT, u.replace('/uploads/', '', 1))
        if not os.path.exists(p):
            miss += 1
    total_missing += miss
    if tot and miss == tot:
        dramas_fully_missing += 1
    elif miss:
        dramas_partial += 1
print('缺失文件总数:', total_missing)
print('全剧集都缺的剧:', dramas_fully_missing)
print('部分缺的剧:', dramas_partial)
print()
print('=== 缺失最多的前 15 部 ===')
for row in sorted(by_drama, key=lambda x: -x[3])[:15]:
    print('  %s %-28s published=%-5s 缺 %d / %d' % row)
print()
print('=== 样例缺失路径 ===')
for m in missing[:10]:
    print('  ', m)
