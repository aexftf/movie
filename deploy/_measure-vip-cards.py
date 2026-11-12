"""本地量会员卡：文案有没有被 nowrap 顶出卡片 / 有没有超出固定高度。

跑在本地 dist/build/h5（由 8099 端口的 http.server 提供），不碰生产。
"""
import json
import pathlib
import subprocess
import sys
import time

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(r'E:\B\海外短剧app (2)')
DIST = ROOT / 'dist' / 'build' / 'h5'
PORT = 8099
BASE = 'http://127.0.0.1:%d' % PORT
PY = r'C:\Users\Administrator\AppData\Local\Programs\Python\Python312\python.exe'

srv = subprocess.Popen([PY, '-m', 'http.server', str(PORT), '--bind', '127.0.0.1'],
                       cwd=str(DIST), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(2.0)

results = []


def check(label, ok, extra=''):
    results.append((label, ok, extra))
    print('    %s %s%s' % ('✓' if ok else '✗', label, ('  -> ' + str(extra)) if extra else ''))


try:
    with sync_playwright() as pw:
        browser = pw.chromium.launch()

        for vw in (375, 390):
            print('  ── 视口宽度 %dpx ──' % vw)
            ctx = browser.new_context(viewport={'width': vw, 'height': 900}, device_scale_factor=2)
            page = ctx.new_page()

            def route(r):
                if '/api/' in r.request.url:
                    r.fulfill(status=200, content_type='application/json', body='{}')
                    return
                r.continue_()

            page.route('**/*', route)
            page.goto(BASE + '/#/pages/vip/vip', wait_until='networkidle', timeout=60000)
            page.wait_for_timeout(2000)

            data = page.evaluate("""() => {
              const out = [];
              document.querySelectorAll('.member-card').forEach(card => {
                const name = card.querySelector('.member-name').innerText.trim();
                const box  = card.querySelector('.benefits');
                const lines = [...box.children].map(t => ({
                  txt: t.innerText.replace('◆','').trim(),
                  w: t.scrollWidth, cw: t.clientWidth,
                  overflow: t.scrollWidth > t.clientWidth + 1
                }));
                out.push({name, boxH: box.clientHeight, boxScrollH: box.scrollHeight,
                          boxOverflow: box.scrollHeight > box.clientHeight + 1,
                          cardW: card.clientWidth, lines});
              });
              return out;
            }""")

            for c in data:
                print('    【%s】卡宽 %dpx  文案区 %d/%d' % (c['name'], c['cardW'], c['boxScrollH'], c['boxH']))
                for ln in c['lines']:
                    flag = 'OVERFLOW' if ln['overflow'] else 'ok'
                    print('        %-30s w=%3d cw=%3d  %s' % (ln['txt'], ln['w'], ln['cw'], flag))
                tag = '%dpx' % vw
                check('[%s] %s 文案区未被裁切' % (tag, c['name']), not c['boxOverflow'],
                      '%d/%d' % (c['boxScrollH'], c['boxH']))
                bad = [ln['txt'] for ln in c['lines'] if ln['overflow']]
                check('[%s] %s 文案行未顶出卡片' % (tag, c['name']), not bad, bad)

            if vw == 390:
                page.screenshot(path=str(ROOT / 'deploy' / '_render-vip-cards-local.png'), full_page=True)
            ctx.close()

        browser.close()
finally:
    srv.terminate()

print()
bad = [r for r in results if not r[1]]
print('  本地量测：通过 %d 项，失败 %d 项' % (len(results) - len(bad), len(bad)))
sys.exit(1 if bad else 0)
