// 只读诊断：采集服务器硬件 / 系统 / 云厂商 / 服务配置
// 用法：node deploy/diag-server-specs.cjs
const { Client } = require('ssh2')

const CMD = `
echo "########## 1. 系统 ##########"
cat /etc/os-release 2>/dev/null | grep -E "^(PRETTY_NAME|VERSION)="
uname -a
echo -n "内核: "; uname -r
echo

echo "########## 2. CPU ##########"
lscpu 2>/dev/null | grep -iE "^(Architecture|CPU\\(s\\)|Thread|Core|Socket|Model name|CPU MHz|Hypervisor|Virtualization|BogoMIPS)"
echo -n "nproc: "; nproc
echo -n "物理核: "; grep -c ^processor /proc/cpuinfo
echo

echo "########## 3. 内存 ##########"
free -h
echo "--- 内存条明细 ---"
free -m | head -3
echo

echo "########## 4. 磁盘 ##########"
df -hT | grep -vE "tmpfs|devtmpfs|squashfs"
echo "--- 块设备 ---"
lsblk -o NAME,SIZE,TYPE,MOUNTPOINT 2>/dev/null | head -25
echo "--- 磁盘 I/O 调度 ---"
for d in /sys/block/*/queue/scheduler; do echo -n "$d: "; cat $d 2>/dev/null; done | head -5
echo

echo "########## 5. 负载 / 运行时长 ##########"
uptime
echo

echo "########## 6. 云厂商 / 虚拟化 ##########"
for f in product_name sys_vendor product_version bios_vendor; do
  echo -n "$f: "; cat /sys/class/dmi/id/$f 2>/dev/null || echo "(无)"
done
echo "--- 云厂商标志目录 ---"
[ -d /usr/local/qcloud ] && echo "★ 存在 /usr/local/qcloud → 腾讯云 CVM"
[ -d /usr/local/aegis ] && echo "★ 存在 /usr/local/aegis → 阿里云"
[ -d /usr/local/cloudmonitor ] && echo "★ 存在 /usr/local/cloudmonitor → 阿里云监控"
ls -d /etc/tencent* /etc/aliyun* 2>/dev/null
echo "--- hostnamectl ---"
hostnamectl 2>/dev/null | grep -iE "Operating|Kernel|Virtualization|Hardware|Machine ID|Chassis" || echo "(hostnamectl 不可用)"
echo

echo "########## 7. 网络 ##########"
ip -4 addr show 2>/dev/null | grep -E "inet |^[0-9]"
echo -n "默认路由: "; ip route | grep default
echo -n "公网出口 IP: "; curl -s --max-time 10 ifconfig.me 2>/dev/null || echo "(取不到)"
echo
echo "--- 网卡速率 ---"
for i in /sys/class/net/*/speed; do n=$(echo $i|cut -d/ -f5); echo -n "$n: "; cat $i 2>/dev/null || echo "N/A"; done
echo

echo "########## 8. 监听端口 ##########"
ss -lntp 2>/dev/null
echo

echo "########## 9. 关键服务 ##########"
for s in nginx shortmax-upload; do echo -n "$s: "; systemctl is-active $s 2>/dev/null || echo "unknown"; done
echo -n "nginx 版本: "; nginx -v 2>&1
echo -n "python3: "; python3 -V 2>&1
echo -n "node: "; node -v 2>/dev/null || echo "(未装)"
echo

echo "########## 10. 数据目录占用 ##########"
du -sh /var/lib/shortmax 2>/dev/null
du -sh /var/www/shortmax 2>/dev/null
du -sh /var/lib/shortmax/* 2>/dev/null | sort -h | tail -10
echo

echo "########## 11. 带宽实测（下载 10MB 到 /dev/null）##########"
curl -s --max-time 25 -o /dev/null -w "下载速率: %{speed_download} B/s  (%.0f)\n" https://speed.cloudflare.com/__down?bytes=10000000 2>/dev/null || echo "(测速失败)"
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
