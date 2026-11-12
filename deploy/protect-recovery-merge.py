from pathlib import Path
import json,subprocess,time,os
p=Path('/var/lib/shortmax/upload-server.py');s=p.read_text()
needle='                    merged[drama_id] = result'
block="                    if old.get('serverRecovered'):\n                        # Stale browsers must not replace recovered media with a\n                        # failed snapshot simply because the original total is larger.\n                        combined = {int(ep['id']): ep for ep in old_eps}\n                        for ep in new_eps:\n                            if os.path.isfile(os.path.join(ROOT, 'videos', os.path.basename(ep.get('url', '')))):\n                                combined[int(ep['id'])] = ep\n                        recovered = [ep for _, ep in sorted(combined.items()) if os.path.isfile(os.path.join(ROOT, 'videos', os.path.basename(ep.get('url', ''))))]\n                        expected = max(int(old.get('episodeCount') or 0), len(recovered))\n                        result.update(episodes=recovered, playableEpisodeCount=len(recovered),\n                                      missingEpisodeIds=sorted(set(range(1, expected + 1)) - {int(ep['id']) for ep in recovered}),\n                                      uploadStatus='ready' if recovered else 'failed',\n                                      isPublished=old.get('isPublished', False) if recovered else False,\n                                      uploadProgress=round(len(recovered) / expected * 100, 1) if expected else 0,\n                                      description='已恢复{}集，共{}集；其余集数待补齐。'.format(len(recovered), expected))\n"
assert needle in s
new=s.replace(needle,block+needle,1)
compile(new,str(p),'exec')
subprocess.run(['systemctl','stop','shortmax-upload.service'],check=True)
try:
 p.with_name('upload-server.before-recovery-merge-'+str(int(time.time()))+'.py').write_text(s)
 p.write_text(new)
 st=Path('/var/lib/shortmax/drama-state.json')
 d=json.loads(st.read_text())
 for row in d['dramas']:
  if row.get('serverRecovered') and row.get('episodes'):
   row.update(uploadStatus='ready',isPublished=True)
 temp=st.with_suffix('.recovery.tmp');temp.write_text(json.dumps(d,ensure_ascii=False));os.replace(temp,st)
finally:
 subprocess.run(['systemctl','start','shortmax-upload.service'],check=True)
print('RECOVERY_MERGE_PROTECTED')

