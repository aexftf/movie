// 导航 + 截图 + 取文本（接管常驻 Chrome）
// 用法: node _teo-nav.cjs <url> <截图名> [等待毫秒]
const { chromium } = require('C:/Users/Administrator/.workbuddy-ai/binaries/node/workspace/node_modules/playwright-core');
const sleep = ms => new Promise(r => setTimeout(r, ms));

(async () => {
  const url = process.argv[2];
  const name = process.argv[3] || 'nav';
  const wait = parseInt(process.argv[4] || '6000', 10);
  if (!url) { console.error('缺少 url'); process.exit(2); }

  const browser = await chromium.connectOverCDP('http://127.0.0.1:9222');
  const ctx = browser.contexts()[0];
  const page = ctx.pages()[0] || await ctx.newPage();

  await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 60000 }).catch(e => console.log('goto 警告:', e.message.slice(0, 80)));
  await sleep(wait);
  await page.screenshot({ path: 'E:/B/海外短剧app (2)/deploy/_teo-' + name + '.png' });
  console.log('截图: _teo-' + name + '.png');
  console.log('URL:', page.url());
  const txt = (await page.evaluate(() => document.body.innerText)).replace(/\s+/g, ' ');
  console.log('文本:', txt.slice(0, 900));
  process.exit(0);
})().catch(e => { console.error('ERR:', e.message); process.exit(1); });
