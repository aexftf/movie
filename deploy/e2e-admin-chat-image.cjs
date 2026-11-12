// 端到端测试「后台客服回复图片」
// 用法：node deploy/e2e-admin-chat-image.cjs
//
// 真做一遍：临时建一个 admin 会话 → 真上传一张 PNG → 真发一条回复 →
// 校验磁盘文件与 chats.json → **finally 里全部清理干净**（会话/消息/图片文件）。
// 任何一步失败都会走清理路径，不留痕迹。
const { Client } = require('ssh2')

const BASE = '/var/lib/shortmax'

// 生成一张最小合法 PNG（1x1），走 Python 写盘避免 shell 转义问题
const E2E = String.raw`import base64, json, hashlib, os, secrets, subprocess, sys, time

BASE = '/var/lib/shortmax'
ACCESS = None
for cand in ('access.json', 'access-control.json', 'access_control.json'):
    if os.path.exists(os.path.join(BASE, cand)):
        ACCESS = os.path.join(BASE, cand)
        break
if ACCESS is None:
    import glob
    hits = [p for p in glob.glob(BASE + '/*.json') if 'access' in os.path.basename(p)]
    print('    ✗ 找不到 access 数据文件，候选:', hits)
    sys.exit(1)
print('    access 数据文件:', ACCESS)

acc = json.load(open(ACCESS, encoding='utf-8'))
staff = acc.get('staff', {})
print('    后台账号:', list(staff.keys()))

# 找一个具备 admin.chat.reply 的账号（直接用 root 角色判断）
ROLE_PERMS = {rid: set(r.get('permissions', [])) for rid, r in acc.get('roles', {}).items()}
target = None
for sid, s in staff.items():
    perms = set()
    for rid in s.get('roleIds', []):
        if acc.get('roles', {}).get(rid, {}).get('enabled'):
            perms |= ROLE_PERMS.get(rid, set())
    if 'admin.chat.reply' in perms and s.get('enabled'):
        target = (sid, s.get('username'), sorted(perms))
        break
if not target:
    print('    ✗ 没有账号具备 admin.chat.reply')
    sys.exit(1)
sid, uname, perms = target
print('    使用账号: %s (id=%s)，具备 admin.chat.reply: %s' % (uname, sid, 'admin.chat.reply' in perms))

# ---- 选一个真实会话（有用户存在即可）----
users = json.load(open(BASE + '/users.json', encoding='utf-8')).get('users', [])
chats = json.load(open(BASE + '/chats.json', encoding='utf-8'))
convs = chats.setdefault('conversations', {})
if not convs:
    print('    ✗ 没有任何会话，无法端到端')
    sys.exit(1)
user_id = sorted(convs.keys())[0]
print('    测试会话 userId =', user_id, '(原消息数 %d)' % len(convs[user_id].get('messages', [])))

# ---- ① 临时建一个 admin session ----
TOKEN = 'sm-e2e-' + secrets.token_hex(16)
KEY = hashlib.sha256(TOKEN.encode()).hexdigest()
acc.setdefault('sessions', {})[KEY] = {'id': sid, 'expires': time.time() + 600}
tmp = ACCESS + '.e2e-tmp'
with open(tmp, 'w', encoding='utf-8') as fh:
    json.dump(acc, fh, ensure_ascii=False)
os.replace(tmp, ACCESS)
print('    ✓ 已建立临时 admin 会话（10 分钟有效）')

IMG = None
MSG_ID = None
try:
    # ---- ② 真上传一张 PNG ----
    png = base64.b64decode(
        'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==')
    src = '/tmp/sm-e2e.png'
    open(src, 'wb').write(png)
    before = set(os.listdir('/data/shortmax-uploads/images'))

    out = subprocess.run(['curl', '-s', '-X', 'POST',
                          '-H', 'X-Admin-Token: ' + TOKEN,
                          '-F', 'file=@' + src,
                          'http://127.0.0.1:3100/api/access/admin-chat-image'],
                         capture_output=True, text=True, timeout=30)
    print('    上传响应:', out.stdout.strip())
    info = json.loads(out.stdout)
    if 'url' not in info:
        print('    ✗ 上传失败')
        sys.exit(1)
    url = info['url']
    IMG = url.rsplit('/', 1)[-1]
    print('    ✓ 上传成功 ->', url)

    after = set(os.listdir('/data/shortmax-uploads/images'))
    new_files = after - before
    print('    新增文件:', sorted(new_files))
    full = '/data/shortmax-uploads/images/' + IMG
    print('    文件存在:', os.path.exists(full), '大小:', os.path.getsize(full) if os.path.exists(full) else 0)
    print('    ★ 文件名符合前端 chatImage() 正则 chat-[a-f0-9]{32}\\.(png|jpg):',
          bool(__import__('re').fullmatch(r'chat-[a-f0-9]{32}\.(png|jpg)', IMG)))

    # ---- ③ 真发一条回复 ----
    payload = json.dumps({'userId': user_id, 'text': '[图片]' + url})
    out2 = subprocess.run(['curl', '-s', '-X', 'POST',
                           '-H', 'X-Admin-Token: ' + TOKEN,
                           '-H', 'Content-Type: application/json',
                           '-d', payload,
                           'http://127.0.0.1:3100/api/admin/chat/reply'],
                          capture_output=True, text=True, timeout=30)
    print('    回复响应:', out2.stdout.strip()[:200])
    res = json.loads(out2.stdout)
    MSG_ID = (res.get('message') or {}).get('id')
    print('    ✓ 消息已发送, id =', MSG_ID)

    # ---- ④ 校验落库 ----
    chats2 = json.load(open(BASE + '/chats.json', encoding='utf-8'))
    msgs = chats2['conversations'][user_id]['messages']
    last = msgs[-1]
    print('    落库末条: role=%s text=%s auto=%s' % (last.get('role'), last.get('text'), last.get('auto')))
    print('    ★ 末条就是这条图片消息:', last.get('id') == MSG_ID)
    print('    ★ unread 已归零:', chats2['conversations'][user_id].get('unread'))
finally:
    # ---- ⑤ 清理（无论如何都执行）----
    print('  [清理]')
    acc2 = json.load(open(ACCESS, encoding='utf-8'))
    if KEY in acc2.get('sessions', {}):
        del acc2['sessions'][KEY]
        t2 = ACCESS + '.e2e-tmp'
        with open(t2, 'w', encoding='utf-8') as fh:
            json.dump(acc2, fh, ensure_ascii=False)
        os.replace(t2, ACCESS)
        print('    ✓ 临时 admin 会话已删除')
    if MSG_ID:
        ch = json.load(open(BASE + '/chats.json', encoding='utf-8'))
        arr = ch['conversations'].get(user_id, {}).get('messages', [])
        keep = [m for m in arr if m.get('id') != MSG_ID]
        if len(keep) != len(arr):
            ch['conversations'][user_id]['messages'] = keep
            t3 = BASE + '/chats.json.e2e-tmp'
            with open(t3, 'w', encoding='utf-8') as fh:
                json.dump(ch, fh, ensure_ascii=False)
            os.replace(t3, BASE + '/chats.json')
            print('    ✓ 测试消息已从 chats.json 移除（%d -> %d 条）' % (len(arr), len(keep)))
    if IMG:
        p = '/data/shortmax-uploads/images/' + IMG
        if os.path.exists(p):
            os.remove(p)
            print('    ✓ 测试图片已删除:', IMG)
    if os.path.exists('/tmp/sm-e2e.png'):
        os.remove('/tmp/sm-e2e.png')

    # 终态核对
    ch3 = json.load(open(BASE + '/chats.json', encoding='utf-8'))
    print('    终态：会话 %d 个 / 消息 %d 条 / 测试消息残留 %s' % (
        len(ch3.get('conversations', {})),
        sum(len(c.get('messages', [])) for c in ch3.get('conversations', {}).values()),
        MSG_ID in [m.get('id') for m in ch3.get('conversations', {}).get(user_id, {}).get('messages', [])]))
    acc3 = json.load(open(ACCESS, encoding='utf-8'))
    print('    终态：临时会话残留 %s' % (KEY in acc3.get('sessions', {})))
print('  E2E_DONE')
`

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

console.log('端到端测试「后台客服回复图片」\n')

connect((conn) => {
  conn.sftp((err, sftp) => {
    if (err) { console.error('SFTP 失败: ' + err.message); return process.exitCode = 1 }
    const buf = Buffer.from(E2E, 'utf8')
    const ws = sftp.createWriteStream('/tmp/sm-e2e-adminimg.py')
    ws.on('close', () => {
      conn.exec('sudo -u www-data python3 /tmp/sm-e2e-adminimg.py; RC=$?; rm -f /tmp/sm-e2e-adminimg.py; exit $RC',
        (e2, s) => {
          if (e2) { console.error(e2.message); conn.end(); return process.exitCode = 1 }
          s.pipe(process.stdout); s.stderr.pipe(process.stderr)
          s.on('close', (code) => { console.log('\n  退出码:', code); conn.end(); if (code !== 0) process.exitCode = 1 })
        })
    })
    ws.on('error', (we) => { console.error('上传失败: ' + we.message); process.exitCode = 1 })
    ws.end(buf)
  })
})
