const {Client} = require('ssh2');
const c = new Client();
function exec(cmd){ return new Promise((res,rej)=>{ c.exec(cmd,(e,s)=>{ if(e) return rej(e); let o=''; s.on('data',d=>o+=d.toString()); s.stderr.on('data',d=>o+='[stderr] '+d.toString()); s.on('close',()=>res(o)); }); }); }
c.on('ready', async ()=>{
  try {
    console.log('=== 支付配置（脱敏：只看键名与非密钥值）===');
    let r = await exec(`sudo -u www-data python3 -c "
import json
p='/var/lib/shortmax/payment-config.json'
d=json.load(open(p))
for k,v in d.items():
    if any(s in k.lower() for s in ('key','secret','sign','token','password')):
        print('  %-24s = <已脱敏 len=%d>' % (k, len(str(v))))
    else:
        print('  %-24s = %s' % (k, json.dumps(v, ensure_ascii=False)[:120]))
" 2>&1`);
    console.log(r.trim());
    console.log();
    console.log('=== 文件属主/权限 ===');
    r = await exec(`ls -la /var/lib/shortmax/payment-config.json`);
    console.log(r.trim());
    console.log();
    console.log('=== 后端源码里 http/https 硬编码 ===');
    r = await exec(`grep -rn "publicOrigin\\|38\\.rqez\\.cn\\|38\\.76\\.188\\.30" /opt/shortmax/*.py 2>/dev/null | head -30 || echo '(未找到 /opt/shortmax)'`);
    console.log(r.trim());
    console.log();
    console.log('=== 服务实际代码目录 ===');
    r = await exec(`systemctl cat shortmax-upload 2>/dev/null | head -20`);
    console.log(r.trim());
  } catch(e){ console.error('ERROR', e.message); }
  c.end();
}).on('error', e=>{ console.error(e.message); process.exit(1); }).connect({host:'38.76.188.30',username:'root',password:'Aa6991573',readyTimeout:20000});
