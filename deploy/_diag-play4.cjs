// 只读诊断 4：模拟手机 4G/3G 网络，量冷启动到「真实剧卡出现」的耗时。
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
const raw = execSync(`node "${REMOTE}" "echo ${Buffer.from(py).toString('base64')} | base64 -d > /tmp/_pg4.py && python3 /tmp/_pg4.py"`, { encoding: 'utf8' });
const { token, profile } = JSON.parse(raw.trim());
const user = profile.user || profile;

const { chromium } = require('C:/Users/Administrator/.workbuddy-ai/binaries/node/workspace/node_modules/playwright-core');

const PROFILES = {
  '4G 良好': { offline: false, latency: 60, downloadThroughput: 1.6 * 1024 * 1024 / 8, uploadThroughput: 750 * 1024 / 8 },
  '3G 一般': { offline: false, latency: 200, downloadThroughput: 400 * 1024 / 8, uploadThroughput: 400 * 1024 / 8 },
};

(async () => {
  const browser = await chromium.launch({ executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true });
  for (const [name, cond] of Object.entries(PROFILES)) {
    const ctx = await browser.newContext({ viewport: { width: 390, height: 844 },
      userAgent: 'Mozilla/5.0 (Linux; Android 12; CHZ-AL00) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36' });
    await ctx.addCookies([{ name: 'shortmax_app', value: token, domain: 'dx70.axeb.cn', path: '/' }]);
    await ctx.addInitScript((u) => { try { localStorage.setItem('shortmax:user:v3', JSON.stringify({ type: 'object', data: u })); } catch (e) {} }, user);
    const page = await ctx.newPage();
    const cdp = await ctx.newCDPSession(page);
    await cdp.send('Network.enable');
    await cdp.send('Network.emulateNetworkConditions', cond);

    const t0 = Date.now();
    let dsMs = null;
    page.on('response', (r) => { if (r.url().includes('/api/drama-state') && dsMs === null) dsMs = Date.now() - t0; });
    await page.goto('https://dx70.axeb.cn/', { waitUntil: 'domcontentloaded', timeout: 120000 });

    let fakeMs = null, realMs = null, maxCards = 0;
    for (let i = 0; i < 80; i++) {
      const info = await page.evaluate(() => {
        const els = document.querySelectorAll('.drama-card');
        const e = els[0];
        return { n: els.length, txt: e ? (e.innerText || '').replace(/\s+/g, ' ').trim() : '' };
      });
      const now = Date.now() - t0;
      if (info.n > maxCards) maxCards = info.n;
      // 假目录只有 1 部剧、标题为空；真实目录有 172 部
      if (info.n >= 1 && fakeMs === null && info.txt.length < 20) fakeMs = now;
      if (info.n >= 3) { realMs = now; break; }
      await page.waitForTimeout(500);
    }
    console.log('[%s] drama-state 到达=%sms  假剧卡出现=%sms  真实目录出现=%sms  最多卡片数=%d',
      name, dsMs, fakeMs, realMs, maxCards);
    await ctx.close();
  }
  await browser.close();
})().catch((e) => { console.error('FAILED', e); process.exit(1); });
