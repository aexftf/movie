// 只读诊断：后台管理系统实况核查
// 用法：node deploy/diag-admin-console.cjs
//
// 回答：
//   1. 后台账号有谁、角色怎么配的（access-control.json 是唯一来源）
//   2. 当前有没有活跃会话（是否已登录、多久过期）
//   3. 审计日志最近记录了什么
//   4. nginx 里 /api/access 与 /pages/admin 是否真的放行
//   5. 后台接口的真实访问记录（谁在用、用了多少）
// 注意：绝不打印任何密码 hash / salt / 明文
const { Client } = require('ssh2')

const CMD = `
AC=/var/lib/shortmax/access-control.json

echo "########## 1. 后台账号与角色（脱敏）##########"
if [ -f "$AC" ]; then
  sudo -u www-data python3 - <<'PY'
import json,time
d=json.load(open('/var/lib/shortmax/access-control.json'))
roles=d.get('roles',{}); staff=d.get('staff',{}); sess=d.get('sessions',{}); asg=d.get('assignments',{})
print(f"  文件大小: {len(json.dumps(d))} 字节")
print(f"  角色总数: {len(roles)}   后台账号: {len(staff)}   会话: {len(sess)}   APP角色分配: {len(asg)}")
print()
print("  --- 角色 ---")
for r in roles.values():
    cnt=sum(r['id'] in s.get('roleIds',[]) for s in staff.values()) if r.get('scope')=='admin' else sum(r['id'] in v for v in asg.values())
    print(f"    [{'后台' if r.get('scope')=='admin' else 'APP '}] {r['name']:<16} id={r['id']:<12} 权限{len(r.get('permissions',[])):>2}项 启用={r.get('enabled')} 用于{cnt}个对象")
print()
print("  --- 后台账号 ---")
for s in staff.values():
    rn=[roles.get(i,{}).get('name',i) for i in s.get('roleIds',[])]
    has_pw = bool(s.get('hash')) and bool(s.get('salt'))
    print(f"    {s.get('username','?'):<20} 姓名={s.get('name','?'):<10} 启用={s.get('enabled')} 角色={rn} 密码已设={has_pw}")
print()
print("  --- 活跃会话（token 只存 hash，无法还原）---")
now=time.time()
for h,v in sess.items():
    left=v.get('expires',0)-now
    print(f"    账号id={v.get('id'):<10} 剩余 {left/3600:5.2f} 小时  {'有效' if left>0 else '已过期'}")
if not sess: print("    (无)")
print()
print("  --- 审计日志（最近 12 条）---")
for a in d.get('audit',[])[-12:]:
    print(f"    {a}")
PY
else
  echo "  ✗ $AC 不存在 —— 后台从未初始化"
fi
echo

echo "########## 2. 权限目录覆盖（代码 vs 数据）##########"
sudo -u www-data python3 - <<'PY'
import json,sys
sys.path.insert(0,'/var/lib/shortmax')
d=json.load(open('/var/lib/shortmax/access-control.json'))
adm=sorted(p for p in (d.get('roles',{}).get('root',{}).get('permissions') or []))
print(f"  root 角色持有后台权限 {len(adm)} 项:")
for p in adm: print(f"    - {p}")
PY
echo

echo "########## 3. nginx 是否放行后台路径 ##########"
echo "  --- snippets ---"
for f in /etc/nginx/snippets/*.conf; do
  [ -f "$f" ] || continue
  hit=$(grep -cE "api/access|pages/admin|/admin" "$f" 2>/dev/null)
  [ "$hit" -gt 0 ] && echo "    $(basename $f): $hit 处命中"
done
echo "  --- 主配置里 access/admin 相关 location ---"
grep -rnE "location[^{]*(access|admin)" /etc/nginx/sites-enabled/ /etc/nginx/snippets/ 2>/dev/null | sed 's/^/    /'
echo "  --- /api/ 白名单正则 ---"
grep -rhoE "location ~ \\^\\(\\?<path>/api/\\(.*\\)\\)" /etc/nginx/sites-enabled/ /etc/nginx/snippets/ 2>/dev/null | sed 's/^/    /' | head -3
echo

echo "########## 4. 后台接口真实访问记录 ##########"
echo "  --- /api/access/* 与 /api/admin/* 请求量（含归档）---"
{ zcat /var/log/nginx/access.log.*.gz 2>/dev/null; cat /var/log/nginx/access.log /var/log/nginx/access.log.1 2>/dev/null; } \\
  | awk '$7 ~ /\\/api\\/(access|admin)\\// {c[$7" "$9]++; ip[$1]++} END{for(k in c) printf "    %6d  %s\\n", c[k], k}' | sort -rn | head -20
echo "  --- 访问过后台接口的来源 IP ---"
{ zcat /var/log/nginx/access.log.*.gz 2>/dev/null; cat /var/log/nginx/access.log /var/log/nginx/access.log.1 2>/dev/null; } \\
  | awk '$7 ~ /\\/api\\/(access|admin)\\// {ip[$1]++} END{for(k in ip) printf "    %6d 次  %s\\n", ip[k], k}' | sort -rn | head -10
echo

echo "########## 5. 后台静态资源是否已构建进 dist ##########"
D=/var/www/shortmax
if [ -d "$D" ]; then
  echo "  站点根: $D"
  find "$D" -maxdepth 3 -ipath "*admin*" 2>/dev/null | head -10 | sed 's/^/    /'
  echo -n "  dist 内 admin 相关文件数: "; find "$D" -ipath "*admin*" 2>/dev/null | wc -l
else
  echo "  (未找到 $D，探测实际站点根)"
  grep -rhoE "root\\s+[^;]+;" /etc/nginx/sites-enabled/ 2>/dev/null | sort -u | head -5 | sed 's/^/    /'
fi
echo "########## DONE ##########"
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
