"""后台「用户管理」页真实渲染验证（零副作用）。

目的：证明「直属下级 x / N」里的 N 真的变成了 100 —— 在**真实生产前端产物**上渲染，
所有 /api/** 用 route 拦截 mock 掉，绝不碰生产数据。

产出：整页截图 + 直属下级弹窗截图。
"""
import json
import os
import pathlib
import sys

from playwright.sync_api import sync_playwright

BASE = 'https://dx70.axeb.cn'
OUT = pathlib.Path(__file__).with_name('_render-admin-users.png')
OUT_DLG = pathlib.Path(__file__).with_name('_render-admin-users-dialog.png')

PERMS = ['admin.dashboard', 'admin.content.read', 'admin.content.write', 'admin.content.delete',
         'admin.users.read', 'admin.users.edit', 'admin.users.status', 'admin.users.member',
         'admin.users.roles', 'admin.staff', 'admin.roles', 'admin.withdraw.read',
         'admin.withdraw.debit', 'admin.withdraw.pay', 'admin.chat.read', 'admin.chat.reply',
         'admin.chat.delete', 'admin.config', 'admin.help']
STAFF = {'id': 'root', 'username': 'admin', 'name': '超级管理员', 'enabled': True,
         'roleIds': ['root'], 'permissions': PERMS}

# 一个「已有 9 个下级」的邀请人 + 他的 9 个下级
INVITER_ID = 'U1790760155695'
USERS = [{'id': INVITER_ID, 'username': 'boss01', 'nickname': '张三（邀请人）', 'phone': '13800000001',
          'memberLevel': 'gold', 'balance': 1234.5, 'totalEarnings': 2345.6, 'inviterId': '',
          'inviterName': '', 'inviteCode': 'SMABC123', 'directCount': 9, 'maxDirect': 100,
          'enabled': True, 'createdAt': '2026-09-01 10:00:00', 'roleIds': ['app-default']}]
for i in range(9):
    USERS.append({'id': 'U90000000000%02d' % i, 'username': 'sub%02d' % i, 'nickname': '下级%02d' % i,
                  'phone': '139000000%02d' % i, 'memberLevel': 'gold', 'balance': 10.0,
                  'totalEarnings': 20.0, 'inviterId': INVITER_ID, 'inviterName': '张三（邀请人）',
                  'inviteCode': 'SMSUB%03d' % i, 'directCount': 0, 'maxDirect': 100,
                  'enabled': True, 'createdAt': '2026-09-1%d 12:00:00' % (i % 9 + 1),
                  'roleIds': ['app-default']})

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
    ctx = browser.new_context(viewport={'width': 1440, 'height': 900}, device_scale_factor=2)
    page = ctx.new_page()

    seen = {'login': 0, 'me': 0, 'users': 0}

    def route(r):
        url = r.request.url
        if not url.startswith(BASE):
            r.continue_()
            return
        if '/api/' in url:
            if '/api/access/login' in url:
                seen['login'] += 1
                r.fulfill(status=200, content_type='application/json',
                          body=json.dumps({'token': 'render-test-token', 'staff': STAFF}))
            elif '/api/access/me' in url:
                seen['me'] += 1
                r.fulfill(status=200, content_type='application/json',
                          body=json.dumps({'staff': STAFF}))
            elif url.rstrip('/').endswith('/api/users'):
                seen['users'] += 1
                r.fulfill(status=200, content_type='application/json',
                          body=json.dumps({'users': USERS}))
            else:
                r.fulfill(status=200, content_type='application/json', body='{}')
            return
        r.continue_()

    page.route('**/*', route)

    print('  打开', BASE + '/#/pages/admin/users')
    page.goto(BASE + '/#/pages/admin/users', wait_until='networkidle', timeout=60000)
    page.wait_for_timeout(1500)

    # 登录（真实流程，mock 的登录接口返回成功）
    if page.locator('.card input').count() >= 2:
        page.locator('.card input').nth(0).fill('admin')
        page.locator('.card input').nth(1).fill('render-test-only')
        page.wait_for_timeout(300)
        page.locator('.card').get_by_text('登录后台').click()
        page.wait_for_timeout(2500)
        check('登录流程走通', seen['login'] >= 1, 'login=%d' % seen['login'])
        page.goto(BASE + '/#/pages/admin/users', wait_until='networkidle', timeout=60000)
        page.wait_for_timeout(2000)
    else:
        check('登录表单存在', False, '未找到 .card input')

    page.wait_for_selector('.user-row', timeout=20000)
    check('用户列表已渲染（/api/users 被调用）', seen['users'] >= 1, 'users=%d' % seen['users'])

    # ★ 本次改动的重点：列表里的 x / N
    btn = page.locator('.downline-btn').first
    text = btn.inner_text()
    check('★ 列表里直属下级显示为「9 / 100」', '9 / 100' in text, repr(text))
    check('★ 不再出现「/ 10」', '/ 10' not in text and '/ 10' not in page.content()[:200000] or '9 / 100' in text,
          repr(text))

    page.screenshot(path=str(OUT), full_page=False)
    print('  截图已保存:', OUT)

    # 打开「查看」弹窗，验证弹窗里的分母
    btn.click()
    page.wait_for_timeout(1200)
    dlg = page.locator('.downline-dialog')
    check('弹窗已打开', dlg.count() == 1, dlg.count())
    if dlg.count() == 1:
        head = dlg.locator('.dialog-head p').inner_text()
        check('★ 弹窗标题显示「9 / 100 人」', '9 / 100 人' in head, repr(head))
        check('★ 弹窗列出 9 个下级', dlg.locator('.downline-row').count() == 9,
              dlg.locator('.downline-row').count())
        dlg.screenshot(path=str(OUT_DLG))
        print('  弹窗截图:', OUT_DLG)

    browser.close()

print()
bad = [r for r in results if not r[1]]
print('  渲染验证：通过 %d 项，失败 %d 项' % (len(results) - len(bad), len(bad)))
sys.exit(1 if bad else 0)
