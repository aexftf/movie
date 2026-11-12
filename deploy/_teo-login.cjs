// 尝试用邮箱+密码登录腾讯云（凭据只从环境变量读取，不落盘、不打印）
const { chromium } = require('C:/Users/Administrator/.workbuddy-ai/binaries/node/workspace/node_modules/playwright-core');
const CHROME = 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const OUT = 'E:/B/海外短剧app (2)/deploy/_teo-login';

const sleep = ms => new Promise(r => setTimeout(r, ms));

(async () => {
  const email = process.env.TCLOUD_EMAIL || '';
  const pass = process.env.TCLOUD_PASS || '';
  if (!email || !pass) { console.error('缺少 TCLOUD_EMAIL / TCLOUD_PASS'); process.exit(2); }

  const browser = await chromium.launch({ executablePath: CHROME, headless: true });
  const page = await browser.newPage({ viewport: { width: 1280, height: 900 } });

  await page.goto('https://cloud.tencent.com/login', { waitUntil: 'domcontentloaded', timeout: 60000 });
  await sleep(3000);

  // 切到「邮箱登录」
  for (const t of ['邮箱登录', '邮箱']) {
    const el = page.getByText(t, { exact: true }).first();
    if (await el.count().catch(() => 0)) {
      try { await el.click({ timeout: 3000 }); console.log('点击标签:', t); await sleep(2000); break; } catch {}
    }
  }
  await page.screenshot({ path: OUT + '-02-email-tab.png' });

  const dump = async tag => {
    const n = await page.locator('input').count();
    const list = [];
    for (let i = 0; i < n; i++) {
      const info = await page.locator('input').nth(i).evaluate(el => ({
        type: el.type, ph: el.placeholder || '', name: el.name || '', id: el.id || '',
        visible: !!el.offsetParent
      })).catch(() => null);
      list.push(info);
    }
    console.log(`[${tag}] input 数量=${n}`, JSON.stringify(list));
    console.log(`[${tag}] 文本:`, (await page.evaluate(() => document.body.innerText)).replace(/\s+/g, ' ').slice(0, 200));
  };
  await dump('切标签后');

  // 填邮箱
  const emailInput = page.locator('input[placeholder*="邮箱"], input[placeholder*="账号"], input[name*="email"], input[type="text"]').first();
  if (await emailInput.count().catch(() => 0)) {
    await emailInput.fill(email);
    console.log('已填入邮箱');
  } else {
    console.log('没找到邮箱输入框，终止');
    await page.screenshot({ path: OUT + '-03-noinput.png' });
    await browser.close();
    return;
  }
  await sleep(500);

  // 若有「下一步」按钮
  for (const t of ['下一步', '继续']) {
    const b = page.getByRole('button', { name: t }).first();
    if (await b.count().catch(() => 0)) { try { await b.click({ timeout: 2000 }); console.log('点击:', t); await sleep(2000); } catch {} }
  }
  await page.screenshot({ path: OUT + '-03-email-filled.png' });
  await dump('填邮箱后');

  // 填密码
  const pwd = page.locator('input[type="password"]').first();
  if (await pwd.count().catch(() => 0)) {
    await pwd.fill(pass);
    console.log('已填入密码（不打印）');
    await sleep(500);
    const loginBtn = page.getByRole('button', { name: /登录|登 录/ }).first();
    if (await loginBtn.count().catch(() => 0)) { await loginBtn.click(); console.log('已点登录'); }
    else { await pwd.press('Enter'); console.log('已回车提交'); }
    await sleep(6000);
  } else {
    console.log('没出现密码框（可能需要先过滑块/验证码）');
  }

  await page.screenshot({ path: OUT + '-04-after-submit.png', fullPage: false });
  console.log('\n=== 提交后 ===');
  console.log('URL:', page.url());
  const txt = (await page.evaluate(() => document.body.innerText)).replace(/\s+/g, ' ');
  console.log('页面文本:', txt.slice(0, 500));

  await browser.close();
})().catch(e => { console.error('ERR:', e.message); process.exit(1); });
