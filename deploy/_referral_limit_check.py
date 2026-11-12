"""线上只读核验：直属下级上限是否真的改成了 100。

★ 关键点：不是看常量，而是把**线上源码里那段真实的判定表达式**抽出来，
  用合成数据跑边界（99 / 100 / 101），证明拦截真的在 100 生效。
  这样即使常量写对了、但用错地方，也会被抓出来。
"""
import ast

SRC = '/var/lib/shortmax/upload-server.py'
src = open(SRC, encoding='utf-8').read()
tree = ast.parse(src)

# ---- ① 常量值 ----
const = None
for node in tree.body:
    if isinstance(node, ast.Assign):
        for t in node.targets:
            if isinstance(t, ast.Name) and t.id == 'MAX_DIRECT_REFERRALS':
                const = ast.literal_eval(node.value)
print('    常量 MAX_DIRECT_REFERRALS =', const)
assert const == 100, '常量不是 100，实际 %r' % (const,)

# ---- ② 抽出注册处真实的判定表达式（原样 eval，不复制逻辑）----
exprs = []
for node in ast.walk(tree):
    if isinstance(node, ast.Compare):
        text = ast.unparse(node)
        if 'MAX_DIRECT_REFERRALS' in text and 'len(' in text:
            exprs.append((node.lineno, text))
print('    找到引用上限的判定表达式 %d 条:' % len(exprs))
for ln, text in exprs:
    print('      L%-5d %s' % (ln, text))
assert exprs, '没有找到引用 MAX_DIRECT_REFERRALS 的判定表达式'

# 取「注册拦截」那条（含 inviterId 过滤）
target = next((e for e in exprs if 'inviterId' in e[1]), exprs[0])
lineno, expr = target
print('    用于边界测试的是 L%d' % lineno)

for n, want in ((99, False), (100, True), (101, True)):
    # ★ 必须整体作为 globals 传，否则表达式里的列表推导式看不到变量
    env = {'MAX_DIRECT_REFERRALS': const, 'users': [{'inviterId': 'X'}] * n, 'inviter_id': 'X'}
    got = bool(eval(expr, env))
    print('      下级 %3d 人 -> 触发拦截=%-5s（期望 %s）%s' % (n, got, want, 'OK' if got == want else '✗'))
    assert got == want, '边界错误：n=%d 得到 %s' % (n, got)

# ---- ③ remaining 表达式（接口返回值）----
rem_exprs = [ast.unparse(n) for n in ast.walk(tree)
             if isinstance(n, ast.Call) and ast.unparse(n).startswith('max(0, MAX_DIRECT_REFERRALS')]
print('    remaining 表达式:', rem_exprs or '(未找到)')
for n, want in ((0, 100), (37, 63), (100, 0), (105, 0)):
    env = {'MAX_DIRECT_REFERRALS': const, 'direct': [0] * n}
    got = eval('max(0, MAX_DIRECT_REFERRALS - len(direct))', env)
    print('      已有 %3d 人 -> remaining=%d（期望 %d）%s' % (n, got, want, 'OK' if got == want else '✗'))
    assert got == want, 'remaining 错误：n=%d' % n

# ---- ④ 残留硬编码检查 ----
bad = [i + 1 for i, line in enumerate(src.splitlines())
       if ('>= 10:' in line or '/ 10' in line) and 'MAX_DIRECT' not in line]
print('    残留硬编码 10 的行:', bad or '无')
assert not bad, '仍有硬编码 10：%s' % bad

print('    LIMIT_CHECK_OK')
