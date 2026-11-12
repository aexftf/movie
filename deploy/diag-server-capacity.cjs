// 只读诊断：服务器「容量体检」——算清还剩多少可用余量
// 用法：node deploy/diag-server-capacity.cjs
//
// 回答的问题：
//   1. CPU / 内存 / 磁盘 还剩多少
//   2. 上行带宽多少（供片靠上行，这是真正的瓶颈）
//   3. 历史每日实际出流量（从 nginx 归档日志汇总 body_bytes_sent）
//   4. /data 视频的增长曲线（判断还能撑多久）
//   5. 已装工具盘点（判断这台机器还能跑什么）
const { Client } = require('ssh2')

const CMD = `
echo "########## 1. 资源占用 ##########"
uptime
free -h | head -2
echo "--- 磁盘 ---"
df -hT | grep -vE "tmpfs|devtmpfs|squashfs|overlay"
echo "--- 负载 Top5 进程 ---"
ps -eo pcpu,pmem,rss,comm --sort=-pcpu 2>/dev/null | head -6
echo

echo "########## 2. 带宽实测（上行才是供片瓶颈）##########"
curl -sS --max-time 40 -o /dev/null -w "  上行: %{speed_upload} B/s\\n" \\
  -X POST --data-binary @<(head -c 20000000 /dev/zero) "https://speed.cloudflare.com/__up" 2>/dev/null || echo "  (上行测速失败)"
curl -sS --max-time 30 -o /dev/null -w "  下行: %{speed_download} B/s\\n" \\
  "https://speed.cloudflare.com/__down?bytes=20000000" 2>/dev/null || echo "  (下行测速失败)"
echo

echo "########## 3. 每日实际出流量（解压归档日志汇总）##########"
for f in /var/log/nginx/access.log /var/log/nginx/access.log.1 $(ls -1 /var/log/nginx/access.log.*.gz 2>/dev/null); do
  [ -f "$f" ] || continue
  case "$f" in *.gz) R="zcat";; *) R="cat";; esac
  D=$(stat -c %y "$f" 2>/dev/null | cut -d' ' -f1)
  $R "$f" 2>/dev/null | awk -v d="$D" -v n="$(basename $f)" '
    {s+=$10; c++}
    /\\/uploads\\/videos\\//{vs+=$10; vc++}
    END{printf "  %s  %-20s 总 %7.2f GB / %6d 请求   其中视频 %7.2f GB / %5d 次\\n", d, n, s/1073741824, c, vs/1073741824, vc}'
done
echo -n "  ---- 合计: "
{ zcat /var/log/nginx/access.log.*.gz 2>/dev/null; cat /var/log/nginx/access.log /var/log/nginx/access.log.1 2>/dev/null; } \\
  | awk '{s+=$10} END{printf "%.1f GB\\n", s/1073741824}'
echo

echo "########## 4. /data 视频增长曲线 ##########"
find /data/shortmax-uploads -type f -printf '%s\\n' 2>/dev/null \\
  | awk '{s+=$1;n++} END{printf "  共 %d 个文件, 合计 %.1f GB, 平均 %.1f MB\\n", n, s/1073741824, s/n/1048576}'
echo "  --- 按天（最近 30 天）---"
find /data/shortmax-uploads -type f -mtime -30 -printf '%TY-%Tm-%Td %s\\n' 2>/dev/null \\
  | awk '{a[$1]+=$2; c[$1]++} END{for(k in a) printf "    %s %9.2f GB %6d 个\\n", k, a[k]/1073741824, c[k]}' | sort
echo

echo "########## 5. 已装工具盘点 ##########"
for t in docker podman git python3 pip3 node npm gcc make ffmpeg sqlite3 redis-server certbot rsync fail2ban-client; do
  printf "  %-16s " "$t"; command -v $t >/dev/null 2>&1 && echo "有" || echo "无"
done
echo

echo "########## 6. 安全态势 ##########"
echo -n "  ufw: "; ufw status 2>/dev/null | head -1 || echo "(无)"
echo "  iptables INPUT 策略:"; iptables -L INPUT -n 2>/dev/null | head -3
echo "  --- 最近 24h 疑似扫描/爆破请求（物联网漏洞路径）---"
grep -hoE "GET /(appGet|login|setup|hudson|boaform|shell|GponForm)[^ ]*" /var/log/nginx/access.log.1 2>/dev/null | sort | uniq -c | sort -rn | head -8 || echo "  (无)"
echo -n "  9-29 唯一访问 IP 数: "
awk '{print $1}' /var/log/nginx/access.log.1 2>/dev/null | sort -u | wc -l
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
