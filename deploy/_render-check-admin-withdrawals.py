"""后台「提现与打款扣款」页真实渲染验证（零副作用）。

用**线上真实响应体**（deploy/_admin-withdrawals-payload.json，从服务器只读导出）
喂给真实生产前端产物，证明「线下扣款记录」到底渲染成什么样。

所有 /api/** 用 route 拦截 mock，**不登录生产后台、不写任何数据**。

产出：整页截图 + 扣款记录面板截图。
"""
import json
import pathlib
import sys

from playwright.sync_api import sync_playwright

BASE = 'https://dx70.axeb.cn'
HERE = pathlib.Path(__file__).parent
OUT = HERE / '_render-admin-withdrawals.png'
OUT_LEDGER = HERE / '_render-admin-withdrawals-ledger.png'
PAYLOAD = HERE / '_admin-withdrawals-payload.json'

PERMS = ['admin.dashboard', 'admin.content.read', 'admin.users.read', 'admin.users.edit',
         'admin.users.status', 'admin.users.member', 'admin.staff', 'admin.roles',
         'admin.withdraw.read', 'admin.withdraw.debit', 'admin.withdraw.pay',
         'admin.chat.read', 'admin.chat.reply', 'admin.config', 'admin.help']
STAFF = {'id': 'root', 'username': 'admin', 'name': '超级管理员', 'enabled': True,
         'roleIds': ['root'], 'permissions': PERMS}
USERS = [{'id': 'U1', 'username': 'u1', 'nickname': '测试用户', 'phone': '13800000000',
          'memberLevel': 'gold', 'balance': 100.0, 'totalEarnings': 200.0,
          'inviteCode': 'SM001', 'directCount': 0, 'maxDirect': 100, 'enabled': True,
          'createdAt': '2026-09-01 10:00:00', 'roleIds': ['app-default']}]

real = json.loads(PAYLOAD.read_text(encoding='utf-8'))
print('  真实响应体：withdrawals=%d  payouts=%d' % (len(real['withdrawals']), len(real['payouts'])))

results = []


def check(label, ok, extra=''):
    results.append((label, ok, extra))
    print('    %s %s%s' % ('✓' if ok else '✗', label, ('  -> ' + str(extra)) if extra else ''))


import os
VW = int(os.environ.get('RENDER_VW', '1440'))
VH = int(os.environ.get('RENDER_VH', '1000'))
if VW != 1440:
    OUT = HERE / ('_render-admin-withdrawals-%d.png' % VW)
    OUT_LEDGER = HERE / ('_render-admin-withdrawals-ledger-%d.png' % VW)
print('  视口 %dx%d' % (VW, VH))

with sync_playwright() as pw:
    browser = pw.chromium.launch()
    ctx = browser.new_context(viewport={'width': VW, 'height': VH}, device_scale_factor=2)
    page = ctx.new_page()

    seen = {'withdrawals': 0}

    def route(r):
        url = r.request.url
        if not url.startswith(BASE):
            r.continue_()
            return
        if '/api/' in url:
            if '/api/access/login' in url:
                body = {'token': 'render-test-token', 'staff': STAFF}
            elif '/api/access/me' in url:
                body = {'staff': STAFF}
            elif url.rstrip('/').endswith('/api/users'):
                body = {'users': USERS}
            elif url.rstrip('/').endswith('/api/admin/withdrawals'):
                seen['withdrawals'] += 1
                body = real
            else:
                body = {}
            r.fulfill(status=200, content_type='application/json',
                      body=json.dumps(body, ensure_ascii=False))
            return
        r.continue_()

    page.route('**/*', route)

    print('  打开', BASE + '/#/pages/admin/withdrawals')
    page.goto(BASE + '/#/pages/admin/withdrawals', wait_until='networkidle', timeout=60000)
    page.wait_for_timeout(1500)

    if page.locator('.card input').count() >= 2:
        page.locator('.card input').nth(0).fill('admin')
        page.locator('.card input').nth(1).fill('render-test-only')
        page.wait_for_timeout(300)
        page.locator('.card').get_by_text('登录后台').click()
        page.wait_for_timeout(2500)
        page.goto(BASE + '/#/pages/admin/withdrawals', wait_until='networkidle', timeout=60000)
        page.wait_for_timeout(2500)
    else:
        check('登录表单存在', False, '未找到 .card input')

    check('接口被调用', seen['withdrawals'] >= 1, seen)

    body = page.content()
    rows = page.locator('.ledger-row')
    n = rows.count()
    check('★ 「线下扣款记录」渲染出行数 == 128', n == len(real['payouts']), '%d 行 / 期望 %d' % (n, len(real['payouts'])))
    check('★ 不再显示「暂无扣款记录」', '暂无扣款记录' not in body)

    stats = page.locator('.stats')
    stext = stats.inner_text().replace('\n', ' ').strip() if stats.count() else ''
    print('      统计条:', stext)
    check('★ 统计条里「线下扣款记录」显示 128 笔', '128' in stext, stext)

    if n:
        first = rows.nth(0).inner_text().replace('\n', ' | ').strip()
        last = rows.nth(n - 1).inner_text().replace('\n', ' | ').strip()
        print('      第一条:', first)
        print('      最后一条:', last)
        check('★ 最新一条是今天那笔（18659972777 / ¥200）',
              '18659972777' in first and '200' in first, first)

    page.screenshot(path=str(OUT), full_page=True)

    # 扣款记录有 128 行，整面板截图会缩到看不清 —— 改成滚到该面板，只截视口
    ledger = page.locator('.panel').last
    if ledger.count():
        ledger.scroll_into_view_if_needed()
        page.wait_for_timeout(600)
        page.screenshot(path=str(OUT_LEDGER), full_page=False)
    print('  截图已保存:', OUT, '/', OUT_LEDGER)

    browser.close()

print()
bad = [r for r in results if not r[1]]
print('  后台扣款记录渲染验证：通过 %d 项，失败 %d 项' % (len(results) - len(bad), len(bad)))
if bad:
    for nm, _, e in bad:
        print('    - %s  %s' % (nm, e))
sys.exit(1 if bad else 0)
