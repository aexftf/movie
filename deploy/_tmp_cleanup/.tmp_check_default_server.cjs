const {Client} = require('ssh2');
const c = new Client();
function exec(cmd){ return new Promise((res,rej)=>{ c.exec(cmd,(e,s)=>{ if(e) return rej(e); let o=''; s.on('data',d=>o+=d.toString()); s.stderr.on('data',d=>o+='[stderr] '+d.toString()); s.on('close',()=>res(o)); }); }); }
c.on('ready', async ()=>{
  try {
    console.log('=== 所有 nginx server 块里的 listen 指令 ===');
    let r = await exec(`grep -rn 'listen' /etc/nginx/sites-enabled/ /etc/nginx/conf.d/ /etc/nginx/nginx.conf 2>/dev/null`);
    console.log(r.trim());
    console.log();
    console.log('=== 是否存在 default_server (443) ===');
    r = await exec(`grep -rn '443.*default_server' /etc/nginx/ 2>/dev/null || echo '(无 443 default_server)'`);
    console.log(r.trim());
    console.log();
    console.log('=== sites-enabled 里所有文件 ===');
    r = await exec(`ls -la /etc/nginx/sites-enabled/`);
    console.log(r.trim());
    console.log();
    console.log('=== nginx.conf 里 include 了哪些目录 ===');
    r = await exec(`grep -n 'include' /etc/nginx/nginx.conf`);
    console.log(r.trim());
  } catch(e){ console.error('ERROR', e.message); }
  c.end();
}).on('error', e=>{ console.error(e.message); process.exit(1); }).connect({host:'38.76.188.30',username:'root',password:'Aa6991573',readyTimeout:20000});
