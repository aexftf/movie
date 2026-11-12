// 用 JS 按文本找元素并点击（绕过遮挡/虚拟列表）
// 用法: node _teo-jsclick.cjs "<文字>" <截图名>
const { chromium } = require('C:/Users/Administrator/.workbuddy-ai/binaries/node/workspace/node_modules/playwright-core');
const sleep = ms => new Promise(r => setTimeout(r, ms));

(async () => {
  const text = process.argv[2];
  const name = process.argv[3] || 'jsclick';
  const browser = await chromium.connectOverCDP('http://127.0.0.1:9222');
  const page = browser.contexts()[0].pages()[0];

  const res = await page.evaluate((t) => {
    const all = [...document.querySelectorAll('a,span,div,li,button,p')];
    const hits = all.filter(el => el.textContent && el.textContent.trim() === t);
    if (!hits.length) return { ok: false, count: 0 };
    // 取最深的那个（避免点到父容器）
    hits.sort((a, b) => b.querySelectorAll('*').length - a.querySelectorAll('*').length);
    const el = hits[hits.length - 1];
    el.scrollIntoView({ block: 'center' });
    el.click();
    return { ok: true, count: hits.length, tag: el.tagName, cls: String(el.className).slice(0, 60) };
  }, text);
  console.log('结果:', JSON.stringify(res));
  await sleep(7000);

  await page.screenshot({ path: 'E:/B/海外短剧app (2)/deploy/_teo-' + name + '.png' });
  console.log('截图: _teo-' + name + '.png');
  console.log('URL:', page.url());
  console.log('文本:', (await page.evaluate(() => document.body.innerText)).replace(/\s+/g, ' ').slice(0, 1100));
  process.exit(0);
})().catch(e => { console.error('ERR:', e.message.slice(0, 200)); process.exit(1); });
