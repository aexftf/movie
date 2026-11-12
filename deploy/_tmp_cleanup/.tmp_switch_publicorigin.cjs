const {Client} = require('ssh2');
const c = new Client();
function exec(cmd){ return new Promise((res,rej)=>{ c.exec(cmd,(e,s)=>{ if(e) return rej(e); let o=''; s.on('data',d=>o+=d.toString()); s.stderr.on('data',d=>o+='[stderr] '+d.toString()); s.on('close',()=>res(o)); }); }); }
c.on('ready', async ()=>{
  try {
    const TS = new Date().toISOString().replace(/[:.]/g,'-');
    const CFG = '/var/lib/shortmax/payment-config.json';

    console.log('=== 1) 备份 ===');
    let r = await exec(`cp -a ${CFG} /root/payment-config-${TS}.bak && ls -la /root/payment-config-${TS}.bak`);
    console.log(r.trim());

    console.log();
    console.log('=== 2) 用 www-data 身份改 publicOrigin（保持属主）===');
    r = await exec(`sudo -u www-data python3 -c "
import json, io
p='${CFG}'
d=json.load(open(p, encoding='utf-8'))
old=d.get('publicOrigin')
d['publicOrigin']='https://38.rqez.cn'
# 只改这一个键，其余原样写回
s=json.dumps(d, ensure_ascii=False, indent=2)
open(p,'w',encoding='utf-8').write(s)
print('publicOrigin: %s  ->  %s' % (old, d['publicOrigin']))
" 2>&1`);
    console.log(r.trim());

    console.log();
    console.log('=== 3) 确认属主/权限未变 ===');
    r = await exec(`ls -la ${CFG}`);
    console.log(r.trim());

    console.log();
    console.log('=== 4) 以服务身份复读校验（避免 root 假阳性）===');
    r = await exec(`sudo -u www-data python3 -c "
import json
d=json.load(open('${CFG}', encoding='utf-8'))
print('publicOrigin =', d['publicOrigin'])
print('enabled      =', d['enabled'])
print('channels     =', d['channels'])
" 2>&1`);
    console.log(r.trim());

    console.log();
    console.log('=== 5) JSON 合法性 ===');
    r = await exec(`sudo -u www-data python3 -m json.tool ${CFG} > /dev/null && echo 'JSON OK'`);
    console.log(r.trim());
  } catch(e){ console.error('ERROR', e.message); }
  c.end();
}).on('error', e=>{ console.error(e.message); process.exit(1); }).connect({host:'38.76.188.30',username:'root',password:'Aa6991573',readyTimeout:20000});
