// 把已打开的 Chrome 切到干净的腾讯云登录页，并置顶，等用户自己输入
const { chromium } = require('C:/Users/Administrator/.workbuddy-ai/binaries/node/workspace/node_modules/playwright-core');
const sleep = ms => new Promise(r => setTimeout(r, ms));

(async () => {
  const browser = await chromium.connectOverCDP('http://127.0.0.1:9222');
  const ctx = browser.contexts()[0];
  const page = ctx.pages()[0] || await ctx.newPage();

  await page.goto('https://cloud.tencent.com/login', { waitUntil: 'domcontentloaded', timeout: 60000 });
  await sleep(2500);

  // 切到邮箱登录
  const tab = page.getByText('邮箱登录', { exact: true }).first();
  if (await tab.count().catch(() => 0)) { await tab.click().catch(() => {}); await sleep(1200); }

  // 清空上次填的内容（密码不留在框里）
  for (const sel of ['input[name="mail"]', 'input[name="password"]']) {
    const el = page.locator(sel).first();
    if (await el.count().catch(() => 0)) { await el.fill('').catch(() => {}); }
  }

  await page.bringToFront().catch(() => {});
  await page.screenshot({ path: 'E:/B/海外短剧app (2)/deploy/_teo-ready.png' });
  console.log('已打开并置顶，输入框已清空');
  console.log('URL:', page.url());
  process.exit(0);
})().catch(e => { console.error('ERR:', e.message); process.exit(1); });
