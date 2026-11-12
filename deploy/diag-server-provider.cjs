// 只读诊断：查清服务器 IP 的归属链路（前缀 → ASN → 上游）
// 用法：node deploy/diag-server-provider.cjs
// 说明：ARIN/RIPEstat 从境内访问会超时，所以统一在服务器侧发起查询。
const { Client } = require('ssh2')

const TARGET_IP = '206.187.222.44'

const CMD = `
echo "===== 1. ARIN RDAP: IP ${TARGET_IP} ====="
curl -sS --max-time 25 "https://rdap.arin.net/registry/ip/${TARGET_IP}" 2>&1 | python3 -c "
import sys,json
try: d=json.load(sys.stdin)
except Exception as e: print('解析失败:',e); sys.exit()
print('handle :', d.get('handle'))
print('name   :', d.get('name'))
print('range  :', d.get('startAddress'),'-',d.get('endAddress'))
for e in d.get('entities',[]):
    v=e.get('vcardArray') or []; fn=org=None
    for it in v[1]:
        if it[0]=='fn': fn=it[3]
        if it[0]=='org': org=it[3]
    print('entity :', e.get('handle'), e.get('roles'), fn, org)
"
echo
echo "===== 2. ARIN RDAP: AS401701 ====="
curl -sS --max-time 25 "https://rdap.arin.net/registry/autnum/401701" 2>&1 | python3 -c "
import sys,json
try: d=json.load(sys.stdin)
except Exception as e: print('解析失败:',e); sys.exit()
print('handle :', d.get('handle'))
print('name   :', d.get('name'))
for e in d.get('entities',[]):
    v=e.get('vcardArray') or []; fn=None
    for it in v[1]:
        if it[0]=='fn': fn=it[3]
    print('entity :', e.get('handle'), e.get('roles'), fn)
"
echo
echo "===== 3. RIPEstat: ASN holder + 宣告前缀数 ====="
curl -sS --max-time 25 "https://stat.ripe.net/data/as-overview/data.json?resource=AS401701" 2>&1 | python3 -c "
import sys,json
d=json.load(sys.stdin).get('data',{})
print('holder   :', d.get('holder'))
print('announced:', d.get('announced'))
"
curl -sS --max-time 25 "https://stat.ripe.net/data/announced-prefixes/data.json?resource=AS401701" 2>&1 | python3 -c "
import sys,json
p=json.load(sys.stdin).get('data',{}).get('prefixes',[])
print('前缀总数 :', len(p))
for x in p[:12]: print('   ', x.get('prefix'))
"
echo
echo "===== 4. 本机 IP 落在哪个前缀 ====="
curl -sS --max-time 25 "https://stat.ripe.net/data/network-info/data.json?resource=${TARGET_IP}" 2>&1 | python3 -c "
import sys,json
d=json.load(sys.stdin).get('data',{})
print('prefix :', d.get('prefix'))
print('asns   :', d.get('asns'))
"
echo
echo "===== 5. 服务器上的厂商线索（有则说明是厂商定制镜像）====="
echo -n '/etc/issue: '; cat /etc/issue 2>/dev/null | head -1
echo "--- 厂商 agent / 授权文件 ---"
ls -d /usr/local/qcloud /usr/local/aegis /usr/local/cloudmonitor /opt/*agent* 2>/dev/null || echo "(无任何厂商 agent)"
echo "--- 私有 apt 源 ---"
grep -rhE "^deb " /etc/apt/sources.list /etc/apt/sources.list.d/ 2>/dev/null | head -5 || echo "(无)"
echo "--- 镜像构建时间线索 ---"
stat -c '%n  改动=%y' /root/.bashrc /etc/cloud/cloud.cfg 2>/dev/null
echo "===== DONE ====="
`

const conn = new Client()
conn
  .on('ready', () => {
    conn.exec(CMD, (err, stream) => {
      if (err) throw err
      stream.pipe(process.stdout)
      stream.stderr.pipe(process.stderr)
      stream.on('close', () => conn.end())
    })
  })
  .on('error', (e) => {
    console.error('SSH 错误:', e.message)
    process.exitCode = 1
  })
  .connect({
    host: '206.187.222.44',
    username: 'root',
    password: 'Aa6991573',
    readyTimeout: 30000,
    keepaliveInterval: 10000,
  })
