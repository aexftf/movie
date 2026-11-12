from pathlib import Path
import subprocess,time
p=Path('/var/lib/shortmax/upload-server.py')
s=p.read_text()
needle='            if changed:\n                temp = STATE_FILE'
block="""            for drama in state.get('dramas', []):
                if drama.get('uploadStatus') != 'failed': continue
                episodes = drama.get('episodes', [])
                expected = int(drama.get('episodeCount') or len(episodes))
                available = [ep for ep in episodes if not str(ep.get('url', '')).startswith('/uploads/') or os.path.isfile(os.path.join(ROOT, str(ep['url']).split('/uploads/', 1)[1]))]
                if len(available) < len(episodes):
                    drama['playableEpisodeCount'] = len(available)
                    drama['uploadProgress'] = round(len(available) / expected * 100, 1) if expected else 0
                    drama['description'] = '视频文件缺失：现有{}集，共{}集。请恢复原视频文件。'.format(len(available), expected)
                    changed = True
"""
assert needle in s
p.with_name('upload-server.py.before-missing-status-'+str(int(time.time()))).write_text(s)
new=s.replace(needle,block+needle,1)
compile(new,str(p),'exec');p.write_text(new)
print('PATCHED_ON_DISK')
