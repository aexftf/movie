const {Client} = require('ssh2');
const c = new Client();
function exec(cmd){ return new Promise((res,rej)=>{ c.exec(cmd,(e,s)=>{ if(e) return rej(e); let o=''; s.on('data',d=>o+=d.toString()); s.stderr.on('data',d=>o+='[stderr] '+d.toString()); s.on('close',()=>res(o)); }); }); }
c.on('ready', async ()=>{
  try {
    console.log('=== 1) index.html 当前内容（确认引用了哪些子资源）===');
    let r = await exec(`cat /var/www/shortmax/index.html`);
    console.log(r.trim());

    console.log();
    console.log('=== 2) 对比：正常设备 36.230.41.162（中国台湾）请求了什么 ===');
    r = await exec(`grep -F '36.230.41.162' /var/log/nginx/access.log* 2>/dev/null | awk '{printf "%-22s %-5s %-55s %s %s\\n", $4, $6, $7, $9, $10}' | head -50`);
    console.log(r.trim() || '(该 IP 在当前日志里无记录，可能已轮转)');

    console.log();
    console.log('=== 3) 全量日志里"只有 GET / 没有后续资源"的 IP（怀疑被中间设备劫持）===');
    r = await exec(`for f in /var/log/nginx/access.log; do
  awk '{print $1}' $f | sort -u | while read ip; do
    total=$(grep -Fc "$ip" $f)
    assets=$(grep -F "$ip" $f | grep -cE "/assets/|\\.js|\\.css|\\.png|\\.jpg|/api/")
    if [ "$total" -ge 3 ] && [ "$assets" -eq 0 ]; then
      echo "  $ip  总请求=$total  子资源=0"
    fi
  done
done`);
    console.log(r.trim() || '(无)');

    console.log();
    console.log('=== 4) 那台手机用的网络（反查 IP 归属）===');
    r = await exec(`curl -s -m 15 "http://ip-api.com/json/110.86.198.190?lang=zh-CN&fields=status,country,regionName,city,isp,org,as,mobile,proxy,hosting" 2>&1`);
    console.log(r.trim());
    console.log();
    r = await exec(`curl -s -m 15 "http://ip-api.com/json/218.56.42.149?lang=zh-CN&fields=status,country,regionName,city,isp,org,as,mobile,proxy,hosting" 2>&1`);
    console.log('218.56.42.149 →', r.trim());
  } catch(e){ console.error('ERROR', e.message); }
  c.end();
}).on('error', e=>{ console.error(e.message); process.exit(1); }).connect({host:'38.76.188.30',username:'root',password:'Aa6991573',readyTimeout:30000});
