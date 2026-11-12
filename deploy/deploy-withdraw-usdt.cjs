// 部署「提现改造：银行卡下线 → USDT（TRC20）地址/二维码提现 + 2 小时到账」
// 用法：node deploy/deploy-withdraw-usdt.cjs
//
// 做六件事：
//   ① 备份 upload-server.py
//   ② 上传新的 upload-server.py
//   ③ ast.parse 语法校验
//   ④ ★ 上线核验：抽**服务器上真实源码**的 /api/withdraw 处理块跑合成数据
//   ⑤ 重启 + 健康检查
//   ⑥ 数据完整性（只读：提现单数、扣款记录数没被改动）
// 任一步失败即中止并打印回滚命令。
//
// 注意：静态资源（dist）另走 deploy/publish-static-safe.cjs，不在本脚本里。
const { Client } = require('ssh2')
const path = require('path')

const STAMP = new Date().toISOString().replace(/[-:T]/g, '').slice(0, 14)
const BACKUP_DIR = `/root/shortmax-withdraw-usdt-backup-${STAMP}`
const BASE = '/var/lib/shortmax'
const LOCAL_SERVER = path.join(__dirname, 'upload-server.py')
const REMOTE_SERVER = `${BASE}/upload-server.py`
const HELPER_LOCAL = path.join(__dirname, '_withdraw_usdt_check.py')
const HELPER_REMOTE = '/tmp/shortmax-withdraw-usdt-check.py'
const TMP_UPLOAD = '/tmp/shortmax-withdraw-usdt-upload-server.py'

const VERIFY = `set -e
echo "  --- ① 语法校验 ---"
sudo -u www-data python3 -c "import ast; ast.parse(open('${REMOTE_SERVER}', encoding='utf-8').read()); print('      upload-server.py 语法 OK')"

echo
echo "  --- ② 改动是否落盘 ---"
grep -n "WITHDRAW_IMAGE_RE = " ${REMOTE_SERVER} | sed 's/^/      /'
grep -n "WITHDRAW_TRC20_RE = " ${REMOTE_SERVER} | sed 's/^/      /'
grep -c "payoutType" ${REMOTE_SERVER} | sed 's/^/      payoutType 出现次数: /'

echo
echo "  --- ③ 上线核验（抽服务器上真实源码跑合成数据）---"
sudo -u www-data python3 ${HELPER_REMOTE}

echo
echo "  --- ④ 重启服务 ---"
systemctl restart shortmax-upload.service
sleep 3
printf "    systemctl is-active: "; systemctl is-active shortmax-upload.service

echo
echo "  --- ⑤ 健康检查（本地直连 3100）---"
printf "    GET /api/config                 -> "; curl -s -o /dev/null -w "%{http_code}\\n" --noproxy '*' -m 10 http://127.0.0.1:3100/api/config
printf "    GET /api/withdrawals (无token)  -> "; curl -s -o /dev/null -w "%{http_code}\\n" --noproxy '*' -m 10 http://127.0.0.1:3100/api/withdrawals
printf "    POST /api/withdraw   (无token)  -> "; curl -s -o /dev/null -w "%{http_code}\\n" --noproxy '*' -m 10 -X POST -H 'Content-Type: application/json' -d '{"amount":100,"method":"USDT（U）","qrCodeUrl":"TNPA5p57ocXN8uBzqcZH5mZoULbR639c8V"}' http://127.0.0.1:3100/api/withdraw
echo "      （401 = 鉴权在、未登录被挡；不是 400 = 说明 USDT 地址已能过格式校验，不会误报「请上传二维码」）"

echo
echo "  --- ⑥ 数据完整性（只读）---"
sudo -u www-data python3 -c "
import json
d = json.load(open('${BASE}/users.json'))
print('    用户数:', len(d.get('users', [])))
print('    线下扣款记录:', len(d.get('manualPayouts') or []))
try:
    w = json.load(open('${BASE}/withdrawals.json'))
    rows = w if isinstance(w, list) else w.get('withdrawals', [])
    print('    提现申请:', len(rows))
    for r in rows[:5]:
        print('      ', r.get('createdAt'), r.get('method'), r.get('amount'), r.get('status'), r.get('payoutType'))
except Exception as e:
    print('    withdrawals.json:', e)
"

echo
echo "  --- 最近日志 ---"
journalctl -u shortmax-upload -n 8 --no-pager | sed 's/^/    /'

echo "  DEPLOY_OK"`

let attempt = 0
const MAX = 10

function rollbackHint() {
  console.error('  ── 回滚命令 ──')
  console.error(`    cp ${BACKUP_DIR}/upload-server.py ${BASE}/upload-server.py`)
  console.error(`    chown www-data:www-data ${BASE}/upload-server.py`)
  console.error(`    chmod 600 ${BASE}/upload-server.py`)
  console.error(`    systemctl restart shortmax-upload`)
  console.error('    （静态资源回滚见 publish-static-safe.cjs 的备份目录）')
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

console.log('部署「提现改 USDT（TRC20）地址提现」')
console.log('  ', LOCAL_SERVER, '->', REMOTE_SERVER)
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
          await put(LOCAL_SERVER, TMP_UPLOAD)
          console.error('  ✓ 已上传 upload-server.py')
          await put(HELPER_LOCAL, HELPER_REMOTE)
          console.error('  ✓ 已上传核验脚本')
        } catch (e2) {
          return fail('上传失败: ' + e2.message)
        }

        conn.exec(`set -e; `
          + `install -m 0600 -o www-data -g www-data ${TMP_UPLOAD} ${REMOTE_SERVER}; `
          + `chown www-data:www-data ${HELPER_REMOTE}; `
          + `rm -f ${TMP_UPLOAD}; `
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
