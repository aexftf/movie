// 只读：查看自动回复配置状态与客服消息统计
// 用法：node deploy/_status-auto-reply.cjs
const { Client } = require('ssh2')
const c = new Client()
c.on('ready', () => c.exec(`sudo -u www-data python3 - <<'PYEOF'
import json, os
B='/var/lib/shortmax'
p=B+'/auto-reply.json'
if not os.path.exists(p):
    print('  auto-reply.json 不存在 -> 功能关闭')
else:
    d=json.load(open(p,encoding='utf-8'))
    print('  总开关 enabled      :', d.get('enabled'))
    w=d.get('welcome') or {}
    print('  欢迎语              :', '开启' if w.get('enabled') is not False else '关闭', '/ 长度', len(w.get('text') or ''))
    o=d.get('offHours') or {}
    print('  非工作时间          :', '开启' if o.get('enabled') else '关闭', '/ 工作时间', o.get('start'), '-', o.get('end'))
    rules=d.get('rules') or []
    print('  关键词规则          :', len(rules), '条')
    for r in rules:
        print('     -', r.get('name') or r.get('id'), '| 启用=', r.get('enabled'), '| 关键词', len(r.get('keywords') or []), '个 | 冷却', r.get('cooldownMinutes'), '分钟 | 回复', len(r.get('reply') or ''), '字')
    f=d.get('fallback') or {}
    print('  兜底回复            :', '开启' if f.get('enabled') else '关闭', '/ 冷却', f.get('cooldownMinutes'), '分钟')
    print('  人工接管            :', d.get('humanTakeoverMinutes'), '分钟')
    import time
    print('  配置最后修改        :', time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(os.path.getmtime(p))))
print()
ch=json.load(open(B+'/chats.json',encoding='utf-8'))
conv=ch.get('conversations',{})
tot=sum(len(v.get('messages',[])) for v in conv.values())
auto=[m for v in conv.values() for m in v.get('messages',[]) if m.get('auto')]
print('  会话', len(conv), '个 / 消息', tot, '条 / 其中自动回复', len(auto), '条')
for m in auto[-5:]:
    print('     -', m.get('createdAt'), '| 规则', m.get('autoRule'), '|', (m.get('text') or '')[:40])
PYEOF`, (e, o) => {
  if (e) { console.error(e.message); process.exit(1) }
  o.pipe(process.stdout); o.stderr.pipe(process.stderr); o.on('close', () => c.end())
})).on('error', e => { console.error(e.message); process.exit(1) })
  .connect({ host: '206.187.222.44', username: 'root', password: 'Aa6991573', readyTimeout: 20000 })
