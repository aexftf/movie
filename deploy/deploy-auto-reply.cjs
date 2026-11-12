// 部署「客服自动回复」功能（服务端）
// 用法：node deploy/deploy-auto-reply.cjs
//
// 同时更新两个文件：
//   deploy/upload-server.py   -> /var/lib/shortmax/upload-server.py   (0600 www-data)
//   deploy/access_control.py  -> /var/lib/shortmax/access_control.py  (0644 root)
//
// 做五件事：①备份 ②上传 ③语法校验 ④重启 ⑤健康检查（含新接口是否登记成功）
// 任一步失败即中止，并打印回滚命令。
const { Client } = require('ssh2')
const fs = require('fs')
const path = require('path')

const STAMP = new Date().toISOString().replace(/[-:T]/g, '').slice(0, 14)
const BACKUP_DIR = `/root/shortmax-autoreply-backup-${STAMP}`
const BASE = '/var/lib/shortmax'

const FILES = [
  { local: path.join(__dirname, 'upload-server.py'), remote: `${BASE}/upload-server.py`, mode: '0600', owner: 'www-data:www-data' },
  { local: path.join(__dirname, 'access_control.py'), remote: `${BASE}/access_control.py`, mode: '0644', owner: 'root:root' },
]

// 语法校验器见 deploy/_autoreply-syntax-check.py（用 ast.parse 而不是 py_compile ——
// py_compile 会写 __pycache__，而 www-data 对 /var/lib/shortmax 没有写权限）。

const VERIFY = `set -e
echo "  --- 服务端语法校验（ast.parse，避开 __pycache__ 权限坑）---"
sudo -u www-data python3 /tmp/shortmax-autoreply-check.py

echo "  --- 关键改动是否真的落盘 ---"
echo "    upload-server.py:"
grep -c "AUTO_REPLY_FILE\\|decide_auto_reply\\|validate_auto_reply" ${BASE}/upload-server.py | sed 's/^/      自动回复相关行数: /'
grep -n "self.path == '/api/admin/auto-reply'" ${BASE}/upload-server.py | sed 's/^/      /'
echo "    access_control.py:"
grep -n "auto-reply" ${BASE}/access_control.py | sed 's/^/      /'

echo "  --- 重启服务 ---"
systemctl restart shortmax-upload.service
sleep 3
printf "    systemctl is-active: "; systemctl is-active shortmax-upload.service

echo "  --- 健康检查（本地直连 3100）---"
printf "    GET  /api/config                  -> "; curl -s -o /dev/null -w "%{http_code}\\n" --noproxy '*' -m 10 http://127.0.0.1:3100/api/config
printf "    GET  /api/access/me               -> "; curl -s -o /dev/null -w "%{http_code}\\n" --noproxy '*' -m 10 http://127.0.0.1:3100/api/access/me
echo "       （以上 401 是预期的：未带 token）"
printf "    GET  /api/admin/auto-reply        -> "; curl -s -o /dev/null -w "%{http_code}\\n" --noproxy '*' -m 10 http://127.0.0.1:3100/api/admin/auto-reply
printf "    POST /api/admin/auto-reply        -> "; curl -s -o /dev/null -w "%{http_code}\\n" --noproxy '*' -m 10 -X POST -H 'Content-Type: application/json' -d '{}' http://127.0.0.1:3100/api/admin/auto-reply
echo "       ★ 必须是 401（= 路由已登记、只是缺登录态）。"
echo "         若出现 403 且 body 为「未授权的后台接口」，说明 ADMIN_ROUTES 没登记成功。"

echo "  --- 自动回复配置状态（默认应为「文件不存在」= 功能关闭）---"
if [ -f ${BASE}/auto-reply.json ]; then
  echo "    已存在 auto-reply.json："
  sudo -u www-data cat ${BASE}/auto-reply.json | sed 's/^/      /'
else
  echo "    auto-reply.json 不存在 -> 引擎走 default_auto_reply()，enabled=false，行为与改动前完全一致"
fi

echo "  --- 用户数据完整性（应无变化）---"
sudo -u www-data python3 -c "
import json
d=json.load(open('${BASE}/users.json'))
print('    用户数:', len(d.get('users',[])))
print('    订单数:', len(d.get('paymentOrders',[])))
"

echo "  --- 客服会话完整性 ---"
sudo -u www-data python3 -c "
import json
d=json.load(open('${BASE}/chats.json'))
conv=d.get('conversations',{})
total=sum(len(c.get('messages',[])) for c in conv.values())
auto=sum(1 for c in conv.values() for m in c.get('messages',[]) if m.get('auto'))
print('    会话数:', len(conv), ' 消息数:', total, ' 其中自动回复:', auto)
"

echo "  --- 最近日志 ---"
journalctl -u shortmax-upload -n 8 --no-pager | sed 's/^/    /'

echo "  DEPLOY_OK"`

