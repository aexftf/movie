import hashlib,json,re,urllib.request
from pathlib import Path
with urllib.request.urlopen('http://127.0.0.1/',timeout=15) as response:
    page=response.read();assert response.status==200
print('LIVE_INDEX_SHA256',hashlib.sha256(page).hexdigest(),flush=True)
for path in re.findall(r'(?:src|href)="(/assets/[^\"]+)"',page.decode()):
    with urllib.request.urlopen('http://127.0.0.1'+path,timeout=15) as response:
        assert response.status==200;print('ASSET_OK',path,flush=True)
data=json.loads(Path('/var/lib/shortmax/access-control.json').read_text())
print('ROLE_COUNTS',len(data['roles']),len(data['staff']),flush=True)
print('USER_ASSIGNMENTS',len(data['assignments']),flush=True)
