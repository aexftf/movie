// E2E：让 App 自己走一遍登录（token 由它自己按正确格式落盘），
// 然后把 /api/access/action 桩成 521 空 body，看用户实际看到什么。
const { chromium } = require('C:/Users/Administrator/.workbuddy-ai/binaries/node/workspace/node_modules/playwright-core');
const CHROME = 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const BASE = process.env.BASE || 'http://127.0.0.1:8791';

const USER = { id: 't1', nickname: '测试用户', memberLevel: 'gold', balance: 100, memberExpire: '2027-01-01', invitedCount: 0, watchCount: 0, earnings: 0 };

(async () => {
  const browser = await chromium.launch({ executablePath: CHROME, headless: true });
  const page = await browser.newPage({ viewport: { width: 390, height: 844 } });
  let actionHits = 0;

  await page.route('**/api/**', route => {
    const path = route.request().url().split('/api/')[1].split('?')[0];
    if (path === 'access/action') {
      actionHits++;
      return route.fulfill({ status: 521, contentType: 'text/html', body: '' });   // ← 模拟 EdgeOne 521
    }
    if (path === 'login') {
      return route.fulfill({ status: 200, contentType: 'application/json; charset=utf-8',
        body: JSON.stringify({ token: 'tok-123', user: USER }) });
    }
    if (path === 'profile') {
      return route.fulfill({ status: 200, contentType: 'application/json; charset=utf-8',
        body: JSON.stringify({ user: USER, permissions: [] }) });
    }
    return route.fulfill({ status: 200, contentType: 'application/json; charset=utf-8', body: '{}' });
  });

  // 1) 走真实登录流程
  await page.goto(BASE + '/#/pages/account/account', { waitUntil: 'domcontentloaded' });
  await page.waitForTimeout(2500);
  const inputs = page.locator('.form input');
  console.log('登录表单输入框数量:', await inputs.count());
  await inputs.nth(0).fill('tester');
  await inputs.nth(1).fill('test1234');
  await page.locator('uni-button.submit').click();
  await page.waitForTimeout(3000);
  console.log('登录后 URL:', page.url());
  const stored = await page.evaluate(() => localStorage.getItem('shortmax:user:v3'));
  console.log('本地存储已写入:', stored ? stored.slice(0, 90) + '...' : '(空)');

  // 2) 此时 allowApp 应该已经被 onShow 触发
  const txt = await page.evaluate(() => document.body.innerText);
  const toast = await page.evaluate(() => {
    const el = document.querySelector('.uni-toast, .uni-sample-toast');
    return el ? el.innerText.replace(/\s+/g, ' ').trim() : '(无 toast)';
  });
  console.log('\n=== 521 空响应下的表现 ===');
  console.log('access/action 请求次数(含重试):', actionHits);
  console.log('toast 文本:', toast);
  console.log('出现 Safari 原始报错?', txt.includes('did not match the expected pattern'));
  console.log('出现「网络繁忙」?', txt.includes('网络繁忙'));

  await browser.close();
})().catch(e => { console.error('TEST ERROR:', e.message); process.exit(1); });
