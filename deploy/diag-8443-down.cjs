// 紧急：8443 从外网立刻失败（0.1s，非超时）→ 区分「服务器没监听」vs「链路被 RST」
const { Client } = require('ssh2');

const CMD = `
echo "========== [1] 8443 是否在监听 =========="
ss -lntp 2>/dev/null | grep -E ":8443|:443" || netstat -lntp 2>/dev/null | grep -E ":8443|:443"

echo ""
echo "========== [2] nginx 配置里 8443 的 listen 行 =========="
grep -n "8443" /etc/nginx/sites-enabled/shortmax

echo ""
echo "========== [3] nginx worker 是否正常 =========="
systemctl is-active nginx
systemctl status nginx --no-pager 2>/dev/null | head -8

echo ""
echo "========== [4] 本机 curl 8443（含 v4/v6）=========="
echo "--- 127.0.0.1:8443 ---"
curl -sk --max-time 5 -w "HTTP %{http_code} · %{size_download}B\\n" -o /dev/null "https://127.0.0.1:8443/"
echo "--- 206.187.222.44:8443 (走公网 IP) ---"
curl -sk --max-time 5 -w "HTTP %{http_code} · %{size_download}B\\n" -o /dev/null "https://206.187.222.44:8443/" -H "Host: dx70.axeb.cn"

echo ""
echo "========== [5] iptables / nft 是否有 8443 相关规则 =========="
iptables -L -n 2>/dev/null | grep -E "8443|dpt:8443" || echo "(iptables 无 8443 规则)"
nft list ruleset 2>/dev/null | grep -E "8443" || echo "(nft 无 8443 规则)"

echo ""
echo "========== [6] 本机自连 8443 是否成功（排除服务器自身问题）=========="
timeout 5 bash -c 'echo > /dev/tcp/127.0.0.1/8443' && echo "TCP 127.0.0.1:8443 可连" || echo "TCP 127.0.0.1:8443 不可连"

echo ""
echo "========== [7] 最近 5 分钟 8443 的访问日志 =========="
grep ":8443" /var/log/nginx/access.log 2>/dev/null | tail -5 || echo "(access.log 里没有 8443 记录 —— 说明外网请求根本没到 nginx)"
`;

const conn = new Client();
conn.on('ready', () => {
  console.log('[OK] SSH 已连接');
  conn.exec(CMD, (err, stream) => {
    if (err) { console.error(err); conn.end(); return; }
    stream.on('close', () => conn.end())
      .on('data', d => process.stdout.write(d.toString('utf8')))
      .stderr.on('data', d => process.stderr.write(d.toString('utf8')));
  });
});
conn.on('error', e => console.error('[ERR]', e.message));
conn.connect({ host: '206.187.222.44', username: 'root', password: 'Aa6991573', readyTimeout: 60000, keepaliveInterval: 10000 });