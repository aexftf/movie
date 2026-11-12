"""后台会话页真实渲染验证（零副作用）。

做法：用真实生产站点 https://dx70.axeb.cn 的前端产物，
但把所有 /api/** 请求用 route 拦截 mock 掉 —— 不碰任何生产数据。
登录也走真实流程（mock /api/access/login 返回成功），
这样 token 存进 storage 用的是真实 key，不用去猜。

产出：截图，用于确认「图片」按钮渲染正常、footer 布局没被挤坏。
"""
import json
import os
import pathlib
import struct
import sys
import zlib

from playwright.sync_api import sync_playwright

BASE = 'https://dx70.axeb.cn'
OUT = pathlib.Path(__file__).with_name('_render-admin-chat.png')

PERMS = ['admin.dashboard', 'admin.content.read', 'admin.content.write', 'admin.content.delete',
         'admin.users.read', 'admin.users.edit', 'admin.users.status', 'admin.users.member',
         'admin.users.roles', 'admin.staff', 'admin.roles', 'admin.withdraw.read',
         'admin.withdraw.debit', 'admin.withdraw.pay', 'admin.chat.read', 'admin.chat.reply',
         'admin.chat.delete', 'admin.config', 'admin.help']
STAFF = {'id': 'root', 'username': 'admin', 'name': '超级管理员', 'enabled': True,
         'roleIds': ['root'], 'permissions': PERMS}

CONVERSATIONS = [{'userId': 'U1789361437535', 'nickname': '测试用户', 'username': 'testuser',
                  'phone': '138****0000', 'lastMessage': '[图片]',
                  'updatedAt': '2026-10-01 06:00:12', 'unread': 0}]

MESSAGES = [
    {'id': 'M1', 'role': 'user', 'text': '你好，请问怎么充值？', 'createdAt': '2026-10-01 05:58:01'},
    {'id': 'M2', 'role': 'agent', 'auto': True, 'autoRule': 'fallback',
     'text': '您好，已收到您的消息，客服会在工作时间内尽快回复您。',
     'createdAt': '2026-10-01 05:58:02'},
    {'id': 'M3', 'role': 'agent',
     'text': '[图片]/uploads/images/chat-ef27e0580198c60fdfb663c439e8d934.jpg',
     'createdAt': '2026-10-01 05:59:10'},
    {'id': 'M4', 'role': 'user',
     'text': '[图片]/uploads/images/chat-ffc1ebdb057d64bf04ac1902ce77dd71.png',
     'createdAt': '2026-10-01 06:00:12'},
]


def solid_png(w, h, rgb):
    """生成一张纯色 PNG 当占位图，避免把真实用户图片拉进来。"""
    raw = b''.join(b'\x00' + bytes(rgb) * w for _ in range(h))

    def chunk(tag, data):
        body = tag + data
        return struct.pack('>I', len(data)) + body + struct.pack('>I', zlib.crc32(body) & 0xffffffff)

    return (b'\x89PNG\r\n\x1a\n'
            + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(raw))
            + chunk(b'IEND', b''))


