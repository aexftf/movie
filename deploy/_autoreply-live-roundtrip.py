"""线上真实落盘往返测试：验证 www-data 真的能把自动回复配置写进去。

单测覆盖了引擎逻辑，但「写文件」这条路径只有真机上才验证得了
（目录属主/权限、原子替换 os.replace、JSON 往返）。
跑完会把文件恢复到测试前的状态（原本不存在就删掉）。
"""
import ast
import json
import os
import shutil
import sys

SERVER = '/var/lib/shortmax/upload-server.py'
CONFIG = '/var/lib/shortmax/auto-reply.json'

WANTED_FUNCS = {'default_auto_reply', 'load_auto_reply', 'save_auto_reply',
                'validate_auto_reply', '_auto_reply_clock'}
WANTED_CONSTS = {'AUTO_REPLY_LIMITS', 'AUTO_REPLY_FILE'}

tree = ast.parse(open(SERVER, encoding='utf-8').read())
picked = []
for node in tree.body:
    if isinstance(node, ast.Assign):
        for t in node.targets:
            if isinstance(t, ast.Name) and t.id in WANTED_CONSTS:
                picked.append(node)
    elif isinstance(node, ast.FunctionDef) and node.name in WANTED_FUNCS:
        picked.append(node)
ns = {'time': __import__('time'), 'json': json, 'os': os}
exec(compile(ast.Module(body=picked, type_ignores=[]), '<extracted>', 'exec'), ns)

missing = (WANTED_FUNCS | WANTED_CONSTS) - set(ns)
if missing:
    raise SystemExit('抽取失败: %s' % sorted(missing))

default_auto_reply = ns['default_auto_reply']
load_auto_reply = ns['load_auto_reply']
save_auto_reply = ns['save_auto_reply']
validate_auto_reply = ns['validate_auto_reply']

PASS = FAIL = 0
def check(label, got, want):
    global PASS, FAIL
    if got == want:
        PASS += 1
        print('    ✓ %s' % label)
    else:
        FAIL += 1
        print('    ✗ %s\n        期望 %r\n        实际 %r' % (label, want, got))

existed = os.path.exists(CONFIG)
backup = CONFIG + '.roundtrip-bak'
if existed:
    shutil.copy2(CONFIG, backup)

try:
    print('  [1] 测试前状态')
    check('auto-reply.json 不存在（功能默认关闭）', existed, False)
    check('load_auto_reply 降级返回默认配置', load_auto_reply()['enabled'], False)
    check('目录可写', os.access(os.path.dirname(CONFIG), os.W_OK), True)

    print('  [2] 真实写盘')
    payload = {
        'enabled': True,
        'welcome': {'enabled': True, 'text': '落盘往返测试欢迎语'},
        'offHours': {'enabled': True, 'start': '12:00', 'end': '24:00', 'text': '夜间留言'},
        'rules': [{'id': 'R1', 'enabled': True, 'name': '充值', 'match': 'any',
                   'keywords': ['充值', '付款'], 'reply': '充值说明', 'cooldownMinutes': 30}],
        'fallback': {'enabled': True, 'text': '已收到', 'cooldownMinutes': 30},
        'humanTakeoverMinutes': 10,
    }
    clean = validate_auto_reply(payload)
    save_auto_reply(clean)
    check('文件已创建', os.path.exists(CONFIG), True)

    print('  [3] 读回校验')
    back = load_auto_reply()
    check('enabled 往返一致', back['enabled'], True)
    check('欢迎语往返一致', back['welcome']['text'], '落盘往返测试欢迎语')
    check('工作时间 24:00 往返一致（回归）', back['offHours']['end'], '24:00')
    check('规则条数一致', len(back['rules']), 1)
    check('规则关键词一致', back['rules'][0]['keywords'], ['充值', '付款'])
    check('冷却往返一致', back['rules'][0]['cooldownMinutes'], 30.0)
    check('兜底往返一致', back['fallback']['text'], '已收到')
    check('接管分钟数往返一致', back['humanTakeoverMinutes'], 10.0)
    check('整个 dict 完全一致', back, clean)

    print('  [4] 文件属性')
    st = os.stat(CONFIG)
    import pwd
    owner = pwd.getpwuid(st.st_uid).pw_name
    print('        owner=%s mode=%o size=%d' % (owner, st.st_mode & 0o777, st.st_size))
    check('属主是 www-data（服务身份可读写）', owner, 'www-data')
    check('没有残留 .tmp 文件', os.path.exists(CONFIG + '.tmp'), False)

    print('  [5] 损坏文件时的降级')
    with open(CONFIG, 'w', encoding='utf-8') as fh:
        fh.write('{ 这不是合法 JSON')
    check('损坏时降级为「不回复」', load_auto_reply()['enabled'], False)

    print('  [6] 校验器拒绝非法输入')
    for bad, label in (({'offHours': {'start': '25:00', 'end': '08:00'}}, '时间越界'),
                       ({'offHours': {'start': '08:00', 'end': '08:00'}}, '起止相同'),
                       ({'welcome': {'text': 'x' * 501}}, '欢迎语超长'),
                       ({'rules': 'abc'}, 'rules 非列表')):
        try:
            validate_auto_reply(bad)
            check('拒绝「%s」' % label, 'no-error', 'ValueError')
        except ValueError as exc:
            check('拒绝「%s」-> %s' % (label, exc), 'ValueError', 'ValueError')
finally:
    print('  [7] 恢复现场')
    if os.path.exists(backup):
        shutil.move(backup, CONFIG)
        print('        已还原原有 auto-reply.json')
    elif os.path.exists(CONFIG):
        os.remove(CONFIG)
        print('        已删除测试文件 -> 功能回到「关闭」状态')
    print('        auto-reply.json 现在存在? %s' % os.path.exists(CONFIG))

print()
print('  线上落盘测试：通过 %d 项，失败 %d 项' % (PASS, FAIL))
sys.exit(1 if FAIL else 0)
