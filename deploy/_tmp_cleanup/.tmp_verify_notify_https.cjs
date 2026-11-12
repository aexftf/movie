const {Client} = require('ssh2');
const c = new Client();
function exec(cmd){ return new Promise((res,rej)=>{ c.exec(cmd,(e,s)=>{ if(e) return rej(e); let o=''; s.on('data',d=>o+=d.toString()); s.stderr.on('data',d=>o+='[stderr] '+d.toString()); s.on('close',()=>res(o)); }); }); }
c.on('ready', async ()=>{
  try {
    console.log('=== 1) 网关新 notifyUrl 是否可达（服务器上模拟，带 SNI）===');
    let r = await exec(`curl -s -o /dev/null -w 'notifyUrl(https) → HTTP %{http_code}  tls=%{ssl_verify_result}\\n' -m 20 https://38.rqez.cn/api/payments/notify -X POST -H 'Content-Type: application/json' -d '{}' 2>&1`);
    console.log(r.trim());

    console.log();
    console.log('=== 2) 从 4 个网关 IP 视角模拟回调（白名单应当放行）===');
    // nginx 的 allow 是按来源 IP，本地测不出；改为验证配置里白名单是否被 443 块继承
    r = await exec(`echo '--- 443 server 块第 1 行（include 白名单）---'; sed -n '139,146p' /etc/nginx/sites-enabled/shortmax`);
    console.log(r.trim());

    console.log();
    console.log('=== 3) 白名单片段内容（确认与 80 共享）===');
    r = await exec(`cat /etc/nginx/snippets/shortmax-payments.conf`);
    console.log(r.trim());

    console.log();
    console.log('=== 4) 用 X-Forwarded-For 伪造网关 IP 是否能过（应当不能，因为 allow 看真实 TCP 源）===');
    for (const ip of ['95.40.103.220','43.199.86.186','95.40.162.78','95.40.200.47','1.2.3.4']) {
      const rr = await exec(`curl -s -o /dev/null -w '%{http_code}' -m 15 -X POST https://38.rqez.cn/api/payments/notify -H 'Content-Type: application/json' -H 'X-Forwarded-For: ${ip}' -d '{}' 2>&1`);
      console.log(`  X-Forwarded-For: ${ip.padEnd(18)} → HTTP ${rr.trim()}`);
    }

    console.log();
    console.log('=== 5) 本机真实 IP 走 https 回调 ===');
    r = await exec(`curl -s -o /dev/null -w '本机 → HTTP %{http_code}\\n' -m 15 -X POST https://38.rqez.cn/api/payments/notify -d '{}' 2>&1`);
    console.log(r.trim());

    console.log();
    console.log('=== 6) 对比：本机走 80 端口回调 ===');
    r = await exec(`curl -s -o /dev/null -w '本机(80) → HTTP %{http_code}\\n' -m 15 -X POST http://127.0.0.1/api/payments/notify -d '{}' 2>&1`);
    console.log(r.trim());
  } catch(e){ console.error('ERROR', e.message); }
  c.end();
}).on('error', e=>{ console.error(e.message); process.exit(1); }).connect({host:'38.76.188.30',username:'root',password:'Aa6991573',readyTimeout:20000});
