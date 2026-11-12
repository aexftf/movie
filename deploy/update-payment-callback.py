import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import sys
import time
import secrets
from urllib.request import Request, build_opener
from urllib.parse import urlencode

base = Path('/var/lib/shortmax')
snippet = Path('/etc/nginx/snippets/shortmax-payments.conf')
config = base / 'payment-config.json'
backup = Path(tempfile.mkdtemp(prefix='callback-ip-backup.', dir=base))
os.chmod(backup, 0o700)
shutil.copy2(snippet, backup / 'nginx.conf')
shutil.copy2(config, backup / 'config.json')
old = snippet.read_text()
if 'allow 95.40.200.4;' not in old and 'allow 95.40.200.47;' not in old:
    raise SystemExit('Unexpected callback configuration')
settings = json.loads(config.read_text())
settings['callbackIPs'] = ['95.40.103.220','43.199.86.186','95.40.162.78','95.40.200.47']
try:
    snippet.write_text(old.replace('allow 95.40.200.4;', 'allow 95.40.200.47;'))
    subprocess.run(['nginx','-t'], check=True)
    temp = config.with_suffix('.callback-new')
    fd = os.open(temp, os.O_WRONLY|os.O_CREAT|os.O_TRUNC, 0o600)
    with os.fdopen(fd,'w') as out:
        json.dump(settings,out)
    os.replace(temp,config)
    subprocess.run(['systemctl','reload','nginx'],check=True)
except Exception:
    shutil.copy2(backup/'nginx.conf',snippet)
    shutil.copy2(backup/'config.json',config)
    subprocess.run(['systemctl','reload','nginx'],check=False)
    raise
print(json.dumps({'callbackUpdated':True,'callbackIPs':settings['callbackIPs'],'backup':str(backup),'paymentsEnabled':settings['enabled']}))
sys.path.insert(0,str(base))
from payment_gateway import sign, NoRedirect
params={'mchKey':settings['mchKey'],'nonce':secrets.token_hex(16),'timestamp':str(int(time.time()*1000))}
params['sign']=sign(params,settings['secret'])
request=Request(settings['gateway']+'/api/v1/merchant/info?'+urlencode(params),headers={'Accept':'application/json'})
try:
    with build_opener(NoRedirect()).open(request,timeout=20) as response:
        result=json.load(response)
    info=result.get('data') or {}
    print(json.dumps({'gatewayCode':result.get('code'),'message':str(result.get('msg','')).replace(settings['secret'],'[redacted]')[:250],
        'merchantId':info.get('mchKey'),'merchantStatus':info.get('status'),'paymentStatus':info.get('paymentStatus')},ensure_ascii=False))
except Exception as exc:
    detail={}
    if hasattr(exc,'read'):
        try: detail=json.loads(exc.read(8192))
        except Exception: pass
    print(json.dumps({'gatewayError':type(exc).__name__,'httpStatus':getattr(exc,'code',None),
        'errorCode':detail.get('error_code'),'errorName':detail.get('error_name'),'rayId':detail.get('ray_id')},ensure_ascii=False))
