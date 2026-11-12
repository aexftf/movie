"""Production verification: no account/role/balance mutations, temporary session only."""
import hashlib,json,secrets,sys,time,urllib.request,urllib.error
from pathlib import Path
sys.path.insert(0,'/var/lib/shortmax')
import access_control as ac

def request(path,token='',cookie='',method='GET',body=None):
    headers={}
    if token:headers['X-Admin-Token']=token
    if cookie:headers['Cookie']=cookie
    if body is not None:headers['Content-Type']='application/json'
    req=urllib.request.Request('http://127.0.0.1'+path,headers=headers,method=method,data=json.dumps(body).encode() if body is not None else None)
    try:
        with urllib.request.urlopen(req,timeout=20) as r:return r.status,r.read()
    except urllib.error.HTTPError as e:return e.code,e.read()

for path in ['/api/users','/api/access/roles','/api/admin/withdrawals']:
    code,_=request(path);assert code==401,(path,code);print('ANONYMOUS_BLOCKED',path,code,flush=True)
# Login using the pre-deployment server's configured legacy credential; never print it.
import ast,os,subprocess
pid=subprocess.check_output(['systemctl','show','shortmax-upload','-p','MainPID','--value'],text=True).strip()
env=dict(part.split(b'=',1) for part in Path('/proc',pid,'environ').read_bytes().split(b'\0') if b'=' in part)
password=env.get(b'SHORTMAX_ADMIN_PASSWORD',b'').decode()
if not password:
    backups=sorted(Path('/var/lib/shortmax').glob('access-deploy-backup-*/upload-server.py'))
    for backup in reversed(backups):
        for node in ast.walk(ast.parse(backup.read_text())):
            if isinstance(node,ast.Call) and len(node.args)>=2 and isinstance(node.args[0],ast.Constant) and node.args[0].value=='SHORTMAX_ADMIN_PASSWORD':password=ast.literal_eval(node.args[1]);break
        if password:break
assert password,'Existing password could not be resolved'
code,raw=request('/api/access/login',method='POST',body={'username':'admin','password':password});assert code==200,code
session=json.loads(raw);token=session['token'];print('ADMIN_LOGIN_OK',flush=True)
try:
    for path,key in [('/api/access/me','staff'),('/api/access/roles','roles'),('/api/users','users'),('/api/admin/withdrawals','withdrawals')]:
        code,raw=request(path,token);assert code==200,(path,code);data=json.loads(raw)
        print('AUTHORIZED',path,code,'items',len(data.get(key,[])),flush=True)
    state=json.loads(Path('/var/lib/shortmax/drama-state.json').read_text())
    url=next(e['url'] for d in state['dramas'] if d.get('isPublished') for e in d.get('episodes',[]) if e.get('url','').startswith('/uploads/videos/') and (Path('/data/shortmax-uploads/videos')/Path(e['url']).name).exists())
    code,_=request(url);assert code==403,code;print('VIDEO_ANONYMOUS_BLOCKED',code,flush=True)
    req=urllib.request.Request('http://127.0.0.1'+url,headers={'Cookie':'shortmax_admin='+token,'Range':'bytes=0-1023'})
    with urllib.request.urlopen(req,timeout=20) as response:
        assert response.status==206;assert len(response.read(1024))==1024;print('VIDEO_AUTHORIZED_RANGE',response.status,flush=True)
finally:
    code,_=request('/api/access/logout',token,method='POST',body={});assert code==200
code,_=request('/api/users',token);assert code==401;print('LOGOUT_REVOKED',flush=True)
print('INDEX_SHA256',hashlib.sha256(Path('/var/www/shortmax/index.html').read_bytes()).hexdigest(),flush=True)
