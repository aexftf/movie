const {Client} = require('ssh2');
const c = new Client();
function exec(cmd){ return new Promise((res,rej)=>{ c.exec(cmd,(e,s)=>{ if(e) return rej(e); let o=''; s.on('data',d=>o+=d.toString()); s.stderr.on('data',d=>o+='[stderr] '+d.toString()); s.on('close',()=>res(o)); }); }); }
c.on('ready', async ()=>{
  try {
    console.log('=== /var/www/shortmax 顶层 ===');
    let r = await exec(`ls -la /var/www/shortmax/`);
    console.log(r.trim());
    console.log();
    console.log('=== 顶层文件计数 ===');
    r = await exec(`find /var/www/shortmax -mindepth 1 -maxdepth 1 -type f | wc -l; echo '--- 目录 ---'; find /var/www/shortmax -mindepth 1 -maxdepth 1 -type d | wc -l`);
    console.log(r.trim());
    console.log();
    console.log('=== downloads/ ===');
    r = await exec(`ls -la /var/www/shortmax/downloads/`);
    console.log(r.trim());
    console.log();
    console.log('=== .well-known/ ===');
    r = await exec(`find /var/www/shortmax/.well-known -type f -o -type d | head; ls -la /var/www/shortmax/.well-known/acme-challenge/ 2>/dev/null`);
    console.log(r.trim());
  } catch(e){ console.error('ERROR', e.message); }
  c.end();
}).on('error', e=>{ console.error(e.message); process.exit(1); }).connect({host:'38.76.188.30',username:'root',password:'Aa6991573',readyTimeout:20000});
