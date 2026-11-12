import json, subprocess

data = json.load(open('/var/lib/shortmax/users.json'))
users = {u['id']: u for u in data.get('users', [])}
tokens = data.get('tokens', {})

tok = None
for t, uid in tokens.items():
    u = users.get(uid)
    if u and u.get('enabled', True) and u.get('memberLevel') == 'diamond':
        tok = t
        break

def curl(args):
    p = subprocess.run(['curl', '-k', '-s', '-o', '/dev/null', '-w', '%{http_code}|%{size_download}|%{time_total}'] + args,
                       capture_output=True, text=True, timeout=60)
    return p.stdout.strip()

VID = '/uploads/videos/1789397036369-_01.mp4'

print('=== 1) media-check 带有效 cookie（应 200）===')
print('  ', curl(['-H', 'Host: dx70.axeb.cn', '-H', 'Cookie: shortmax_app=' + tok,
                 'https://127.0.0.1/api/access/media-check']))

print('=== 2) media-check 无 cookie（应 403）===')
print('  ', curl(['-H', 'Host: dx70.axeb.cn', 'https://127.0.0.1/api/access/media-check']))

print('=== 3) 取视频 Range 0-1023 带 cookie（应 206）===')
print('  ', curl(['-H', 'Host: dx70.axeb.cn', '-H', 'Cookie: shortmax_app=' + tok,
                 '-H', 'Range: bytes=0-1023', 'https://127.0.0.1' + VID]))

print('=== 4) 取视频无 cookie（应 403）===')
print('  ', curl(['-H', 'Host: dx70.axeb.cn', '-H', 'Range: bytes=0-1023',
                 'https://127.0.0.1' + VID]))

print('=== 5) 取视频前 2MB 带 cookie（测吞吐）===')
print('  ', curl(['-H', 'Host: dx70.axeb.cn', '-H', 'Cookie: shortmax_app=' + tok,
                 '-H', 'Range: bytes=0-2097151', 'https://127.0.0.1' + VID]))

print('=== 6) /api/drama-state 本地耗时 ===')
print('  ', curl(['-H', 'Host: dx70.axeb.cn', 'https://127.0.0.1/api/drama-state']))

print('=== 7) /api/profile 带 cookie ===')
print('  ', curl(['-H', 'Host: dx70.axeb.cn', '-H', 'Cookie: shortmax_app=' + tok,
                 'https://127.0.0.1/api/profile']))
