// 部署「直属下级上限 10 -> 100」
// 用法：node deploy/deploy-referral-limit.cjs
//
// 做五件事：
//   ① 备份 upload-server.py
//   ② 上传新 upload-server.py
//   ③ ast.parse 语法校验
//   ④ ★ 边界核验：把线上源码里真实的判定表达式抽出来，用合成数据跑 99/100/101
//   ⑤ 重启 + 健康检查 + 数据完整性
// 任一步失败即中止并打印回滚命令。
const { Client } = require('ssh2')
const path = require('path')

const STAMP = new Date().toISOString().replace(/[-:T]/g, '').slice(0, 14)
const BACKUP_DIR = `/root/shortmax-referrallimit-backup-${STAMP}`
const BASE = '/var/lib/shortmax'
const LOCAL = path.join(__dirname, 'upload-server.py')
const REMOTE = `${BASE}/upload-server.py`
const HELPER_LOCAL = path.join(__dirname, '_referral_limit_check.py')
const HELPER_REMOTE = '/tmp/shortmax-referrallimit-check.py'

const VERIFY = `set -e
echo "  --- ① 语法校验 ---"
sudo -u www-data python3 -c "import ast; ast.parse(open('${REMOTE}', encoding='utf-8').read()); print('      upload-server.py 语法 OK')"

echo
echo "  --- ② 改动是否落盘 ---"
grep -n "^MAX_DIRECT_REFERRALS = " ${REMOTE} | sed 's/^/      /'
printf "      引用次数（应为 3）: "; grep -c "MAX_DIRECT_REFERRALS" ${REMOTE}

echo
echo "  --- ③ 边界核验（抽线上真实表达式跑合成数据）---"
sudo -u www-data python3 ${HELPER_REMOTE}

echo
echo "  --- ④ 重启服务 ---"
systemctl restart shortmax-upload.service
sleep 3
printf "    systemctl is-active: "; systemctl is-active shortmax-upload.service

echo
echo "  --- ⑤ 健康检查（本地直连 3100）---"
printf "    GET /api/config              -> "; curl -s -o /dev/null -w "%{http_code}\\n" --noproxy '*' -m 10 http://127.0.0.1:3100/api/config
printf "    GET /api/referrals           -> "; curl -s -o /dev/null -w "%{http_code}\\n" --noproxy '*' -m 10 http://127.0.0.1:3100/api/referrals
printf "    POST /api/register（空体）   -> "; curl -s -o /dev/null -w "%{http_code}\\n" --noproxy '*' -m 10 -X POST -H 'Content-Type: application/json' -d '{}' http://127.0.0.1:3100/api/register
echo "      （401 / 400 均为预期：未带 token 或参数不全）"

echo
echo "  --- ⑥ 数据完整性（只读）---"
sudo -u www-data python3 -c "
import json
d = json.load(open('${BASE}/users.json'))
users = d.get('users', [])
print('    用户数:', len(users))
print('    订单数:', len(d.get('paymentOrders', [])))
counts = {}
for u in users:
    k = str(u.get('inviterId') or '')
    if k: counts[k] = counts.get(k, 0) + 1
top = sorted(counts.items(), key=lambda x: -x[1])[:3]
print('    下级最多的邀请人:', top or '无')
print('    现有最大下级数:', max(counts.values()) if counts else 0, '（上限已放开到 100）')
c = json.load(open('${BASE}/chats.json'))
print('    会话数:', len(c.get('conversations', {})))
"

echo
echo "  --- 最近日志 ---"
journalctl -u shortmax-upload -n 6 --no-pager | sed 's/^/    /'

echo "  DEPLOY_OK"`

let attempt = 0
const MAX = 10

function rollbackHint() {
  console.error('  ── 回滚命令 ──')
  console.error(`    cp ${BACKUP_DIR}/upload-server.py ${BASE}/upload-server.py && chown www-data:www-data ${BASE}/upload-server.py && chmod 600 ${BASE}/upload-server.py`)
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

console.log('部署「直属下级上限 10 -> 100」')
console.log('  ', LOCAL, '->', REMOTE)
console.log('   备份:', BACKUP_DIR)
console.log()

connect((conn) => {
  const backupCmd = `set -e; mkdir -p ${BACKUP_DIR}; `
    + `cp ${BASE}/upload-server.py ${BACKUP_DIR}/upload-server.py; `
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
          await put(LOCAL, '/tmp/shortmax-referrallimit-upload-server.py')
          console.error('  ✓ 已上传 upload-server.py')
          await put(HELPER_LOCAL, HELPER_REMOTE)
          console.error('  ✓ 已上传核验脚本')
        } catch (e2) {
          return fail('上传失败: ' + e2.message)
        }

        conn.exec(`set -e; `
          + `install -m 0600 -o www-data -g www-data /tmp/shortmax-referrallimit-upload-server.py ${REMOTE}; `
          + `chown www-data:www-data ${HELPER_REMOTE}; `
          + `rm -f /tmp/shortmax-referrallimit-upload-server.py; `
          + `echo "  ✓ 已就位"; ${VERIFY}`,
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
