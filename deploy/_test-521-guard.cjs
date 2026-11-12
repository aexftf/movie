// 验证 521 防御补丁：本地静态服务没有后端，所以把 /api/** 全部打桩，
// 只让 /api/access/action 返回 521 空 body，看用户实际看到什么。
const { chromium } = require('C:/Users/Administrator/.workbuddy-ai/binaries/node/workspace/node_modules/playwright-core');
const CHROME = 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const BASE = 'http://127.0.0.1:8791';

(async () => {
  const browser = await chromium.launch({ executablePath: CHROME, headless: true });
  const ctx = await browser.newContext({ viewport: { width: 390, height: 844 } });
  await ctx.addInitScript(() => {
    localStorage.setItem('shortmax:user:v3', JSON.stringify({
      id: 't1', nickname: '测试', token: 'fake-token', memberLevel: 'gold',
      balance: 100, invitedCount: 0, permissions: []
    }));
  });
  const page = await ctx.newPage();
  let actionHits = 0;
  const apiLog = [];

  await page.route('**/api/**', route => {
    const url = route.request().url();
    const path = url.split('/api/')[1].split('?')[0];
    apiLog.push(route.request().method() + ' ' + path);
    if (path === 'access/action') {
      actionHits++;
      return route.fulfill({ status: 521, contentType: 'text/html', body: '' });
    }
    return route.fulfill({ status: 200, contentType: 'application/json; charset=utf-8', body: '{}' });
  });

  console.log('--- 场景 1：/api/access/action 返回 521 空 body ---');
  await page.goto(BASE + '/#/pages/vip/vip', { waitUntil: 'domcontentloaded' });
  await page.waitForTimeout(5000);
  const t1 = await page.evaluate(() => document.body.innerText);
  const toast1 = await page.evaluate(() => {
    const el = document.querySelector('.uni-toast, .uni-sample-toast');
    return el ? el.innerText.replace(/\s+/g, ' ').trim() : '(无 toast)';
  });
  console.log('access/action 请求次数(含重试):', actionHits);
  console.log('toast 文本:', toast1);
  console.log('出现 Safari 原始报错?', t1.includes('did not match the expected pattern'));
  console.log('当前 URL:', page.url());
  console.log('API 调用记录:', apiLog.slice(0, 8).join(' | '));

  console.log('\n--- 场景 2：/api/access/action 返回 401 + 正常 JSON ---');
  actionHits = 0; apiLog.length = 0;
  await page.unroute('**/api/**');
  await page.route('**/api/**', route => {
    const path = route.request().url().split('/api/')[1].split('?')[0];
    apiLog.push(route.request().method() + ' ' + path);
    if (path === 'access/action') {
      actionHits++;
      return route.fulfill({ status: 401, contentType: 'application/json; charset=utf-8',
        body: JSON.stringify({ error: '暂无操作权限' }) });
    }
    return route.fulfill({ status: 200, contentType: 'application/json; charset=utf-8', body: '{}' });
  });
  await page.goto(BASE + '/#/pages/invite/invite', { waitUntil: 'domcontentloaded' });
  await page.waitForTimeout(4000);
  const t2 = await page.evaluate(() => document.body.innerText);
  console.log('access/action 请求次数:', actionHits);
  console.log('出现「暂无操作权限」?', t2.includes('暂无操作权限'));

  await browser.close();
})().catch(e => { console.error('TEST ERROR:', e.message); process.exit(1); });
