"""无双会员（¥90000）真实渲染验证（零副作用）。

默认跑**本地刚构建的产物** dist/build/h5（127.0.0.1:8102 的 http.server）；
设 RENDER_BASE=https://dx70.axeb.cn 可改跑线上生产产物。
所有 /api/** 一律 route 拦截成 mock —— 不登录生产、不提交、不写任何数据。

覆盖：
  A. 会员页：6 张卡、「无双会员 ¥90000」卡文案完整、无横向溢出、容器可横滚
  B. 充值页 ?level=wushuang：显示 ¥90000 / 每日上限 3000 元
  C. 后台用户管理页：筛选含「无双会员」、规则面板含「无双 600 元」、
     管理操作表含「升级无双会员（90000元）」

用法：python _render-check-wushuang.py
"""
import json
import os
import pathlib
import subprocess
import sys
import time

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(r'E:\B\海外短剧app (2)')
DIST = ROOT / 'dist' / 'build' / 'h5'
HERE = pathlib.Path(__file__).parent
PORT = 8102
# 默认跑本地产物；RENDER_BASE=https://dx70.axeb.cn 可改跑线上生产产物
LIVE = os.environ.get('RENDER_BASE', '').strip()
BASE = LIVE or 'http://127.0.0.1:%d' % PORT
PY = r'C:\Users\Administrator\AppData\Local\Programs\Python\Python312\python.exe'
SUFFIX = '-live' if LIVE else ''
OUT_VIP = HERE / ('_render-vip-wushuang%s.png' % SUFFIX)
OUT_CARDS = HERE / ('_render-vip-wushuang-cards%s.png' % SUFFIX)
OUT_CARDS_END = HERE / ('_render-vip-wushuang-cards-end%s.png' % SUFFIX)
OUT_RECHARGE = HERE / ('_render-recharge-wushuang%s.png' % SUFFIX)
OUT_ADMIN = HERE / ('_render-admin-users-wushuang%s.png' % SUFFIX)

PERMS = ['admin.dashboard', 'admin.content.read', 'admin.users.read', 'admin.users.edit',
         'admin.users.status', 'admin.users.member', 'admin.staff', 'admin.roles',
         'admin.withdraw.read', 'admin.withdraw.debit', 'admin.withdraw.pay',
         'admin.chat.read', 'admin.chat.reply', 'admin.config', 'admin.help']
STAFF = {'id': 'root', 'username': 'admin', 'name': '超级管理员', 'enabled': True,
         'roleIds': ['root'], 'permissions': PERMS}
USERS = [{'id': 'U1', 'username': 'u1', 'nickname': '测试用户', 'phone': '13800000000',
          'memberLevel': 'wushuang', 'balance': 100.0, 'totalEarnings': 200.0,
          'inviteCode': 'SM001', 'directCount': 0, 'maxDirect': 100, 'enabled': True,
          'createdAt': '2026-09-01 10:00:00', 'roleIds': ['app-default']}]

results = []


def check(label, ok, extra=''):
    results.append((label, ok, extra))
    print('    %s %s%s' % ('✓' if ok else '✗', label, ('  -> ' + str(extra)) if extra else ''))


