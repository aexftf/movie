"""Apply provider-confirmed endpoints without exposing credentials or creating orders."""
import json
import os
from pathlib import Path
import secrets
import shutil
import sys
import tempfile
import time
from urllib.parse import urlencode
from urllib.request import Request, build_opener

base = Path('/var/lib/shortmax')
sys.path.insert(0, str(base))
from payment_gateway import sign, NoRedirect

target = base / 'payment-config.json'
settings = json.loads(target.read_text())
if settings.get('mchKey') != '130':
    raise SystemExit('Unexpected merchant')
gateway = 'https://tsapi-ruiying.tsqqai.com'
endpoints = {'init': gateway + '/api/v1/payment/init',
             'query': gateway + '/api/v1/payment/query',
             'account': gateway + '/api/v1/merchant/account'}
backup = Path(tempfile.mkdtemp(prefix='payment-endpoints-backup.', dir=base))
shutil.copy2(target, backup / 'payment-config.json')
settings.update(gateway=gateway, endpoints=endpoints)
temporary = target.with_name(target.name + '.endpoints-new')
fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
with os.fdopen(fd, 'w') as out:
    json.dump(settings, out)
    out.flush()
    os.fsync(out.fileno())
os.replace(temporary, target)
# Existing production code constructs init/query from this same root.
assert settings['gateway'] + '/api/v1/payment/init' == endpoints['init']
assert settings['gateway'] + '/api/v1/payment/query' == endpoints['query']
print(json.dumps({'configured': endpoints, 'paymentsEnabled': settings['enabled'], 'backup': str(backup)}))
params = {'mchKey': '130', 'nonce': secrets.token_hex(16), 'timestamp': str(int(time.time()*1000))}
params['sign'] = sign(params, settings['secret'])
request = Request(settings['endpoints']['account'] + '?' + urlencode(params),
                  headers={'Content-Type': 'application/json', 'Accept': 'application/json'})
try:
    with build_opener(NoRedirect()).open(request, timeout=20) as response:
        result = json.load(response)
    info = result.get('data') or {}
    merchant = info.get('merchant') or {}
    print(json.dumps({'accountQueryCode': result.get('code'),
                      'message': str(result.get('msg','')).replace(settings['secret'],'[redacted]')[:250],
                      'merchantId': merchant.get('mchKey'), 'paymentStatus': merchant.get('paymentStatus')}, ensure_ascii=False))
except Exception as exc:
    detail = {}
    if hasattr(exc, 'read'):
        try: detail = json.loads(exc.read(8192))
        except Exception: pass
    print(json.dumps({'accountQueryError': type(exc).__name__, 'httpStatus': getattr(exc,'code',None),
                      'errorCode': detail.get('error_code'), 'errorName': detail.get('error_name'),
                      'rayId': detail.get('ray_id')}))
with build_opener().open('http://127.0.0.1:3100/api/payments/config', timeout=5) as response:
    print(json.dumps({'livePaymentConfig': json.load(response)}))
