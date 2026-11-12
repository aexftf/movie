import json, subprocess

d = json.load(open('/var/lib/shortmax/users.json'))
us = {u['id']: u for u in d.get('users', [])}
tok = None
for t, uid in d.get('tokens', {}).items():
    u = us.get(uid)
    if u and u.get('enabled', True) and u.get('memberLevel') == 'diamond':
        tok = t
        break
print('token 找到:', bool(tok))

p = subprocess.run(['curl', '-k', '-s', '-o', '/dev/stdout', '-w', '\n<<HTTP %{http_code}>>',
                    '-H', 'Host: dx70.axeb.cn',
                    '-H', 'Authorization: Bearer ' + tok,
                    'https://127.0.0.1/api/profile'], capture_output=True, text=True)
out = p.stdout
print('--- stdout 前 400 字 ---')
print(out[:400])
print('--- stderr ---', p.stderr[:300])
