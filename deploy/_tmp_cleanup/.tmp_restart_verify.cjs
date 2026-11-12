const {Client} = require('ssh2');
const c = new Client();
function exec(cmd){ return new Promise((res,rej)=>{ c.exec(cmd,(e,s)=>{ if(e) return rej(e); let o=''; s.on('data',d=>o+=d.toString()); s.stderr.on('data',d=>o+='[stderr] '+d.toString()); s.on('close',()=>res(o)); }); }); }
c.on('ready', async ()=>{
  try {
    console.log('=== 1) 重启服务 ===');
    let r = await exec(`systemctl restart shortmax-upload && sleep 2 && systemctl is-active shortmax-upload && echo ACTIVE`);
    console.log(r.trim());

    console.log();
    console.log('=== 2) 服务启动日志（最近 15 行）===');
    r = await exec(`journalctl -u shortmax-upload -n 15 --no-pager 2>&1`);
    console.log(r.trim());

    console.log();
    console.log('=== 3) 本地接口自检 ===');
    r = await exec(`curl -s -m 20 http://127.0.0.1:3100/api/payments/config`);
    console.log(r.trim());

    console.log();
    console.log('=== 4) 后端里 publicOrigin 的消费点（确认确实用于回调地址）===');
    r = await exec(`grep -n 'publicOrigin' /var/lib/shortmax/*.py 2>/dev/null`);
    console.log(r.trim());
  } catch(e){ console.error('ERROR', e.message); }
  c.end();
}).on('error', e=>{ console.error(e.message); process.exit(1); }).connect({host:'38.76.188.30',username:'root',password:'Aa6991573',readyTimeout:20000});
