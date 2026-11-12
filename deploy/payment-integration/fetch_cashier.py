import ssl, urllib.request

URL = ("https://iz8nx.onepaycheckout.top/pay/l/MDmvSXh58VaOH3OzPYsLaQ"
       "?t=1790603161957&s=9tC6C7Xn16FpHBLsetUpr4iPfERjuSiGR5qFCA9-WEw")

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE

req = urllib.request.Request(URL, headers={
    'User-Agent': 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
    'Accept-Language': 'zh-CN,zh;q=0.9',
})

try:
    with urllib.request.urlopen(req, timeout=30, context=ctx) as r:
        html = r.read().decode('utf-8', 'replace')
        print('HTTP', r.status, '| 字节数', len(html))
        print('最终URL:', r.url)
        with open('cashier-snapshot.html', 'w', encoding='utf-8') as f:
            f.write(html)
except Exception as e:
    print('失败:', type(e).__name__, e)
