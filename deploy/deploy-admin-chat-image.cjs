// 部署「后台客服回复图片」
// 用法：node deploy/deploy-admin-chat-image.cjs
//
// 只改一个文件：deploy/access_control.py -> /var/lib/shortmax/access_control.py
// 新增 /api/access/admin-chat-image（权限 admin.chat.reply），
// 与既有 /api/access/chat-image、/api/access/receipt 共用同一段图片处理逻辑。
//
// ★ 本次改的是「共享分支」，所以健康检查里必须回归验证另外两个接口没被搞坏。
const { Client } = require('ssh2')
const fs = require('fs')
const path = require('path')

const STAMP = new Date().toISOString().replace(/[-:T]/g, '').slice(0, 14)
const BACKUP_DIR = `/root/shortmax-adminimg-backup-${STAMP}`
const BASE = '/var/lib/shortmax'
const LOCAL = path.join(__dirname, 'access_control.py')

// 语法校验器复用 deploy/_autoreply-syntax-check.py（ast.parse，避开 __pycache__ 权限坑），
// 它本来就会校验 upload-server.py + access_control.py 两个文件。

const VERIFY = `set -e
echo "  --- 服务端语法校验（ast.parse，避开 __pycache__ 权限坑）---"
sudo -u www-data python3 /tmp/sm-adminimg-check.py

echo "  --- 新分支是否真的落盘 ---"
grep -n "admin-chat-image" ${BASE}/access_control.py | sed 's/^/      /'

echo "  --- nginx 是否覆盖新路径（应为 ^~ /api/access/ 前缀块）---"
nginx -T 2>/dev/null | grep -n "location \\^~ /api/access/" | head -2 | sed 's/^/      /'
nginx -T 2>/dev/null | grep -A2 "location \\^~ /api/access/" | grep -n "client_max_body_size" | head -2 | sed 's/^/      /'

echo "  --- 重启服务 ---"
systemctl restart shortmax-upload.service
sleep 3
printf "    systemctl is-active: "; systemctl is-active shortmax-upload.service

echo "  --- 健康检查（本地直连 3100，全部应为 401）---"
printf "    GET  /api/config                     -> "; curl -s -o /dev/null -w "%{http_code}\\n" --noproxy '*' -m 10 http://127.0.0.1:3100/api/config
echo "       （这个必须是 200）"
echo "    新接口："
printf "      POST /api/access/admin-chat-image   -> "; curl -s -o /dev/null -w "%{http_code}\\n" --noproxy '*' -m 10 -X POST -H 'Content-Type: multipart/form-data' http://127.0.0.1:3100/api/access/admin-chat-image
echo "        期望 401 + body「请重新登录后台」（= 已登记，只是缺 admin token）"
echo "    回归：既有两个上传接口不能被搞坏（都应 401 + body「请登录账号」）："
printf "      POST /api/access/chat-image         -> "; curl -s -o /dev/null -w "%{http_code}\\n" --noproxy '*' -m 10 -X POST -H 'Content-Type: multipart/form-data' http://127.0.0.1:3100/api/access/chat-image
printf "      POST /api/access/receipt            -> "; curl -s -o /dev/null -w "%{http_code}\\n" --noproxy '*' -m 10 -X POST -H 'Content-Type: multipart/form-data' http://127.0.0.1:3100/api/access/receipt
echo "    body 对照（确认三者走的是各自正确的分支）："
printf "      admin-chat-image -> "; curl -s -m 10 -X POST http://127.0.0.1:3100/api/access/admin-chat-image; echo
printf "      chat-image       -> "; curl -s -m 10 -X POST http://127.0.0.1:3100/api/access/chat-image; echo
printf "      receipt          -> "; curl -s -m 10 -X POST http://127.0.0.1:3100/api/access/receipt; echo

echo "  --- 其它后台接口存活 ---"
printf "    GET  /api/admin/auto-reply           -> "; curl -s -o /dev/null -w "%{http_code}\\n" --noproxy '*' -m 10 http://127.0.0.1:3100/api/admin/auto-reply
printf "    POST /api/admin/chat/reply           -> "; curl -s -o /dev/null -w "%{http_code}\\n" --noproxy '*' -m 10 -X POST -H 'Content-Type: application/json' -d '{}' http://127.0.0.1:3100/api/admin/chat/reply

echo "  --- 图片存储目录 ---"
sudo -u www-data python3 -c "
import os
p = '/data/shortmax-uploads/images'
print('    /data 已挂载:', os.path.ismount('/data'))
print('    images 目录存在:', os.path.isdir(p))
if os.path.isdir(p):
    files = os.listdir(p)
    print('    图片文件数:', len(files))
    print('    最近 3 个:', sorted(files)[-3:])
print('    磁盘剩余:')
"
df -h /data | tail -1 | sed 's/^/      /'

echo "  --- 数据完整性 ---"
sudo -u www-data python3 -c "
import json
d=json.load(open('${BASE}/chats.json'))
conv=d.get('conversations',{})
total=sum(len(c.get('messages',[])) for c in conv.values())
img=sum(1 for c in conv.values() for m in c.get('messages',[]) if str(m.get('text','')).startswith('[图片]'))
print('    会话数:', len(conv), ' 消息数:', total, ' 图片消息:', img)
"

echo "  --- 最近日志 ---"
journalctl -u shortmax-upload -n 6 --no-pager | sed 's/^/    /'

rm -f /tmp/sm-adminimg-check.py
echo "  DEPLOY_OK"`

