// 只读诊断：用真实 VIP 账号在真浏览器里打开播放页，看视频到底能不能播。
// 不修改任何线上数据；token 只在进程内使用，不打印。
const { execSync } = require('child_process');
const path = require('path');

const REMOTE = path.join(__dirname, 'remote-exec.cjs');

// 1) 从服务器取一个 diamond 用户的 token + profile（不落盘、不打印 token）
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
const raw = execSync(`node "${REMOTE}" "echo ${b64} | base64 -d > /tmp/_pg.py && python3 /tmp/_pg.py"`, { encoding: 'utf8' });
const { token, profile } = JSON.parse(raw.trim());
const user = profile.user || profile;
console.log('[账号] memberLevel=%s  余额=%s  token长度=%d', user.memberLevel, user.balance, token.length);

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
  const net = [];
  const errors = [];
  page.on('response', async (r) => {
    const u = r.url();
    if (/\.mp4|drama-state|\/api\/profile/.test(u)) {
      const h = r.headers();
      net.push({ url: u.replace('https://dx70.axeb.cn', ''), status: r.status(), len: h['content-length'] || '-', range: h['content-range'] || '-', ct: h['content-type'] || '-' });
    }
  });
  page.on('requestfailed', (r) => errors.push('REQFAIL ' + r.url().replace('https://dx70.axeb.cn', '') + ' :: ' + (r.failure() || {}).errorText));
  page.on('pageerror', (e) => errors.push('PAGEERR ' + String(e).slice(0, 200)));
  page.on('console', (m) => { if (m.type() === 'error') errors.push('CONSOLE ' + m.text().slice(0, 200)); });

  const t0 = Date.now();
  await page.goto('https://dx70.axeb.cn/#/pages/player/player?id=D1789397033595&episode=1', { waitUntil: 'domcontentloaded', timeout: 60000 });
  console.log('[导航] 到 DOMContentLoaded 用时 %dms', Date.now() - t0);

  // 等视频元素出现
  await page.waitForSelector('video', { timeout: 30000 }).catch(() => console.log('!! 30s 内没出现 <video>'));
  await page.waitForTimeout(12000); // 让视频真正开始缓冲

  const state = await page.evaluate(() => {
    const v = document.querySelector('video');
    const lock = document.querySelector('.lock-mask');
    const err = document.querySelector('.video-error');
    const play = document.querySelector('.play');
    if (!v) return { noVideo: true, lock: !!lock, errText: err ? err.textContent : null };
    return {
      src: v.currentSrc || v.src, readyState: v.readyState, networkState: v.networkState,
      error: v.error ? { code: v.error.code, message: v.error.message } : null,
      duration: v.duration, currentTime: v.currentTime, paused: v.paused,
      buffered: v.buffered.length ? [v.buffered.start(0), v.buffered.end(v.buffered.length - 1)] : [],
      videoWidth: v.videoWidth, videoHeight: v.videoHeight,
      lock: !!lock, errText: err ? err.textContent.trim() : null, hasPlayBtn: !!play,
    };
  });
  console.log('[视频元素]', JSON.stringify(state, null, 2));
  console.log('[网络]');
  net.forEach((n) => console.log('   ', JSON.stringify(n)));
  console.log('[错误]', errors.length ? '\n    ' + errors.join('\n    ') : '无');

  await page.screenshot({ path: path.join(__dirname, '_render-player.png'), fullPage: false });
  console.log('[截图] deploy/_render-player.png');
  await browser.close();
})().catch((e) => { console.error('FAILED', e); process.exit(1); });
