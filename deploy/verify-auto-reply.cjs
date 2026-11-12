// 线上核验：①落盘往返测试 ②发送钩子的真实位置 ③配置状态
// 用法：node deploy/verify-auto-reply.cjs
const { Client } = require('ssh2')
const fs = require('fs')
const path = require('path')

const BASE = '/var/lib/shortmax'
const ROUNDTRIP = path.join(__dirname, '_autoreply-live-roundtrip.py')

const INSPECT = `echo "  --- ① /api/chat/send 里的自动回复钩子（真实位置）---"
grep -n "self.path == '/api/chat/send'" ${BASE}/upload-server.py | sed 's/^/    分支起始: /'
awk '/self.path == .\\/api\\/chat\\/send./{f=NR} END{}' ${BASE}/upload-server.py >/dev/null
grep -n "auto_config = load_auto_reply\\|decide_auto_reply(auto_config\\|auto_message\\['autoRule'\\]\\|save_chats(chats)" ${BASE}/upload-server.py | sed 's/^/    /'

echo
echo "  --- ② 钩子所属的接口分支（确认没跑错分支）---"
python3 - <<'PYEOF'
import ast
src = open('/var/lib/shortmax/upload-server.py', encoding='utf-8').read()
tree = ast.parse(src)

# 收集每个 handler 里「if self.path == '...'」这类分支的起始行
branches = []
for node in tree.body:
    if not isinstance(node, ast.ClassDef):
        continue
    for item in node.body:
        if not isinstance(item, ast.FunctionDef) or item.name not in ('do_GET', 'do_POST', 'do_DELETE'):
            continue
        for sub in item.body:
            if isinstance(sub, ast.If) and 'self.path' in ast.unparse(sub.test):
                branches.append((sub.lineno, item.name, ast.unparse(sub.test)[:60]))
branches.sort()

# 钩子所在行
hook_lines = [i + 1 for i, line in enumerate(src.splitlines())
              if 'decide_auto_reply(auto_config' in line or "auto_message['autoRule']" in line]

for lineno in hook_lines:
    owner = None
    for start, fn, test in branches:
        if start <= lineno:
            owner = (start, fn, test)
        else:
            break
    print('    钩子 L%-5d -> %s  %s' % (lineno, owner[1], owner[2]))
print('    （正确结果应为 /api/chat/send）')
PYEOF

echo
echo "  --- ③ auto-reply.json 当前状态 ---"
if [ -f ${BASE}/auto-reply.json ]; then
  echo "    存在。enabled ="
  sudo -u www-data python3 -c "import json;print('   ', json.load(open('${BASE}/auto-reply.json')).get('enabled'))"
else
  echo "    不存在 -> 功能关闭，行为与改动前完全一致"
fi

echo
echo "  --- ④ 线上真实落盘往返测试 ---"
sudo -u www-data python3 /tmp/sm-autoreply-roundtrip.py
RT=$?
echo "    落盘测试退出码: $RT"
rm -f /tmp/sm-autoreply-roundtrip.py
exit $RT`

let attempt = 0
const MAX = 10

function connect(then) {
  attempt++
  const c = new Client()
  let done = false
  const retry = (m) => {
    if (done) return
    done = true
    try { c.end() } catch {}
    console.error(`  [${attempt}/${MAX}] ${m}`)
    if (attempt < MAX) setTimeout(() => connect(then), 2500)
    else { console.error('  ✗ SSH 重试耗尽'); process.exitCode = 1 }
  }
  c.on('ready', () => { console.error(`  [${attempt}/${MAX}] SSH 已连接`); done = true; then(c) })
  c.on('error', e => retry(e.message))
  c.on('timeout', () => retry('连接超时'))
  c.connect({ host: '206.187.222.44', username: 'root', password: 'Aa6991573',
              readyTimeout: 20000, keepaliveInterval: 10000 })
}

console.log('线上核验「客服自动回复」\n')

connect((conn) => {
  conn.sftp((err, sftp) => {
    if (err) { console.error('SFTP 失败: ' + err.message); return process.exitCode = 1 }
    sftp.fastPut(ROUNDTRIP, '/tmp/sm-autoreply-roundtrip.py', e => {
      if (e) { console.error('上传失败: ' + e.message); return process.exitCode = 1 }
      conn.exec(INSPECT, (e2, s) => {
        if (e2) { console.error(e2.message); conn.end(); return process.exitCode = 1 }
        s.pipe(process.stdout)
        s.stderr.pipe(process.stderr)
        s.on('close', (code) => {
          console.log('\n  退出码:', code)
          conn.end()
          if (code !== 0) process.exitCode = 1
        })
      })
    })
  })
})
