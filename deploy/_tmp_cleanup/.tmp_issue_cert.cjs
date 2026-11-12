const {Client} = require('ssh2');
const c = new Client();
const CMDS = [
  "echo '=== 0) 确认挑战目录仍在 ==='; ls -la /var/www/shortmax/.well-known/acme-challenge/ 2>&1",
  "echo; echo '=== 1) 签发证书（webroot，不停服务） ==='; certbot certonly --webroot -w /var/www/shortmax -d 38.rqez.cn --non-interactive --agree-tos --email admin@38.rqez.cn --preferred-challenges http 2>&1 | tail -40",
  "echo; echo '=== 2) 证书文件列表 ==='; ls -la /etc/letsencrypt/live/38.rqez.cn/ 2>&1",
  "echo; echo '=== 3) 证书有效期与主题 ==='; openssl x509 -in /etc/letsencrypt/live/38.rqez.cn/fullchain.pem -noout -subject -issuer -dates 2>&1",
  "echo; echo '=== 4) 续期定时器 ==='; systemctl list-timers 2>/dev/null | grep -i certbot; systemctl is-enabled snap.certbot.renew.timer 2>&1"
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
 .connect({host:'38.76.188.30', username:'root', password:'Aa6991573', readyTimeout:20000});
