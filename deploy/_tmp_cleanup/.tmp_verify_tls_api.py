import ssl, urllib.request, json, sys

ctx = ssl.create_default_context()
opener = urllib.request.build_opener(
    urllib.request.ProxyHandler({}),
    urllib.request.HTTPSHandler(context=ctx))

def probe(name, url, method='GET', data=None, headers=None):
    h = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120'}
    if headers: h.update(headers)
    req = urllib.request.Request(url, data=data, headers=h, method=method)
    try:
        with opener.open(req, timeout=30) as r:
            b = r.read()
            print(' %-28s %s %-6s %6d B  %s' % (name, 'HTTPS', r.status, len(b), (b[:70].decode('utf-8','replace').replace('\n',' '))))
            return r.status, b
    except urllib.error.HTTPError as e:
        b = e.read()
        print(' %-28s %s %-6s %6d B  %s' % (name, 'HTTPS', e.code, len(b), (b[:70].decode('utf-8','replace').replace('\n',' '))))
        return e.code, b
    except Exception as e:
        print(' %-28s %s ❌ %s: %s' % (name, 'HTTPS', type(e).__name__, e))
        return None, b''

print('=== HTTPS 关键接口回归 ===')
probe('首页',        'https://38.rqez.cn/')
probe('下载页',      'https://38.rqez.cn/download.html')
probe('APK 下载',    'https://38.rqez.cn/downloads/ShortMax-v1.0.6.apk')
probe('iOS 描述文件', 'https://38.rqez.cn/shortmax.mobileconfig')
probe('PWA 清单',    'https://38.rqez.cn/shortmax.webmanifest')
probe('网络自检页',   'https://38.rqez.cn/net-check.html')
print()
print('=== 支付接口（HTTPS）===')
probe('支付配置(公开)', 'https://38.rqez.cn/api/payments/config')
probe('下单(无鉴权)',   'https://38.rqez.cn/api/payments/orders', 'POST',
      json.dumps({'level':'diamond','method':'bank'}).encode(),
      {'Content-Type':'application/json'})
print()
print('=== 回调白名单（HTTPS，本机 IP 不在名单 → 应 403）===')
probe('notify 回调',    'https://38.rqez.cn/api/payments/notify', 'POST',
      b'{}', {'Content-Type':'application/json'})
print()
print('=== 媒体鉴权路径（HTTPS）===')
probe('视频(未鉴权)',   'https://38.rqez.cn/uploads/videos/nonexistent-xyz.mp4')
