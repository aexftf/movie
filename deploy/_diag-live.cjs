// 只读：真浏览器打开线上首页 + 后台登录页，看能不能进去
const path = require('path');
const { chromium } = require('C:/Users/Administrator/.workbuddy-ai/binaries/node/workspace/node_modules/playwright-core');

(async () => {
  const browser = await chromium.launch({ executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true });

  // 1) 手机 UA 打开首页
  const ctx = await browser.newContext({ viewport: { width: 390, height: 844 },
    userAgent: 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_7 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.7.5 Mobile/15E148 Safari/604.1' });
  const page = await ctx.newPage();
  const fails = [];
  page.on('requestfailed', (r) => fails.push(r.url().slice(0, 90) + ' :: ' + (r.failure() || {}).errorText));
  page.on('pageerror', (e) => fails.push('PAGEERR ' + String(e).slice(0, 120)));

  const t0 = Date.now();
  const resp = await page.goto('https://dx70.axeb.cn/', { waitUntil: 'domcontentloaded', timeout: 60000 });
  console.log('[首页] status=%d 用时=%dms', resp.status(), Date.now() - t0);
  await page.waitForTimeout(9000);
  const home = await page.evaluate(() => ({
    cards: document.querySelectorAll('.drama-card').length,
    first: (document.querySelector('.drama-card') || {}).innerText || '',
    booted: window.__SM_BOOTED__,
    bodyLen: document.body.innerText.length,
    txt: document.body.innerText.replace(/\s+/g, ' ').slice(0, 120),
  }));
  console.log('[首页状态]', JSON.stringify(home, null, 1));
  await page.screenshot({ path: path.join(__dirname, '_render-live-home.png') });

  // 2) 后台登录页
  const p2 = await ctx.newPage();
  const t1 = Date.now();
  const r2 = await p2.goto('https://dx70.axeb.cn/#/pages/admin/admin', { waitUntil: 'domcontentloaded', timeout: 60000 });
  console.log('[后台] status=%d 用时=%dms', r2.status(), Date.now() - t1);
  await p2.waitForTimeout(7000);
  const admin = await p2.evaluate(() => ({
    url: location.href,
    bodyLen: document.body.innerText.length,
    txt: document.body.innerText.replace(/\s+/g, ' ').slice(0, 200),
    inputs: document.querySelectorAll('input').length,
    btns: Array.from(document.querySelectorAll('uni-button,button')).map(b => (b.innerText || '').trim()).filter(Boolean).slice(0, 6),
  }));
  console.log('[后台状态]', JSON.stringify(admin, null, 1));
  await p2.screenshot({ path: path.join(__dirname, '_render-live-admin.png') });

  console.log('[失败请求]', fails.length ? fails.slice(0, 8) : '无');
  await browser.close();
})().catch((e) => { console.error('FAILED', e.message); process.exit(1); });
