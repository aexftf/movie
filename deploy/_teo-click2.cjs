// 关掉所有遮罩后点击目标文字
// 用法: node _teo-click2.cjs "<文字>" <截图名>
const { chromium } = require('C:/Users/Administrator/.workbuddy-ai/binaries/node/workspace/node_modules/playwright-core');
const sleep = ms => new Promise(r => setTimeout(r, ms));

(async () => {
  const text = process.argv[2];
  const name = process.argv[3] || 'click';
  const browser = await chromium.connectOverCDP('http://127.0.0.1:9222');
  const page = browser.contexts()[0].pages()[0];

  // 关遮罩：先 Escape，再点空白处，最后兜底移除
  await page.keyboard.press('Escape').catch(() => {});
  await sleep(500);
  await page.mouse.click(30, 500).catch(() => {});
  await sleep(500);
  await page.evaluate(() => {
    document.querySelectorAll('.app-edgeone-backdrop, #tea-overlay-root-clone').forEach(el => el.remove());
  }).catch(() => {});
  await sleep(400);

  const loc = page.getByText(text, { exact: true });
  const n = await loc.count();
  console.log('匹配到', n, '个「' + text + '」');
  if (!n) { process.exit(1); }
  await loc.nth(0).click({ timeout: 10000, force: true });
  await sleep(7000);

  await page.screenshot({ path: 'E:/B/海外短剧app (2)/deploy/_teo-' + name + '.png' });
  console.log('截图: _teo-' + name + '.png');
  console.log('URL:', page.url());
  console.log('文本:', (await page.evaluate(() => document.body.innerText)).replace(/\s+/g, ' ').slice(0, 1000));
  process.exit(0);
})().catch(e => { console.error('ERR:', e.message.slice(0, 200)); process.exit(1); });
