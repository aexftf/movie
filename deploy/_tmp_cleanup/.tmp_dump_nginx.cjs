const {Client} = require('ssh2');
const c = new Client();
const CMDS = [
  "echo '=== 1) 当前 nginx 站点配置全文（行号） ==='; cat -n /etc/nginx/sites-enabled/shortmax"
];
let out = '';
function run(i){
  if(i >= CMDS.length){ c.end(); return; }
  c.exec(CMDS[i], (e, s)=>{
    if(e){ console.log('ERR', e.message); run(i+1); return; }
    s.on('data', d=>{ out += d.toString(); process.stdout.write(d.toString()); });
    s.stderr.on('data', d=>process.stdout.write('[stderr] '+d.toString()));
    s.on('close', ()=>run(i+1));
  });
}
c.on('ready', ()=>run(0)).on('error', e=>{ console.error('CONNECT ERR', e.message); process.exit(1); })
 .connect({host:'38.76.188.30', username:'root', password:'Aa6991573', readyTimeout:20000});
