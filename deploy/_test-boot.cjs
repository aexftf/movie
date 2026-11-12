const { chromium } = require('C:/Users/Administrator/.workbuddy-ai/binaries/node/workspace/node_modules/playwright-core');
const CHROME = 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const BASE = 'http://127.0.0.1:8791';
(async () => {
  const browser = await chromium.launch({ executablePath: CHROME, headless: true });
  const page = await browser.newPage({ viewport: { width: 390, height: 844 } });
  page.on('console', m => console.log('[console:' + m.type() + ']', m.text().slice(0, 200)));
  page.on('pageerror', e => console.log('[pageerror]', e.message.slice(0, 300)));
  page.on('requestfailed', r => console.log('[reqfail]', r.url().slice(0, 120), r.failure() && r.failure().errorText));
  const resp = await page.goto(BASE + '/', { waitUntil: 'networkidle' });
  console.log('HTTP:', resp && resp.status());
  console.log('TITLE:', await page.title());
  console.log('URL:', page.url());
  await page.waitForTimeout(2000);
  const t = await page.evaluate(() => document.body.innerText);
  console.log('BODY(前 300 字):', JSON.stringify(t.slice(0, 300)));
  console.log('__SM_BOOTED__ =', await page.evaluate(() => window.__SM_BOOTED__));
  await browser.close();
})().catch(e => { console.error('ERR', e.message); process.exit(1); });