PLACEHOLDER = solid_png(240, 150, (206, 212, 222))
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
    ctx = browser.new_context(viewport={'width': 1440, 'height': 880}, device_scale_factor=2)
    page = ctx.new_page()

    seen = {'login': 0, 'me': 0, 'chats': 0, 'detail': 0}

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
            elif '/api/admin/chats/' in url:
                seen['detail'] += 1
                r.fulfill(status=200, content_type='application/json',
                          body=json.dumps({'messages': MESSAGES}))
            elif '/api/admin/chats' in url:
                seen['chats'] += 1
                r.fulfill(status=200, content_type='application/json',
                          body=json.dumps({'conversations': CONVERSATIONS}))
            else:
                r.fulfill(status=200, content_type='application/json', body='{}')
            return
        if '/uploads/images/' in url:
            r.fulfill(status=200, content_type='image/png', body=PLACEHOLDER)
            return
        r.continue_()

    page.route('**/*', route)

    print('  打开', BASE + '/#/pages/admin/chat')
    page.goto(BASE + '/#/pages/admin/chat', wait_until='networkidle', timeout=60000)
    page.wait_for_timeout(1500)

    # 登录（走真实流程，mock 的登录接口返回成功）
    # 注意：uni-app H5 会把 <button> 渲染成 <uni-button>，<input> 渲染成 <uni-input>，
    # 所以用文本定位而不是 .card button。
    if page.locator('.card input').count() >= 2:
        page.locator('.card input').nth(0).fill('admin')
        page.locator('.card input').nth(1).fill('render-test-only')
        page.wait_for_timeout(300)
        page.locator('.card').get_by_text('登录后台').click()
        page.wait_for_timeout(2500)
        check('登录流程走通（/api/access/login 被调用）', seen['login'] >= 1, 'login=%d' % seen['login'])
        # AdminLayout 登录成功后会 redirectTo 到第一个有权限的页面（内容概览），
        # 所以这里再显式回到客服会话页。整页重载会走 /api/access/me，
        # 顺便验证 token 真的落进了 storage（key 不用猜）。
        page.goto(BASE + '/#/pages/admin/chat', wait_until='networkidle', timeout=60000)
        page.wait_for_timeout(2000)
        check('token 已落进 storage（重载后 /api/access/me 通过）', seen['me'] >= 1, 'me=%d' % seen['me'])
    else:
        check('登录表单存在', False, '未找到 .card input')

    page.wait_for_selector('.conversation', timeout=20000)
    check('后台主界面已渲染（侧栏出现会话）', page.locator('.conversation').count() >= 1)

    # 点开会话
    page.locator('.conversation').first.click()
    page.wait_for_timeout(2000)

    check('消息区已加载（/api/admin/chats/<uid> 被调用）', seen['detail'] >= 1, 'detail=%d' % seen['detail'])
    check('消息气泡数 = 4', page.locator('.message').count() == 4, page.locator('.message').count())
    check('「自动」标签渲染出来了', page.locator('.auto-badge').count() >= 1,
          page.locator('.auto-badge').count())
    check('图片气泡渲染成 <image>（不是纯文本）',
          page.locator('.message-list .chat-image').count() == 2,
          page.locator('.message-list .chat-image').count())

    # 本次改动的重点
    btn = page.locator('.message-area footer .image-button')
    check('★ footer 出现「图片」按钮', btn.count() == 1, btn.count())
    if btn.count() == 1:
        box = btn.bounding_box()
        check('★ 按钮可见且有尺寸', bool(box and box['width'] > 50 and box['height'] > 50),
              '%sx%s' % (round(box['width']) if box else '?', round(box['height']) if box else '?'))
        ta = page.locator('.message-area footer textarea').bounding_box()
        if ta and box:
            check('★ 按钮没有挤坏输入框（textarea 仍 >= 400px 宽）', ta['width'] >= 400, round(ta['width']))
            check('★ 按钮与输入框垂直对齐（高度一致）', abs(ta['height'] - box['height']) <= 6,
                  'textarea=%s 按钮=%s' % (round(ta['height']), round(box['height'])))
        check('★ 按钮文案正确', '图片' in btn.inner_text(), repr(btn.inner_text()))

    # 点一下按钮，确认会创建 file input（不真正选文件）
    # 注意：headless 下 input.click() 会立即被取消 -> 触发 oncancel -> input 被移除，
    # 所以要在 click 那一刻把 accept 抓下来，不能事后 querySelector。
    page.evaluate("""() => {
        window.__picked = 0; window.__accept = '';
        const orig = document.createElement.bind(document);
        document.createElement = function(tag){
            const el = orig(tag);
            if (tag === 'input') {
                el.addEventListener('click', () => { window.__picked++; window.__accept = el.accept || ''; });
            }
            return el;
        };
    }""")
    if btn.count() == 1:
        btn.click()
        page.wait_for_timeout(600)
        check('★ 点击「图片」按钮会唤起文件选择', page.evaluate('window.__picked') >= 1,
              'picked=%d' % page.evaluate('window.__picked'))
        accept = page.evaluate('window.__accept')
        check('★ 文件选择框只接受 png/jpeg', accept == 'image/png,image/jpeg', repr(accept))

    page.screenshot(path=str(OUT), full_page=False)
    print('  截图已保存:', OUT)

    # footer 特写
    try:
        page.locator('.message-area footer').screenshot(path=str(OUT.with_name('_render-footer.png')))
        print('  footer 特写:', OUT.with_name('_render-footer.png'))
    except Exception as exc:
        print('  footer 特写失败:', exc)

    browser.close()

print()
bad = [r for r in results if not r[1]]
print('  渲染验证：通过 %d 项，失败 %d 项' % (len(results) - len(bad), len(bad)))
sys.exit(1 if bad else 0)
