"""Recover only verifiable media on this host; retain all original records."""
import concurrent.futures,copy,datetime,json,os,re,subprocess,time
from pathlib import Path
root=Path('/data/shortmax-uploads')
state_path=Path('/var/lib/shortmax/drama-state.json')
state=json.loads(state_path.read_text())
targets={d['id']:d for d in state['dramas'] if d.get('uploadStatus')=='failed'}
candidates={}
for key,d in targets.items():
    rows={int(e['id']):e for e in d.get('episodes',[])}
    p=Path('/var/lib/shortmax/upload-sessions')/(key+'.json')
    if p.exists():
        for e in json.loads(p.read_text()).get('episodes',[]):
            if e.get('status')=='ready':rows[int(e['id'])]=e
    candidates[key]=rows
def valid(url):
    if not re.fullmatch(r'/uploads/videos/[^/]+',url):return False
    p=root/'videos'/os.path.basename(url)
    if not p.is_file() or p.stat().st_size==0:return False
    try:
        r=subprocess.run(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=codec_name','-of','csv=p=0',str(p)],capture_output=True,text=True,timeout=20)
        return r.returncode==0 and r.stdout.strip()=='h264'
    except subprocess.TimeoutExpired:return False
urls={e.get('url','') for rows in candidates.values() for e in rows.values()}
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
    good=dict(zip(urls,pool.map(valid,urls)))
report=[];plans={}
for key,rows in candidates.items():
    d=targets[key];expected=int(d.get('sourceEpisodeCount') or d.get('episodeCount') or 0)
    ready=[e for i,e in sorted(rows.items()) if 1<=i<=expected and good.get(e.get('url',''))]
    missing=sorted(set(range(1,expected+1))-{int(e['id']) for e in ready})
    report.append({'id':key,'title':d['title'],'expected':expected,'playable':len(ready),'missing':missing})
    if ready:plans[key]=(ready,missing,expected)
print(json.dumps(report,ensure_ascii=False),flush=True)
# Restart once after verified candidates are ready, preventing concurrent state writes.
subprocess.run(['systemctl','stop','shortmax-upload.service'],check=True)
try:
    state=json.loads(state_path.read_text())
    stamp=str(int(time.time()))
    state_path.with_name('drama-state.before-server-recovery-'+stamp+'.json').write_text(json.dumps(state,ensure_ascii=False))
    for d in state['dramas']:
        if d['id'] not in plans or d.get('uploadStatus')!='failed':continue
        ready,missing,expected=plans[d['id']]
        d['recoveryOriginalEpisodes']=copy.deepcopy(d.get('episodes',[]))
        d.update(episodes=ready,playableEpisodeCount=len(ready),missingEpisodeIds=missing,
                 sourceEpisodeCount=expected,episodeCount=expected,uploadStatus='ready',isPublished=True,
                 uploadProgress=round(len(ready)/expected*100,1),serverRecovered=True,
                 description='已恢复{}集，共{}集；其余{}集待补齐。'.format(len(ready),expected,len(missing)))
    tmp=state_path.with_suffix('.recovery.tmp');tmp.write_text(json.dumps(state,ensure_ascii=False));os.replace(tmp,state_path)
    server=state_path.with_name('upload-server.py');source=server.read_text()
    needle="            for drama in state.get('dramas', []):\n                urls ="
    insert="""            for drama in state.get('dramas', []):
                if drama.get('serverRecovered'):
                    # Recovery was verified from actual media; incomplete historical
                    # manifests must not hide these playable episodes again.
                    actual = [e for e in drama.get('episodes', []) if os.path.isfile(os.path.join(ROOT, 'videos', os.path.basename(e.get('url', ''))))]
                    if len(actual) != len(drama.get('episodes', [])):
                        drama['episodes'] = actual
                        drama['playableEpisodeCount'] = len(actual)
                        if not actual:
                            drama['isPublished'] = False
                            drama['uploadStatus'] = 'failed'
                        changed = True
                    continue
                urls ="""
    if needle not in source:raise RuntimeError('Unexpected server version')
    patched=source.replace(needle,insert,1);compile(patched,str(server),'exec')
    server.with_name('upload-server.before-recovery-'+stamp+'.py').write_text(source)
    server.write_text(patched)
    Path('/var/lib/shortmax/recovery-report-'+stamp+'.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
finally:
    subprocess.run(['systemctl','start','shortmax-upload.service'],check=True)
print('RECOVERY_SAVED',len(plans),flush=True)
