import json, subprocess, time
from pathlib import Path
for command in [
    ['ss','-Htnp','state','established','( sport = :3100 )'],
    ['ps','-C','ffmpeg','-o','pid,etime,time,args'],
    ['systemctl','show','shortmax-upload','-p','MainPID'],
    ['ss','-Htinp','state','established','( sport = :3100 )'],
]:
    print(subprocess.run(command,capture_output=True,text=True).stdout,flush=True)
pid=subprocess.check_output(['systemctl','show','shortmax-upload','-p','MainPID','--value'],text=True).strip()
for f in Path('/proc',pid,'fd').iterdir():
    try:
        target=str(f.readlink())
        if target.startswith(('/tmp/','/data/')):
            print('OPEN_FILE',target,'SIZE',f.stat().st_size,flush=True)
    except FileNotFoundError:pass
data=json.loads(Path('/var/lib/shortmax/drama-state.json').read_text())
for d in data.get('dramas',[]):
    if d.get('id')=='D1789530564342' or d.get('uploadStatus') in ('uploading','updating'):
        print(json.dumps({k:d.get(k) for k in ['id','title','uploadStatus','isPublished','serverRecovered','episodeCount','playableEpisodeCount','uploadProgress']},ensure_ascii=False),flush=True)
