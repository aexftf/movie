"""P0000 diagnostic only: no user, membership, reward or production order writes."""
import json
import os
from pathlib import Path
import secrets
import sys
import time
from urllib.request import Request, build_opener
from urllib.error import HTTPError

base = Path('/var/lib/shortmax')
sys.path.insert(0, str(base))
from payment_gateway import sign, NoRedirect

settings = json.loads((base / 'payment-config.json').read_text())
if settings['mchKey'] != '130' or settings['gateway'] != 'https://tsapi-ruiying.tsqqai.com':
    raise SystemExit('Unexpected merchant or gateway')
if 'P0000' in settings.get('channels', {}).values():
    raise SystemExit('Test channel must not be in production channels')
order_id = 'TEST130' + secrets.token_hex(12)
params = {'mchKey':'130', 'product':'P0000', 'mchOrderNo':order_id, 'amount':100,
          'nonce':secrets.token_hex(16), 'timestamp':str(int(time.time()*1000)),
          # Deliberately isolated from /api/payments/notify; no fulfillment route.
          'notifyUrl':settings['publicOrigin'].rstrip('/') + '/api/payments/test-notify',
          'remark':'Integration test only - no membership or balance credit'}
params['sign'] = sign(params, settings['secret'])
record = {'orderId':order_id,'product':'P0000','amountFen':100,'createdAt':time.time(),
          'productionOrderCreated':False,'autoCredit':False}
folder = base / 'payment-test-probes'
folder.mkdir(mode=0o700, exist_ok=True)
record_path = folder / (order_id + '.json')
def save():
    fd=os.open(record_path,os.O_WRONLY|os.O_CREAT|os.O_TRUNC,0o600)
    with os.fdopen(fd,'w') as out: json.dump(record,out,ensure_ascii=False)
save()
request = Request(settings['gateway'] + '/api/v1/payment/init',
                  data=json.dumps(params).encode(), method='POST',
                  headers={'Content-Type':'application/json','Accept':'application/json'})
try:
    with build_opener(NoRedirect()).open(request,timeout=20) as response:
        result=json.load(response)
    info=result.get('data') or {}
    record.update(code=result.get('code'),message=str(result.get('msg','')).replace(settings['secret'],'[redacted]')[:300],
                  status=info.get('payStatus'),serialOrderNo=info.get('serialOrderNo'),
                  payUrl=(info.get('url') or {}).get('payUrl'))
except HTTPError as exc:
    raw=exc.read(8192)
    try: error=json.loads(raw)
    except Exception: error={}
    record.update(httpStatus=exc.code,errorCode=error.get('error_code'),errorName=error.get('error_name'),
                  rayId=error.get('ray_id'),code=error.get('code'),
                  message=str(error.get('msg','')).replace(settings['secret'],'[redacted]')[:300])
except Exception as exc:
    record.update(error=type(exc).__name__,status='UNKNOWN - do not blindly retry')
save()
print(json.dumps(record,ensure_ascii=False))
