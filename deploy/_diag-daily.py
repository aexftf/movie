import gzip, glob, os, re, collections

files = glob.glob('/var/log/nginx/access.log*')
def op(p):
    return gzip.open if p.endswith('.gz') else open

rows = []
for p in files:
    days = collections.Counter()
    dom = collections.Counter()
    raw = collections.Counter()
    vids = collections.Counter()
    pages = collections.Counter()
    bad = 0
    try:
        with op(p)(p, 'rt', errors='replace') as f:
            for line in f:
                m = re.search(r'\[(\d+)/(\w+)/(\d{4}):', line)
                if not m:
                    bad += 1
                    continue
                d = '%s-%s-%s' % (m.group(3), m.group(2), m.group(1).zfill(2))
                days[d] += 1
                if 'https://dx70.axeb.cn/' in line:
                    dom[d] += 1
                if 'http://206.187.222.44/' in line:
                    raw[d] += 1
                if '/uploads/videos/' in line:
                    vids[d] += 1
                if re.search(r'"GET / HTTP/1\.', line):
                    pages[d] += 1
    except Exception as e:
        print(os.path.basename(p), 'ERR', e)
        continue
    for d in days:
        rows.append((d, os.path.basename(p), days[d], dom[d], raw[d], vids[d], pages[d]))

rows.sort()
print('%-14s %-22s %8s %8s %8s %7s %7s' % ('日期', '日志文件', '总请求', '域名ref', '裸IPref', '视频', '首页'))
seen = set()
for d, fn, tot, dom, raw, vids, pages in rows:
    if d in seen:
        print('%-14s %-22s %8d %8d %8d %7d %7d  (同日前段)' % (d, fn, tot, dom, raw, vids, pages))
    else:
        seen.add(d)
        print('%-14s %-22s %8d %8d %8d %7d %7d' % (d, fn, tot, dom, raw, vids, pages))