let attempt = 0
const MAX = 10

function fail(msg) {
  console.error('\n  ✗ ' + msg)
  console.error('  ── 回滚命令 ──')
  console.error(`    cp ${BACKUP_DIR}/access_control.py ${BASE}/access_control.py && chmod 644 ${BASE}/access_control.py && systemctl restart shortmax-upload`)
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
  c.on('ready', () => { console.error(`  [${attempt}/${MAX}] SSH 已连接`); done = true; then(c) })
  c.on('error', e => retry(e.message))
  c.on('timeout', () => retry('连接超时'))
  c.connect({ host: '206.187.222.44', username: 'root', password: 'Aa6991573',
              readyTimeout: 20000, keepaliveInterval: 10000 })
}

console.log('部署「后台客服回复图片」')
console.log('  ', LOCAL, '->', `${BASE}/access_control.py`)
console.log('  备份:', BACKUP_DIR)
console.log()

connect((conn) => {
  conn.exec(`set -e; mkdir -p ${BACKUP_DIR}; cp ${BASE}/access_control.py ${BACKUP_DIR}/access_control.py; ls -l ${BACKUP_DIR}`,
    (e, s) => {
      if (e) return fail('备份失败: ' + e.message)
      s.pipe(process.stdout); s.stderr.pipe(process.stderr)
      s.on('close', () => {
        console.error('  ✓ 备份完成')
        conn.sftp(async (err, sftp) => {
          if (err) return fail('SFTP 失败: ' + err.message)
          const put = (lp, rp) => new Promise((res, rej) =>
            sftp.fastPut(lp, rp, { concurrency: 1, chunkSize: 32768 }, e2 => e2 ? rej(e2) : res()))
          try {
            await put(LOCAL, '/tmp/sm-adminimg-access_control.py')
            await put(path.join(__dirname, '_autoreply-syntax-check.py'), '/tmp/sm-adminimg-check.py')
            console.error('  ✓ 已上传 access_control.py 与语法校验器')
          } catch (e2) { return fail('上传失败: ' + e2.message) }

          conn.exec(`set -e; install -m 0644 -o root -g root /tmp/sm-adminimg-access_control.py ${BASE}/access_control.py; `
            + `rm -f /tmp/sm-adminimg-access_control.py; echo "  ✓ 已就位"; ${VERIFY}`,
            (e3, s3) => {
              if (e3) return fail('部署执行失败: ' + e3.message)
              s3.pipe(process.stdout); s3.stderr.pipe(process.stderr)
              s3.on('close', () => conn.end())
            })
        })
      })
    })
})
