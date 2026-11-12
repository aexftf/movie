// 核实：dx70.axeb.cn 是否已接入腾讯云 EdgeOne CDN，以及各入口的真实可达性
// 方法：用 --resolve 强制把域名指到指定 IP，区分「走 CDN」vs「直连源站」
const { execSync } = require('child_process');

function run(cmd) {
  try { return execSync(cmd, { encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'], timeout: 30000 }); }
  catch (e) { return (e.stdout || '') + (e.stderr || ''); }
}

const CDN_IP = '119.188.166.167';   // EdgeOne 边缘节点
const ORIGIN_IP = '206.187.222.44';   // 我们的香港源站

console.log('===== A) 走 CDN (119.188.166.167) =====');
for (const p of [443, 8443, 80]) {
  const proto = p === 80 ? 'http' : 'https';
  const url = `${proto}://dx70.axeb.cn${p === 80 ? '' : ':' + p}/`;
  const out = run(`curl -sk --noproxy "*" --resolve dx70.axeb.cn:${p}:${CDN_IP} --max-time 12 -w "HTTP=%{http_code} 字节=%{size_download} 耗时=%{time_total} IP=%{remote_ip}" -o /dev/null "${url}" 2>&1`);
  console.log(`  ${p}/tcp  → ${out.trim()}`);
}

console.log('\n===== B) 直连源站 (206.187.222.44) =====');
for (const p of [443, 8443, 80]) {
  const proto = p === 80 ? 'http' : 'https';
  const url = `${proto}://dx70.axeb.cn${p === 80 ? '' : ':' + p}/`;
  const out = run(`curl -sk --noproxy "*" --resolve dx70.axeb.cn:${p}:${ORIGIN_IP} --max-time 12 -w "HTTP=%{http_code} 字节=%{size_download} 耗时=%{time_total} IP=%{remote_ip}" -o /dev/null "${url}" 2>&1`);
  console.log(`  ${p}/tcp  → ${out.trim()}`);
}

console.log('\n===== C) 走 CDN 时看到的证书是谁签的 =====');
const cert = run(`curl -svk --noproxy "*" --resolve dx70.axeb.cn:443:${CDN_IP} --max-time 12 -o /dev/null "https://dx70.axeb.cn/" 2>&1 | grep -iE "subject:|issuer:|SSL certificate verify|expire"`);
console.log(cert.trim() || '(未取到)');

console.log('\n===== D) 走 CDN 的响应头（看是不是 EdgeOne） =====');
const hdr = run(`curl -sIk --noproxy "*" --resolve dx70.axeb.cn:443:${CDN_IP} --max-time 12 "https://dx70.axeb.cn/" 2>&1 | head -20`);
console.log(hdr.trim());

console.log('\n===== E) 119.188.166.167 归属确认 =====');
const who = run(`curl -s --noproxy "*" --max-time 10 "https://ipinfo.io/119.188.166.167/json" 2>&1`);
console.log(who.trim().slice(0, 400));
