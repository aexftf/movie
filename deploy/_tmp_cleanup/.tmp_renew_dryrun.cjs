const {Client} = require('ssh2');
const c = new Client();
function exec(cmd){ return new Promise((res,rej)=>{ c.exec(cmd,(e,s)=>{ if(e) return rej(e); let o=''; s.on('data',d=>o+=d.toString()); s.stderr.on('data',d=>o+='[stderr] '+d.toString()); s.on('close',()=>res(o)); }); }); }
c.on('ready', async ()=>{
  try {
    console.log('=== 续期演练（dry-run，不消耗配额、不改真实证书）===');
    let r = await exec(`certbot renew --cert-name 38.rqez.cn --dry-run 2>&1 | tail -25`);
    console.log(r.trim());
    console.log();
    console.log('=== 真实证书仍完好吗 ===');
    r = await exec(`openssl x509 -in /etc/letsencrypt/live/38.rqez.cn/fullchain.pem -noout -subject -enddate 2>&1`);
    console.log(r.trim());
    console.log();
    console.log('=== certbot 续期配置 ===');
    r = await exec(`cat /etc/letsencrypt/renewal/38.rqez.cn.conf 2>&1`);
    console.log(r.trim());
  } catch(e){ console.error('ERROR', e.message); }
  c.end();
}).on('error', e=>{ console.error(e.message); process.exit(1); }).connect({host:'38.76.188.30',username:'root',password:'Aa6991573',readyTimeout:30000});
