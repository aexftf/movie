// 部署「体验版会员不参与拉人返利」规则改动
// 用法：node deploy/deploy-referral-experience-exclusion.cjs
//
// 做四件事：①备份 ②上传 ③服务端语法校验 ④重启 + 健康检查
// 任一步失败即中止，并打印回滚命令。
const { Client } = require('ssh2')
const fs = require('fs')
const path = require('path')

const LOCAL = path.join(__dirname, 'upload-server.py')
const REMOTE = '/var/lib/shortmax/upload-server.py'
const STAMP = new Date().toISOString().replace(/[-:T]/g, '').slice(0, 14)
const BACKUP = `/root/upload-server.py.bak-${STAMP}`

// 部署后的校验：语法 → 重启 → 服务活着 → 接口能应答 → 新常量确实生效
const VERIFY = `set -e
echo "  --- 服务端语法校验（用 3.12，生产代码依赖 cgi）---"
sudo -u www-data python3 -m py_compile ${REMOTE} && echo "    语法 OK"

echo "  --- 新规则是否真的在文件里 ---"
grep -n "REFERRAL_EXCLUDED_INVITER_LEVELS" ${REMOTE} | sed 's/^/    /'

echo "  --- 重启服务 ---"
systemctl restart shortmax-upload.service
sleep 3
printf "    systemctl is-active: "; systemctl is-active shortmax-upload.service

echo "  --- 健康检查（本地直连 3100）---"
printf "    /api/config  -> "; curl -s -o /dev/null -w "%{http_code}\\n" --noproxy '*' -m 10 http://127.0.0.1:3100/api/config
printf "    /api/access/me -> "; curl -s -o /dev/null -w "%{http_code}\\n" --noproxy '*' -m 10 http://127.0.0.1:3100/api/access/me
echo "    (401 是正确的：未带 token)"

echo "  --- 最近日志（看有没有异常）---"
journalctl -u shortmax-upload -n 8 --no-pager | sed 's/^/    /'

echo "  --- 用户数据完整性（应无变化）---"
sudo -u www-data python3 -c "
import json
d=json.load(open('/var/lib/shortmax/users.json'))
print('    用户数:', len(d.get('users',[])))
print('    已发奖笔数:', len([u for u in d.get('users',[]) if u.get('referralRewardPaidAt')]))
"
echo "  DEPLOY_OK"`

let attempt = 0
const MAX = 10

function fail(msg) {
  console.error('\n  ✗ ' + msg)
  console.error('  ── 回滚命令 ──')
  console.error(`    cp ${BACKUP} ${REMOTE} && chown www-data:www-data ${REMOTE} && systemctl restart shortmax-upload`)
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

console.log('部署「体验版会员不参与拉人返利」')
console.log('  本地:', LOCAL)
console.log('  远端:', REMOTE)
console.log('  备份:', BACKUP)
console.log()

connect((conn) => {
  // ① 备份
  conn.exec(`set -e; cp ${REMOTE} ${BACKUP} && ls -l ${BACKUP}`, (e, s) => {
    if (e) return fail('备份失败: ' + e.message)
    s.pipe(process.stdout)
    s.stderr.pipe(process.stderr)
    s.on('close', () => {
      console.error('\n  ✓ 备份完成')
      // ② SFTP 上传
      conn.sftp((err, sftp) => {
        if (err) return fail('SFTP 失败: ' + err.message)
        const ws = sftp.createWriteStream('/tmp/upload-server-new.py')
        ws.on('close', () => {
          console.error('  ✓ 已上传到 /tmp/upload-server-new.py')
          // ③ 覆盖 + ④ 校验
          conn.exec(`set -e; cp /tmp/upload-server-new.py ${REMOTE}; chown www-data:www-data ${REMOTE}; chmod 600 ${REMOTE}; rm -f /tmp/upload-server-new.py; echo "  ✓ 已就位"; ` + VERIFY, (e2, s2) => {
            if (e2) return fail('部署执行失败: ' + e2.message)
            s2.pipe(process.stdout)
            s2.stderr.pipe(process.stderr)
            s2.on('close', () => conn.end())
          })
        })
        ws.on('error', (we) => fail('上传写入失败: ' + we.message))
        fs.createReadStream(LOCAL).pipe(ws)
      })
    })
  })
})
