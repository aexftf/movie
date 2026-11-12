import glob,json,os,time
root='/data/shortmax-uploads/videos'
refs=set()
for path in ['/var/lib/shortmax/drama-state.json']+glob.glob('/var/lib/shortmax/upload-sessions/*.json'):
    def visit(v):
        if isinstance(v,dict):
            for x in v.values(): visit(x)
        elif isinstance(v,list):
            for x in v: visit(x)
        elif isinstance(v,str) and v.startswith('/uploads/videos/'):
            refs.add(os.path.basename(v))
    with open(path) as f: visit(json.load(f))
totals={'referenced':0,'unreferenced_recent':0,'unreferenced_older_24h':0}
counts={k:0 for k in totals}
for f in os.scandir(root):
    if not f.is_file(): continue
    s=f.stat()
    key='referenced' if f.name in refs else ('unreferenced_older_24h' if time.time()-s.st_mtime>86400 else 'unreferenced_recent')
    totals[key]+=s.st_size;counts[key]+=1
print(json.dumps({'GiB':{k:round(v/1024**3,2) for k,v in totals.items()},'files':counts}))
