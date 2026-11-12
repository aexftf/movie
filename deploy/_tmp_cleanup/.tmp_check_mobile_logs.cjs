const {Client} = require('ssh2');
const c = new Client();
function exec(cmd){ return new Promise((res,rej)=>{ c.exec(cmd,(e,s)=>{ if(e) return rej(e); let o=''; s.on('data',d=>o+=d.toString()); s.stderr.on('data',d=>o+='[stderr] '+d.toString()); s.on('close',()=>res(o)); }); }); }
c.on('ready', async ()=>{
  try {
    console.log('=== 1) access.log 里最近的手机/移动网络请求（按 IP 聚合）===');
    let r = await exec(`awk '{print $1}' /var/log/nginx/access.log | sort | uniq -c | sort -rn | head -20`);
    console.log(r.trim());

    console.log();
    console.log('=== 2) 最近 60 条请求（方法/路径/状态/UA 摘要）===');
    r = await exec(`tail -60 /var/log/nginx/access.log | awk '{printf "%-15s %-4s %-42s %s  %s\\n", $1, $6, $7, $9, substr($0, index($0,"\\"")+1, 0)}' 2>/dev/null | head -60`);
    console.log(r.trim());
  } catch(e){ console.error('ERROR', e.message); }
  c.end();
}).on('error', e=>{ console.error(e.message); process.exit(1); }).connect({host:'38.76.188.30',username:'root',password:'Aa6991573',readyTimeout:20000});
