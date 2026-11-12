// 发布后回归：真实浏览器打开生产站点，确认没被这次发布搞坏
const { chromium } = require('C:/Users/Administrator/.workbuddy-ai/binaries/node/workspace/node_modules/playwright-core');
const CHROME = 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const SITE = 'https://dx70.axeb.cn';

(async () => {
  const browser = await chromium.launch({ executablePath: CHROME, headless: true });
  const page = await browser.newPage({ viewport: { width: 390, height: 844 } });
  const errs = [];
  page.on('pageerror', e => errs.push(e.message.slice(0, 120)));
  page.on('response', r => { if (r.status() >= 500) errs.push(r.status() + ' ' + r.url().slice(0, 90)); });

  const t0 = Date.now();
  const resp = await page.goto(SITE + '/', { waitUntil: 'domcontentloaded', timeout: 60000 });
  await page.waitForTimeout(9000);

  console.log('首页 HTTP:', resp && resp.status());
  console.log('加载耗时(到 domcontentloaded):', ((Date.now() - t0) / 1000).toFixed(1) + 's');
  console.log('标题:', await page.title());
  console.log('__SM_BOOTED__ =', await page.evaluate(() => window.__SM_BOOTED__));
  console.log('剧卡数量:', await page.locator('.drama-card').count());
  console.log('入口 JS:', await page.evaluate(() => {
    const s = [...document.querySelectorAll('script[src]')].map(x => x.src.split('/').pop());
    return s.filter(x => x.startsWith('index-')).join(', ');
  }));

  console.log('\n--- 后台登录页 ---');
  const r2 = await page.goto(SITE + '/#/pages/admin/admin', { waitUntil: 'domcontentloaded', timeout: 60000 });
  await page.waitForTimeout(4000);
  console.log('HTTP:', r2 && r2.status());
  const adminTxt = await page.evaluate(() => document.body.innerText);
  console.log('出现「登录后台」:', adminTxt.includes('登录后台'));

  console.log('\n--- 下载页 ---');
  const r3 = await page.goto(SITE + '/download.html', { waitUntil: 'domcontentloaded', timeout: 60000 });
  console.log('HTTP:', r3 && r3.status());

  console.log('\n页面异常(5xx / JS 报错):', errs.length ? errs.join(' | ') : '无');
  await browser.close();
})().catch(e => { console.error('TEST ERROR:', e.message); process.exit(1); });
