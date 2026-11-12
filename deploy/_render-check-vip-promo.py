"""会员页「体验会员 3 天 · 拉满 3 人奖励会员 1 个月」真实渲染验证（零副作用）。

在**真实生产前端产物**（https://dx70.axeb.cn）上渲染会员页，
所有 /api/** 用 route 拦截 mock 掉，绝不碰生产数据、不登录、不下单。

产出：会员页整页截图（手机视口）+ 常见问题弹窗截图。
"""
import json
import os
import pathlib
import sys

from playwright.sync_api import sync_playwright

BASE = 'https://dx70.axeb.cn'
HERE = pathlib.Path(__file__).parent
OUT = HERE / '_render-vip-promo.png'
OUT_FAQ = HERE / '_render-vip-promo-faq.png'

PROMO_A = '体验会员 3 天'
PROMO_B = '拉满 3 人奖励会员 1 个月'
OLD = '人民币直接结算'

results = []


def check(label, ok, extra=''):
    results.append((label, ok, extra))
    print('    %s %s%s' % ('✓' if ok else '✗', label, ('  -> ' + str(extra)) if extra else ''))


proxy = os.environ.get('HTTPS_PROXY') or os.environ.get('https_proxy') or os.environ.get('HTTP_PROXY')
launch_args = {}
if proxy:
    launch_args['proxy'] = {'server': proxy}
    print('  使用代理:', proxy)

with sync_playwright() as pw:
    browser = pw.chromium.launch(**launch_args)
    ctx = browser.new_context(viewport={'width': 390, 'height': 900}, device_scale_factor=2)
    page = ctx.new_page()

    def route(r):
        url = r.request.url
        if url.startswith(BASE) and '/api/' in url:
            r.fulfill(status=200, content_type='application/json', body='{}')
            return
        r.continue_()

    page.route('**/*', route)

    print('  打开', BASE + '/#/pages/vip/vip')
    page.goto(BASE + '/#/pages/vip/vip', wait_until='networkidle', timeout=60000)
    page.wait_for_timeout(2500)

    check('页面标题为「开通会员 畅享收益」', '开通会员' in page.content(), page.title())

    promo = page.locator('.promo-note')
    check('★ 新增文案块 .promo-note 已渲染', promo.count() == 1, promo.count())

    if promo.count() == 1:
        txt = promo.inner_text().strip()
        check('★ 文案含「%s」' % PROMO_A, PROMO_A in txt, repr(txt))
        check('★ 文案含「%s」' % PROMO_B, PROMO_B in txt, repr(txt))
        check('文案块在页面可见区域内', promo.is_visible())

    rule = page.locator('.rule-note')
    check('原有规则块 .rule-note 仍在（未被破坏）', rule.count() == 1 and OLD in rule.inner_text(),
          rule.count())

    # 位置：promo 应在 rule 上方
    if promo.count() == 1 and rule.count() == 1:
        check('★ 新文案位于原规则块上方', promo.bounding_box()['y'] < rule.bounding_box()['y'],
              'promo_y=%.0f rule_y=%.0f' % (promo.bounding_box()['y'], rule.bounding_box()['y']))

    # ★ 卡片上的新文案
    cards = page.evaluate("""() => {
      const out = [];
      document.querySelectorAll('.member-card').forEach(c => {
        const box = c.querySelector('.benefits');
        const kids = [...box.children];
        out.push({
          name: c.querySelector('.member-name').innerText.trim(),
          lines: kids.map(t => t.innerText.replace('◆','').trim()),
          boxOver: box.scrollHeight > box.clientHeight + 1,
          wide: kids.filter(t => t.scrollWidth > t.clientWidth + 1).map(t => t.innerText.trim())
        });
      });
      return out;
    }""")
    by_name = {c['name']: c for c in cards}
    check('★ 体验版会员卡上有「会员有效期 3 天」',
          '会员有效期 3 天' in by_name.get('体验版会员', {}).get('lines', []),
          by_name.get('体验版会员', {}).get('lines'))
    for lvl in ('黄金会员', '钻石会员', '荣耀会员'):
        check('★ %s卡上有「3 人送 1 个月会员」' % lvl,
              '3 人送 1 个月会员' in by_name.get(lvl, {}).get('lines', []),
              by_name.get(lvl, {}).get('lines'))
        check('★ %s卡上有「会员有效期 2 个月」' % lvl,
              '会员有效期 2 个月' in by_name.get(lvl, {}).get('lines', []),
              by_name.get(lvl, {}).get('lines'))
    check('★ 体验版卡仍写「会员有效期 3 天」（未被改动）',
          '会员有效期 3 天' in by_name.get('体验版会员', {}).get('lines', []),
          by_name.get('体验版会员', {}).get('lines'))
    check('★ 荣耀卡的长句已拆行（不再顶出卡片）',
          '每 10 秒收益 5 元' in by_name.get('荣耀会员', {}).get('lines', [])
          and '约 17 分钟达上限' in by_name.get('荣耀会员', {}).get('lines', []),
          by_name.get('荣耀会员', {}).get('lines'))
    check('所有卡片文案区都未被裁切', not any(c['boxOver'] for c in cards),
          [c['name'] for c in cards if c['boxOver']])
    check('所有卡片文案行都未顶出卡片', not any(c['wide'] for c in cards),
          [c['name'] + ':' + str(c['wide']) for c in cards if c['wide']])

    page.screenshot(path=str(OUT), full_page=True)
    print('  截图已保存:', OUT)

    # 常见问题弹窗里也应带上这句
    try:
        page.get_by_text('常见问题').first.click()
        page.wait_for_timeout(1200)
        body = page.content()
        check('★ 常见问题弹窗里也含新文案',
              body.count(PROMO_B) >= 2, '出现 %d 次' % body.count(PROMO_B))
        page.screenshot(path=str(OUT_FAQ), full_page=False)
        print('  弹窗截图:', OUT_FAQ)
    except Exception as exc:
        check('常见问题弹窗可点击', False, repr(exc))

    browser.close()

print()
bad = [r for r in results if not r[1]]
print('  渲染验证：通过 %d 项，失败 %d 项' % (len(results) - len(bad), len(bad)))
sys.exit(1 if bad else 0)
