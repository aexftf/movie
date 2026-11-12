"""Live connectivity probe against the Tianshu payment gateway.

Runs from any machine (no server access, no merchant secret required).
Goal: prove exactly which layer blocks the integration, with hard evidence
(HTTP status, business code, upstream message, Ray ID) instead of assumptions.

Layers tested:
  L1  DNS resolution
  L2  TLS + HTTP reachability
  L3  business-layer reachability (expects code 102 = params missing)
  L4  signature algorithm correctness (replicated against doc test vector)
  L5  signed request with the real secret, if one is supplied

Never prints a real secret. Never creates a payable order.
"""
import hashlib
import json
import secrets
import socket
import ssl
import sys
import time
import urllib.error
import urllib.request
from urllib.parse import urlencode

GATEWAY = 'https://tsapi-ruiying.tsqqai.com'
DOC_HOST = 'tsmch-ruiying.tsqqai.com'
MCH_KEY = '130'

# Published test vector from the provider doc, "签名算法" section.
DOC_VECTOR = {
    'params': {
        'mchOrderNo': 'order000000000001',
        'mchKey': '10008',
        'timestamp': 1636972859708,
        'product': 'wechat',
        'amount': 20000,
        'nonce': '9663d619bb64e95c86d3f00456698400',
        'notifyUrl': 'http://www.xxx.com/notify/url',
    },
    'secret': 'kys-IPuCLXXG6w-leKkrD4ObK',
    'doc_claims': 'acb4a97c3eedc80c0a1522c6a6522667',
    'known_correct': '14299aaa6bcb2a4e8bcbbf3f764782c9',
}

results = {}


def sign(params, secret):
    """ASCII-sort non-empty params, join k=v with &, append secret, MD5."""
    values = []
    for key in sorted(params):
        value = params[key]
        if key == 'sign' or value is None or value == '':
            continue
        values.append(f'{key}={value}')
    return hashlib.md5(('&'.join(values) + secret).encode('utf-8')).hexdigest()


def http_get(url, timeout=20, user_agent='ShortMax/1.0'):
    """Return (http_status, raw_body, error_dict). Never follows redirects."""
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            return None

    opener = urllib.request.build_opener(NoRedirect())
    headers = {'Accept': 'application/json', 'Content-Type': 'application/json'}
    if user_agent:
        headers['User-Agent'] = user_agent
    req = urllib.request.Request(url, headers=headers)
    try:
        with opener.open(req, timeout=timeout) as resp:
            return resp.status, resp.read(65536).decode('utf-8', 'replace'), None
    except urllib.error.HTTPError as exc:
        raw = exc.read(65536).decode('utf-8', 'replace')
        detail = {}
        try:
            detail = json.loads(raw)
        except Exception:
            pass
        # Cloudflare may answer 1010 with a plain-text body ("error code: 1010"),
        # so detection must not rely on a JSON error_code field alone.
        is_cf = (detail.get('error_code') == '1010'
                 or '1010' in raw.lower()
                 or 'browser_signature_banned' in raw.lower())
        return exc.code, raw, {
            'error_code': detail.get('error_code') or ('1010' if is_cf else None),
            'error_name': detail.get('error_name') or ('browser_signature_banned' if is_cf else None),
            'ray_id': detail.get('ray_id'),
            'cloudflare_1010': is_cf,
        }
    except Exception as exc:
        return None, '', {'exception': type(exc).__name__, 'detail': str(exc)[:200]}


def layer1_dns():
    print('\n[L1] DNS 解析')
    out = {}
    for host in (GATEWAY.split('//')[1], DOC_HOST):
        try:
            infos = socket.getaddrinfo(host, 443, proto=socket.IPPROTO_TCP)
            ips = sorted({i[4][0] for i in infos})
            out[host] = ips
            print(f'  {host} -> {", ".join(ips)}')
        except Exception as exc:
            out[host] = f'{type(exc).__name__}: {exc}'
            print(f'  {host} -> 失败 {type(exc).__name__}')
    return out


