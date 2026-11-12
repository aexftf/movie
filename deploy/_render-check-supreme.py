"""至尊会员（¥45000）真实渲染验证（零副作用）。

在**真实生产前端产物**（https://dx70.axeb.cn）上渲染会员页与充值页，
所有 /api/** 用 route 拦截 mock 掉，**不登录、不下单、不碰生产数据**。

重点验证：
  · 会员页第 5 张卡「至尊会员 ¥45000」出现且信息完整
  · 5 张卡不会把布局挤坏（横向滚动可用）
  · 每张卡的每一行文案都不会溢出卡片（卡片是 nowrap，溢出会顶出边界）
  · 充值页 ?level=supreme 能正确显示 ¥45000
"""
import json
import pathlib
import sys

from playwright.sync_api import sync_playwright

BASE = 'https://dx70.axeb.cn'
HERE = pathlib.Path(__file__).parent
OUT_VIP = HERE / '_render-vip-supreme.png'
OUT_CARDS = HERE / '_render-vip-supreme-cards.png'
OUT_CARDS_END = HERE / '_render-vip-supreme-cards-end.png'
OUT_RECHARGE = HERE / '_render-recharge-supreme.png'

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
            r.fulfill(status=200, content_type='application/json', body='{}')
            return
        r.continue_()

    page.route('**/*', route)

    # ---------------- 会员页 ----------------
    print('  打开', BASE + '/#/pages/vip/vip')
    page.goto(BASE + '/#/pages/vip/vip', wait_until='networkidle', timeout=60000)
    page.wait_for_timeout(2500)

    body = page.content()
    cards = page.locator('.member-card')
    names = [cards.nth(i).locator('.member-name').inner_text().strip() for i in range(cards.count())]
    prices = [cards.nth(i).locator('.price').inner_text().replace('\n', '').strip() for i in range(cards.count())]

    # 2026-10-16 起会员页多了「无双会员」第 6 张卡，所以这里改成「至尊档仍在」而不是写死 5 张。
    check('★ 会员页含至尊档（卡片数 ≥ 5）', cards.count() >= 5 and '至尊会员' in names, cards.count())
    check('★ 出现「至尊会员」卡', '至尊会员' in names, names)
    check('★ 至尊会员标价 ¥45000', any('45000' in p for p in prices), prices)
    check('原有 4 档未被改动',
          names[:4] == ['体验版会员', '黄金会员', '钻石会员', '荣耀会员'], names)

    # 至尊卡的全部文案
    # ★ uni-app H5 把 <text> 渲染成 <uni-text>，选择器必须写 uni-text，否则永远取到空数组
    idx = names.index('至尊会员') if '至尊会员' in names else -1
    if idx >= 0:
        lines = [t.inner_text().strip() for t in cards.nth(idx).locator('.benefits uni-text').all()]
        print('      至尊卡文案:', lines)
        check('★ 至尊卡文案行数正常（不是空数组）', len(lines) >= 6, len(lines))
        for want in ('会员有效期 2 个月', '充值 45000 元', '每日收益上限 1500 元',
                     '每 10 秒收益 15 元', '3 人送 1 个月会员'):
            # 每行渲染时带「◆ 」前缀，所以用包含匹配而不是精确匹配
            check('至尊卡含「%s」' % want, any(want in ln for ln in lines), lines)
    else:
        check('至尊卡可定位', False)

    # 页面底部规则条
    check('底部规则条补上了至尊档', '至尊会员充值 45000 元' in body)

    # ---------------- 溢出量测（每张卡每一行）----------------
    print('  --- 逐卡逐行量测是否溢出 ---')
    geo = page.evaluate("""() => {
      const out = [];
      document.querySelectorAll('.member-card').forEach(card => {
        const name = card.querySelector('.member-name').innerText.trim();
        const box = card.querySelector('.benefits');
        const rows = [...box.querySelectorAll('uni-text, text')].map(t => ({
          text: t.innerText.trim(),
          overflow: Math.round(t.scrollWidth - t.clientWidth),
          w: Math.round(t.scrollWidth)
        }));
        out.push({
          name,
          cardW: Math.round(card.getBoundingClientRect().width),
          contentW: Math.round(box.clientWidth),
          boxH: Math.round(box.getBoundingClientRect().height),
          contentH: Math.round(box.scrollHeight),
          rows
        });
      });
      const wrap = document.querySelector('.cards');
      return {cards: out, scrollable: wrap ? wrap.scrollWidth > wrap.clientWidth : null,
              wrapScrollW: wrap ? Math.round(wrap.scrollWidth) : null,
              wrapClientW: wrap ? Math.round(wrap.clientWidth) : null};
    }""")

    check('★ 卡片容器可横向滚动（5 张卡不挤压）', geo['scrollable'] is True,
          'scrollW %s > clientW %s' % (geo['wrapScrollW'], geo['wrapClientW']))

    total_rows = sum(len(c['rows']) for c in geo['cards'])
    check('★ 量测确实取到了文案行（防选择器失效导致假通过）', total_rows >= 25, total_rows)

    worst = 0
    for c in geo['cards']:
        print('      %-8s 卡宽 %3d  文案区 %3d  高 %3d/%3d  行数 %d' %
              (c['name'], c['cardW'], c['contentW'], c['boxH'], c['contentH'], len(c['rows'])))
        for r in c['rows']:
            if r['overflow'] > 0:
                print('        ✗ 溢出 %2dpx: %s' % (r['overflow'], r['text']))
            worst = max(worst, r['overflow'])
        check('%s 文案区高度不超框' % c['name'], c['contentH'] <= c['boxH'] + 1,
              '%s / %s' % (c['contentH'], c['boxH']))
    check('★ 所有卡片所有行都没有横向溢出', worst <= 1, '最大溢出 %spx' % worst)

    page.screenshot(path=str(OUT_VIP), full_page=True)
    page.locator('.cards').screenshot(path=str(OUT_CARDS))

    # 卡片区是横向滚动容器，默认只截到前几张 —— 滚到末尾再截一张，让至尊卡可见
    page.evaluate("() => { const w = document.querySelector('.cards'); if (w) w.scrollLeft = w.scrollWidth; }")
    page.wait_for_timeout(600)
    page.locator('.cards').screenshot(path=str(OUT_CARDS_END))
    print('  截图已保存:', OUT_VIP, '/', OUT_CARDS, '/', OUT_CARDS_END)

    # ---------------- 充值页 ----------------
    print('  打开', BASE + '/#/pages/recharge/recharge?level=supreme')
    page.goto(BASE + '/#/pages/recharge/recharge?level=supreme', wait_until='networkidle', timeout=60000)
    page.wait_for_timeout(2500)
    body2 = page.content()
    summary = page.locator('.summary')
    stext = summary.inner_text().replace('\n', ' ').strip() if summary.count() else ''
    check('★ 充值页认出至尊档', '至尊会员' in stext, stext)
    check('★ 充值页金额为 ¥45000', '45000' in stext, stext)
    check('充值页每日上限显示 1500', '1500' in stext, stext)
    page.screenshot(path=str(OUT_RECHARGE), full_page=True)

    browser.close()

print()
bad = [r for r in results if not r[1]]
print('  至尊会员渲染验证：通过 %d 项，失败 %d 项' % (len(results) - len(bad), len(bad)))
if bad:
    for n, _, e in bad:
        print('    - %s  %s' % (n, e))
sys.exit(1 if bad else 0)
