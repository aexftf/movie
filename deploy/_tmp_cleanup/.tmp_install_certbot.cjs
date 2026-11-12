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
 .connect({host:'38.76.188.30', username:'root', password:'Aa6991573', readyTimeout:20000});
