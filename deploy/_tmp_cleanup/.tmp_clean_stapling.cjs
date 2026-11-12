const {Client} = require('ssh2');
const c = new Client();
function exec(cmd){
  return new Promise((res, rej)=>{
    c.exec(cmd, (e, s)=>{
      if(e) return rej(e);
      let o = '';
      s.on('data', d=>o += d.toString());
      s.stderr.on('data', d=>o += '[stderr] ' + d.toString());
      s.on('close', ()=>res(o));
    });
  });
}
c.on('ready', async ()=>{
  try {
    const SITE = '/etc/nginx/sites-enabled/shortmax';
    // 移除 ssl_stapling 两行（LE 已停 OCSP，保留只会刷警告）
    let r = await exec(`sed -i '/^\\s*ssl_stapling\\b/d' ${SITE} && grep -n 'ssl_stapling' ${SITE} || echo '(已无 ssl_stapling)'`);
    console.log(r.trim());
    r = await exec(`nginx -t 2>&1`);
    console.log('--- nginx -t ---');
    console.log(r.trim());
    if (r.includes('test is successful')) {
      r = await exec(`systemctl reload nginx && echo RELOADED`);
      console.log(r.trim());
    }
    r = await exec(`echo '--- 443 最终配置块 ---'; sed -n '/^server {/,/^}/p' ${SITE} | awk '/listen 443/,/ssl_stapling|^    root/' | head -30`);
    console.log(r.trim());
  } catch(e){ console.error('ERROR', e.message); }
  c.end();
}).on('error', e=>{ console.error('CONNECT ERR', e.message); process.exit(1); })
 .connect({host:'38.76.188.30', username:'root', password:'Aa6991573', readyTimeout:20000});
