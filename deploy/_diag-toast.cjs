// 只读：用真实至尊会员账号复现「The string did not match the expected pattern.」toast
const path = require('path');
const { execSync } = require('child_process');
const REMOTE = path.join(__dirname, 'remote-exec.cjs');

const py = `
import json,subprocess
d=json.load(open('/var/lib/shortmax/users.json'))
us={u['id']:u for u in d.get('users',[])}
tok=None; uid=None
for t,i in d.get('tokens',{}).items():
    u=us.get(i)
    if u and u.get('username')=='17318368188':
        tok=t; uid=i; break
if not tok:
    for t,i in d.get('tokens',{}).items():
        u=us.get(i)
        if u and u.get('memberLevel')=='supreme':
            tok=t; uid=i; break
p=subprocess.run(['curl','-k','-s','-H','Host: dx70.axeb.cn','-H','Authorization: Bearer '+tok,'https://127.0.0.1/api/profile'],capture_output=True,text=True)
print(json.dumps({'token':tok,'profile':json.loads(p.stdout)},ensure_ascii=False))
`;
const raw = execSync(`node "${REMOTE}" "echo ${Buffer.from(py).toString('base64')} | base64 -d > /tmp/_pg9.py && python3 /tmp/_pg9.py"`, { encoding: 'utf8' });
const { token, profile } = JSON.parse(raw.trim());
const user = profile.user || profile;
console.log('[账号] %s 等级=%s 到期=%s', user.username, user.memberLevel, user.memberExpire);

const { chromium } = require('C:/Users/Administrator/.workbuddy-ai/binaries/node/workspace/node_modules/playwright-core');

(async () => {
  const browser = await chromium.launch({ executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true });
  const ctx = await browser.newContext({ viewport: { width: 390, height: 844 },
    userAgent: 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_7 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.7.5 Mobile/15E148 Safari/604.1' });
  await ctx.addCookies([{ name: 'shortmax_app', value: token, domain: 'dx70.axeb.cn', path: '/' }]);
  await ctx.addInitScript((u) => { try { localStorage.setItem('shortmax:user:v3', JSON.stringify({ type: 'object', data: u })); } catch (e) {} }, user);

  const page = await ctx.newPage();
  const errs = [];
  const toasts = [];
  page.on('pageerror', (e) => errs.push('PAGEERR: ' + String(e).slice(0, 200)));
  page.on('console', (m) => { if (m.type() === 'error') errs.push('CONSOLE: ' + m.text().slice(0, 200)); });
  page.on('response', async (r) => {
    const u = r.url();
    if (u.includes('/api/access/')) {
      let body = '';
      try { body = (await r.text()).slice(0, 160); } catch (e) {}
      errs.push('API ' + r.status() + ' ' + u.replace('https://dx70.axeb.cn', '') + ' :: ' + body);
    }
  });

  await page.goto('https://dx70.axeb.cn/', { waitUntil: 'domcontentloaded', timeout: 60000 });

  // 每 500ms 扫一次 toast
  for (let i = 0; i < 40; i++) {
    const t = await page.evaluate(() => {
      const nodes = document.querySelectorAll('.uni-toast, .uni-sample-toast, .uni-modal, [class*="toast"]');
      return Array.from(nodes).map((n) => (n.innerText || '').replace(/\s+/g, ' ').trim()).filter(Boolean);
    });
    t.forEach((x) => { if (!toasts.includes(x)) toasts.push(x); });
    await page.waitForTimeout(500);
  }

  // 再切到「我的」
  await page.evaluate(() => { const t = document.querySelector('#tabbar, uni-view[class*="tab"]'); if (t) t.click(); });
  await page.waitForTimeout(3000);
  const t2 = await page.evaluate(() => Array.from(document.querySelectorAll('.uni-toast,[class*="toast"]')).map((n) => (n.innerText || '').trim()).filter(Boolean));
  t2.forEach((x) => { if (!toasts.includes(x)) toasts.push(x); });

  console.log('[抓到的 toast]', toasts.length ? toasts : '无');
  console.log('[控制台/接口]');
  errs.forEach((e) => console.log('   ', e));
  await page.screenshot({ path: path.join(__dirname, '_render-repro.png') });
  await browser.close();
})().catch((e) => { console.error('FAILED', e.message); process.exit(1); });
