import ssl, urllib.request, hashlib, zipfile, io

ctx = ssl.create_default_context()
opener = urllib.request.build_opener(
    urllib.request.ProxyHandler({}),
    urllib.request.HTTPSHandler(context=ctx))

LOCAL_SHA = '11a42772ab70eab2c20cb7567b81cf61844789ba864d1b2e159b43c347bcc20e'

def get(name, url, minb=0):
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 Chrome/120 Mobile'})
    try:
        with opener.open(req, timeout=40) as r:
            b = r.read()
            print('  %-34s %s %8d B  %s' % (name, r.status, len(b), 'OK' if len(b) >= minb else '!! 偏小'))
            return b, dict(r.headers)
    except Exception as e:
        print('  %-34s ❌ %s: %s' % (name, type(e).__name__, e))
        return b'', {}

print('=== HTTPS 外网端到端 ===')
b_dl, h_dl = get('下载页', 'https://38.rqez.cn/download.html', 8000)
print('    → 页面引用:', [l for l in b_dl.decode('utf-8','replace').split('\n') if 'ShortMax-v1.0.7' in l][:1] or '(未找到)')

b_apk, h_apk = get('APK v1.0.7', 'https://38.rqez.cn/downloads/ShortMax-v1.0.7.apk', 16000)

print()
print('=== APK 完整性与可解析性 ===')
sha = hashlib.sha256(b_apk).hexdigest()
print('  本地 SHA256 :', LOCAL_SHA)
print('  外网 SHA256 :', sha)
print('  一致性      :', '✅ 完全一致' if sha == LOCAL_SHA else '❌ 不一致！')
print('  Content-Type:', h_apk.get('Content-Type'))
print('  Content-Disp:', h_apk.get('Content-Disposition'))
print('  Accept-Ranges:', h_apk.get('Accept-Ranges'))

try:
    z = zipfile.ZipFile(io.BytesIO(b_apk))
    bad = z.testzip()
    print('  ZIP 结构    :', '✅ 完好' if bad is None else f'❌ 损坏于 {bad}')
    print('  包内文件    :', [n for n in z.namelist() if n.endswith('.dex') or n.endswith('.xml') or n.endswith('.arsc')])
except Exception as e:
    print('  ZIP 结构    : ❌', e)

print()
print('=== 旧版本仍可下载（不破坏老用户）===')
for v in ['1.0.5', '1.0.6']:
    get(f'APK v{v}', f'https://38.rqez.cn/downloads/ShortMax-v{v}.apk', 16000)

print()
print('=== HTTP 并存 ===')
for name, url in [('http 下载页', 'http://38.rqez.cn/download.html'),
                  ('http APK 1.0.7', 'http://38.rqez.cn/downloads/ShortMax-v1.0.7.apk')]:
    get(name, url, 8000)
