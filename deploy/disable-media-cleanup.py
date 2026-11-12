from pathlib import Path
import subprocess,time
p=Path('/var/lib/shortmax/upload-server.py')
s=p.read_text()
needle='def cleanup_orphaned_videos(max_age=24 * 3600):\n'
assert needle in s
if needle+'    return 0' not in s:
    p.with_name('upload-server.py.before-cleanup-disable-'+str(int(time.time()))).write_text(s)
    new=s.replace(needle,needle+'    return 0  # Never delete media based on potentially stale catalogs.\n',1)
    compile(new,str(p),'exec')
    p.write_text(new)
    subprocess.run(['systemctl','restart','shortmax-upload.service'],check=True)
print('AUTOMATIC_MEDIA_DELETION_DISABLED')
