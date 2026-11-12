"""Read-only configuration audit. Never print the stored merchant secret."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
from urllib.request import urlopen

base=Path('/var/lib/shortmax')
settings=json.loads((base/'payment-config.json').read_text())
expected=json.load(sys.stdin)
root='https://tsapi-ruiying.tsqqai.com'
urls={'init':root+'/api/v1/payment/init','query':root+'/api/v1/payment/query','account':root+'/api/v1/merchant/account'}
ips=['95.40.103.220','43.199.86.186','95.40.162.78','95.40.200.47']
snippet=Path('/etc/nginx/snippets/shortmax-payments.conf').read_text()
source=(base/'payment_gateway.py').read_text()
checks={
 'merchant130':settings.get('mchKey')=='130',
 'secretMatchesProvided':hashlib.sha256(settings.get('secret','').encode()).hexdigest()==expected['secretHash'],
 'privateConfigPermissions':oct((base/'payment-config.json').stat().st_mode & 0o777)=='0o600',
 'gatewayMatches':settings.get('gateway')==root,
 'endpointsMatch':settings.get('endpoints')==urls,
 'productionCodeUsesConfirmedPaths':"settings['gateway'].rstrip('/') + '/api/v1/payment/' + path" in source,
 'callbackConfigMatches':settings.get('callbackIPs')==ips,
 'callbackNginxIPsMatch':set(re.findall(r'allow ([0-9.]+);',snippet))==set(ips+['127.0.0.1']),
 'callbackIncluded': 'include /etc/nginx/snippets/shortmax-payments.conf;' in Path('/etc/nginx/sites-enabled/shortmax').read_text(),
 'callbackPathPresent':'location = /api/payments/notify' in snippet,
 'signatureAndAmountChecks':all(x in source for x in ['hmac.compare_digest','realAmount',"state == 'SUCCESS'", "order['status'] == 'SUCCESS'"]),
 'formalChannel9999':settings.get('channels')=={'bank':'9999'},
 'testChannelNotExposed':'P0000' not in settings.get('channels',{}).values(),
 'paymentsDisabled':settings.get('enabled') is False,
}
nginx=subprocess.run(['nginx','-t'],capture_output=True)
checks['nginxConfigValid']=nginx.returncode==0
checks['serviceActive']=subprocess.run(['systemctl','is-active','--quiet','shortmax-upload']).returncode==0
with urlopen('http://127.0.0.1/api/payments/config',timeout=5) as result:
 checks['publicPaymentEntryDisabled']=json.load(result)=={'enabled':False,'methods':[]}
probes=[]
for path in (base/'payment-test-probes').glob('TEST130*.json'):
 d=json.loads(path.read_text())
 probes.append({k:d.get(k) for k in ['orderId','product','amountFen','autoCredit','httpStatus','errorCode','rayId']})
print(json.dumps({'checks':checks,'allChecksPass':all(checks.values()),'endpoints':urls,
 'callbackUrl':settings.get('publicOrigin','')+'/api/payments/notify','testProbes':probes},ensure_ascii=False))
