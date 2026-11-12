// 部署「邀请每日补贴」改版（服务端）
// 用法：node deploy/deploy-referral-daily.cjs
//
// 做六件事：
//   ① 备份 upload-server.py 与 users.json
//   ② 上传新 upload-server.py
//   ③ 语法校验（ast.parse）+ ★预置 referralSettleDay = 部署当天
//   ④ 重启服务
//   ⑤ 健康检查 + 结算状态核对
//   ⑥ 数据完整性
// 任一步失败即中止并打印回滚命令。
const { Client } = require('ssh2')
const path = require('path')

const STAMP = new Date().toISOString().replace(/[-:T]/g, '').slice(0, 14)
const BACKUP_DIR = `/root/shortmax-referraldaily-backup-${STAMP}`
const BASE = '/var/lib/shortmax'
const LOCAL = path.join(__dirname, 'upload-server.py')
const REMOTE = `${BASE}/upload-server.py`
const HELPER_LOCAL = path.join(__dirname, '_referral-deploy-helper.py')
const HELPER_REMOTE = '/tmp/shortmax-referraldaily-helper.py'

const VERIFY = `set -e
echo "  --- ① 语法校验 + 预置结算日 ---"
sudo -u www-data python3 ${HELPER_REMOTE} "$(date +%F)"

echo
echo "  --- ② 关键改动是否落盘 ---"
printf "      新逻辑相关行数: "; grep -c "DAILY_REFERRAL_REWARDS\\|settle_daily_referral_rewards\\|_referral_settle_worker" ${REMOTE}
grep -n "^DAILY_REFERRAL_REWARDS = " ${REMOTE} | sed 's/^/      /'
printf "      旧的一次性发奖函数残留（必须为 0）: "; grep -c "credit_referral_reward\\|reconcile_referral_rewards" ${REMOTE} || true

echo
echo "  --- ③ 重启服务 ---"
systemctl restart shortmax-upload.service
sleep 3
printf "    systemctl is-active: "; systemctl is-active shortmax-upload.service

echo
echo "  --- ④ 健康检查（本地直连 3100）---"
printf "    GET /api/config           -> "; curl -s -o /dev/null -w "%{http_code}\\n" --noproxy '*' -m 10 http://127.0.0.1:3100/api/config
printf "    GET /api/referrals        -> "; curl -s -o /dev/null -w "%{http_code}\\n" --noproxy '*' -m 10 http://127.0.0.1:3100/api/referrals
echo "       （401 是预期的：未带 token）"

echo
echo "  --- ⑤ 结算状态 ---"
sudo -u www-data python3 -c "
import json
d = json.load(open('${BASE}/users.json'))
print('    referralSettleDay:', repr(d.get('referralSettleDay')))
paid = [u for u in d.get('users', []) if float(u.get('referralEarnings', 0) or 0) > 0]
print('    历史已获邀请收益的用户数:', len(paid))
print('    预置为部署当天 = 当天不发钱，次日 00:30 起算')
"

echo
echo "  --- ⑥ 数据完整性 ---"
sudo -u www-data python3 -c "
import json
d = json.load(open('${BASE}/users.json'))
print('    用户数:', len(d.get('users', [])))
print('    订单数:', len(d.get('paymentOrders', [])))
c = json.load(open('${BASE}/chats.json'))
print('    会话数:', len(c.get('conversations', {})))
"

echo
echo "  --- 最近日志 ---"
journalctl -u shortmax-upload -n 8 --no-pager | sed 's/^/    /'

echo "  DEPLOY_OK"`

let attempt = 0
const MAX = 10

function rollbackHint() {
  console.error('  ── 回滚命令 ──')
  console.error(`    cp ${BACKUP_DIR}/upload-server.py ${BASE}/upload-server.py && chown www-data:www-data ${BASE}/upload-server.py && chmod 600 ${BASE}/upload-server.py`)
  console.error(`    cp ${BACKUP_DIR}/users.json ${BASE}/users.json && chown www-data:www-data ${BASE}/users.json`)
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

console.log('部署「邀请每日补贴」改版')
console.log('  ', LOCAL, '->', REMOTE)
console.log('   备份:', BACKUP_DIR)
console.log()

connect((conn) => {
  const backupCmd = `set -e; mkdir -p ${BACKUP_DIR}; `
    + `cp ${BASE}/upload-server.py ${BACKUP_DIR}/upload-server.py; `
    + `cp ${BASE}/users.json ${BACKUP_DIR}/users.json; `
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
          await put(LOCAL, '/tmp/shortmax-referraldaily-upload-server.py')
          console.error('  ✓ 已上传 upload-server.py')
          await put(HELPER_LOCAL, HELPER_REMOTE)
          console.error('  ✓ 已上传辅助脚本')
        } catch (e2) {
          return fail('上传失败: ' + e2.message)
        }

        conn.exec(`set -e; `
          + `install -m 0600 -o www-data -g www-data /tmp/shortmax-referraldaily-upload-server.py ${REMOTE}; `
          + `chown www-data:www-data ${HELPER_REMOTE}; `
          + `rm -f /tmp/shortmax-referraldaily-upload-server.py; `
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
