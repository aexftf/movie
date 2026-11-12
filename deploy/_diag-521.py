import json, subprocess, collections

d = json.load(open('/var/lib/shortmax/users.json'))
us = {u['id']: u for u in d.get('users', [])}
tok = None
for t, i in d.get('tokens', {}).items():
    u = us.get(i)
    if u and u.get('username') == '17318368188':
        tok = t
        break

def probe(url, host_header=True):
    args = ['curl', '-k', '-s', '-o', '/dev/null', '-w', '%{http_code}|%{size_download}|%{time_total}',
            '-X', 'POST', '-H', 'Content-Type: application/json',
            '-H', 'Authorization: Bearer ' + tok,
            '-d', json.dumps({'permission': 'app.browse'})]
    if host_header:
        args += ['-H', 'Host: dx70.axeb.cn']
    args.append(url)
    p = subprocess.run(args, capture_output=True, text=True)
    return p.stdout.strip()

def run(label, url, host_header=True, n=20):
    res = collections.Counter()
    times = []
    for _ in range(n):
        r = probe(url, host_header)
        code, size, t = r.split('|')
        res[code] += 1
        times.append(float(t))
    print('%-34s %s  (平均 %.2fs)' % (label, dict(res), sum(times) / len(times)))

print('=== POST /api/access/action 连打 20 次 ===')
run('经 CDN (dx70.axeb.cn)', 'https://dx70.axeb.cn/api/access/action', True, 20)
run('直连源站 (127.0.0.1)', 'https://127.0.0.1/api/access/action', True, 20)

print()
print('=== GET /api/config 连打 10 次（对照）===')
def probe_get(url, host_header=True):
    args = ['curl', '-k', '-s', '-o', '/dev/null', '-w', '%{http_code}|%{size_download}|%{time_total}']
    if host_header:
        args += ['-H', 'Host: dx70.axeb.cn']
    args.append(url)
    p = subprocess.run(args, capture_output=True, text=True)
    return p.stdout.strip()

for label, url in [('经 CDN', 'https://dx70.axeb.cn/api/config'), ('直连源站', 'https://127.0.0.1/api/config')]:
    res = collections.Counter()
    for _ in range(10):
        code, size, t = probe_get(url).split('|')
        res[code] += 1
    print('%-34s %s' % (label, dict(res)))
