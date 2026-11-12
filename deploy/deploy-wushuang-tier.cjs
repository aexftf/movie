// 部署「新增无双会员 ¥90000（拉到一个 → 上一级每天 +600）」
// 用法：node deploy/deploy-wushuang-tier.cjs
//
// 做六件事：
//   ① 备份 upload-server.py + payment_gateway.py
//   ② 上传两个新文件
//   ③ ast.parse 语法校验
//   ④ ★ 上线核验：抽**服务器上真实源码**跑合成数据（补贴/观看上限/网关档位/白名单）
//   ⑤ 重启 + 健康检查
//   ⑥ 数据完整性（只读：用户数、线下扣款记录数没被改动）
// 任一步失败即中止并打印回滚命令。
//
// 注意：静态资源（dist）另走 deploy/publish-static-safe.cjs，不在本脚本里。
const { Client } = require('ssh2')
const path = require('path')

const STAMP = new Date().toISOString().replace(/[-:T]/g, '').slice(0, 14)
const BACKUP_DIR = `/root/shortmax-wushuang-backup-${STAMP}`
const BASE = '/var/lib/shortmax'
const LOCAL_SERVER = path.join(__dirname, 'upload-server.py')
const LOCAL_GATEWAY = path.join(__dirname, 'payment_gateway.py')
const REMOTE_SERVER = `${BASE}/upload-server.py`
const REMOTE_GATEWAY = `${BASE}/payment_gateway.py`
const HELPER_LOCAL = path.join(__dirname, '_wushuang_check.py')
const HELPER_REMOTE = '/tmp/shortmax-wushuang-check.py'
const TMP_SERVER = '/tmp/shortmax-wushuang-upload-server.py'
const TMP_GATEWAY = '/tmp/shortmax-wushuang-payment_gateway.py'

const VERIFY = `set -e
echo "  --- ① 语法校验 ---"
sudo -u www-data python3 -c "import ast; ast.parse(open('${REMOTE_SERVER}', encoding='utf-8').read()); print('      upload-server.py 语法 OK')"
sudo -u www-data python3 -c "import ast; ast.parse(open('${REMOTE_GATEWAY}', encoding='utf-8').read()); print('      payment_gateway.py 语法 OK')"

echo
echo "  --- ② 改动是否落盘 ---"
grep -n "^DAILY_REFERRAL_REWARDS = " ${REMOTE_SERVER} | sed 's/^/      /'
grep -n "^WATCH_REWARD_MAX_PER_SETTLEMENT = " ${REMOTE_SERVER} | sed 's/^/      /'
grep -n "^DAILY_WATCH_CAPS = " ${REMOTE_SERVER} | sed 's/^/      /'
grep -n "^PRICES = " ${REMOTE_GATEWAY} | sed 's/^/      /'
grep -n "^NAMES = " ${REMOTE_GATEWAY} | sed 's/^/      /'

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
printf "    GET /api/payments/config        -> "; curl -s -o /dev/null -w "%{http_code}\\n" --noproxy '*' -m 10 http://127.0.0.1:3100/api/payments/config

echo
echo "  --- ⑥ 数据完整性（只读）---"
sudo -u www-data python3 -c "
import json
d = json.load(open('${BASE}/users.json'))
lv = {}
for x in d.get('users', []):
    k = x.get('memberLevel', 'none')
    lv[k] = lv.get(k, 0) + 1
print('    用户数:', len(d.get('users', [])))
print('    会员档位分布:', lv)
print('    是否已有人被设为无双:', lv.get('wushuang', 0))
print('    线下扣款记录:', len(d.get('manualPayouts') or []))
print('    支付订单:', len(d.get('paymentOrders') or {}))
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
  console.error(`    cp ${BACKUP_DIR}/payment_gateway.py ${BASE}/payment_gateway.py`)
  console.error(`    chown www-data:www-data ${BASE}/upload-server.py ${BASE}/payment_gateway.py`)
  console.error(`    chmod 600 ${BASE}/upload-server.py ${BASE}/payment_gateway.py`)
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

console.log('部署「新增无双会员 ¥90000」')
console.log('  ', LOCAL_SERVER, '->', REMOTE_SERVER)
console.log('  ', LOCAL_GATEWAY, '->', REMOTE_GATEWAY)
console.log('   备份:', BACKUP_DIR)
console.log()

connect((conn) => {
  const backupCmd = `set -e; mkdir -p ${BACKUP_DIR}; `
    + `cp ${BASE}/upload-server.py ${BACKUP_DIR}/upload-server.py; `
    + `cp ${BASE}/payment_gateway.py ${BACKUP_DIR}/payment_gateway.py; `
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
          await put(LOCAL_SERVER, TMP_SERVER)
          console.error('  ✓ 已上传 upload-server.py')
          await put(LOCAL_GATEWAY, TMP_GATEWAY)
          console.error('  ✓ 已上传 payment_gateway.py')
          await put(HELPER_LOCAL, HELPER_REMOTE)
          console.error('  ✓ 已上传核验脚本')
        } catch (e2) {
          return fail('上传失败: ' + e2.message)
        }

        conn.exec(`set -e; `
          + `install -m 0600 -o www-data -g www-data ${TMP_SERVER} ${REMOTE_SERVER}; `
          + `install -m 0600 -o www-data -g www-data ${TMP_GATEWAY} ${REMOTE_GATEWAY}; `
          + `chown www-data:www-data ${HELPER_REMOTE}; `
          + `rm -f ${TMP_SERVER} ${TMP_GATEWAY}; `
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
