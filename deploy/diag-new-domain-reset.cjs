// 排查：手机连不上新域名，服务器侧是否有 IP 封禁 / 连接层拦截
const { Client } = require('ssh2');
const CMD = `
LOG=/var/log/nginx/access.log

echo "########## [1] access.log 最后 15 条 ##########"
tail -15 "\$LOG" | awk '{print \$1, \$4, \$7, \$9}'

echo ""
echo "########## [2] 今天出现过的所有 IP（按请求数）##########"
awk '{print \$1}' "\$LOG" | sort | uniq -c | sort -rn | head -20

echo ""
echo "########## [3] 福建电信 110.86.198.190 今天记录 ##########"
grep -c "110.86.198.190" "\$LOG"
grep "110.86.198.190" "\$LOG" | tail -5

echo ""
echo "########## [4] error.log 最后 30 行 ##########"
tail -30 /var/log/nginx/error.log

echo ""
echo "########## [5] iptables 规则（是否有 DROP/REJECT）##########"
iptables -L INPUT -n -v --line-numbers 2>/dev/null | head -30
echo "--- FORWARD ---"
iptables -L FORWARD -n -v 2>/dev/null | head -10

echo ""
echo "########## [6] ufw / nftables / firewalld ##########"
ufw status verbose 2>/dev/null | head -20 || echo "(无 ufw)"
nft list ruleset 2>/dev/null | head -30 || echo "(无 nftables 规则)"
systemctl is-active firewalld 2>/dev/null || echo "(无 firewalld)"

echo ""
echo "########## [7] fail2ban / ipset ##########"
fail2ban-client status 2>/dev/null || echo "(无 fail2ban)"
ipset list 2>/dev/null | head -20 || echo "(无 ipset)"

echo ""
echo "########## [8] nginx 配置里的 deny / allow / limit ##########"
grep -rn "deny \\|allow \\|limit_conn\\|limit_req" /etc/nginx/sites-enabled/ /etc/nginx/snippets/ 2>/dev/null | grep -v "^.*#" | head -20

echo ""
echo "########## [9] 服务器本机能否正常响应 ##########"
curl -sS -o /dev/null -w "https 本地 = %{http_code}\n" --noproxy '*' -k --max-time 10 https://127.0.0.1/ -H "Host: dx70.axeb.cn"

echo ""
echo "########## [10] 当前连接数 ##########"
ss -s 2>/dev/null | head -5
`;

(async () => {
  const conn = new Client();
  conn.on('ready', () => {
    conn.exec(CMD, (err, stream) => {
      if (err) { console.error('EXEC ERR:', err.message); conn.end(); return; }
      stream.on('data', d => process.stdout.write(d.toString()));
      stream.stderr.on('data', d => process.stderr.write(d.toString()));
      stream.on('close', () => conn.end());
    });
  });
  conn.on('error', e => { console.error('SSH ERROR:', e.message); process.exit(1); });
  conn.connect({ host: '206.187.222.44', username: 'root', password: 'Aa6991573', readyTimeout: 60000, keepaliveInterval: 10000 });
})();