srv = None
if not LIVE:
    srv = subprocess.Popen([PY, '-m', 'http.server', str(PORT), '--bind', '127.0.0.1'],
                           cwd=str(DIST), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(2.0)

try:
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        ctx = browser.new_context(viewport={'width': 390, 'height': 900}, device_scale_factor=2)
        page = ctx.new_page()

        def route(r):
            url = r.request.url
            if url.startswith(BASE) and '/api/' in url:
                if '/api/access/login' in url:
                    body = {'token': 'render-test-token', 'staff': STAFF}
                elif '/api/access/me' in url:
                    body = {'staff': STAFF}
                elif url.rstrip('/').endswith('/api/users'):
                    body = {'users': USERS}
                else:
                    body = {}
                r.fulfill(status=200, content_type='application/json',
                          body=json.dumps(body, ensure_ascii=False))
                return
            r.continue_()

        page.route('**/*', route)

        # ---------------- A. 会员页 ----------------
        print('  打开', BASE + '/#/pages/vip/vip')
        page.goto(BASE + '/#/pages/vip/vip', wait_until='networkidle', timeout=60000)
        page.wait_for_timeout(2500)

        body = page.content()
        cards = page.locator('.member-card')
        names = [cards.nth(i).locator('.member-name').inner_text().strip() for i in range(cards.count())]
        prices = [cards.nth(i).locator('.price').inner_text().replace('\n', '').strip() for i in range(cards.count())]

        check('★ 会员页现在是 6 张卡', cards.count() == 6, cards.count())
        check('★ 出现「无双会员」卡', '无双会员' in names, names)
        check('★ 无双会员标价 ¥90000', any('90000' in p for p in prices), prices)
        check('原有 5 档未被改动',
              names[:5] == ['体验版会员', '黄金会员', '钻石会员', '荣耀会员', '至尊会员'], names)
        check('★ 无双排在最后（最高档）', names[-1:] == ['无双会员'], names)

        # ★ uni-app H5 把 <text> 渲染成 <uni-text>，选择器必须写 uni-text，否则永远取到空数组
        idx = names.index('无双会员') if '无双会员' in names else -1
        if idx >= 0:
            lines = [t.inner_text().strip() for t in cards.nth(idx).locator('.benefits uni-text').all()]
            print('      无双卡文案:', lines)
            check('★ 无双卡文案行数正常（不是空数组）', len(lines) >= 6, len(lines))
            for want in ('会员有效期 2 个月', '充值 90000 元', '每日收益上限 3000 元',
                         '每 10 秒收益 30 元', '约 17 分钟达上限', '3 人送 1 个月会员'):
                # 每行渲染时带「◆ 」前缀，所以用包含匹配而不是精确匹配
                check('无双卡含「%s」' % want, any(want in ln for ln in lines), lines)
        else:
            check('无双卡可定位', False)

        check('底部规则条补上了无双档', '无双会员充值 90000 元' in body)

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

        check('★ 卡片容器可横向滚动（6 张卡不挤压）', geo['scrollable'] is True,
              'scrollW %s > clientW %s' % (geo['wrapScrollW'], geo['wrapClientW']))

        total_rows = sum(len(c['rows']) for c in geo['cards'])
        check('★ 量测确实取到了文案行（防选择器失效导致假通过）', total_rows >= 30, total_rows)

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

        # 卡片区是横向滚动容器，默认只截到前几张 —— 滚到末尾再截一张，让无双卡可见
        page.evaluate("() => { const w = document.querySelector('.cards'); if (w) w.scrollLeft = w.scrollWidth; }")
        page.wait_for_timeout(600)
        page.locator('.cards').screenshot(path=str(OUT_CARDS_END))
        print('  截图已保存:', OUT_VIP, '/', OUT_CARDS, '/', OUT_CARDS_END)

        # FAQ 是 uni.showModal 弹窗，必须点开才进 DOM —— 放在截图之后做，免得遮住卡片区
        # ★ 用 .links uni-text 精确取第二个链接；get_by_text 会连父容器一起匹配，
        #   点到容器上会触发 Playwright 的重试循环（弹窗遮住容器 → 永远点不中）。
        faq = page.locator('.links uni-text')
        print('      会员页底部链接数:', faq.count())
        if faq.count() >= 2:
            faq.nth(1).click(timeout=10000)
            page.wait_for_timeout(1000)
            modal = page.content()
            check('★ FAQ 弹窗文案含「无双会员 600 元/天」', '无双会员 600 元/天' in modal)
            check('★ FAQ 弹窗文案含「无双会员充值 90000 元」', '无双会员充值 90000 元' in modal)
            # ★ 必须关掉弹窗：uni-app H5 是 hash 路由，后面的 page.goto 不会重载文档，
            #   残留的 .uni-modal 遮罩会挡住之后所有点击（实测会导致后续 click 超时）。
            btn = page.locator('.uni-modal__btn')
            if btn.count():
                btn.last.click(timeout=5000)
                page.wait_for_timeout(700)
            print('      弹窗已关闭，遮罩残留:', page.locator('.uni-modal').count())
        else:
            check('FAQ 入口存在', False, faq.count())

        # ---------------- B. 充值页 ----------------
        print('  打开', BASE + '/#/pages/recharge/recharge?level=wushuang')
        page.goto(BASE + '/#/pages/recharge/recharge?level=wushuang', wait_until='networkidle', timeout=60000)
        page.wait_for_timeout(2500)
        summary = page.locator('.summary')
        stext = summary.inner_text().replace('\n', ' ').strip() if summary.count() else ''
        check('★ 充值页认出无双档', '无双会员' in stext, stext)
        check('★ 充值页金额为 ¥90000', '90000' in stext, stext)
        check('充值页每日上限显示 3000', '3000' in stext, stext)
        page.screenshot(path=str(OUT_RECHARGE), full_page=True)

        # ---------------- C. 后台用户管理页 ----------------
        print('  打开', BASE + '/#/pages/admin/users')
        page.goto(BASE + '/#/pages/admin/users', wait_until='networkidle', timeout=60000)
        page.wait_for_timeout(1500)
        if page.locator('.card input').count() >= 2:
            page.locator('.card input').nth(0).fill('admin')
            page.locator('.card input').nth(1).fill('render-test-only')
            page.wait_for_timeout(300)
            page.locator('.card').get_by_text('登录后台').click()
            page.wait_for_timeout(2500)
            page.goto(BASE + '/#/pages/admin/users', wait_until='networkidle', timeout=60000)
            page.wait_for_timeout(2500)

        abody = page.content()
        check('★ 后台筛选出现「无双会员」', '无双会员' in abody)
        check('★ 后台规则面板含「无双 600 元」', '无双 600 元' in abody)
        check('★ 后台会员标签渲染出「无双会员」（mock 用户即无双档）',
              page.locator('.member-tag.wushuang').count() >= 1,
              page.locator('.member-tag.wushuang').count())

        # 点「管理」看升级项里有没有无双
        detail = page.locator('.detail-btn').first
        if detail.count():
            detail.click()
            page.wait_for_timeout(1200)
            sheet = page.content()
            check('★ 管理操作表含「升级无双会员（90000元）」', '升级无双会员（90000元）' in sheet)
            check('管理操作表仍含「升级至尊会员（45000元）」', '升级至尊会员（45000元）' in sheet)
        else:
            check('后台「管理」按钮存在', False)

        page.screenshot(path=str(OUT_ADMIN), full_page=True)
        print('  截图已保存:', OUT_ADMIN)

        browser.close()
finally:
    if srv is not None:
        srv.terminate()

print()
bad = [r for r in results if not r[1]]
print('  无双会员渲染验证：通过 %d 项，失败 %d 项' % (len(results) - len(bad), len(bad)))
if bad:
    for nm, _, e in bad:
        print('    - %s  %s' % (nm, e))
sys.exit(1 if bad else 0)