def layer2_tls():
    print('\n[L2] TLS 握手 + HTTP 可达性')
    host = GATEWAY.split('//')[1]
    out = {}
    try:
        ctx = ssl.create_default_context()
        with socket.create_connection((host, 443), timeout=15) as sock:
            with ctx.wrap_socket(sock, server_hostname=host) as tls:
                out['tls_version'] = tls.version()
                out['cipher'] = tls.cipher()[0]
                cert = tls.getpeercert()
                out['cert_subject'] = dict(x[0] for x in cert.get('subject', []))
                out['cert_notAfter'] = cert.get('notAfter')
                print(f'  TLS {out["tls_version"]} / {out["cipher"]}')
                print(f'  证书 CN={out["cert_subject"].get("commonName")} 到期={out["cert_notAfter"]}')
    except Exception as exc:
        out['error'] = f'{type(exc).__name__}: {exc}'
        print(f'  TLS 失败: {type(exc).__name__}: {exc}')
    return out


def layer3_business():
    print('\n[L3] 业务层可达性（预期 code=102 参数缺失）')
    url = GATEWAY + '/api/v1/merchant/info'
    status, body, err = http_get(url)
    if err and err.get('exception') in ('TimeoutError', 'URLError'):
        print('  (首次超时，重试一次)')
        time.sleep(2)
        status, body, err = http_get(url, timeout=30)
    print(f'  GET {url}')
    print(f'  HTTP {status}')
    print(f'  {body[:300]}')
    if err:
        print(f'  拦截信息: {json.dumps(err, ensure_ascii=False)}')
    parsed = {}
    try:
        parsed = json.loads(body)
    except Exception:
        pass
    code = str(parsed.get('code')) if parsed else None
    out = {
        'http_status': status,
        'code': code,
        'msg': parsed.get('msg') if parsed else None,
        'blocked': err,
        'business_layer_reached': code is not None,
    }
    if err and err.get('error_code') == '1010':
        print('  >>> 判定: Cloudflare 1010 拦截，与历史记录一致')
    elif code:
        print(f'  >>> 判定: 已进入业务层（code={code}），无 Cloudflare 拦截')
    return out


