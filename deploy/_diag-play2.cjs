// 只读诊断 2：模拟真实用户 —— 先进首页等数据加载，再点剧卡进播放页。
const { execSync } = require('child_process');
const path = require('path');
const REMOTE = path.join(__dirname, 'remote-exec.cjs');

const py = `
import json,subprocess
d=json.load(open('/var/lib/shortmax/users.json'))
us={u['id']:u for u in d.get('users',[])}
tok=None
for t,uid in d.get('tokens',{}).items():
    u=us.get(uid)
    if u and u.get('enabled',True) and u.get('memberLevel')=='diamond':
        tok=t;break
p=subprocess.run(['curl','-k','-s','-H','Host: dx70.axeb.cn','-H','Authorization: Bearer '+tok,'https://127.0.0.1/api/profile'],capture_output=True,text=True)
print(json.dumps({'token':tok,'profile':json.loads(p.stdout)},ensure_ascii=False))
`;
const b64 = Buffer.from(py, 'utf8').toString('base64');
const raw = execSync(`node "${REMOTE}" "echo ${b64} | base64 -d > /tmp/_pg2.py && python3 /tmp/_pg2.py"`, { encoding: 'utf8' });
const { token, profile } = JSON.parse(raw.trim());
const user = profile.user || profile;

const { chromium } = require('C:/Users/Administrator/.workbuddy-ai/binaries/node/workspace/node_modules/playwright-core');

(async () => {
  const browser = await chromium.launch({ executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true });
  const ctx = await browser.newContext({
    viewport: { width: 390, height: 844 },
    userAgent: 'Mozilla/5.0 (Linux; Android 12; CHZ-AL00) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36',
  });
  await ctx.addCookies([{ name: 'shortmax_app', value: token, domain: 'dx70.axeb.cn', path: '/' }]);
  await ctx.addInitScript((u) => {
    try { localStorage.setItem('shortmax:user:v3', JSON.stringify({ type: 'object', data: u })); } catch (e) {}
  }, user);

  const page = await ctx.newPage();
  const mp4 = [];
  page.on('response', (r) => {
    const u = r.url();
    if (/\.mp4/.test(u)) mp4.push({ t: Date.now(), url: u.replace('https://dx70.axeb.cn', ''), status: r.status(), len: r.headers()['content-length'] || '-' });
  });
  page.on('pageerror', (e) => console.log('[PAGEERR]', String(e).slice(0, 160)));

  const t0 = Date.now();
  await page.goto('https://dx70.axeb.cn/', { waitUntil: 'domcontentloaded', timeout: 60000 });
  console.log('[首页] DOMContentLoaded %dms', Date.now() - t0);
  await page.waitForTimeout(6000);

  // 首页剧卡：找第一个可点进播放页的元素
  const cards = await page.evaluate(() => {
    const out = [];
    document.querySelectorAll('[class*="card"],[class*="item"],[class*="poster"]').forEach((el) => {
      const txt = (el.textContent || '').trim().slice(0, 20);
      if (txt && out.length < 12) out.push({ cls: el.className.toString().slice(0, 40), txt });
    });
    return out;
  });
  console.log('[首页卡片样例]', JSON.stringify(cards.slice(0, 8), null, 1));

  // 直接点第一个剧卡（用 a 标签或带 href 的元素）
  const clicked = await page.evaluate(() => {
    const el = document.querySelector('uni-view[class*="card"]');
    if (el) { el.dispatchEvent(new MouseEvent('click', { bubbles: true })); return el.className.toString(); }
    return null;
  });
  console.log('[点击]', clicked);
  await page.waitForTimeout(4000);
  console.log('[点击后 URL]', page.url());

  // 再等 12 秒看视频是否播起来
  await page.waitForTimeout(12000);
  const st = await page.evaluate(() => {
    const v = document.querySelector('video');
    if (!v) return { noVideo: true, url: location.hash };
    return {
      url: location.hash, src: v.currentSrc || v.src, readyState: v.readyState,
      error: v.error ? v.error.code : null, duration: v.duration, currentTime: v.currentTime,
      paused: v.paused, w: v.videoWidth, h: v.videoHeight,
      buffered: v.buffered.length ? [v.buffered.start(0), v.buffered.end(v.buffered.length - 1)] : [],
      errText: (document.querySelector('.video-error') || {}).textContent || null,
      title: (document.querySelector('.title') || {}).textContent || null,
    };
  });
  console.log('[播放页状态]', JSON.stringify(st, null, 1));
  console.log('[mp4 请求序列]');
  mp4.forEach((m) => console.log('   +' + (m.t - t0) + 'ms', m.status, m.url, m.len));
  await page.screenshot({ path: path.join(__dirname, '_render-home-flow.png') });
  await browser.close();
})().catch((e) => { console.error('FAILED', e); process.exit(1); });
