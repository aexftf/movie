import subprocess,ast,json
from pathlib import Path
p=Path('/var/lib/shortmax/upload-server.py');s=p.read_text()
print('ACCESS_INSTALLED','from access_control import install' in s)
print('STORAGE_INSTALLED','from storage_guard' in s)
print('SERVICE',subprocess.getoutput('systemctl is-active shortmax-upload'))
print('ACTIVITY',subprocess.getoutput("ss -Htn state established '( sport = :3100 )'"))
print('TRANSCODING',subprocess.getoutput('pgrep -x ffmpeg'))
print('NGINX_API', '\n'.join(line for line in subprocess.getoutput('nginx -T 2>/dev/null').splitlines() if any(x in line for x in ['location','proxy_pass','3100','auth_request'])))
print('USER_COUNT',len(json.loads(Path('/var/lib/shortmax/users.json').read_text()).get('users',[])))
