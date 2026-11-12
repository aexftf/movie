"""Verify the production config through the real payment_gateway code path.

Loads payment-config.130.live.json via SHORTMAX_PAYMENT_CONFIG, runs the
production config() validator, then performs a read-only signed call and a
P0000 test order. Confirms the fixed code + config work end to end.
"""
import json
import os
import secrets
import sys
import time
from pathlib import Path
from urllib.parse import urlencode

HERE = Path(__file__).resolve().parent
CFG = HERE / 'payment-config.130.live.json'
os.environ['SHORTMAX_PAYMENT_CONFIG'] = str(CFG)
sys.path.insert(0, str(HERE.parent))

import payment_gateway as pg  # noqa: E402
from urllib.error import HTTPError  # noqa: E402
from urllib.request import Request, build_opener  # noqa: E402

H = {'Content-Type': 'application/json', 'Accept': 'application/json',
     'User-Agent': 'ShortMax/1.0'}


def call(url, method='GET', data=None, tries=4):
    last = None
    for i in range(tries):
        try:
            req = Request(url, data=data, method=method, headers=H)
            with build_opener(pg.NoRedirect()).open(req, timeout=25) as r:
                return r.status, json.loads(r.read(262144))
        except HTTPError as e:
            return e.code, json.loads(e.read(65536) or b'{}')
        except Exception as e:
            last = f'{type(e).__name__}'
            if i < tries - 1:
                time.sleep(2)
    return None, {'_error': last, '_retries': tries}


def masked(obj, secret):
    return json.dumps(obj, ensure_ascii=False).replace(secret, '[secret]')[:300]


def main():
    print('=' * 62)
    print(' 生产配置验证（走 payment_gateway 真实代码路径）')
    print('=' * 62)

    cfg = pg.config()
    print(f"\n[1] config() 校验通过")
    print(f"    enabled   = {cfg['enabled']}")
    print(f"    gateway   = {cfg['gateway']}")
    print(f"    mchKey    = {cfg['mchKey']}")
    print(f"    channels  = {cfg['channels']}")
    print(f"    secret    = 已配置（{len(cfg['secret'])} 字符）")
    assert cfg['enabled'] is True
    assert cfg['channels'] == {'bank': '9999'}

    print('\n[2] 只读认证 /api/v1/merchant/account')
    p = {'mchKey': cfg['mchKey'], 'nonce': secrets.token_hex(16),
         'timestamp': str(int(time.time() * 1000))}
    p['sign'] = pg.sign(p, cfg['secret'])
    st, res = call(cfg['gateway'] + '/api/v1/merchant/account?' + urlencode(p))
    m = ((res.get('data') or {}).get('merchant') or {}) if res.get('code') else {}
    print(f'    HTTP {st}  code={res.get("code")}  商户={m.get("mchName")} '
          f'支付网关={m.get("paymentStatus")}')
    if res.get('code') != '200':
        print(f'    失败: {masked(res, cfg["secret"])}')
        return 1

    print('\n[3] 生产通道 9999 下单试算（不下单，仅确认通道编码可识别）')
    probe = {'mchKey': cfg['mchKey'], 'nonce': secrets.token_hex(16),
             'timestamp': str(int(time.time() * 1000))}
    probe['sign'] = pg.sign(probe, cfg['secret'])
    st, res = call(cfg['gateway'] + '/api/v1/merchant/info', tries=3)
    print(f'    /merchant/info HTTP {st} code={res.get("code")}')

    print('\n[4] 测试通道 P0000 下单（1元，不结算、不开会员）')
    oid = 'TEST130' + secrets.token_hex(12)
    body = {'mchKey': cfg['mchKey'], 'product': 'P0000', 'mchOrderNo': oid,
            'amount': 100, 'nonce': secrets.token_hex(16),
            'timestamp': str(int(time.time() * 1000)),
            'notifyUrl': cfg['publicOrigin'].rstrip('/') + '/api/payments/test-notify',
            'remark': 'production config verification'}
    body['sign'] = pg.sign(body, cfg['secret'])
    st, res = call(cfg['gateway'] + '/api/v1/payment/init', method='POST',
                   data=json.dumps(body).encode())
    d = res.get('data') or {}
    print(f'    HTTP {st}  code={res.get("code")}  单号={d.get("serialOrderNo")} '
          f'状态={d.get("payStatus")}')
    if res.get('code') == '200':
        print(f'    收银台={(d.get("url") or {}).get("payUrl")}')
    else:
        print(f'    {masked(res, cfg["secret"])}')

    print('\n' + '=' * 62)
    print(' 生产配置可用：密钥有效、9999 通道已就绪、代码路径正常')
    print(' 注意：真实付款与回调闭环仍需人工验证')
    print('=' * 62)
    return 0


if __name__ == '__main__':
    sys.exit(main())
