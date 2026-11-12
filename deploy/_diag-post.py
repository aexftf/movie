import json, subprocess, collections

d = json.load(open('/var/lib/shortmax/users.json'))
us = {u['id']: u for u in d.get('users', [])}
tok = None
for t, i in d.get('tokens', {}).items():
    u = us.get(i)
    if u and u.get('username') == '17318368188':
        tok = t
        break

def post(url, body, auth=True, n=12):
    args = ['curl', '-k', '-s', '-o', '/dev/null', '-w', '%{http_code}',
            '-X', 'POST', '-H', 'Host: dx70.axeb.cn', '-H', 'Content-Type: application/json',
            '-d', json.dumps(body)]
    if auth:
        args += ['-H', 'Authorization: Bearer ' + tok]
    args.append(url)
    res = collections.Counter()
    for _ in range(n):
        p = subprocess.run(args, capture_output=True, text=True)
        res[p.stdout.strip()] += 1
    return dict(res)

print('=== 经 CDN，各类 POST 各打 12 次 ===')
cases = [
    ('/api/access/action', {'permission': 'app.browse'}, True),
    ('/api/access/me', {}, True),
    ('/api/earnings', {'amount': 0}, True),
    ('/api/chat/send', {'text': '__probe__'}, True),
    ('/api/access/login', {'username': '__nobody__', 'password': 'x'}, False),
]
for path, body, auth in cases:
    r = post('https://dx70.axeb.cn' + path, body, auth)
    print('%-24s %s' % (path, r))

print()
print('=== 对照：GET 类各打 12 次 ===')
def get(url, n=12):
    args = ['curl', '-k', '-s', '-o', '/dev/null', '-w', '%{http_code}', '-H', 'Host: dx70.axeb.cn', url]
    res = collections.Counter()
    for _ in range(n):
        p = subprocess.run(args, capture_output=True, text=True)
        res[p.stdout.strip()] += 1
    return dict(res)

for path in ['/api/config', '/api/drama-state', '/api/access/media-check']:
    print('%-24s %s' % (path, get('https://dx70.axeb.cn' + path)))
