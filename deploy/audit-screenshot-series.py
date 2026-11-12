import collections,json,os,subprocess
from pathlib import Path

ids={'D1788879317093','D1788870640706','D1788880634405','D1788798559245','D1788881279005','D1788865913435','D1788841967904'}
base=Path('/var/lib/shortmax');root=Path('/data/shortmax-uploads')
state=json.loads((base/'drama-state.json').read_text())
targets=[d for d in state['dramas'] if d.get('id') in ids]
titles={d['title'] for d in targets}
files={p.name:p for p in (root/'videos').iterdir() if p.is_file()}
def present(ep):
    return os.path.basename(ep.get('url','')) in files
for d in state['dramas']:
    if d.get('id') not in ids and d.get('title') not in titles:continue
    session=base/'upload-sessions'/(d['id']+'.json')
    manifest=json.loads(session.read_text()) if session.exists() else {}
    eps=d.get('episodes',[]);seps=manifest.get('episodes',[])
    print('TARGET',json.dumps({'id':d['id'],'title':d['title'],'published':d.get('isPublished'),'status':d.get('uploadStatus'),'expected':d.get('episodeCount'),'catalogEpisodes':len(eps),'catalogFiles':sum(map(present,eps)),'sessionEpisodes':len(seps),'sessionFiles':sum(map(present,seps)),'sampleUrls':[e.get('url') for e in eps[:2]],'sessionStatuses':dict(collections.Counter(e.get('status') for e in seps))},ensure_ascii=False),flush=True)
print('NOT_IN_CATALOG',sorted(ids-{d['id'] for d in targets}),flush=True)
print('DATA_FILES',len(files),flush=True)
print('SNAPSHOTS',[str(p) for p in base.glob('*recovery*')],flush=True)
print('MOUNTS',subprocess.getoutput('findmnt -o TARGET,SOURCE,FSTYPE /data'),flush=True)
missing_names={os.path.basename(e.get('url','')) for d in targets for e in d.get('episodes',[])}
hits=[];archives=[]
for folder,dirs,names in os.walk('/'):
    dirs[:]=[d for d in dirs if os.path.join(folder,d) not in ['/proc','/sys','/dev','/run','/data/shortmax-uploads/videos'] and d not in ['node_modules','.cache','.npm']]
    for name in names:
        if name in missing_names:hits.append(os.path.join(folder,name))
        if name.lower().endswith(('.zip','.tar','.tar.gz','.tgz','.7z','.rar')):archives.append(os.path.join(folder,name))
print('OTHER_DIRECTORY_MATCHES',hits,flush=True)
print('ARCHIVE_CANDIDATES',archives,flush=True)
print('CLEANUP_HISTORY',subprocess.getoutput("journalctl -u shortmax-upload --since '2026-09-15' --no-pager | grep -i 'clean\|removed\|orphan' | tail -12"),flush=True)
