// 追加诊断：/data 分区占用构成 + 与业务的关系
const { Client } = require('ssh2')

const CMD = `
echo "########## /data 顶层占用 ##########"
ls -la /data 2>/dev/null | head -30
echo
echo "--- du 排序（Top 20）---"
du -sh /data/* 2>/dev/null | sort -h | tail -20
echo
echo "########## /data 是否被业务使用 ##########"
echo "--- nginx 配置里引用 /data 的地方 ---"
grep -rn "/data" /etc/nginx/sites-enabled/ /etc/nginx/snippets/ 2>/dev/null | head -20 || echo "(无引用)"
echo
echo "--- systemd 单元 ---"
systemctl cat shortmax-upload 2>/dev/null | head -30
echo
echo "--- 进程工作目录 / 打开的大文件 ---"
ls -l /proc/46998/cwd 2>/dev/null
echo
echo "########## 大文件 Top 15（全盘，排除 /proc /sys）##########"
find / -xdev -type f -size +200M 2>/dev/null | head -20
echo "--- /data 上的大文件 Top 15 ---"
find /data -xdev -type f -size +200M 2>/dev/null | head -20
echo
echo "########## 挂载详情 ##########"
mount | grep -E "vda|vdb"
echo
echo "--- /data 的挂载选项 ---"
findmnt /data 2>/dev/null
echo
echo "########## 内存细节（有无 OOM 记录）##########"
dmesg -T 2>/dev/null | grep -iE "oom|out of memory|killed process" | tail -10 || echo "(无 OOM 记录或 dmesg 受限)"
echo
echo "########## 最近的 nginx 错误日志（末 10 行）##########"
tail -10 /var/log/nginx/error.log 2>/dev/null || echo "(无)"
echo
echo "########## 磁盘增长趋势参考 ##########"
stat -c "%n 最后修改=%y 大小=%s" /var/lib/shortmax/catalog-backups 2>/dev/null
du -sh /var/lib/shortmax/catalog-backups 2>/dev/null
echo
echo "########## 公网 IP 归属 ##########"
curl -s --max-time 10 "https://ipinfo.io/206.187.222.44/json" 2>/dev/null
echo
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
