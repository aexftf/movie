// 只读诊断 3：量化「假目录」持续多久，以及真实剧卡能否正常播放。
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
const raw = execSync(`node "${REMOTE}" "echo ${Buffer.from(py).toString('base64')} | base64 -d > /tmp/_pg3.py && python3 /tmp/_pg3.py"`, { encoding: 'utf8' });
const { token, profile } = JSON.parse(raw.trim());
const user = profile.user || profile;

const { chromium } = require('C:/Users/Administrator/.workbuddy-ai/binaries/node/workspace/node_modules/playwright-core');

(async () => {
  const browser = await chromium.launch({ executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true });
  const ctx = await browser.newContext({ viewport: { width: 390, height: 844 },
    userAgent: 'Mozilla/5.0 (Linux; Android 12; CHZ-AL00) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36' });
  await ctx.addCookies([{ name: 'shortmax_app', value: token, domain: 'dx70.axeb.cn', path: '/' }]);
  await ctx.addInitScript((u) => { try { localStorage.setItem('shortmax:user:v3', JSON.stringify({ type: 'object', data: u })); } catch (e) {} }, user);

  const page = await ctx.newPage();
  const t0 = Date.now();
  let dsDone = null, dsStatus = null;
  page.on('response', (r) => {
    if (r.url().includes('/api/drama-state')) { dsStatus = r.status(); dsDone = Date.now() - t0; }
  });

  await page.goto('https://dx70.axeb.cn/', { waitUntil: 'domcontentloaded', timeout: 60000 });

  // 轮询第一张剧卡的标题，看假数据持续多久
  const timeline = [];
  for (let i = 0; i < 60; i++) {
    const info = await page.evaluate(() => {
      const el = document.querySelector('uni-view.drama-card, .drama-card');
      if (!el) return null;
      const t = el.innerText || el.textContent || '';
      return { txt: t.replace(/\s+/g, ' ').trim().slice(0, 40), cls: el.className };
    });
    const key = info ? info.txt : '(无卡片)';
    if (!timeline.length || timeline[timeline.length - 1].txt !== key) timeline.push({ t: Date.now() - t0, txt: key });
    if (info && info.txt && info.txt.length > 4 && !info.txt.includes('每日上限')) break;
    await page.waitForTimeout(500);
  }
  console.log('[drama-state] 状态=%s 完成于 %sms', dsStatus, dsDone);
  console.log('[首页首卡变化时间线]');
  timeline.forEach((x) => console.log('   +%sms  "%s"', x.t, x.txt));

  // 点击第一张真实剧卡
  const before = await page.evaluate(() => (document.querySelector('.drama-card') || {}).innerText || '');
  await page.evaluate(() => { const el = document.querySelector('.drama-card'); if (el) el.dispatchEvent(new MouseEvent('click', { bubbles: true })); });
  await page.waitForTimeout(1500);
  console.log('[点击前卡片文案]', JSON.stringify(before.replace(/\s+/g, ' ').trim().slice(0, 40)));
  console.log('[跳转后 URL]', page.url());

  const mp4 = [];
  page.on('response', (r) => { if (/\.mp4/.test(r.url())) mp4.push({ t: Date.now() - t0, s: r.status(), u: r.url().replace('https://dx70.axeb.cn', '') }); });
  await page.waitForTimeout(10000);

  const st = await page.evaluate(() => {
    const v = document.querySelector('video');
    return v ? {
      src: v.currentSrc || v.src, readyState: v.readyState, err: v.error ? v.error.code : null,
      dur: v.duration, ct: v.currentTime, paused: v.paused, w: v.videoWidth,
      bufferedEnd: v.buffered.length ? v.buffered.end(v.buffered.length - 1) : 0,
      errText: (document.querySelector('.video-error') || {}).textContent || null,
      title: (document.querySelector('.title') || {}).textContent || null,
      playBtn: !!document.querySelector('.play'),
    } : { noVideo: true };
  });
  console.log('[播放页状态]', JSON.stringify(st));
  console.log('[mp4 请求]', JSON.stringify(mp4));
  await page.screenshot({ path: path.join(__dirname, '_render-real-card.png') });
  await browser.close();
})().catch((e) => { console.error('FAILED', e); process.exit(1); });
