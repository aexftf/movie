import ssl, socket, urllib.request, json

ctx = ssl.create_default_context()
ctx.check_hostname = False          # 故意关掉主机名校验，测 SNI/Host 绕过
ctx.verify_mode = ssl.CERT_NONE
opener = urllib.request.build_opener(
    urllib.request.ProxyHandler({}),
    urllib.request.HTTPSHandler(context=ctx))

def raw(host_header, path='/', port=443, sni='38.rqez.cn', method='GET', body=None):
    """用指定 SNI 建 TLS，但发指定 Host 头"""
    s = socket.create_connection(('38.76.188.30', port), timeout=20)
    ss = ctx.wrap_socket(s, server_hostname=sni)
    req = (f'{method} {path} HTTP/1.1\r\nHost: {host_header}\r\n'
           f'User-Agent: probe/1.0\r\nConnection: close\r\n')
    if body is not None:
        req += f'Content-Type: application/json\r\nContent-Length: {len(body)}\r\n'
    req += '\r\n'
    ss.sendall(req.encode() + (body or b''))
    buf = b''
    while True:
        try:
            d = ss.recv(4096)
        except Exception:
            break
        if not d: break
        buf += d
    ss.close()
    line = buf.split(b'\r\n', 1)[0].decode('utf-8', 'replace')
    return line, buf

print('=== 443 端口：换 Host 头是否绕过白名单 / 拿到站点 ===')
cases = [
    ('38.rqez.cn',        '/',                            'GET',  None),
    ('38.rqez.cn',        '/api/payments/notify',         'POST', b'{}'),
    ('38.76.188.30',      '/api/payments/notify',         'POST', b'{}'),
    ('evil.example.com',  '/api/payments/notify',         'POST', b'{}'),
    ('evil.example.com',  '/',                            'GET',  None),
    ('38.rqez.cn.evil.com','/',                           'GET',  None),
]
for hh, p, m, b in cases:
    try:
        line, buf = raw(hh, p, method=m, body=b)
        # 找 server 头
        ht = buf.split(b'\r\n\r\n', 1)[0].decode('utf-8','replace')
        srv = ''
        for l in ht.split('\r\n'):
            if l.lower().startswith('server:'): srv = l.strip()
        print(f'  Host={hh:<22} {m:<4} {p:<24} → {line}   {srv}')
    except Exception as e:
        print(f'  Host={hh:<22} {m:<4} {p:<24} → ❌ {type(e).__name__}: {e}')

print()
print('=== 443 用非 38.rqez.cn 的 SNI（无匹配 server → 应取 default 或失败）===')
for sni in ['evil.example.com', '38.76.188.30', 'localhost']:
    try:
        s = socket.create_connection(('38.76.188.30', 443), timeout=20)
        ss = ctx.wrap_socket(s, server_hostname=sni)
        cert = ss.getpeercert(binary_form=True)
        ss.close()
        print(f'  SNI={sni:<22} → 握手成功，返回证书 {len(cert)} B（说明有默认 server 兜底）')
    except Exception as e:
        print(f'  SNI={sni:<22} → ❌ {type(e).__name__}: {e}')
