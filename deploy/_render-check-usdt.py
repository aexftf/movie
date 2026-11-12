"""充值页「U 充值」真实渲染验证（零副作用）。

在**真实生产前端产物**（https://dx70.axeb.cn）上渲染充值页，
/api/payments/config 用 route 拦截 mock（只给 wechat/alipay），绝不碰生产数据、不创建订单。

产出：U 充值面板截图 + 二维码解码结果。
"""
import pathlib
import sys

import cv2
import numpy as np
from playwright.sync_api import sync_playwright

BASE = 'https://dx70.axeb.cn'
HERE = pathlib.Path(__file__).parent
OUT = HERE / '_render-usdt-recharge.png'

ADDR = 'TNPA5p57ocXN8uBzqcZH5mZoULbR639c8V'
CONFIG = {'enabled': True, 'methods': ['wechat', 'alipay'],
          'methodLabels': {'wechat': '微信支付', 'alipay': '支付宝'}}

results = []


def check(label, ok, extra=''):
    results.append((label, ok, extra))
    print('    %s %s%s' % ('✓' if ok else '✗', label, ('  -> ' + str(extra)) if extra else ''))


with sync_playwright() as pw:
    browser = pw.chromium.launch()
    ctx = browser.new_context(viewport={'width': 390, 'height': 900}, device_scale_factor=2)
    page = ctx.new_page()

    def route(r):
        url = r.request.url
        if url.startswith(BASE) and '/api/' in url:
            body = CONFIG if '/api/payments/config' in url else {}
            r.fulfill(status=200, content_type='application/json', body=__import__('json').dumps(body))
            return
        r.continue_()

    page.route('**/*', route)

    print('  打开', BASE + '/#/pages/recharge/recharge?level=gold')
    page.goto(BASE + '/#/pages/recharge/recharge?level=gold', wait_until='networkidle', timeout=60000)
    page.wait_for_timeout(2500)

    items = page.locator('.methods .pay')
    names = [items.nth(i).inner_text().replace('\n', ' ').strip() for i in range(items.count())]
    check('★ 支付方式列表里出现「U 充值（USDT）」', any('U 充值' in n for n in names), names)
    check('网关方式仍在（微信/支付宝）', any('微信' in n for n in names) and any('支付宝' in n for n in names), names)
    check('★ 默认选中的是网关方式，不是 U 充值', 'U 充值' not in items.nth(0).inner_text(),
          items.nth(0).inner_text().strip())

    # 点「U 充值」
    for i in range(items.count()):
        if 'U 充值' in items.nth(i).inner_text():
            items.nth(i).click()
            break
    page.wait_for_timeout(1200)

    panel = page.locator('.usdt-panel')
    check('★ 选中后出现 U 充值面板', panel.count() == 1, panel.count())

    body = page.content()
    check('★ 页面上显示钱包地址', ADDR in body)

    qr = page.locator('.usdt-qr')
    check('二维码 <image> 已渲染', qr.count() == 1, qr.count())

    # 真正把图片从线上拉下来，确认不是 404 / 空白
    img = qr.locator('img').first
    src = img.get_attribute('src') if img.count() else None
    check('二维码 src 指向 /static/images/usdt-qr.png',
          bool(src) and '/static/images/usdt-qr.png' in src, src)
    ok_img = page.evaluate(
        "() => { const el=document.querySelector('.usdt-qr img')||document.querySelector('.usdt-qr');"
        " if(!el) return [0,0]; return [el.naturalWidth||el.clientWidth||0, el.naturalHeight||el.clientHeight||0]; }")
    check('★ 二维码图片真的加载出来（宽高 > 0）', ok_img[0] > 0 and ok_img[1] > 0, ok_img)

    check('★ U 充值下没有「创建支付订单」按钮（不会走网关下单）', '创建支付订单' not in body)
    check('U 充值下有「联系客服」按钮', '联系客服' in body)
    check('页面提示了 TRC20 网络', 'TRC20' in body)

    panel.screenshot(path=str(OUT))
    page.screenshot(path=str(OUT), full_page=True)
    print('  截图已保存:', OUT)

    browser.close()

# 顺手把线上那张二维码拉下来解码，确认扫出来就是用户给的地址
import urllib.request
try:
    raw = urllib.request.urlopen(BASE + '/static/images/usdt-qr.png', timeout=30).read()
    dec = cv2.QRCodeDetector().detectAndDecode(cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR))[0]
    check('★ 线上二维码解码 == 用户给的地址', dec.strip() == ADDR, repr(dec))
except Exception as exc:
    check('线上二维码可下载并解码', False, repr(exc))

print()
bad = [r for r in results if not r[1]]
print('  渲染验证：通过 %d 项，失败 %d 项' % (len(results) - len(bad), len(bad)))
sys.exit(1 if bad else 0)
