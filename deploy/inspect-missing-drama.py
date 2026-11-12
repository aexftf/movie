import json,os,glob
s=json.load(open('/var/lib/shortmax/drama-state.json'))
for d in s.get('dramas',[]):
    eps=d.get('episodes',[])
    missing=[e for e in eps if str(e.get('url','')).startswith('/uploads/') and not os.path.isfile('/data/shortmax-uploads/'+e['url'].split('/uploads/',1)[1])]
    cover=d.get('cover','')
    cm=cover.startswith('/uploads/') and not os.path.isfile('/data/shortmax-uploads/'+cover.split('/uploads/',1)[1])
    if missing or cm or d.get('uploadStatus')=='failed':
        print(json.dumps(dict(id=d['id'],title=d.get('title'),status=d.get('uploadStatus'),published=d.get('isPublished'),count=len(eps),expected=d.get('episodeCount'),missing=len(missing),coverMissing=cm,samples=missing[:2]),ensure_ascii=False))
