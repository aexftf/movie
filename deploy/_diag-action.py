import json, subprocess

d = json.load(open('/var/lib/shortmax/users.json'))
us = {u['id']: u for u in d.get('users', [])}
tok = None
for t, i in d.get('tokens', {}).items():
    u = us.get(i)
    if u and u.get('username') == '17318368188':
        tok = t
        break
print('找到账号 token:', bool(tok))

for perm in ['app.browse', 'app.watch', 'app.member']:
    p = subprocess.run(['curl', '-k', '-s', '-o', '/dev/stdout', '-w', '\n<<HTTP %{http_code} CT=%{content_type}>>',
                        '-X', 'POST', '-H', 'Host: dx70.axeb.cn',
                        '-H', 'Content-Type: application/json',
                        '-H', 'Authorization: Bearer ' + tok,
                        '-d', json.dumps({'permission': perm}),
                        'https://127.0.0.1/api/access/action'], capture_output=True, text=True)
    print('--- %s ---' % perm)
    print(p.stdout[:300])
