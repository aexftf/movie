import ast,json,subprocess,urllib.request
from pathlib import Path
base=Path('/var/lib/shortmax')
tree=ast.parse((base/'upload-server.py').read_text())
cleanup=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='cleanup_orphaned_videos')
print('AUTO_CLEANUP_DISABLED',any(isinstance(n,ast.Return) and isinstance(n.value,ast.Constant) and n.value.value==0 for n in cleanup.body[:2]),flush=True)
session=json.loads((base/'upload-sessions/D1789485425063.json').read_text())
valid=[];bad=[]
for ep in session.get('episodes',[]):
    path=Path('/data/shortmax-uploads/videos')/Path(ep.get('url','')).name
    result=subprocess.run(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',str(path)],capture_output=True,text=True,timeout=20)
    (valid if result.returncode==0 and result.stdout.strip() else bad).append(ep['id'])
print('WATCH_WIFE_VALID_EPISODES',valid,'INVALID',bad,flush=True)
for ep in session.get('episodes',[])[:1]+session.get('episodes',[])[-1:]:
    request=urllib.request.Request('http://127.0.0.1'+ep['url'],headers={'Range':'bytes=0-1023'})
    with urllib.request.urlopen(request,timeout=10) as response:
        print('PLAYBACK',ep['id'],response.status,len(response.read(1024)),flush=True)
