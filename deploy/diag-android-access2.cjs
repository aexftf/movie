// 聚焦诊断：报错安卓设备 vs 正常设备
const { Client } = require('ssh2');
const CMDS = [
  `echo "=== A. 110.86.198.190 全部请求（时间正序） ==="; grep -F "110.86.198.190" /var/log/nginx/access.log | tail -60`,

  `echo "=== B. 110.86.198.190 按状态码统计 ==="; grep -F "110.86.198.190" /var/log/nginx/access.log | awk '{print $9}' | sort | uniq -c | sort -rn`,

  `echo "=== C. 110.86.198.190 请求过的 URL 种类 ==="; grep -F "110.86.198.190" /var/log/nginx/access.log | awk '{print $7}' | sed 's/?.*//' | sort | uniq -c | sort -rn | head -30`,

  `echo "=== D. 110.86.198.190 用的 UA ==="; grep -F "110.86.198.190" /var/log/nginx/access.log | awk -F'"' '{print $6}' | sort | uniq -c | sort -rn | head -10`,

  `echo "=== E. 110.86.198.190 用的协议(HTTP/1.1 vs HTTP/2.0) ==="; grep -F "110.86.198.190" /var/log/nginx/access.log | awk '{print $8}' | sort | uniq -c`,

  `echo "=== F. 110.86.198.190 的 Host/Referer ==="; grep -F "110.86.198.190" /var/log/nginx/access.log | awk -F'"' '{print $4}' | sort | uniq -c | sort -rn | head -10`,

  `echo "=== G. 该设备最近 10 条完整原始行 ==="; grep -F "110.86.198.190" /var/log/nginx/access.log | tail -10`,

  `echo "=== H. 最近 5 分钟内所有请求（时间窗） ==="; tail -n 300 /var/log/nginx/access.log | grep -E "21:0[0-9]:|20:5[0-9]:" | tail -40`,

  `echo "=== I. 有没有任何安卓/HarmonyOS UA 的请求 ==="; grep -icE "Android|HarmonyOS|CHZ-AL00|HMSCore" /var/log/nginx/access.log; echo "(计数)"; grep -iE "Android|HarmonyOS|CHZ-AL00" /var/log/nginx/access.log | tail -20`,

  `echo "=== J. 服务器当前时间 ==="; date -u; date`,

  `echo "=== K. 当前 443 上的活动连接 ==="; ss -tnp 2>/dev/null | grep ":443" | head -20; echo "并发 443 连接数:"; ss -tn 2>/dev/null | grep -c ":443"`,

  `echo "=== L. nginx 是否有 limit_req / limit_conn ==="; grep -rnE "limit_req|limit_conn" /etc/nginx/ 2>/dev/null | head -20`,

  `echo "=== M. access.log 尾部最后的 5 行原始格式 ==="; tail -5 /var/log/nginx/access.log`,

  `echo "=== N. 后端服务健康 ==="; systemctl is-active shortmax-upload; curl -s -o /dev/null -w "本地 3100 /api/config → %{http_code}\\n" --noproxy '*' -m 10 http://127.0.0.1:3100/api/config`,
];

(async () => {
  const conn = new Client();
  conn.on('ready', () => {
    let i = 0;
    const next = () => {
      if (i >= CMDS.length) { conn.end(); return; }
      conn.exec(CMDS[i++], (err, stream) => {
        if (err) { console.log('EXEC ERR:', err.message); return next(); }
        let out = '';
        stream.on('data', d => out += d.toString());
        stream.stderr.on('data', d => out += '[err] ' + d.toString());
        stream.on('close', () => { console.log(out.trim()); console.log(''); next(); });
      });
    };
    next();
  });
  conn.on('error', e => { console.error('SSH ERROR:', e.message); process.exit(1); });
  conn.connect({ host: '206.187.222.44', username: 'root', password: 'Aa6991573', readyTimeout: 60000, keepaliveInterval: 10000 });
})();
