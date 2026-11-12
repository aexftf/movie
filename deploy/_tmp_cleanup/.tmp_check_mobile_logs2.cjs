const {Client} = require('ssh2');
const c = new Client();
function exec(cmd){ return new Promise((res,rej)=>{ c.exec(cmd,(e,s)=>{ if(e) return rej(e); let o=''; s.on('data',d=>o+=d.toString()); s.stderr.on('data',d=>o+='[stderr] '+d.toString()); s.on('close',()=>res(o)); }); }); }
c.on('ready', async ()=>{
  try {
    console.log('=== 1) 最近的真实客户端 IP（按请求数）===');
    let r = await exec(`tail -2000 /var/log/nginx/access.log | awk '{print $1}' | sort | uniq -c | sort -rn | head -25`);
    console.log(r.trim());

    console.log();
    console.log('=== 2) 最近的移动端 UA（含鸿蒙/安卓/iOS）===');
    r = await exec(`tail -2000 /var/log/nginx/access.log | grep -iE "HarmonyOS|HuaweiBrowser|OpenHarmony|Android|iPhone|iPad|MicroMessenger|wv\\)" | tail -25 | cut -c1-260`);
    console.log(r.trim());

    console.log();
    console.log('=== 3) 最近 30 分钟的状态码分布 ===');
    r = await exec(`tail -3000 /var/log/nginx/access.log | awk '{print $9}' | sort | uniq -c | sort -rn | head`);
    console.log(r.trim());

    console.log();
    console.log('=== 4) 是否有 499/502/504 等异常（最近 3000 条）===');
    r = await exec(`tail -3000 /var/log/nginx/access.log | awk '$9 ~ /^(499|500|502|503|504)$/ {print}' | tail -20; echo "--- 计数 ---"; tail -3000 /var/log/nginx/access.log | awk '$9 ~ /^(499|500|502|503|504)$/' | wc -l`);
    console.log(r.trim());

    console.log();
    console.log('=== 5) 日志时间范围（最新一条 / 最早一条）===');
    r = await exec(`echo "最新: $(tail -1 /var/log/nginx/access.log | cut -c1-200)"; echo "总行数: $(wc -l < /var/log/nginx/access.log)"; echo "服务器当前时间: $(date -u '+%Y-%m-%dT%H:%M:%SZ')"`);
    console.log(r.trim());
  } catch(e){ console.error('ERROR', e.message); }
  c.end();
}).on('error', e=>{ console.error(e.message); process.exit(1); }).connect({host:'38.76.188.30',username:'root',password:'Aa6991573',readyTimeout:20000});
