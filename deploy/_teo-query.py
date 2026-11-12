#!/usr/bin/env python3
"""
EdgeOne 只读诊断（TC3-HMAC-SHA256 签名，纯标准库）

用法：
    set TEO_SECRET_ID=xxx
    set TEO_SECRET_KEY=yyy
    python _teo-query.py

只调用只读接口，不会修改任何配置。
密钥只从环境变量读取，不写入任何文件。
"""
import os
import sys
import json
import time
import hmac
import hashlib
import urllib.request

HOST = 'teo.tencentcloudapi.com'
SERVICE = 'teo'
VERSION = '2022-09-01'
ACTION_TIMEOUT = 30


def _hmac(key: bytes, msg: str) -> bytes:
    return hmac.new(key, msg.encode('utf-8'), hashlib.sha256).digest()


def call(action: str, payload: dict, secret_id: str, secret_key: str, region: str = '') -> dict:
    body = json.dumps(payload, separators=(',', ':'))
    ts = int(time.time())
    date = time.strftime('%Y-%m-%d', time.gmtime(ts))

    canonical_headers = 'content-type:application/json; charset=utf-8\nhost:%s\n' % HOST
    signed_headers = 'content-type;host'
    hashed_payload = hashlib.sha256(body.encode('utf-8')).hexdigest()
    canonical_request = '\n'.join([
        'POST', '/', '', canonical_headers, signed_headers, hashed_payload
    ])

    credential_scope = '%s/%s/tc3_request' % (date, SERVICE)
    string_to_sign = '\n'.join([
        'TC3-HMAC-SHA256', str(ts), credential_scope,
        hashlib.sha256(canonical_request.encode('utf-8')).hexdigest()
    ])

    k_date = _hmac(('TC3' + secret_key).encode('utf-8'), date)
    k_service = _hmac(k_date, SERVICE)
    k_signing = _hmac(k_service, 'tc3_request')
    signature = hmac.new(k_signing, string_to_sign.encode('utf-8'), hashlib.sha256).hexdigest()

    auth = ('TC3-HMAC-SHA256 Credential=%s/%s, SignedHeaders=%s, Signature=%s'
            % (secret_id, credential_scope, signed_headers, signature))

    headers = {
        'Authorization': auth,
        'Content-Type': 'application/json; charset=utf-8',
        'Host': HOST,
        'X-TC-Action': action,
        'X-TC-Version': VERSION,
        'X-TC-Timestamp': str(ts),
    }
    if region:
        headers['X-TC-Region'] = region

    req = urllib.request.Request('https://' + HOST, data=body.encode('utf-8'),
                                 headers=headers, method='POST')
    opener = urllib.request.build_opener()
    with opener.open(req, timeout=ACTION_TIMEOUT) as resp:
        return json.loads(resp.read().decode('utf-8'))


def show(title: str, data) -> None:
    print('\n=== %s ===' % title)
    print(json.dumps(data, ensure_ascii=False, indent=2)[:4000])


def main() -> int:
    sid = os.environ.get('TEO_SECRET_ID', '').strip()
    skey = os.environ.get('TEO_SECRET_KEY', '').strip()
    if not sid or not skey:
        print('缺少 TEO_SECRET_ID / TEO_SECRET_KEY 环境变量')
        return 2

    try:
        zones = call('DescribeZones', {}, sid, skey)
    except Exception as e:
        print('调用失败:', e)
        return 1

    resp = zones.get('Response', {})
    if 'Error' in resp:
        show('DescribeZones 报错', resp['Error'])
        return 1

    zone_list = resp.get('Zones') or []
    print('站点数量:', len(zone_list))
    for z in zone_list:
        print('  ZoneId=%s  Name=%s  Status=%s' % (z.get('ZoneId'), z.get('ZoneName'), z.get('Status')))

    if not zone_list:
        print('没有可访问的站点 —— 检查子账号权限是否包含 QcloudTEOReadOnlyAccess')
        return 1

    zone_id = zone_list[0].get('ZoneId')

    # 加速域名（看回源协议 / 回源 Host / 源站组）
    try:
        show('DescribeAccelerationDomains', call('DescribeAccelerationDomains',
             {'ZoneId': zone_id, 'Offset': 0, 'Limit': 20}, sid, skey).get('Response'))
    except Exception as e:
        print('DescribeAccelerationDomains 失败:', e)

    # 源站组 —— 重点看有几个 IP，是否残留旧 IP
    try:
        show('DescribeOriginGroup', call('DescribeOriginGroup',
             {'ZoneId': zone_id, 'Offset': 0, 'Limit': 20}, sid, skey).get('Response'))
    except Exception as e:
        print('DescribeOriginGroup 失败:', e)

    # 安全策略（WAF / CC / 速率限制）
    try:
        show('DescribeSecurityPolicy', call('DescribeSecurityPolicy',
             {'ZoneId': zone_id}, sid, skey).get('Response'))
    except Exception as e:
        print('DescribeSecurityPolicy 失败:', e)

    return 0


if __name__ == '__main__':
    sys.exit(main())
