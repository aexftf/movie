import os,json,glob,collections,subprocess
state=json.load(open('/var/lib/shortmax/drama-state.json'))
files=[]; errors=[]
for root,dirs,names in os.walk('/',onerror=lambda e:errors.append(str(e))):
 dirs[:]=[d for d in dirs if os.path.join(root,d) not in ['/proc','/sys','/dev','/run'] and d not in ['node_modules','.cache','.npm']]
 for n in names:
  if n.lower().endswith(('.mp4','.mkv','.mov','.tar','.tar.gz','.zip','.rar','.7z')):
   files.append(os.path.join(root,n))
index=collections.defaultdict(list)
for f in files:index[os.path.basename(f)].append(f)
print('DISKS',subprocess.getoutput('lsblk -o NAME,SIZE,FSTYPE,MOUNTPOINTS'))
print('DIR_COUNTS',collections.Counter(os.path.dirname(f) for f in files).most_common(20))
print('ARCHIVES',[f for f in files if not f.endswith(('.mp4','.mkv','.mov'))][:50])
for d in state['dramas']:
 missing=[];found=[]
 for ep in d.get('episodes',[]):
  url=ep.get('url','');p='/data/shortmax-uploads/'+url.split('/uploads/',1)[-1]
  if url.startswith('/uploads/') and not os.path.isfile(p):
   missing.append(ep['id']);matches=index.get(os.path.basename(url),[])
   if matches:found.append([ep['id'],matches])
 session='/var/lib/shortmax/upload-sessions/'+d['id']+'.json'
 m=json.load(open(session)) if os.path.exists(session) else {}
 valid=[e for e in m.get('episodes',[]) if e.get('status')=='ready' and os.path.isfile('/data/shortmax-uploads/'+e.get('url','').split('/uploads/',1)[-1])]
 if missing or d.get('uploadStatus')=='failed' or (not d.get('episodes') and d.get('uploadStatus')=='ready'):
  print('DRAMA',json.dumps({'id':d['id'],'title':d['title'],'status':d.get('uploadStatus'),'count':len(d.get('episodes',[])),'expected':d.get('episodeCount'),'missing':len(missing),'found':found,'sessionReady':len(valid),'titleFiles':[f for f in files if d['title'] in f][:4]},ensure_ascii=False))
print('ERRORS',errors[:10])
