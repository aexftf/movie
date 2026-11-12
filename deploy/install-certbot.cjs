/**
 * 在服务器上安装 certbot（snap 官方推荐方式），并为 38.rqez.cn 签发 Let's Encrypt 证书。
 *
 * 前置条件（2026-09-28 已确认）：
 *   - nginx 已编译 --with-http_ssl_module / --with-http_v2_module
 *   - nginx 站点配置里已有 /.well-known/acme-challenge/ 的精确 location（try_files $uri =404）
 *     否则 location / 的 try_files 会把不存在的挑战文件回退到 index.html（返回 200 而非 404），
 *     certbot 的 webroot 校验会因此产生歧义。
 *   - 80 端口由 nginx 独占 → 用 webroot 方式，不能停服务、不能用 --standalone
 *
 * 签发结果（2026-09-28）：
 *   /etc/letsencrypt/live/38.rqez.cn/{fullchain,privkey,chain,cert}.pem
 *   有效期至 2026-12-27，snap.certbot.renew.timer 自动续期已启用
 *   续期 deploy hook: /etc/letsencrypt/renewal-hooks/deploy/reload-nginx.sh
 */
const {Client} = require('ssh2');
const c = new Client();
const CMDS = [
  "echo '=== 0) 开始前状态 ==='; which certbot || echo '(certbot 未装)'",
  "echo; echo '=== 1) 安装 certbot（snap 官方推荐方式） ==='; snap install --classic certbot 2>&1 | tail -20",
  "echo; echo '=== 2) 建立 /usr/bin/certbot 软链 ==='; ln -sf /snap/bin/certbot /usr/bin/certbot && echo 'LINKED'",
  "echo; echo '=== 3) 验证 ==='; certbot --version 2>&1",
  "echo; echo '=== 4) snap 里的 certbot 插件 ==='; snap list 2>/dev/null | grep -i certbot"
];
function run(i){
  if(i >= CMDS.length){ c.end(); return; }
  c.exec(CMDS[i], (e, s)=>{
    if(e){ console.log('ERR', e.message); run(i+1); return; }
    s.on('data', d=>process.stdout.write(d.toString()));
    s.stderr.on('data', d=>process.stdout.write('[stderr] '+d.toString()));
    s.on('close', ()=>run(i+1));
  });
}
c.on('ready', ()=>run(0)).on('error', e=>{ console.error('CONNECT ERR', e.message); process.exit(1); })
 .connect({host:'206.187.222.44', username:'root', password:'Aa6991573', readyTimeout:20000});