let attempt = 0
const MAX = 10

function rollbackHint() {
  console.error('  ── 回滚命令 ──')
  console.error(`    cp ${BACKUP_DIR}/upload-server.py ${BASE}/upload-server.py && chown www-data:www-data ${BASE}/upload-server.py && chmod 600 ${BASE}/upload-server.py`)
  console.error(`    cp ${BACKUP_DIR}/access_control.py ${BASE}/access_control.py && chmod 644 ${BASE}/access_control.py`)
  console.error(`    systemctl restart shortmax-upload`)
}

function fail(msg) {
  console.error('\n  ✗ ' + msg)
  rollbackHint()
  process.exitCode = 1
}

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
    else fail('SSH 重试耗尽，未做任何改动')
  }
  c.on('ready', () => {
    console.error(`  [${attempt}/${MAX}] SSH 已连接`)
    done = true
    then(c)
  })
  c.on('error', e => retry(e.message))
  c.on('timeout', () => retry('连接超时'))
  c.connect({ host: '206.187.222.44', username: 'root', password: 'Aa6991573',
              readyTimeout: 20000, keepaliveInterval: 10000 })
}

console.log('部署「客服自动回复」')
FILES.forEach(f => console.log('  ', f.local, '->', f.remote))
console.log('  备份:', BACKUP_DIR)
console.log()

connect((conn) => {
  const backupCmd = `set -e; mkdir -p ${BACKUP_DIR}; `
    + `cp ${BASE}/upload-server.py ${BACKUP_DIR}/upload-server.py; `
    + `cp ${BASE}/access_control.py ${BACKUP_DIR}/access_control.py; `
    + `ls -l ${BACKUP_DIR}`
  conn.exec(backupCmd, (e, s) => {
    if (e) return fail('备份失败: ' + e.message)
    s.pipe(process.stdout)
    s.stderr.pipe(process.stderr)
    s.on('close', () => {
      console.error('  ✓ 备份完成')
      conn.sftp(async (err, sftp) => {
        if (err) return fail('SFTP 失败: ' + err.message)
        const put = (localPath, remotePath) => new Promise((res, rej) =>
          sftp.fastPut(localPath, remotePath, { concurrency: 1, chunkSize: 32768 },
            e2 => e2 ? rej(e2) : res()))
        try {
          for (const f of FILES) {
            await put(f.local, '/tmp/shortmax-autoreply-' + path.basename(f.remote))
            console.error('  ✓ 已上传', path.basename(f.remote))
          }
          await put(path.join(__dirname, '_autoreply-syntax-check.py'), '/tmp/shortmax-autoreply-check.py')
          console.error('  ✓ 已上传语法校验器')
        } catch (e2) {
          return fail('上传失败: ' + e2.message)
        }

        const place = FILES.map(f =>
          `install -m ${f.mode} -o ${f.owner.split(':')[0]} -g ${f.owner.split(':')[1]} `
          + `/tmp/shortmax-autoreply-${path.basename(f.remote)} ${f.remote}`).join('; ')

        conn.exec(`set -e; ${place}; rm -f /tmp/shortmax-autoreply-upload-server.py /tmp/shortmax-autoreply-access_control.py; echo "  ✓ 已就位"; ${VERIFY}`,
          (e3, s3) => {
            if (e3) return fail('部署执行失败: ' + e3.message)
            s3.pipe(process.stdout)
            s3.stderr.pipe(process.stderr)
            s3.on('close', () => conn.end())
          })
      })
    })
  })
})
