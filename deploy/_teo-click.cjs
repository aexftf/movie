// 点击页面上的文字并截图（接管常驻 Chrome）
// 用法: node _teo-click.cjs "<文字>" <截图名> [序号]
const { chromium } = require('C:/Users/Administrator/.workbuddy-ai/binaries/node/workspace/node_modules/playwright-core');
const sleep = ms => new Promise(r => setTimeout(r, ms));

(async () => {
  const text = process.argv[2];
  const name = process.argv[3] || 'click';
  const idx = parseInt(process.argv[4] || '0', 10);
  if (!text) { console.error('缺少文字'); process.exit(2); }

  const browser = await chromium.connectOverCDP('http://127.0.0.1:9222');
  const ctx = browser.contexts()[0];
  const page = ctx.pages()[0];

  const loc = page.getByText(text, { exact: true });
  // 先关掉可能残留的抽屉/弹层
  await page.keyboard.press('Escape').catch(() => {});
  await sleep(800);
  const backdrop = page.locator('.app-edgeone-backdrop, .tea-dialog__mask, .tea-drawer__mask');
  if (await backdrop.count().catch(() => 0)) {
    await page.keyboard.press('Escape').catch(() => {});
    await sleep(600);
  }
  const n = await loc.count();
  console.log('匹配到', n, '个「' + text + '」');
  if (!n) { console.log('未找到，当前文本:', (await page.evaluate(() => document.body.innerText)).replace(/\s+/g, ' ').slice(0, 400)); process.exit(1); }
  await loc.nth(idx).click({ timeout: 10000 });
  await sleep(7000);

  await page.screenshot({ path: 'E:/B/海外短剧app (2)/deploy/_teo-' + name + '.png' });
  console.log('截图: _teo-' + name + '.png');
  console.log('URL:', page.url());
  console.log('文本:', (await page.evaluate(() => document.body.innerText)).replace(/\s+/g, ' ').slice(0, 1200));
  process.exit(0);
})().catch(e => { console.error('ERR:', e.message); process.exit(1); });
