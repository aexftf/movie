// 接管常驻 Chrome（CDP 9222），分步操作腾讯云登录
// 用法: node _teo-cdp.cjs login | shot <名字> | click <序号> | ok | text
const { chromium } = require('C:/Users/Administrator/.workbuddy-ai/binaries/node/workspace/node_modules/playwright-core');
const OUT = 'E:/B/海外短剧app (2)/deploy/_teo-';
const sleep = ms => new Promise(r => setTimeout(r, ms));

(async () => {
  const step = process.argv[2] || 'shot';
  const arg = process.argv[3] || 'cap';
  const browser = await chromium.connectOverCDP('http://127.0.0.1:9222');
  const ctx = browser.contexts()[0];
  const page = ctx.pages()[0] || await ctx.newPage();

  if (step === 'login') {
    const email = process.env.TCLOUD_EMAIL || '';
    const pass = process.env.TCLOUD_PASS || '';
    if (!email || !pass) { console.error('缺少凭据'); process.exit(2); }
    await page.goto('https://cloud.tencent.com/login', { waitUntil: 'domcontentloaded', timeout: 60000 });
    await sleep(3000);
    const tab = page.getByText('邮箱登录', { exact: true }).first();
    if (await tab.count().catch(() => 0)) { await tab.click(); await sleep(1500); }
    await page.locator('input[name="mail"]').fill(email);
    await page.locator('input[name="password"]').fill(pass);
    await sleep(300);
    const btn = page.getByRole('button', { name: /登\s*录/ }).first();
    if (await btn.count().catch(() => 0)) await btn.click(); else await page.locator('input[name="password"]').press('Enter');
    console.log('已提交，等待验证码...');
    await sleep(5000);
  }

  if (step === 'click') {
    const n = parseInt(arg, 10);
    // 验证码九宫格：优先找弹窗里的图片格子
    const tiles = page.locator('[class*="captcha"] img, [class*="verify"] img, .tc-captcha img');
    let cnt = await tiles.count().catch(() => 0);
    console.log('候选格子数量(class):', cnt);
    if (!cnt) {
      const all = page.locator('img');
      const total = await all.count();
      const boxes = [];
      for (let i = 0; i < total; i++) {
        const b = await all.nth(i).boundingBox().catch(() => null);
        if (b && b.width > 40 && b.width < 260 && b.height > 40 && b.height < 260) boxes.push({ i, b });
      }
      console.log('按尺寸筛出的格子:', boxes.length, JSON.stringify(boxes.map(x => ({ i: x.i, x: Math.round(x.b.x), y: Math.round(x.b.y), w: Math.round(x.b.width) }))));
      if (!boxes[n]) { console.error('序号越界'); process.exit(1); }
      await all.nth(boxes[n].i).click();
      console.log('已点击第', n, '个格子');
    } else {
      await tiles.nth(n).click();
      console.log('已点击第', n, '个格子');
    }
    await sleep(600);
  }

  if (step === 'ok') {
    const b = page.getByText('确定', { exact: true }).first();
    if (await b.count().catch(() => 0)) { await b.click(); console.log('已点确定'); }
    else console.log('没找到确定按钮');
    await sleep(5000);
  }

  if (step === 'text') {
    console.log('URL:', page.url());
    console.log((await page.evaluate(() => document.body.innerText)).replace(/\s+/g, ' ').slice(0, 600));
    process.exit(0);
  }

  await page.screenshot({ path: OUT + arg + '.png' });
  console.log('截图:', OUT + arg + '.png');
  console.log('URL:', page.url());
  console.log('文本:', (await page.evaluate(() => document.body.innerText)).replace(/\s+/g, ' ').slice(0, 300));
  process.exit(0);
})().catch(e => { console.error('ERR:', e.message); process.exit(1); });
