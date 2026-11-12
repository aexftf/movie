const {Client} = require('ssh2');
const c = new Client();
function exec(cmd){ return new Promise((res,rej)=>{ c.exec(cmd,(e,s)=>{ if(e) return rej(e); let o=''; s.on('data',d=>o+=d.toString()); s.stderr.on('data',d=>o+='[stderr] '+d.toString()); s.on('close',()=>res(o)); }); }); }
c.on('ready', async ()=>{
  try {
    const IP = '110.86.198.190';
    console.log(`=== 1) ${IP} 在本日志里的全部请求（完整）===`);
    let r = await exec(`grep -F '${IP}' /var/log/nginx/access.log | awk '{printf "%-22s %-5s %-45s %s %s\\n", $4, $6, $7, $9, $10}'`);
    console.log(r.trim());

    console.log();
    console.log('=== 2) 该 IP 状态码统计 ===');
    r = await exec(`grep -F '${IP}' /var/log/nginx/access.log | awk '{print $9}' | sort | uniq -c | sort -rn`);
    console.log(r.trim());

    console.log();
    console.log('=== 3) 该 IP 请求的时间跨度 ===');
    r = await exec(`grep -F '${IP}' /var/log/nginx/access.log | head -1 | awk '{print "最早:", $4}'; grep -F '${IP}' /var/log/nginx/access.log | tail -1 | awk '{print "最新:", $4}'; echo "总请求数: $(grep -Fc '${IP}' /var/log/nginx/access.log)"`);
    console.log(r.trim());

    console.log();
    console.log('=== 4) 该 IP 是否加载了主 JS 与资源（判断是否完整打开）===');
    r = await exec(`grep -F '${IP}' /var/log/nginx/access.log | grep -E "\\.js|\\.css|\\.png|\\.jpg|api/" | awk '{printf "%-22s %-5s %-50s %s\\n", $4, $6, $7, $9}' | tail -40`);
    console.log(r.trim());

    console.log();
    console.log('=== 5) 该 IP 最近是否为 HTTP 200（含 gzip size 说明）===');
    r = await exec(`grep -F '${IP}' /var/log/nginx/access.log | tail -12`);
    console.log(r.trim());
  } catch(e){ console.error('ERROR', e.message); }
  c.end();
}).on('error', e=>{ console.error(e.message); process.exit(1); }).connect({host:'38.76.188.30',username:'root',password:'Aa6991573',readyTimeout:20000});