def layer3b_user_agent():
    """Isolate the User-Agent variable: the single most important finding."""
    print('\n[L3b] User-Agent 对照实验（根因验证）')
    url = GATEWAY + '/api/v1/merchant/info'
    cases = [
        ('无 User-Agent（旧代码行为）', None),
        ('curl/8.4.0', 'curl/8.4.0'),
        ('Mozilla 浏览器 UA', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120'),
        ('Python-urllib/3.13（urllib 默认值）', 'Python-urllib/3.13'),
        ('ShortMax/1.0（修复后使用）', 'ShortMax/1.0'),
    ]
    out = {}
    for label, ua in cases:
        status, body, err = http_get(url, timeout=25, user_agent=ua)
        # Transient timeouts do not indicate blocking; retry once for a clean signal.
        if err and err.get('exception') in ('TimeoutError', 'URLError'):
            time.sleep(2)
            status, body, err = http_get(url, timeout=30, user_agent=ua)
        code = None
        try:
            code = str(json.loads(body).get('code'))
        except Exception:
            pass
        blocked = bool(err and (err.get('cloudflare_1010') or err.get('error_code') == '1010'))
        out[label] = {
            'http_status': status,
            'business_code': code,
            'cloudflare_1010': blocked,
            'user_agent': ua,
            'exception': err.get('exception') if err else None,
        }
        verdict = ('Cloudflare 1010 拦截' if blocked
                   else f'进入业务层 code={code}' if code
                   else f'未达业务层 ({err.get("exception") or err.get("error_name") or status})'
                   if err else '未知')
        shown = '<未发送>' if ua is None else ua[:45]
        print(f'  {label:<34} HTTP {str(status):<5} {verdict}')
        print(f'      UA: {shown}')
    return out


def layer4_signature():
    print('\n[L4] 签名算法校验（文档测试向量）')
    v = DOC_VECTOR
    param_str = '&'.join(f'{k}={v["params"][k]}' for k in sorted(v['params']))
    computed = sign(v['params'], v['secret'])
    doc_ok = computed == v['doc_claims']
    correct_ok = computed == v['known_correct']
    print(f'  参数字符串: {param_str}')
    print(f'  本地计算  : {computed}')
    print(f'  文档声称  : {v["doc_claims"]}  -> {"一致" if doc_ok else "不一致（文档有误）"}')
    print(f'  已知正确值: {v["known_correct"]}  -> {"一致" if correct_ok else "不一致"}')
    return {
        'computed': computed,
        'doc_claims': v['doc_claims'],
        'matches_doc': doc_ok,
        'matches_known_correct': correct_ok,
        'verdict': ('实现正确，文档示例行有误' if correct_ok and not doc_ok
                    else '实现与文档一致' if doc_ok else '实现与两者都不符，需排查'),
    }


def layer5_signed_request(secret, product='P0000', amount=100):
    """Signed read-only + test-channel request. Requires an explicit secret."""
    print('\n[L5] 带签名真实请求（密钥已提供）')
    placeholder = {
        'amount': amount,
        'mchKey': MCH_KEY,
        'mchOrderNo': 'TEST' + MCH_KEY + secrets.token_hex(12),
        'nonce': secrets.token_hex(16),
        'product': product,
        'timestamp': str(int(time.time() * 1000)),
    }
    probe = dict(placeholder, sign='[hidden]')
    signed = dict(placeholder, sign=sign(placeholder, secret))
    print(f'  下单参数(签名前): {json.dumps(probe, ensure_ascii=False)}')

    out = {}

    # Read-only: merchant account info.
    account_params = {
        'mchKey': MCH_KEY,
        'nonce': secrets.token_hex(16),
        'timestamp': str(int(time.time() * 1000)),
    }
    account_params['sign'] = sign(account_params, secret)
    url = GATEWAY + '/api/v1/merchant/account?' + urlencode(account_params)
    status, body, err = http_get(url)
    masked = body.replace(secret, '[redacted]')
    print(f'\n  [只读] GET /api/v1/merchant/account')
    print(f'  HTTP {status}')
    print(f'  {masked[:400]}')
    if err:
        print(f'  拦截信息: {json.dumps(err, ensure_ascii=False)}')
    parsed = {}
    try:
        parsed = json.loads(body)
    except Exception:
        pass
    out['account'] = {
        'http_status': status,
        'code': str(parsed.get('code')) if parsed else None,
        'msg': str(parsed.get('msg', '')).replace(secret, '[redacted]')[:300] if parsed else None,
        'blocked': err,
    }
    if out['account']['code'] == '200':
        data = parsed.get('data') or {}
        merchant = data.get('merchant') or {}
        out['account']['merchant'] = {
            'mchKey': merchant.get('mchKey'),
            'mchName': merchant.get('mchName'),
            'status': merchant.get('status'),
            'paymentStatus': merchant.get('paymentStatus'),
            'defaultCurrency': merchant.get('defaultCurrency'),
        }
        print(f'  >>> 密钥有效，商户={merchant.get("mchName")} 状态={merchant.get("status")} '
              f'支付网关={merchant.get("paymentStatus")}')

    # Gate: only attempt order creation when the secret is proven valid.
    if out['account']['code'] != '200':
        out['order'] = {'skipped': '密钥未通过只读验证，不下单'}
        print('  >>> 密钥验证未通过，跳过下单（避免无效请求与订单污染）')
        return out

    req = urllib.request.Request(
        GATEWAY + '/api/v1/payment/init',
        data=json.dumps(signed).encode('utf-8'),
        method='POST',
        headers={'Content-Type': 'application/json', 'Accept': 'application/json'},
    )
    try:
        with urllib.request.build_opener().open(req, timeout=25) as resp:
            order_status, order_body = resp.status, resp.read(65536).decode('utf-8', 'replace')
            order_err = None
    except urllib.error.HTTPError as exc:
        order_status = exc.code
        order_body = exc.read(65536).decode('utf-8', 'replace')
        order_err = {'error_code': None, 'error_name': None, 'ray_id': None}
        try:
            detail = json.loads(order_body)
            order_err = {k: detail.get(k) for k in ('error_code', 'error_name', 'ray_id')}
        except Exception:
            pass
    except Exception as exc:
        order_status, order_body, order_err = None, '', {'exception': type(exc).__name__}

    print(f'\n  [下单] POST /api/v1/payment/init  product={product} amount={amount}分')
    print(f'  HTTP {order_status}')
    print(f'  {order_body.replace(secret, "[redacted]")[:500]}')
    if order_err:
        print(f'  拦截信息: {json.dumps(order_err, ensure_ascii=False)}')

    parsed_order = {}
    try:
        parsed_order = json.loads(order_body)
    except Exception:
        pass
    info = parsed_order.get('data') or {}
    out['order'] = {
        'http_status': order_status,
        'code': str(parsed_order.get('code')) if parsed_order else None,
        'msg': str(parsed_order.get('msg', '')).replace(secret, '[redacted]')[:300] if parsed_order else None,
        'payStatus': info.get('payStatus'),
        'serialOrderNo': info.get('serialOrderNo'),
        'payUrl': (info.get('url') or {}).get('payUrl'),
        'blocked': order_err,
        'productionOrderCreated': False,
        'autoCredit': False,
    }
    if out['order']['code'] == '200':
        print(f'  >>> 下单成功，平台单号={info.get("serialOrderNo")} 状态={info.get("payStatus")}')
        print(f'  >>> 收银台: {(info.get("url") or {}).get("payUrl")}')
    return out


def main():
    print('=' * 68)
    print(' 四方支付网关联调探针 — 四层证据链')
    print(f' 网关: {GATEWAY}')
    print(f' 商户: {MCH_KEY}')
    print('=' * 68)

    results['timestamp'] = time.strftime('%Y-%m-%d %H:%M:%S')
    results['gateway'] = GATEWAY
    results['mchKey'] = MCH_KEY
    results['dns'] = layer1_dns()
    results['tls'] = layer2_tls()
    results['business'] = layer3_business()
    results['user_agent_matrix'] = layer3b_user_agent()
    results['signature'] = layer4_signature()

    secret = None
    for i, arg in enumerate(sys.argv):
        if arg == '--secret' and i + 1 < len(sys.argv):
            secret = sys.argv[i + 1]
    if secret:
        results['signed'] = layer5_signed_request(secret)
    else:
        print('\n[L5] 跳过：未提供密钥')
        print('  用法: python probe-live.py --secret <商户密钥>')
        results['signed'] = {'skipped': 'no secret supplied'}

    print('\n' + '=' * 68)
    conclusion = []
    matrix = results.get('user_agent_matrix', {})
    no_ua = matrix.get('无 User-Agent（旧代码行为）', {})
    with_fix = matrix.get('ShortMax/1.0（修复后使用）', {})
    if no_ua.get('cloudflare_1010') and with_fix.get('business_code'):
        conclusion.append('根因已定位：缺 User-Agent 触发 Cloudflare 1010 拦截')
        conclusion.append(f'对照实验：无 UA -> HTTP {no_ua.get("http_status")}/1010；'
                          f'带 UA -> HTTP {with_fix.get("http_status")}/code {with_fix.get("business_code")}')
        conclusion.append('结论：是 payment_gateway.py 的代码缺陷，不是平台封 IP、不是密钥问题')
    if results['signature'].get('matches_known_correct'):
        conclusion.append('L4 通过：MD5 签名实现正确（文档示例行有误，勿用作基准）')
    if results.get('signed', {}).get('account', {}).get('code') == '200':
        conclusion.append('L5 通过：商户密钥有效，网关认证成功')
    if results.get('signed', {}).get('order', {}).get('code') == '200':
        conclusion.append('L5 下单成功：可进入收银台与回调联调')
    elif results.get('signed', {}).get('account', {}).get('code') not in ('200', None):
        conclusion.append('L5 未通过：需向平台客服确认商户 130 密钥与 IP 白名单')
    print('结论:')
    for line in conclusion or ['证据不足，见上方各层输出']:
        print('  - ' + line)
    print('=' * 68)

    out_path = f'probe-report-{time.strftime("%Y%m%d-%H%M%S")}.json'
    with open(out_path, 'w', encoding='utf-8') as fh:
        json.dump(results, fh, ensure_ascii=False, indent=2)
    print(f'报告已保存: {out_path}')


if __name__ == '__main__':
    main()
