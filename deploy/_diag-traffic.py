import re, collections, gzip, glob, os

LOG = '/var/log/nginx/access.log'

def analyze(path, opener=open):
    dom = collections.Counter()
    raw = collections.Counter()
    tot = collections.Counter()
    with opener(path, 'rt', errors='replace') as f:
        for line in f:
            m = re.search(r'\[(\d+)/\w+/\d+:(\d\d):', line)
            if not m:
                continue
            h = m.group(2)
            tot[h] += 1
            if 'https://dx70.axeb.cn/' in line:
                dom[h] += 1
            if 'http://206.187.222.44/' in line:
                raw[h] += 1
    return dom, raw, tot

dom, raw, tot = analyze(LOG)
print('=== 今天（10-31）按小时 ===')
print('%-6s %-8s %-8s %-8s' % ('小时', '域名', '裸IP', '总计'))
for h in sorted(tot):
    print('%-6s %-8d %-8d %-8d' % (h, dom[h], raw[h], tot[h]))

print()
print('=== 最近 7 天每天：视频播放请求数 / drama-state 请求数 ===')
for p in sorted(glob.glob('/var/log/nginx/access.log*'), key=os.path.getmtime):
    if p.endswith('.log'):
        op = open
    else:
        op = gzip.open
    vids = 0
    ds = 0
    pages = 0
    domn = 0
    try:
        with op(p, 'rt', errors='replace') as f:
            for line in f:
                if '/uploads/videos/' in line:
                    vids += 1
                if '/api/drama-state' in line:
                    ds += 1
                if 'https://dx70.axeb.cn/' in line:
                    domn += 1
                if re.search(r'"GET / HTTP/1\.1"', line):
                    pages += 1
    except Exception as e:
        print(p, 'ERR', e)
        continue
    print('%-28s 首页=%5d  视频=%5d  drama-state=%4d  域名referer=%6d' % (os.path.basename(p), pages, vids, ds, domn))
