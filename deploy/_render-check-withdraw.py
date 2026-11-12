"""钱包页「立即提现」→ 提现页（收款码）真实渲染验证（零副作用）。

在**真实生产前端产物**（https://dx70.axeb.cn）上跑：
  1) 打开钱包页，确认「立即提现」在、旧的「提现请联系客服」弹窗已消失
  2) 真的点一下「立即提现」，确认跳到了提现页
  3) 确认提现页的收款码流程元素齐全

所有 /api/* 一律 route 拦截成 mock，**不登录、不提交、不碰生产数据**。
"""

import json
import pathlib
import sys

from playwright.sync_api import sync_playwright

BASE = 'https://dx70.axeb.cn'
HERE = pathlib.Path(__file__).parent
OUT_WALLET = HERE / '_render-wallet-withdraw-entry.png'
OUT_WITHDRAW = HERE / '_render-withdraw-qr.png'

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
            r.fulfill(status=200, content_type='application/json', body=json.dumps({}))
            return
        r.continue_()

    page.route('**/*', route)

    # ---------- 1. 钱包页 ----------
    print('  打开钱包页', BASE + '/#/pages/earnings/earnings')
    page.goto(BASE + '/#/pages/earnings/earnings', wait_until='networkidle', timeout=60000)
    page.wait_for_timeout(2500)

    body = page.content()
    check('★ 钱包页有「立即提现」按钮', '立即提现' in body)
    check('★ 旧的「提现请联系客服」弹窗已移除', '提现请联系客服' not in body)
    check('旧的「客服微信号」弹窗文案已移除', '客服微信号' not in body)
    check('旧的 contact-mask 弹窗 DOM 已移除', page.locator('.contact-mask').count() == 0)

    page.screenshot(path=str(OUT_WALLET), full_page=True)

    # ---------- 2. 点「立即提现」，确认真的跳转 ----------
    btn = page.locator('.withdraw uni-button, .withdraw button').first
    check('「立即提现」按钮可定位', btn.count() == 1, btn.count())
    before = page.url
    btn.click()
    page.wait_for_timeout(2000)
    after = page.url
    check('★ 点击后跳转到提现页', 'pages/withdraw/withdraw' in after, after)
    check('确实发生了跳转（URL 变了）', before != after)

    # ---------- 3. 提现页内容 ----------
    page.wait_for_timeout(1500)
    body2 = page.content()

    items = page.locator('.methods .pay')
    names = [items.nth(i).inner_text().replace('\n', ' ').strip() for i in range(items.count())]
    check('★ 到账方式有 3 项', items.count() == 3, names)
    check('含「微信收款」', any('微信收款' in n for n in names), names)
    check('含「支付宝收款」', any('支付宝收款' in n for n in names), names)
    check('含「银行卡」', any('银行卡' in n for n in names), names)

    check('★ 有「收款二维码（必填）」区', '收款二维码（必填）' in body2)
    check('★ 有「上传微信/支付宝收款二维码」按钮', '上传微信/支付宝收款二维码' in body2)
    check('有提现金额输入框', page.locator('.amount-input input').count() == 1)
    check('有「确认提现」按钮', '确认提现' in body2)
    check('提示了最低提现 10 元', '最低提现 10 元' in body2)
    check('有「查看提现记录」入口', '查看提现记录' in body2)

    # ★ 二维码区块布局：标签不能被上传按钮压住（这正是原来的 bug）
    geo = page.evaluate("""() => {
      const box = document.querySelector('.qr-box');
      if (!box) return null;
      const label = box.querySelector('uni-text, text');
      const btn = box.querySelector('uni-button, button');
      if (!label || !btn) return null;
      const a = label.getBoundingClientRect(), b = btn.getBoundingClientRect();
      return {labelTop: Math.round(a.top), labelBottom: Math.round(a.bottom),
              btnTop: Math.round(b.top), btnBottom: Math.round(b.bottom),
              btnW: Math.round(b.width), boxH: Math.round(box.getBoundingClientRect().height)};
    }""")
    check('★ 二维码区块已渲染出布局', bool(geo), geo)
    if geo:
        check('★ 「收款二维码」标签没有被上传按钮压住',
              geo['labelBottom'] <= geo['btnTop'] + 1,
              'label 底 %s vs 按钮顶 %s' % (geo['labelBottom'], geo['btnTop']))
        check('★ 上传按钮宽度撑满卡片（不是默认样式）',
              geo['btnW'] > 250, 'width=%s' % geo['btnW'])
        # 卡片高 = 上下内边距 26 + 标签 17 + 间距 10 + 按钮 44 ≈ 97px
        check('二维码区块高度正常', 80 < geo['boxH'] < 320, 'height=%s' % geo['boxH'])
        check('上传按钮高度符合可点区域（≥40px）',
              (geo['btnBottom'] - geo['btnTop']) >= 40,
              'h=%s' % (geo['btnBottom'] - geo['btnTop']))

    page.screenshot(path=str(OUT_WITHDRAW), full_page=True)
    print('  截图已保存:', OUT_WALLET, '/', OUT_WITHDRAW)

    browser.close()

# ---------- 4. 顺手确认上传接口是活的（不带 token，应得 401，不会写任何数据）----------
import urllib.error
import urllib.request
try:
    req = urllib.request.Request(BASE + '/api/access/receipt', data=b'', method='POST')
    try:
        code = urllib.request.urlopen(req, timeout=20).status
    except urllib.error.HTTPError as e:
        code = e.code
    check('★ 收款码上传接口 /api/access/receipt 是活的（无 token 返回 401）', code == 401, 'HTTP %s' % code)
except Exception as exc:
    check('收款码上传接口可达', False, repr(exc))

print()
bad = [r for r in results if not r[1]]
print('  渲染验证：通过 %d 项，失败 %d 项' % (len(results) - len(bad), len(bad)))
sys.exit(1 if bad else 0)
