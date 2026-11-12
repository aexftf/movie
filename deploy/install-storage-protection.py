import json,os,shutil,subprocess,time
from pathlib import Path
from storage_patch import patch

base=Path('/var/lib/shortmax');staging=Path('/tmp/shortmax-storage-protection')
mount=json.loads(subprocess.check_output(['findmnt','-J','-o','TARGET,UUID,FSTYPE','/data']))['filesystems'][0]
assert mount['target']=='/data' and mount['fstype']=='ext4' and mount['uuid']
config={'mount':'/data','uuid':mount['uuid']}
existing=base/'storage-config.json'
if existing.exists():assert json.loads(existing.read_text())==config
stamp=str(time.time_ns());backup=base/('storage-deploy-backup-'+stamp);backup.mkdir()
shutil.copy2(base/'upload-server.py',backup/'upload-server.py')
shutil.copy2(base/'drama-state.json',backup/'drama-state.json')
new=patch((base/'upload-server.py').read_text())
for name in ['storage_guard.py','storage_prepare.py']:
    compile((staging/name).read_text(),name,'exec')
# Find an idle window rather than killing an upload or a conversion.
idle=0
for attempt in range(120):
    sockets=subprocess.check_output(['ss','-Htn','state','established','( sport = :3100 )'],text=True).strip()
    ffmpeg=subprocess.run(['pgrep','-x','ffmpeg'],capture_output=True).returncode==0
    idle=idle+1 if not sockets and not ffmpeg else 0
    if idle>=3:break
    time.sleep(0.5)
else:
    raise RuntimeError('Active uploads: installation deferred; running service left untouched')
subprocess.run(['systemctl','stop','shortmax-upload.service'],check=True)
try:
    shutil.copy2(base/'drama-state.json',backup/'drama-state.json')
    existing.write_text(json.dumps(config))
    for name in ['storage_guard.py','storage_prepare.py']:
        shutil.copy2(staging/name,base/name)
        os.chmod(base/name,0o644)
    (base/'upload-server.py').write_text(new)
    shutil.copy2(staging/'shortmax-storage-prepare.service','/etc/systemd/system/shortmax-storage-prepare.service')
    drop=Path('/etc/systemd/system/shortmax-upload.service.d');drop.mkdir(exist_ok=True)
    shutil.copy2(staging/'shortmax-storage-dependency.conf',drop/'storage.conf')
    # Web requests must not serve an empty underlying directory before mount.
    nd=Path('/etc/systemd/system/nginx.service.d');nd.mkdir(exist_ok=True)
    (nd/'shortmax-storage.conf').write_text('[Unit]\nRequiresMountsFor=/data\nAfter=data.mount\n')
    subprocess.run(['systemctl','daemon-reload'],check=True)
    subprocess.run(['systemctl','enable','shortmax-storage-prepare.service'],check=True)
    subprocess.run(['systemctl','restart','shortmax-storage-prepare.service'],check=True)
finally:
    subprocess.run(['systemctl','start','shortmax-upload.service'],check=True)
subprocess.run(['systemctl','is-active','shortmax-upload.service'],check=True)
print('STORAGE_PROTECTION_INSTALLED',str(backup),flush=True)
