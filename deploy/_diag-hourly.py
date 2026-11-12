import gzip, re, collections

def scan(path):
    op = gzip.open if path.endswith('.gz') else open
    dom = collections.Counter()   # (date, hour) -> count via domain
    tot = collections.Counter()
    with op(path, 'rt', errors='replace') as f:
        for line in f:
            m = re.search(r'\[(\d+)/(\w+)/(\d{4}):(\d\d):', line)
            if not m:
                continue
            k = '%s-%s-%s %s' % (m.group(3), m.group(2), m.group(1).zfill(2), m.group(4))
            tot[k] += 1
            if 'https://dx70.axeb.cn/' in line:
                dom[k] += 1
    return dom, tot

for p in ['/var/log/nginx/access.log.1', '/var/log/nginx/access.log']:
    dom, tot = scan(p)
    print('###', p)
    print('%-18s %8s %8s' % ('时间(UTC)', '域名ref', '总请求'))
    for k in sorted(tot):
        if k.startswith('2026-Oct-29') or k.startswith('2026-Oct-30') or k.startswith('2026-Oct-31'):
            print('%-18s %8d %8d' % (k, dom[k], tot[k]))
    print()
