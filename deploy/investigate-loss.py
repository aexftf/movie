import os,glob,json,subprocess
print(subprocess.getoutput('df -h /data; findmnt /data; ls -lah /var/www/shortmax/uploads/videos | head -8; crontab -l 2>/dev/null'))
print('CLEANUP LOGS')
print(subprocess.getoutput("journalctl -u shortmax-upload.service --no-pager | grep 'cleaned orphaned' | tail -12"))
print('ARCHIVES')
for base in ['/data','/var/www','/root','/tmp','/opt','/mnt']:
 for root,dirs,files in os.walk(base):
  dirs[:]=[d for d in dirs if d not in ['node_modules','.cache','.npm']]
  for f in files:
   if f.endswith(('.tar','.tar.gz','.zip','.bak')): print(os.path.join(root,f))
print('SESSION')
p='/var/lib/shortmax/upload-sessions/D1788875048153.json'
print(open(p).read()[:2000] if os.path.isfile(p) else 'absent')
