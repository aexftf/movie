import ssl, socket, json, sys, urllib.request

HOST = '38.rqez.cn'
ctx = ssl.create_default_context()  # 用系统 CA 严格校验
try:
    with socket.create_connection((HOST, 443), timeout=20) as sock:
        with ctx.wrap_socket(sock, server_hostname=HOST) as ss:
            cert = ss.getpeercert()
            ver = ss.version()
            cipher = ss.cipher()
except Exception as e:
    print('TLS 失败:', type(e).__name__, e)
    sys.exit(1)

print('=== TLS 握手 ===')
print('协议版本 :', ver)
print('加密套件 :', cipher[0], '(%s bits)' % cipher[2])
print()
print('=== 证书主体 ===')
for rdn in cert.get('subject', ()):
    for k, v in rdn:
        print(' subject.%s = %s' % (k, v))
for rdn in cert.get('issuer', ()):
    for k, v in rdn:
        print(' issuer.%s  = %s' % (k, v))
print(' 生效 from :', cert.get('notBefore'))
print(' 到期  to  :', cert.get('notAfter'))
print(' SAN       :', [v for k, v in cert.get('subjectAltName', ())])
print()
print('=== 严格校验结论 ===')
print(' ✅ 证书链验证通过（ssl.create_default_context 无报错）')
print(' ✅ 主机名匹配:', HOST in [v for k, v in cert.get('subjectAltName', ())])

# HTTP 层验证
urllib.request.install_opener(urllib.request.build_opener(
    urllib.request.ProxyHandler({}),
    urllib.request.HTTPSHandler(context=ctx)))

TARGETS = [
    ('https 首页',        'https://38.rqez.cn/',                          1500),
    ('https 主程序 JS',   'https://38.rqez.cn/assets/index-CvvbD79L.js',  300000),
    ('https 样式 CSS',    'https://38.rqez.cn/assets/uni.732cbc69.css',   20000),
    ('https API 配置',    'https://38.rqez.cn/api/payments/config',        10),
    ('http  首页(保留)',  'http://38.rqez.cn/',                           1500),
    ('http  挑战目录',    'http://38.rqez.cn/.well-known/acme-challenge/testfile', 10),
]
print()
print('=== 端到端抓取（严格校验证书）===')
for name, url, minb in TARGETS:
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120'})
        with urllib.request.urlopen(req, timeout=30) as r:
            body = r.read()
            ok = len(body) >= minb
            print(' %-16s HTTP %s  %7d B  %s' % (name, r.status, len(body), 'OK' if ok else '(偏小!)'))
    except Exception as e:
        print(' %-16s ❌ %s: %s' % (name, type(e).__name__, e))
