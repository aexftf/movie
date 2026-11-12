// 验证 8443 备用端口的完整性。
// 假设：新域名在 443 上被概率性 RST（GFW SNI 干扰），8443 可能绕过端口级拦截。
// 必须确认 8443 的 nginx 块里有 /api/、/uploads/、/assets/ 等关键 location，否则降级没意义。
const { Client } = require('ssh2');

const CMD = `
echo "========== [1] 8443 nginx 块配置（sites-enabled/shortmax 里 dx86 不存在的就是 8443）=========="
ls -la /etc/nginx/snippets/shortmax-site.conf 2>/dev/null
echo "---"
grep -n "listen\\|server_name\\|ssl_certificate\\|location\\|include\\|ssl_listen" /etc/nginx/snippets/shortmax-site.conf 2>/dev/null

echo ""
echo "========== [2] 8443 server 块全文（sites-enabled 里 listen 8443 的块）=========="
awk '/server {/,/^}/' /etc/nginx/sites-enabled/shortmax 2>/dev/null | grep -B1 -A0 "8443" | head -5
echo "---"
# 提取包含 listen 8443 的整段 server 块
awk '
  /server[[:space:]]*\{/ { capture=1; buf=""; }
  capture { buf = buf $0 "\\n"; }
  /^\}/ && capture { if (buf ~ /8443/) print buf; capture=0; }
' /etc/nginx/sites-enabled/shortmax

echo ""
echo "========== [3] 三个入口在本机实测全部资源（443 / 8443 / 裸 IP 80）=========="
for tr in "443:https://127.0.0.1/" "8443:https://127.0.0.1:8443/" "80:http://127.0.0.1/"; do
  port="\${tr%%:*}"; url="\${tr##*:}"
  echo "--- 端口 \${port} (\${url}) ---"
  curl -sk --resolve "dx70.axeb.cn:\${port}:127.0.0.1" --max-time 5 -w "HTTP %{http_code} · %{time_total}s · %{size_download}B\\n" -o /dev/null "\${url}"
  curl -sk --resolve "dx70.axeb.cn:\${port}:127.0.0.1" --max-time 5 -w "首页HTTP %{http_code} · %{size_download}B\\n" -o /dev/null "\${url}index.html"
  curl -sk --resolve "dx70.axeb.cn:\${port}:127.0.0.1" --max-time 5 -w "主页HTTP %{http_code} · %{size_download}B\\n" -o /dev/null "\${url}assets/index-CvvbD79L.js"
done

echo ""
echo "========== [4] 实际访问 dns 接口（绕开证书校验）=========="
curl -sk --resolve "dx70.axeb.cn:8443:127.0.0.1" --max-time 8 -w "API HTTP %{http_code} · %{size_download}B\\n" -o /dev/null "https://dx70.axeb.cn:8443/api/movies/list?page=1"
curl -sk --resolve "dx70.axeb.cn:443:127.0.0.1" --max-time 8 -w "API HTTP %{http_code} · %{size_download}B\\n" -o /dev/null "https://dx70.axeb.cn/api/movies/list?page=1"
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