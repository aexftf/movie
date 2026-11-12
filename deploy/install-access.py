import ast,grp,os,pwd,re,shutil,subprocess,time
from pathlib import Path
from access_patch import patch
from access_control import initialize

base=Path('/var/lib/shortmax');stage=Path('/tmp/shortmax-access-deploy')
server=base/'upload-server.py';nginx=Path('/etc/nginx/sites-enabled/shortmax').resolve()
source=server.read_text();new=patch(source);config=nginx.read_text()
if '/api/access/' not in config:
    anchor='    location / {'
    assert config.count(anchor)==1,'Unknown nginx config'
    locations='''    location ^~ /api/access/ {
        client_max_body_size 6m;
        proxy_pass http://127.0.0.1:3100;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
    location = /_shortmax_media_auth {
        internal;
        proxy_pass http://127.0.0.1:3100/api/access/media-check;
        proxy_pass_request_body off;
        proxy_set_header Content-Length "";
        proxy_set_header Cookie $http_cookie;
    }
    location ^~ /uploads/videos/ {
        auth_request /_shortmax_media_auth;
        alias /data/shortmax-uploads/videos/;
        add_header Cache-Control "private, no-store" always;
    }
'''
    config=config.replace(anchor,locations+anchor,1)
password=os.environ.get('SHORTMAX_ADMIN_PASSWORD')
pid=subprocess.check_output(['systemctl','show','shortmax-upload','-p','MainPID','--value'],text=True).strip()
if pid.isdigit() and pid!='0':
    process_env=dict(part.split(b'=',1) for part in Path('/proc',pid,'environ').read_bytes().split(b'\0') if b'=' in part)
    password=process_env.get(b'SHORTMAX_ADMIN_PASSWORD',b'').decode() or password
if not password:
    for node in ast.walk(ast.parse(source)):
        if isinstance(node,ast.Call) and len(node.args)>=2 and isinstance(node.args[0],ast.Constant) and node.args[0].value=='SHORTMAX_ADMIN_PASSWORD':
            password=ast.literal_eval(node.args[1]);break
if not password and not (base/'access-control.json').exists():raise RuntimeError('Existing administrator password unavailable')
# Existing boot protections and media are untouched; deploy only the auth extension.
idle=0
for attempt in range(120):
    sockets=subprocess.check_output(['ss','-Htn','state','established','( sport = :3100 )'],text=True).strip()
    converting=subprocess.run(['pgrep','-x','ffmpeg'],capture_output=True).returncode==0
    idle=idle+1 if not sockets and not converting else 0
    if idle>=3:break
    time.sleep(.5)
else:raise RuntimeError('Active upload: deployment deferred without restart')
backup=base/('access-deploy-backup-'+str(time.time_ns()));backup.mkdir(mode=0o700)
shutil.copy2(server,backup/'upload-server.py');shutil.copy2(nginx,backup/'nginx.conf')
for filename in ['users.json','access-control.json','access_control.py']:
    if (base/filename).exists():shutil.copy2(base/filename,backup/filename)
subprocess.run(['systemctl','stop','shortmax-upload'],check=True)
try:
    initialize(password)
    uid=pwd.getpwnam('www-data').pw_uid;gid=grp.getgrnam('www-data').gr_gid
    os.chown(base/'access-control.json',uid,gid);os.chmod(base/'access-control.json',0o600)
    shutil.copy2(stage/'access_control.py',base/'access_control.py');os.chmod(base/'access_control.py',0o644)
    server.write_text(new);nginx.write_text(config)
    subprocess.run(['nginx','-t'],check=True)
    subprocess.run(['systemctl','start','shortmax-upload'],check=True)
    time.sleep(1)
    subprocess.run(['systemctl','is-active','shortmax-upload'],check=True)
    subprocess.run(['systemctl','reload','nginx'],check=True)
except Exception:
    shutil.copy2(backup/'upload-server.py',server);shutil.copy2(backup/'nginx.conf',nginx)
    subprocess.run(['systemctl','restart','shortmax-upload'],check=True)
    subprocess.run(['systemctl','reload','nginx'],check=True)
    raise
print('ACCESS_DEPLOYED',str(backup),flush=True)
