// 诊断：安卓设备访问站点失败的原因（只读，不修改服务器任何东西）
const { Client } = require('ssh2');

const HOST = '206.187.222.44';
const USER = 'root';
const PASS = 'Aa6991573';

const CMDS = [
  // 0) 服务与 nginx 概览
  `echo "===== [0] nginx 状态 ====="; systemctl is-active nginx; nginx -t 2>&1 | head -3`,

  // 1) 日志文件定位与大小
  `echo "===== [1] 日志文件 ====="; ls -la /var/log/nginx/ 2>/dev/null | head -20`,

  // 2) 最近 60 行访问日志（看有没有新请求进来）
  `echo "===== [2] access.log 最近 60 行 ====="; tail -n 60 /var/log/nginx/access.log 2>/dev/null`,

  // 3) 最近 30 分钟内的请求来源 IP 统计（按分钟）
  `echo "===== [3] 最近请求按 IP 统计（近 2000 行） ====="; tail -n 2000 /var/log/nginx/access.log 2>/dev/null | awk '{print $1}' | sort | uniq -c | sort -rn | head -30`,

  // 4) 最近错误日志
  `echo "===== [4] error.log 最近 40 行 ====="; tail -n 40 /var/log/nginx/error.log 2>/dev/null`,

  // 5) 错误码统计
  `echo "===== [5] 近 2000 行的状态码分布 ====="; tail -n 2000 /var/log/nginx/access.log 2>/dev/null | awk '{print $9}' | sort | uniq -c | sort -rn | head -15`,

  // 6) https(443) 与 http(80) 的流量对比 —— 关键：看 443 有没有请求
  `echo "===== [6] 443 vs 80 请求数（近 3000 行，含 \$server_port 则按其分） ====="; tail -n 3000 /var/log/nginx/access.log 2>/dev/null | grep -cE ' ":443"' ; echo "(上行为 443 计数)"; tail -n 3000 /var/log/nginx/access.log 2>/dev/null | grep -cE ' ":80"' ; echo "(上行为 80 计数)"`,

  // 7) 关键：找「只请求了 / 但没有子资源」的 IP（零子资源诊断法）
  `echo "===== [7] 零子资源可疑 IP（近 3000 行） =====";
LOG=/var/log/nginx/access.log;
tail -n 3000 "$LOG" | awk '{print $1}' | sort -u | while read ip; do
  total=$(tail -n 3000 "$LOG" | grep -Fc "$ip");
  assets=$(tail -n 3000 "$LOG" | grep -F "$ip" | grep -cE "/assets/|\\.js|\\.css|\\.png|\\.jpg|/api/");
  if [ "$total" -ge 3 ] && [ "$assets" -eq 0 ]; then echo "$ip 总=$total 子资源=0"; fi
done`,

  // 8) 特定受害设备的最新记录
  `echo "===== [8] 110.86.198.190 全部记录（末 40 行） ====="; grep -F "110.86.198.190" /var/log/nginx/access.log 2>/dev/null | tail -40`,
  `echo "===== [8b] 110.86.198.190 计数 ====="; grep -Fc "110.86.198.190" /var/log/nginx/access.log 2>/dev/null`,

  // 9) 含 User-Agent 中 Android/鸿蒙 的最近请求
  `echo "===== [9] 最近 Android UA 请求（末 30 条） ====="; grep -iE "Android|HarmonyOS|CHZ-AL00" /var/log/nginx/access.log 2>/dev/null | tail -30`,

  // 10) 有没有针对某些 UA / IP 的封禁规则
  `echo "===== [10] nginx 配置中的 allow/deny 与 map ====="; grep -rnE "allow |deny |user_agent|map .*\\$http" /etc/nginx/ 2>/dev/null | grep -v "^Binary" | head -35`,

  // 11) 443 监听与证书
  `echo "===== [11] 443 监听 ====="; ss -lntp 2>/dev/null | grep -E ":443|:80" | head -10`,

  // 12) 最近是否有 nginx reload / 崩溃
  `echo "===== [12] nginx 事件（末 20） ====="; journalctl -u nginx --no-pager -n 20 2>/dev/null | tail -20`,
];

(async () => {
  const conn = new Client();
  conn.on('ready', () => {
    let i = 0;
    const next = () => {
      if (i >= CMDS.length) { conn.end(); return; }
      const cmd = CMDS[i++];
      conn.exec(cmd, (err, stream) => {
        if (err) { console.log('EXEC ERR:', err.message); return next(); }
        let out = '';
        stream.on('data', (d) => { out += d.toString(); });
        stream.stderr.on('data', (d) => { out += '[stderr] ' + d.toString(); });
        stream.on('close', () => {
          console.log(out.trim());
          console.log('');
          next();
        });
      });
    };
    next();
  });
  conn.on('error', (e) => { console.error('SSH ERROR:', e.message); process.exit(1); });
  conn.connect({ host: HOST, username: USER, password: PASS, readyTimeout: 60000, keepaliveInterval: 10000 });
})();
