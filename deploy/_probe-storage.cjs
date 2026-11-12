const { chromium } = require('C:/Users/Administrator/.workbuddy-ai/binaries/node/workspace/node_modules/playwright-core');
const CHROME = 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const BASE = 'http://127.0.0.1:8791';
(async () => {
  const browser = await chromium.launch({ executablePath: CHROME, headless: true });
  const page = await browser.newPage({ viewport: { width: 390, height: 844 } });
  await page.route('**/api/**', r => r.fulfill({ status: 200, contentType: 'application/json', body: '{}' }));
  await page.goto(BASE + '/', { waitUntil: 'domcontentloaded' });
  await page.waitForTimeout(2500);
  console.log('window.uni 存在?', await page.evaluate(() => typeof window.uni));
  const fmt = await page.evaluate(() => {
    if (!window.uni) return 'no uni';
    window.uni.setStorageSync('__probe__', { token: 'abc', n: 1 });
    return localStorage.getItem('__probe__');
  });
  console.log('uni 写入后的 localStorage 原文:', fmt);
  console.log('getStorageSync 读回:', await page.evaluate(() => JSON.stringify(window.uni.getStorageSync('__probe__'))));
  await browser.close();
})().catch(e => { console.error('ERR', e.message); process.exit(1); });
