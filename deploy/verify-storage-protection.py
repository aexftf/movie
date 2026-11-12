import json, subprocess, urllib.request, hashlib, re
from pathlib import Path

for cmd in [
    ['systemctl','is-active','shortmax-upload','shortmax-storage-prepare'],
    ['systemctl','show','shortmax-upload','-p','Requires','-p','After','-p','BindsTo'],
    ['pgrep','-af','install-storage-protection.py'],
    ['ls','-l','/tmp/shortmax-storage-protection'],
    ['journalctl','-u','shortmax-storage-prepare','-n','15','--no-pager'],
]:
    result=subprocess.run(cmd,capture_output=True,text=True)
    print('CHECK',cmd, result.stdout, result.stderr,flush=True)
for url in ['http://127.0.0.1:3100/api/storage-health','http://127.0.0.1:3100/api/drama-state']:
    try:
        with urllib.request.urlopen(url,timeout=20) as response:
            data=json.load(response)
        if url.endswith('drama-state'):
            dramas=data.get('dramas',[])
            print('CATALOG',len(dramas),flush=True)
            for d in dramas:
                if d.get('id') in ['D1788935473401','D1789445760513','D1789530564342']:
                    print('RECOVERED',d.get('id'),d.get('title'),d.get('isPublished'),flush=True)
                    episodes=d.get('episodes',[])
                    if d.get('isPublished') and episodes:
                        for ep in [episodes[0],episodes[-1]]:
                            path=ep.get('url','')
                            if not path.startswith('/uploads/videos/'):continue
                            request=urllib.request.Request('http://127.0.0.1'+path,headers={'Range':'bytes=0-1023'})
                            with urllib.request.urlopen(request,timeout=15) as media:
                                print('VIDEO_RANGE',d['id'],ep.get('id'),media.status,len(media.read(1024)),flush=True)
        else: print('HEALTH',data,flush=True)
    except Exception as error: print('REQUEST_ERROR',str(error),flush=True)
print('BACKUPS',len(list(Path('/var/lib/shortmax/catalog-backups').glob('catalog-*.json'))),flush=True)
print('INDEX_SHA256',hashlib.sha256(Path('/var/www/shortmax/index.html').read_bytes()).hexdigest(),flush=True)
page=urllib.request.urlopen('http://127.0.0.1/',timeout=10).read().decode()
assets=re.findall(r'(?:src|href)="(/assets/[^\"]+)"',page)
for path in assets:
    with urllib.request.urlopen('http://127.0.0.1'+path,timeout=10) as asset:
        print('WEB_ASSET',asset.status,path,flush=True)
