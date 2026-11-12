const {Client} = require('ssh2');
const c = new Client();
const CMDS = [
  "echo '=== 1) 系统版本 ==='; cat /etc/os-release | head -3",
  "echo; echo '=== 2) certbot 是否已装 ==='; which certbot 2>/dev/null || echo '(未装)'; certbot --version 2>/dev/null || echo '(无 certbot 命令)'",
  "echo; echo '=== 3) snap 是否可用 ==='; which snap 2>/dev/null && snap version 2>/dev/null | head -3 || echo '(无 snap)'",
  "echo; echo '=== 4) python3 / pip ==='; python3 --version; which pip3 || echo '(无 pip3)'",
  "echo; echo '=== 5) openssl 版本 ==='; openssl version",
  "echo; echo '=== 6) acme.sh 是否已装 ==='; ls -d ~/.acme.sh 2>/dev/null || echo '(未装 acme.sh)'",
  "echo; echo '=== 7) 80 端口是否被 nginx 独占（certbot standalone 需要） ==='; ss -lntp | grep ':80'",
  "echo; echo '=== 8) 已有证书目录 ==='; ls -la /etc/letsencrypt 2>/dev/null || echo '(无 /etc/letsencrypt)'",
  "echo; echo '=== 9) 出网测试（能否访问 letsencrypt / 换源） ==='; curl -s -o /dev/null -w 'acme-v02.api.letsencrypt.org → HTTP %{http_code} time=%{time_total}\\n' -m 15 https://acme-v02.api.letsencrypt.org/directory; curl -s -o /dev/null -w 'github.com → HTTP %{http_code}\\n' -m 15 https://github.com",
  "echo; echo '=== 10) 磁盘可用空间 ==='; df -h / | tail -1",
  "echo; echo '=== 11) nginx 版本与编译参数中的 ssl 模块 ==='; nginx -V 2>&1 | tr ' ' '\\n' | grep -E 'ssl|http_v2' | head -5",
  "echo; echo '=== 12) 是否有其他域名/证书配置残留 ==='; ls /etc/nginx/sites-enabled/; ls /etc/nginx/snippets/ 2>/dev/null"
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
c.on('ready', ()=>run(0)).on('error', e=>{ console.error(e.message); process.exit(1); })
 .connect({host:'38.76.188.30', username:'root', password:'Aa6991573', readyTimeout:20000});
