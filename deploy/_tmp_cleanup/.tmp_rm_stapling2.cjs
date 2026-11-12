const {Client} = require('ssh2');
const c = new Client();
function exec(cmd){ return new Promise((res,rej)=>{ c.exec(cmd,(e,s)=>{ if(e) return rej(e); let o=''; s.on('data',d=>o+=d.toString()); s.stderr.on('data',d=>o+='[stderr] '+d.toString()); s.on('close',()=>res(o)); }); }); }
c.on('ready', async ()=>{
  try {
    const SITE='/etc/nginx/sites-enabled/shortmax';
    const TS = new Date().toISOString().replace(/[:.]/g,'-');
    let r = await exec(`cp -a ${SITE} /root/shortmax-nginx-stapling2-${TS}.bak; sed -i '/ssl_stapling/d' ${SITE}; grep -n 'ssl_stapling' ${SITE} || echo '(已彻底移除 ssl_stapling)'`);
    console.log(r.trim());
    r = await exec(`nginx -t 2>&1 | tail -2`);
    console.log('--- nginx -t ---');
    console.log(r.trim());
    r = await exec(`systemctl reload nginx && echo RELOADED`);
    console.log(r.trim());
    r = await exec(`ss -lntp | grep -E ':(80|443)'`);
    console.log('--- 监听端口 ---');
    console.log(r.trim());
  } catch(e){ console.error('ERROR', e.message); }
  c.end();
}).on('error', e=>{ console.error(e.message); process.exit(1); }).connect({host:'38.76.188.30',username:'root',password:'Aa6991573',readyTimeout:20000});
