import json, sys
sys.path.insert(0, '..')
import os
os.environ['SHORTMAX_PAYMENT_CONFIG'] = os.path.abspath('payment-config.130.live.json')
from payment_gateway import call_gateway, config

settings = config()
for oid in ['SMdd63999a935762db9711e169eba328e5',
            'SMd958fe758f653239a8a4e7fa0d4e6ee5',
            'SM1c3979c3b14b1ee5427924517053fd10']:
    try:
        r = call_gateway(settings, 'query', {'mchOrderNo': oid}, 'GET')
        print('订单', oid)
        print('  payStatus :', r.get('payStatus'))
        print('  code      :', r.get('code'), '|', r.get('msg'))
        print('  serial    :', r.get('serialOrderNo'))
        print('  url       :', r.get('url'))
        print('  realAmount:', r.get('realAmount'))
        print()
    except Exception as e:
        print('订单', oid, '查询异常:', type(e).__name__, e)
        print()
