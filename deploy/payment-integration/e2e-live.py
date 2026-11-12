"""End-to-end integration test against the live Tianshu gateway (merchant 130).

Covers the full happy path with retries to tolerate transient network flakiness:
  1. merchant account (read-only, proves the secret)
  2. payment init  (order creation)
  3. payment query (order status)
  4. cashier page load

The P0000 test channel is used deliberately: amount 1-2000 fen, no settlement.
It is never added to production channels and never reaches /api/payments/notify,
so no membership, balance or referral reward can be triggered.

Usage: python e2e-live.py --secret <merchant secret>
"""
import argparse
import json
import re
import secrets
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlencode

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from payment_gateway import sign  # noqa: E402

GATEWAY = 'https://tsapi-ruiying.tsqqai.com'
MCH = '130'
PRODUCT = 'P0000'
AMOUNT = 100  # 1 CNY

BROWSER_UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
              '(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')


def call(url, method='GET', headers=None, data=None, timeout=30, tries=3):
    """HTTP call with retry. Returns (status, body_text, error)."""
    last = None
    for attempt in range(tries):
        req = urllib.request.Request(url, data=data, method=method, headers=headers or {})
        try:
            with urllib.request.build_opener().open(req, timeout=timeout) as resp:
                return resp.status, resp.read(262144).decode('utf-8', 'replace'), None
        except urllib.error.HTTPError as exc:
            body = exc.read(262144).decode('utf-8', 'replace')
            cf = '1010' in body or 'browser_signature_banned' in body
            return exc.code, body, {
                'http_status': exc.code,
                'cloudflare_1010': cf,
                'body_head': body[:200],
            }
        except Exception as exc:
            last = f'{type(exc).__name__}: {exc}'
            if attempt < tries - 1:
                time.sleep(2)
    return None, '', {'exception': last, 'retries': tries}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--secret', required=True)
    args = ap.parse_args()
    secret = args.secret.strip()

    base_headers = {'Content-Type': 'application/json', 'Accept': 'application/json',
                    'User-Agent': 'ShortMax/1.0'}
    report = {'gateway': GATEWAY, 'mchKey': MCH, 'product': PRODUCT,
              'amountFen': AMOUNT, 'startedAt': time.strftime('%Y-%m-%d %H:%M:%S')}
    print('=' * 66)
    print(' 四方支付端到端联调（商户 130 / 测试通道 P0000 / 1 元）')
    print('=' * 66)

    # ---- Step 1: read-only account check, proves the secret ----
    print('\n[1/4] 商户账户查询（只读，验证密钥）')
    params = {'mchKey': MCH, 'nonce': secrets.token_hex(16),
              'timestamp': str(int(time.time() * 1000))}
    params['sign'] = sign(params, secret)
    status, body, err = call(GATEWAY + '/api/v1/merchant/account?' + urlencode(params),
                             headers=base_headers)
    print(f'  HTTP {status}')
    print(f'  {body.replace(secret, "[redacted]")[:320]}')
    if err:
        print(f'  失败: {json.dumps(err, ensure_ascii=False)}')
        report['account'] = {'http_status': status, 'error': err}
        _finish(report)
        return 1
    parsed = json.loads(body)
    if str(parsed.get('code')) != '200':
        print('  密钥未通过验证，终止（不下单）')
        report['account'] = {'http_status': status, 'code': parsed.get('code'),
                             'msg': str(parsed.get('msg'))[:200]}
        _finish(report)
        return 1
    merchant = (parsed.get('data') or {}).get('merchant') or {}
    print(f'  >>> 密钥有效 | 商户={merchant.get("mchName")} 状态={merchant.get("status")} '
          f'支付网关={merchant.get("paymentStatus")} 默认币种={merchant.get("defaultCurrency")}')
    report['account'] = {'http_status': status, 'code': '200',
                         'merchantName': merchant.get('mchName'),
                         'merchantStatus': merchant.get('status'),
                         'paymentStatus': merchant.get('paymentStatus')}

    # ---- Step 2: create order ----
    print('\n[2/4] 发起支付（下单）')
    order_no = 'TEST' + MCH + secrets.token_hex(12)
    payload = {'mchKey': MCH, 'product': PRODUCT, 'mchOrderNo': order_no, 'amount': AMOUNT,
               'nonce': secrets.token_hex(16), 'timestamp': str(int(time.time() * 1000)),
               'notifyUrl': 'http://38.76.188.30/api/payments/test-notify',
               'remark': 'Integration test - no membership credit'}
    payload['sign'] = sign(payload, secret)
    status, body, err = call(GATEWAY + '/api/v1/payment/init', method='POST',
                             headers=base_headers,
                             data=json.dumps(payload).encode('utf-8'))
    print(f'  HTTP {status}')
    print(f'  {body.replace(secret, "[redacted]")[:420]}')
    if err:
        print(f'  失败: {json.dumps(err, ensure_ascii=False)}')
        report['order'] = {'http_status': status, 'error': err, 'orderNo': order_no}
        _finish(report)
        return 1
    parsed = json.loads(body)
    if str(parsed.get('code')) != '200':
        print('  下单失败')
        report['order'] = {'http_status': status, 'code': parsed.get('code'),
                           'msg': str(parsed.get('msg'))[:200], 'orderNo': order_no}
        _finish(report)
        return 1
    data = parsed.get('data') or {}
    serial = data.get('serialOrderNo')
    pay_url = ((data.get('url') or {}).get('payUrl'))
    print(f'  >>> 下单成功 | 商户单号={order_no} 平台单号={serial} 状态={data.get("payStatus")}')
    print(f'  >>> 收银台={pay_url}')
    report['order'] = {'http_status': status, 'code': '200', 'orderNo': order_no,
                       'serialOrderNo': serial, 'payStatus': data.get('payStatus'),
                       'payUrl': pay_url, 'amount': data.get('amount')}

    # ---- Step 3: query the order back ----
    print('\n[3/4] 订单查询（回读校验）')
    q = {'mchKey': MCH, 'mchOrderNo': order_no, 'nonce': secrets.token_hex(16),
         'timestamp': str(int(time.time() * 1000))}
    q['sign'] = sign(q, secret)
    status, body, err = call(GATEWAY + '/api/v1/payment/query?' + urlencode(q),
                             headers=base_headers)
    print(f'  HTTP {status}')
    print(f'  {body.replace(secret, "[redacted]")[:320]}')
    if err:
        report['query'] = {'http_status': status, 'error': err}
    else:
        parsed = json.loads(body)
        d = parsed.get('data') or {}
        consistent = (d.get('mchOrderNo') == order_no
                      and d.get('serialOrderNo') == serial
                      and d.get('amount') == AMOUNT)
        print(f'  >>> 查单 code={parsed.get("code")} 状态={d.get("payStatus")} '
              f'金额={d.get("amount")} 一致性={"通过" if consistent else "不符"}')
        report['query'] = {'http_status': status, 'code': str(parsed.get('code')),
                           'payStatus': d.get('payStatus'), 'amount': d.get('amount'),
                           'consistent': consistent}

    # ---- Step 4: cashier page reachability ----
    print('\n[4/4] 收银台页面可达性')
    if pay_url:
        status, body, err = call(pay_url, headers={'User-Agent': BROWSER_UA,
                                                   'Accept': 'text/html,application/xhtml+xml'})
        title = None
        m = re.search(r'<title>(.*?)</title>', body, re.S | re.I)
        if m:
            title = m.group(1).strip()
        print(f'  HTTP {status} 长度={len(body)} 标题={title}')
        report['cashier'] = {'http_status': status, 'length': len(body),
                             'title': title, 'error': err}
        if status == 200:
            print('  >>> 收银台可正常加载')
    else:
        report['cashier'] = {'skipped': 'no payUrl'}

    print('\n' + '=' * 66)
    print(' 结果汇总')
    print('=' * 66)
    ok = (report.get('order', {}).get('code') == '200'
          and report.get('query', {}).get('consistent')
          and report.get('cashier', {}).get('http_status') == 200)
    print(f'  密钥验证 : {"通过" if report.get("account", {}).get("code") == "200" else "未通过"}')
    print(f'  下单     : {"通过" if report.get("order", {}).get("code") == "200" else "未通过"}')
    print(f'  订单查询 : {"通过" if report.get("query", {}).get("consistent") else "未通过"}')
    print(f'  收银台   : {"通过" if report.get("cashier", {}).get("http_status") == 200 else "未通过"}')
    print(f'  全链路   : {"✅ 打通" if ok else "⚠ 部分步骤未通过（见上）"}')
    print('=' * 66)
    _finish(report)
    return 0 if ok else 1


def _finish(report):
    report['finishedAt'] = time.strftime('%Y-%m-%d %H:%M:%S')
    path = f'e2e-report-{time.strftime("%Y%m%d-%H%M%S")}.json'
    with open(path, 'w', encoding='utf-8') as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2)
    print(f'报告已保存: {path}')


if __name__ == '__main__':
    sys.exit(main())
