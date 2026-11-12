"""Receive the secret on SSH stdin, save privately, and check merchant access."""
import json
import os
import re
from pathlib import Path
import secrets
import sys
import time
from urllib.parse import urlencode
from urllib.request import Request, build_opener

sys.path.insert(0, '/var/lib/shortmax')
from payment_gateway import sign, NoRedirect

payload = json.load(sys.stdin)
secret = payload.get('secret', '')
if not isinstance(secret, str) or not 16 <= len(secret) <= 256 or '*' in secret:
    raise SystemExit('Invalid merchant secret')
target = Path('/var/lib/shortmax/payment-config.json')
settings = json.loads(target.read_text())
if settings.get('mchKey') != '130' or settings.get('gateway') != 'https://tsapi-ruiying.tsqqai.com':
    raise SystemExit('Unexpected merchant configuration')
settings['secret'] = secret
settings['enabled'] = False
temporary = target.with_name(target.name + '.new')
fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
with os.fdopen(fd, 'w') as out:
    json.dump(settings, out)
    out.flush()
    os.fsync(out.fileno())
os.chmod(temporary, 0o600)
os.replace(temporary, target)
params = {'mchKey': settings['mchKey'], 'nonce': secrets.token_hex(16), 'timestamp': str(int(time.time() * 1000))}
params['sign'] = sign(params, secret)
request = Request(settings['gateway'] + '/api/v1/merchant/info?' + urlencode(params), headers={'Accept':'application/json'})
try:
    with build_opener(NoRedirect()).open(request, timeout=20) as response:
        result = json.loads(response.read(1024 * 1024))
    code = str(result.get('code'))
    message = str(result.get('msg', '')).replace(secret, '[redacted]').replace(params['sign'], '[redacted]')[:300]
    info = result.get('data') or {}
    passed = code == '200' and str(info.get('mchKey')) == '130' and info.get('status') == 1 and info.get('paymentStatus') == 1 and info.get('defaultCurrency') == 'CNY'
    print(json.dumps({'secretConfigured':True, 'paymentsEnabled':False, 'gatewayCode':code, 'gatewayMessage':message,
                      'merchantVerified':passed, 'merchantStatus':info.get('status'), 'paymentStatus':info.get('paymentStatus'), 'currency':info.get('defaultCurrency')}, ensure_ascii=False))
except Exception as exc:
    # Never log the signed URL, request data or full exception.
    detail = ''
    if hasattr(exc, 'read'):
        detail = exc.read(4096).decode('utf-8', errors='replace')
        detail = re.sub(r'<[^>]*>', ' ', detail)
        detail = ' '.join(detail.split()).replace(secret, '[redacted]').replace(params['sign'], '[redacted]')[:700]
    print(json.dumps({'secretConfigured':True, 'paymentsEnabled':False, 'merchantVerified':False,
                      'connectionError':type(exc).__name__, 'httpStatus':getattr(exc,'code',None), 'detail':detail,
                      'server':getattr(exc,'headers',{}).get('Server','')}, ensure_ascii=False))
    sys.exit(1)
