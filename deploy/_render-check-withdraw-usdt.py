"""提现改 USDT 后的真实渲染验证（零副作用）。

跑在**本地刚构建的产物** dist/build/h5（127.0.0.1:8100 的 http.server），
所有 /api/** 一律 route 拦截成 mock —— 不登录生产、不提交、不写任何数据。

覆盖两端：
  A. 用户端提现页：银行卡已下线、USDT 选项、地址/二维码二选一、TRC20 校验提示、2 小时文案
  B. 后台提现页：USDT 地址渲染成可复制文本、历史图片行仍渲染成 <image>

用法：python _render-check-withdraw-usdt.py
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
PORT = 8100
# 默认跑本地产物；RENDER_BASE=https://dx70.axeb.cn 可改跑线上生产产物
LIVE = os.environ.get('RENDER_BASE', '').strip()
BASE = LIVE or 'http://127.0.0.1:%d' % PORT
PY = r'C:\Users\Administrator\AppData\Local\Programs\Python\Python312\python.exe'
SUFFIX = '-live' if LIVE else ''
OUT_WITHDRAW = HERE / ('_render-withdraw-usdt%s.png' % SUFFIX)
OUT_PANEL = HERE / ('_render-withdraw-usdt-panel%s.png' % SUFFIX)
OUT_ADMIN = HERE / ('_render-admin-usdt%s.png' % SUFFIX)

ADDR = 'TNPA5p57ocXN8uBzqcZH5mZoULbR639c8V'

# 后台 mock：一行 U 地址（新形态）、一行图片（历史形态）
ADMIN_PAYLOAD = {
    'withdrawals': [
        {'id': 'W1', 'userId': 'U1', 'nickname': '财源广进', 'phone': '13900000001',
         'amount': 1772.0, 'method': 'USDT（U）', 'qrCodeUrl': ADDR, 'payoutType': 'usdt',
         'status': 'processing', 'createdAt': '2026-10-15 08:47:42'},
        {'id': 'W2', 'userId': 'U2', 'nickname': '13999999999', 'phone': '13999999999',
         'amount': 500.0, 'method': '微信收款',
         'qrCodeUrl': '/uploads/images/receipt-3f2a9c1b.png', 'payoutType': 'image',
         'status': 'success', 'createdAt': '2026-10-15 08:40:28'},
    ],
    'payouts': [],
}
PERMS = ['admin.dashboard', 'admin.users.read', 'admin.withdraw.read',
         'admin.withdraw.debit', 'admin.withdraw.pay']
STAFF = {'id': 'root', 'username': 'admin', 'name': '超级管理员', 'enabled': True,
         'roleIds': ['root'], 'permissions': PERMS}
USERS = [{'id': 'U1', 'username': 'u1', 'nickname': '财源广进', 'phone': '13900000001',
          'memberLevel': 'gold', 'balance': 2000.0, 'totalEarnings': 200.0,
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
print('  目标:', BASE, '（线上生产）' if LIVE else '（本地产物）')

try:
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        ctx = browser.new_context(viewport={'width': 390, 'height': 900}, device_scale_factor=2)
        page = ctx.new_page()

        # 1x1 透明 PNG —— 让 uni-image 真的把 src 写进 background-image，才能断言到
        import base64
        PNG = base64.b64decode(
            'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII=')

        def route(r):
            url = r.request.url
            if '/uploads/images/' in url:
                r.fulfill(status=200, content_type='image/png', body=PNG)
                return
            if '/api/' in url:
                if '/api/access/login' in url:
                    body = {'token': 'render-test-token', 'staff': STAFF}
                elif '/api/access/me' in url:
                    body = {'staff': STAFF}
                elif url.rstrip('/').endswith('/api/users'):
                    body = {'users': USERS}
                elif url.rstrip('/').endswith('/api/admin/withdrawals'):
                    body = ADMIN_PAYLOAD
                else:
                    body = {}
                r.fulfill(status=200, content_type='application/json',
                          body=json.dumps(body, ensure_ascii=False))
                return
            r.continue_()

        page.route('**/*', route)

        # ---------- A. 用户端提现页 ----------
        print('  ── A. 用户端提现页 ──')
        page.goto(BASE + '/#/pages/withdraw/withdraw', wait_until='networkidle', timeout=60000)
        page.wait_for_timeout(2000)

        body = page.content()
        items = page.locator('.methods .pay')
        names = [items.nth(i).inner_text().replace('\n', ' ').strip() for i in range(items.count())]
        print('      到账方式:', names)
        check('★ 到账方式 3 项', items.count() == 3, names)
        check('★ 含「USDT（U）」', any('USDT' in n for n in names), names)
        check('★ 银行卡已下线', not any('银行卡' in n for n in names), names)
        check('保留「微信收款」', any('微信收款' in n for n in names))
        check('保留「支付宝收款」', any('支付宝收款' in n for n in names))
        check('到账文案 = 2 小时', '预计 2 小时到账' in body)
        check('已无「1-3 个工作日」', '1-3 个工作日' not in body)

        # 默认（微信）：应是二维码区，不应有 U 地址输入框
        check('默认微信 → 有「收款二维码（必填）」', '收款二维码（必填）' in page.content())
        check('默认微信 → 无 U 地址输入框', page.locator('.addr-input').count() == 0)
        check('默认微信 → 有上传二维码按钮', page.locator('.qr-upload').count() == 1)

        # 切到 USDT
        items.nth(2).click()
        page.wait_for_timeout(900)
        body2 = page.content()
        check('★ 选 USDT → 出现 U 地址输入框', page.locator('.addr-input').count() == 1)
        check('★ 选 USDT → 有「或上传 U 收款二维码（可选）」', '或上传 U 收款二维码' in body2)
        check('★ 选 USDT → 有 TRC20 网络风险提示', '链选错资金无法找回' in body2)
        check('选 USDT → 不再要求「收款二维码（必填）」', '收款二维码（必填）' not in body2)

        # 地址格式校验：错 → 红字；对 → 灰字
        def tip():
            loc = page.locator('.addr-tip')
            return (loc.first.inner_text().strip(),
                    page.evaluate("() => { const e=document.querySelector('.addr-tip'); return e ? getComputedStyle(e).color : ''; }"))

        inp = page.locator('.addr-input input').first
        inp.fill('0x1234567890abcdef')
        page.wait_for_timeout(500)
        t_bad, c_bad = tip()
        print('      非法地址提示:', t_bad, c_bad)
        check('★ 非法地址 → 提示「地址格式不对」', '地址格式不对' in t_bad, t_bad)
        check('★ 非法地址提示是红色', c_bad.replace(' ', '') == 'rgb(244,144,135)', c_bad)

        inp.fill(ADDR)
        page.wait_for_timeout(500)
        t_ok, c_ok = tip()
        print('      合法地址提示:', t_ok, c_ok)
        check('★ 合法地址 → 提示切回网络风险说明', '链选错资金无法找回' in t_ok, t_ok)
        check('★ 合法地址提示不是红色', c_ok.replace(' ', '') != 'rgb(244,144,135)', c_ok)

        # 几何：输入框与提示不重叠
        geo = page.evaluate("""() => {
          const i = document.querySelector('.addr-input');
          const t = document.querySelector('.addr-tip');
          if (!i || !t) return null;
          const a = i.getBoundingClientRect(), b = t.getBoundingClientRect();
          return {inTop: Math.round(a.top), inBottom: Math.round(a.bottom), inW: Math.round(a.width),
                  tipTop: Math.round(b.top), tipH: Math.round(b.height)};
        }""")
        check('★ U 地址输入框已渲染出布局', bool(geo), geo)
        if geo:
            check('★ 输入框与提示不重叠', geo['inBottom'] <= geo['tipTop'] + 1,
                  '输入框底 %s vs 提示顶 %s' % (geo['inBottom'], geo['tipTop']))
            check('输入框撑满卡片宽', geo['inW'] > 250, 'w=%s' % geo['inW'])

        # 登录态：往 storage 里塞 token + 余额，再验证提交前的核对弹窗
        seeded = page.evaluate("""() => {
          const state = { token: 'render-test-token', balance: 2000, nickname: '渲染测试',
                          memberLevel: 'gold', withdrawalRecords: [], notifications: [], settings: {} };
          try {
            if (window.uni && window.uni.setStorageSync) {
              window.uni.setStorageSync('shortmax:user:v3', state);
              return 'uni.setStorageSync';
            }
            localStorage.setItem('shortmax:user:v3', JSON.stringify({ type: 'object', data: state }));
            return 'localStorage';
          } catch (e) { return 'FAILED:' + e.message; }
        }""")
        print('      登录态注入方式:', seeded)
        page.reload(wait_until='networkidle')
        page.wait_for_timeout(2000)

        if seeded and not str(seeded).startswith('FAILED'):
            page.locator('.methods .pay').nth(2).click()
            page.wait_for_timeout(600)
            page.locator('.addr-input input').first.fill(ADDR)
            page.locator('.amount-input input').first.fill('100')
            page.wait_for_timeout(400)
            logged = page.locator('.balance b').inner_text().strip()
            print('      余额显示:', logged)
            page.screenshot(path=str(OUT_PANEL), full_page=True)
            if '2000' in logged:
                page.locator('uni-button.gold-button').first.click()
                page.wait_for_timeout(1500)
                modal = page.locator('uni-modal, .uni-modal').first
                mtext = modal.inner_text().replace('\n', ' | ') if modal.count() else ''
                print('      弹窗文案:', mtext[:160])
                check('★ 提交前弹窗带完整 U 地址供核对', ADDR in mtext, mtext[:120])
                check('★ 弹窗带 TRC20 网络提醒', 'TRC20' in mtext, mtext[:120])
                check('弹窗金额正确', '100.00' in mtext, mtext[:120])
                page.screenshot(path=str(OUT_WITHDRAW), full_page=True)
            else:
                check('登录态注入生效（余额显示 2000）', False, logged)
        page.screenshot(path=str(OUT_WITHDRAW), full_page=True)

        # ---------- B. 后台提现页（桌面控制台，另开 1440 宽上下文）----------
        print('  ── B. 后台「提现与打款扣款」页（1440px）──')
        ctx2 = browser.new_context(viewport={'width': 1440, 'height': 1000}, device_scale_factor=2)
        page2 = ctx2.new_page()
        page2.route('**/*', route)
        page2.goto(BASE + '/#/pages/admin/withdrawals', wait_until='networkidle', timeout=60000)
        page2.wait_for_timeout(1500)
        if page2.locator('.card input').count() >= 2:
            page2.locator('.card input').nth(0).fill('admin')
            page2.locator('.card input').nth(1).fill('render-test-only')
            page2.wait_for_timeout(300)
            page2.locator('.card').get_by_text('登录后台').click()
            page2.wait_for_timeout(2500)
            page2.goto(BASE + '/#/pages/admin/withdrawals', wait_until='networkidle', timeout=60000)
            page2.wait_for_timeout(2500)

        abody = page2.content()
        rows = page2.locator('.request-row')
        print('      提现行数:', rows.count())
        check('★ 后台渲染出 2 条提现申请', rows.count() == 2, rows.count())
        check('★ U 地址行渲染成文本块（不是破图）', page2.locator('.payout-text').count() == 1)
        check('★ U 地址完整显示', ADDR in abody)
        # uni-app 把 <image> 渲染成 <uni-image><div style="background-image:url(...)"></div></uni-image>
        img_count = page2.locator('.request-row uni-image').count()
        img_src = page2.evaluate("""() => {
          const d = document.querySelector('.request-row uni-image div');
          return d ? (d.style.backgroundImage || '') : '';
        }""")
        print('      图片行:', img_count, img_src)
        check('★ 历史图片行仍渲染成图片', img_count == 1, img_count)
        check('★ 图片行背景图指向已上传的 receipt 文件',
              'receipt-3f2a9c1b.png' in str(img_src), img_src)
        check('U 地址旁标注「USDT 地址」', 'USDT 地址' in abody)
        check('提示「点击复制」', '点击复制' in abody)

        pg = page2.evaluate("""() => {
          const e = document.querySelector('.payout-text');
          if (!e) return null;
          const r = e.getBoundingClientRect();
          const t = e.querySelector('uni-text, text');
          return {w: Math.round(r.width), h: Math.round(r.height),
                  txt: t ? t.innerText.trim() : '',
                  overflow: t ? t.scrollWidth > t.clientWidth + 1 : null};
        }""")
        print('      U 地址块:', pg)
        check('U 地址块已布局', bool(pg and pg['w'] > 80), pg)
        check('U 地址文本完整未截断', bool(pg and pg['txt'] == ADDR), pg and pg['txt'])
        page2.screenshot(path=str(OUT_ADMIN), full_page=True)

        print('  截图已保存:', OUT_WITHDRAW, '/', OUT_ADMIN)
        browser.close()
finally:
    if srv:
        srv.terminate()

print()
bad = [r for r in results if not r[1]]
print('  渲染验证：通过 %d 项，失败 %d 项' % (len(results) - len(bad), len(bad)))
for nm, _, e in bad:
    print('    - %s  %s' % (nm, e))
sys.exit(1 if bad else 0)
