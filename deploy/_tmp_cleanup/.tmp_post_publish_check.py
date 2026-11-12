import ssl, urllib.request, json

ctx = ssl.create_default_context()
opener = urllib.request.build_opener(
    urllib.request.ProxyHandler({}),
    urllib.request.HTTPSHandler(context=ctx))

def probe(name, url, minb=0, expect_contains=None):
    h = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120'}
    req = urllib.request.Request(url, headers=h)
    try:
        with opener.open(req, timeout=30) as r:
            b = r.read()
            flag = 'OK' if len(b) >= minb else '!! 偏小'
            extra = ''
            if expect_contains is not None:
                hit = expect_contains.encode() in b
                extra = '  含"%s":%s' % (expect_contains, '✓' if hit else '✗ 缺失!')
                if not hit: flag = '!! 内容不符'
            print('  %-30s HTTPS %s %8d B  %s%s' % (name, r.status, len(b), flag, extra))
            return b
    except Exception as e:
        print('  %-30s ❌ %s: %s' % (name, type(e).__name__, e))
        return b''

print('=== HTTPS 发布后回归 ===')
b = probe('首页', 'https://38.rqez.cn/', 1900)
probe('下载页', 'https://38.rqez.cn/download.html', 8000, 'downloads/ShortMax')
probe('APK v1.0.6', 'https://38.rqez.cn/downloads/ShortMax-v1.0.6.apk', 16000)
probe('iOS 描述文件', 'https://38.rqez.cn/shortmax.mobileconfig', 10000, 'https://38.rqez.cn/#/pages/index/index')
probe('网络自检页', 'https://38.rqez.cn/net-check.html', 7000, "location.origin + '/'")
probe('PWA 清单', 'https://38.rqez.cn/shortmax.webmanifest', 500)
probe('图标 app-icon-192', 'https://38.rqez.cn/app-icon-192.png', 10000)

print()
print('=== 主程序 JS 里邀请文案 ===')
# 先从 index.html 找主 JS
import re
m = re.search(rb'src="(/assets/index-[^"]+\.js)"', b)
if m:
    jsurl = 'https://38.rqez.cn' + m.group(1).decode()
    js = probe('主程序 JS', jsurl, 300000)
else:
    print('  未找到主 JS 引用')

print()
print('=== HTTP 仍并存可用 ===')
for name, url in [('http 首页', 'http://38.rqez.cn/'),
                  ('http 下载页', 'http://38.rqez.cn/download.html'),
                  ('http 挑战目录', 'http://38.rqez.cn/.well-known/acme-challenge/testfile')]:
    probe(name, url, 0)

print()
print('=== 邀请页 JS 是否含 https 文案 ===')
import urllib.request as ur
# 邀请页是懒加载 chunk，从 assets 目录猜不到名字，改为直接抓已知 chunk
