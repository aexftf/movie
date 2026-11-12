// iOS 端排查：
// 1) nginx error.log 最近有没有 TLS / SSL 握手错误（iOS 老版本对 TLS 1.3 / 某些 cipher 不支持）
// 2) access.log 最近 30 分钟 iOS / AppleWebKit 的请求痕迹
// 3) 服务器 TLS 配置（cipher 列表、session tickets）— iOS WebKit 的兼容偏好
// 4) 模拟 iOS UA 测 HTTPS 443 / 8443，看是否 iOS UA 被有意拦截（应该不会，但要排除）
const { Client } = require('ssh2');

const CMD = `
echo "========== [1] nginx error.log 最近 TLS / SSL 相关错误 =========="
grep -iE "ssl|tls|handshake|alert|cipher" /tmp/error.log 2>/dev/null | tail -20
echo "(若无输出则没有相关错误)"

echo ""
echo "========== [2] iOS UA 最近 30 分钟请求 =========="
grep -E "AppleWebKit|Mac OS X|iPhone" /tmp/access.log 2>/dev/null | tail -10 || true

echo ""
echo "========== [3] TLS / Cipher 配置（443 + 8443 同块） =========="
grep -nE "ssl_protocols|ssl_ciphers|ssl_prefer_server_ciphers|ssl_session_cache|ssl_session_tickets|ssl_early_data|ssl_stapling" /etc/nginx/snippets/shortmax-site.conf /etc/nginx/sites-enabled/shortmax 2>/dev/null

echo ""
echo "========== [4] 实测：iOS UA 探活 443 vs 8443 =========="
echo "--- 443 (iOS Safari UA) ---"
curl -sk --resolve "dx70.axeb.cn:443:127.0.0.1" \\
  -H "User-Agent: Mozilla/5.0 (iPhone; CPU iPhone OS 17_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.6 Mobile/15E148 Safari/604.1" \\
  --max-time 8 -w "HTTP %{http_code} · %{time_total}s · %{size_download}B\\n" -o /dev/null \\
  "https://dx70.axeb.cn/shortmax.webmanifest"
echo "--- 8443 (iOS Safari UA) ---"
curl -sk --resolve "dx70.axeb.cn:8443:127.0.0.1" \\
  -H "User-Agent: Mozilla/5.0 (iPhone; CPU iPhone OS 17_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.6 Mobile/15E148 Safari/604.1" \\
  --max-time 8 -w "HTTP %{http_code} · %{time_total}s · %{size_download}B\\n" -o /dev/null \\
  "https://dx70.axeb.cn:8443/shortmax.webmanifest"

echo ""
echo "========== [5] 检查 TLS 握手对 iOS 的兼容性（H2 协商 + 协议版本） =========="
echo "--- 443 ---"
curl -sk --resolve "dx70.axeb.cn:443:127.0.0.1" \\
  -H "User-Agent: Mozilla/5.0 (iPhone; CPU iPhone OS 17_6 like Mac OS X) AppleWebKit/605.1.15" \\
  --tlsv1.3 --tls-max 1.3 --max-time 6 -w "TLSv1.3: HTTP %{http_code} · %{ssl_verify_result}\\n" -o /dev/null \\
  "https://dx70.axeb.cn/" 2>&1 | grep -E "^TLSv1\\.[23]:" | head -1
echo "--- 8443 ---"
curl -sk --resolve "dx70.axeb.cn:8443:127.0.0.1" \\
  -H "User-Agent: Mozilla/5.0 (iPhone; CPU iPhone OS 17_6 like Mac OS X) AppleWebKit/605.1.15" \\
  --tlsv1.3 --tls-max 1.3 --max-time 6 -w "TLSv1.3: HTTP %{http_code} · %{ssl_verify_result}\\n" -o /dev/null \\
  "https://dx70.axeb.cn:8443/" 2>&1 | grep -E "^TLSv1\\.[23]:" | head -1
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