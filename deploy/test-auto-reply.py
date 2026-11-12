#!/usr/bin/env python3
"""客服自动回复引擎回归测试。

不连服务器、不写任何文件。用 AST 从 upload-server.py 里
**抽取真实函数**执行，而不是复制一份逻辑 —— 测的就是线上那份代码。

用法（必须 Python 3.12，生产代码依赖 cgi）：
  C:/Users/Administrator/AppData/Local/Programs/Python/Python312/python.exe \
    deploy/test-auto-reply.py
"""
import ast
import pathlib
import time

SOURCE = pathlib.Path(__file__).with_name('upload-server.py')
WANTED_FUNCS = {'default_auto_reply', '_auto_reply_ts', '_auto_reply_clock', '_auto_reply_is_off_hours',
                '_auto_reply_cooldown', '_auto_reply_pick', 'decide_auto_reply',
                'validate_auto_reply', 'chat_message'}
WANTED_CONSTS = {'AUTO_REPLY_LIMITS'}


def load_real_logic():
    tree = ast.parse(SOURCE.read_text(encoding='utf-8'))
    picked = []
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name) and t.id in WANTED_CONSTS:
                    picked.append(node)
        elif isinstance(node, ast.FunctionDef) and node.name in WANTED_FUNCS:
            picked.append(node)
    ns = {'time': time, 'secrets': __import__('secrets')}
    exec(compile(ast.Module(body=picked, type_ignores=[]), '<extracted>', 'exec'), ns)
    missing = (WANTED_FUNCS | WANTED_CONSTS) - set(ns)
    if missing:
        raise SystemExit('抽取失败，源码结构变了: %s' % sorted(missing))
    return ns


NS = load_real_logic()
default_auto_reply = NS['default_auto_reply']
decide_auto_reply = NS['decide_auto_reply']
validate_auto_reply = NS['validate_auto_reply']
_auto_reply_is_off_hours = NS['_auto_reply_is_off_hours']
chat_message = NS['chat_message']
LIMITS = NS['AUTO_REPLY_LIMITS']

# ---------------------------------------------------------------- 测试脚手架
PASS = FAIL = 0
FAILURES = []


def check(label, got, want):
    global PASS, FAIL
    if got == want:
        PASS += 1
    else:
        FAIL += 1
        FAILURES.append('%s\n      期望: %r\n      实际: %r' % (label, want, got))


def raises(label, fn, exc=ValueError):
    global PASS, FAIL
    try:
        fn()
    except exc:
        PASS += 1
        return
    except Exception as e:
        FAIL += 1
        FAILURES.append('%s\n      期望抛 %s，实际抛 %s: %s' % (label, exc.__name__, type(e).__name__, e))
        return
    FAIL += 1
    FAILURES.append('%s\n      期望抛 %s，实际没有抛' % (label, exc.__name__))


# ---------------------------------------------------------------- 工具函数
NOW = time.mktime((2026, 10, 1, 20, 0, 0, 0, 0, -1))          # 本地 2026-10-01 20:00


def stamp(offset_seconds):
    return time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(NOW + offset_seconds))


def umsg(text, offset=-1):
    return {'role': 'user', 'text': text, 'createdAt': stamp(offset)}


def amsg(text, offset=-1, auto=False, rule=None):
    m = {'role': 'agent', 'text': text, 'createdAt': stamp(offset)}
    if auto:
        m['auto'] = True
        m['autoRule'] = rule
    return m


def cfg(**over):
    base = default_auto_reply()
    base['enabled'] = True
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            base[k] = dict(base[k], **v)
        else:
            base[k] = v
    return base


def rule(rid='R1', keywords=('充值',), reply='充值说明…', match='any', enabled=True, cd=0):
    return {'id': rid, 'enabled': enabled, 'name': rid, 'match': match,
            'keywords': list(keywords), 'reply': reply, 'cooldownMinutes': cd}


# ---------------------------------------------------------------- 1. 总开关
check('1.1 总开关关闭时不回复',
      decide_auto_reply(cfg(enabled=False, rules=[rule()], fallback={'enabled': True, 'text': 'x', 'cooldownMinutes': 0}),
                        [umsg('充值怎么弄')], now=NOW), (None, None))
check('1.2 config 非 dict 时安全返回', decide_auto_reply(None, [umsg('hi')], now=NOW), (None, None))
check('1.3 消息为空时不回复', decide_auto_reply(cfg(rules=[rule()]), [], now=NOW), (None, None))
check('1.4 只有客服消息时不回复', decide_auto_reply(cfg(rules=[rule()]), [amsg('你好')], now=NOW), (None, None))

# ---------------------------------------------------------------- 2. 关键词
check('2.1 any：命中任一关键词', decide_auto_reply(cfg(rules=[rule(keywords=('充值', '付款'))]),
                                              [umsg('请问怎么充值？')], now=NOW), ('充值说明…', 'R1'))
check('2.2 all：全部关键词都在才命中（缺一个 -> 不命中）',
      decide_auto_reply(cfg(rules=[rule(keywords=('充值', '苹果'), match='all')]),
                        [umsg('请问怎么充值？')], now=NOW), (None, None))
check('2.3 all：全部命中', decide_auto_reply(cfg(rules=[rule(keywords=('充值', '苹果'), match='all')]),
                                         [umsg('苹果手机怎么充值')], now=NOW), ('充值说明…', 'R1'))
check('2.4 大小写不敏感', decide_auto_reply(cfg(rules=[rule(keywords=('PAY',))]),
                                        [umsg('how to pay?')], now=NOW), ('充值说明…', 'R1'))
check('2.5 规则顺序：先命中的优先',
      decide_auto_reply(cfg(rules=[rule('R1', ('充值',), '第一条'), rule('R2', ('充值',), '第二条')]),
                        [umsg('充值')], now=NOW), ('第一条', 'R1'))
check('2.6 停用的规则跳过',
      decide_auto_reply(cfg(rules=[rule('R1', ('充值',), '第一条', enabled=False), rule('R2', ('充值',), '第二条')]),
                        [umsg('充值')], now=NOW), ('第二条', 'R2'))
check('2.7 关键词为空的规则跳过', decide_auto_reply(cfg(rules=[rule(keywords=())]),
                                              [umsg('充值')], now=NOW), (None, None))
check('2.8 回复为空的规则跳过', decide_auto_reply(cfg(rules=[rule(reply='')]),
                                             [umsg('充值')], now=NOW), (None, None))
check('2.9 取最后一条用户消息做匹配',
      decide_auto_reply(cfg(rules=[rule(keywords=('充值',))]),
                        [umsg('充值', -60), umsg('我想问别的', -10)], now=NOW), (None, None))
check('2.10 图片消息不参与关键词匹配（避免 URL 误命中）',
      decide_auto_reply(cfg(rules=[rule(keywords=('uploads',))]),
                        [umsg('[图片]/uploads/images/abc.jpg')], now=NOW), (None, None))

# ---------------------------------------------------------------- 3. 兜底
check('3.1 无命中 + 兜底开启 -> 兜底', decide_auto_reply(cfg(fallback={'enabled': True, 'text': '已收到', 'cooldownMinutes': 0}),
                                                  [umsg('随便问问')], now=NOW), ('已收到', 'fallback'))
check('3.2 无命中 + 兜底关闭 -> 不回复', decide_auto_reply(cfg(fallback={'enabled': False, 'text': '已收到', 'cooldownMinutes': 0}),
                                                  [umsg('随便问问')], now=NOW), (None, None))
check('3.3 图片消息可触发兜底', decide_auto_reply(cfg(fallback={'enabled': True, 'text': '已收到', 'cooldownMinutes': 0}),
                                             [umsg('[图片]/uploads/images/abc.jpg')], now=NOW), ('已收到', 'fallback'))

# ---------------------------------------------------------------- 4. 非工作时间
OFF = {'enabled': True, 'start': '12:00', 'end': '24:00', 'text': '客服不在线'}
check('4.1 20:00 在工作时间内 -> 不走 offHours',
      decide_auto_reply(cfg(offHours=OFF, rules=[rule()]), [umsg('充值')], now=NOW), ('充值说明…', 'R1'))
NIGHT = time.mktime((2026, 10, 1, 3, 0, 0, 0, 0, -1))
check('4.2 03:00 在时间外 -> 走 offHours',
      decide_auto_reply(cfg(offHours=OFF, rules=[rule()]), [umsg('充值')], now=NIGHT), ('客服不在线', 'offHours'))
check('4.3 offHours 关闭时不生效',
      decide_auto_reply(cfg(offHours=dict(OFF, enabled=False), rules=[rule()]), [umsg('充值')], now=NIGHT),
      ('充值说明…', 'R1'))
CROSS = {'enabled': True, 'start': '22:00', 'end': '08:00', 'text': '夜间留言'}
# ★ 注意语义：offHours.start/end 描述的是「工作时间」。跨天 22:00–08:00 意味着
#   晚上 22 点到次日早 8 点在线，其余时间才回这条文案。
check('4.4 跨天工作时间 22:00-08:00，23:00 仍在工作时间内 -> 走规则',
      decide_auto_reply(cfg(offHours=CROSS, rules=[rule()]), [umsg('充值')],
                        now=time.mktime((2026, 10, 1, 23, 0, 0, 0, 0, -1))), ('充值说明…', 'R1'))
check('4.5 跨天工作时间 22:00-08:00，02:00 仍在工作时间内 -> 走规则',
      decide_auto_reply(cfg(offHours=CROSS, rules=[rule()]), [umsg('充值')],
                        now=time.mktime((2026, 10, 1, 2, 0, 0, 0, 0, -1))), ('充值说明…', 'R1'))
check('4.6 跨天工作时间 22:00-08:00，12:00 不在工作时间 -> 走 offHours',
      decide_auto_reply(cfg(offHours=CROSS, rules=[rule()]), [umsg('充值')],
                        now=time.mktime((2026, 10, 1, 12, 0, 0, 0, 0, -1))), ('夜间留言', 'offHours'))
check('4.7 时间格式非法 -> 视为工作时间（不误伤）',
      decide_auto_reply(cfg(offHours=dict(OFF, start='abc'), rules=[rule()]), [umsg('充值')], now=NIGHT),
      ('充值说明…', 'R1'))
check('4.8 起止相同 -> 视为工作时间', _auto_reply_is_off_hours({'start': '08:00', 'end': '08:00'}, NIGHT), False)
check('4.9 边界：正好等于结束时间 -> 算工作时间',
      _auto_reply_is_off_hours({'start': '12:00', 'end': '24:00'},
                               time.mktime((2026, 10, 1, 23, 59, 0, 0, 0, -1))), False)
check('4.10 边界：正好等于开始时间 -> 算工作时间',
      _auto_reply_is_off_hours({'start': '12:00', 'end': '24:00'},
                               time.mktime((2026, 10, 1, 12, 0, 0, 0, 0, -1))), False)
# ★ 24:00 是默认值，必须被正确当成「当天结束」而不是「非法」或「全天在线」
check('4.11 24:00 被解析为 1440 分钟', NS['_auto_reply_clock']('24:00'), 1440)
check('4.12 00:00 被解析为 0 分钟', NS['_auto_reply_clock']('00:00'), 0)
check('4.13 24:01 非法', NS['_auto_reply_clock']('24:01'), None)
check('4.14 25:00 非法', NS['_auto_reply_clock']('25:00'), None)
check('4.15 12:60 非法', NS['_auto_reply_clock']('12:60'), None)
check('4.16 空串非法', NS['_auto_reply_clock'](''), None)
check('4.17 None 非法', NS['_auto_reply_clock'](None), None)
check('4.18 01:00 在 12:00-24:00 之外 -> offHours',
      _auto_reply_is_off_hours({'start': '12:00', 'end': '24:00'},
                               time.mktime((2026, 10, 1, 1, 0, 0, 0, 0, -1))), True)

# ---------------------------------------------------------------- 5. 人工接管
TAKEOVER = cfg(rules=[rule()], humanTakeoverMinutes=10)
check('5.1 人工 5 分钟前回过 -> 不自动回复',
      decide_auto_reply(TAKEOVER, [amsg('我来帮您', -300), umsg('充值')], now=NOW), (None, None))
check('5.2 人工 20 分钟前回过 -> 恢复自动回复',
      decide_auto_reply(TAKEOVER, [amsg('我来帮您', -1200), umsg('充值')], now=NOW), ('充值说明…', 'R1'))
check('5.3 自动回复不算人工（不能把自己当成接管）',
      decide_auto_reply(TAKEOVER, [amsg('充值说明…', -60, auto=True, rule='R1'), umsg('充值')], now=NOW),
      ('充值说明…', 'R1'))
check('5.4 自动回复之后有真人工 -> 仍然闭嘴',
      decide_auto_reply(TAKEOVER, [amsg('充值说明…', -200, auto=True, rule='R1'), amsg('人工来了', -100), umsg('充值')],
                        now=NOW), (None, None))
check('5.5 接管分钟数为 0 -> 不启用该保护',
      decide_auto_reply(cfg(rules=[rule()], humanTakeoverMinutes=0),
                        [amsg('我来帮您', -5), umsg('充值')], now=NOW), ('充值说明…', 'R1'))
check('5.6 时间戳损坏的人工消息不阻塞',
      decide_auto_reply(TAKEOVER, [{'role': 'agent', 'text': 'x', 'createdAt': 'bad'}, umsg('充值')], now=NOW),
      ('充值说明…', 'R1'))

# ---------------------------------------------------------------- 6. 冷却
COOL = cfg(rules=[rule('R1', ('充值',), '充值说明…', cd=30)])
check('6.1 同规则 10 分钟前刚回过 -> 冷却中，不回复',
      decide_auto_reply(COOL, [amsg('充值说明…', -600, auto=True, rule='R1'), umsg('充值')], now=NOW), (None, None))
check('6.2 同规则 40 分钟前回过 -> 冷却已过，回复',
      decide_auto_reply(COOL, [amsg('充值说明…', -2400, auto=True, rule='R1'), umsg('充值')], now=NOW),
      ('充值说明…', 'R1'))
check('6.3 不同规则之间互不影响冷却',
      decide_auto_reply(cfg(rules=[rule('R1', ('充值',), 'A', cd=30), rule('R2', ('播放',), 'B', cd=30)]),
                        [amsg('A', -600, auto=True, rule='R1'), umsg('播放不了')], now=NOW), ('B', 'R2'))
check('6.4 冷却 0 表示每次都回',
      decide_auto_reply(cfg(rules=[rule('R1', ('充值',), 'A', cd=0)]),
                        [amsg('A', -10, auto=True, rule='R1'), umsg('充值')], now=NOW), ('A', 'R1'))
check('6.5 兜底冷却独立生效',
      decide_auto_reply(cfg(fallback={'enabled': True, 'text': '已收到', 'cooldownMinutes': 30}),
                        [amsg('已收到', -600, auto=True, rule='fallback'), umsg('随便')], now=NOW), (None, None))
check('6.6 非自动的 agent 消息不影响冷却',
      decide_auto_reply(COOL, [amsg('充值说明…', -600), umsg('充值')], now=NOW), ('充值说明…', 'R1'))
check('6.7 冷却时间戳损坏时视为已过期',
      decide_auto_reply(COOL, [{'role': 'agent', 'text': 'x', 'createdAt': 'bad', 'auto': True, 'autoRule': 'R1'},
                               umsg('充值')], now=NOW), ('充值说明…', 'R1'))

# ---------------------------------------------------------------- 7. 保存校验
base = default_auto_reply()
check('7.1 默认配置是关闭的', base['enabled'], False)
check('7.2 enabled 必须严格为 True 才为真', validate_auto_reply({'enabled': 'yes'})['enabled'], False)
clean = validate_auto_reply({'enabled': True, 'welcome': {'enabled': False, 'text': '  hi  '}})
check('7.3 文案两端去空白', clean['welcome']['text'], 'hi')
check('7.4 welcome.enabled=False 被保留', clean['welcome']['enabled'], False)
raises('7.5 时间格式非法 -> 报错', lambda: validate_auto_reply({'offHours': {'start': '9点', 'end': '18:00'}}))
raises('7.6 起止时间相同 -> 报错', lambda: validate_auto_reply({'offHours': {'start': '08:00', 'end': '08:00'}}))
raises('7.7 时间越界 -> 报错', lambda: validate_auto_reply({'offHours': {'start': '25:00', 'end': '08:00'}}))
raises('7.8 关键词超长 -> 报错',
       lambda: validate_auto_reply({'rules': [rule(keywords=('x' * (LIMITS['keyword_len'] + 1),))]}))
raises('7.9 单条规则关键词超量 -> 报错',
       lambda: validate_auto_reply({'rules': [rule(keywords=tuple('k%d' % i for i in range(LIMITS['keywords_per_rule'] + 1)))]}))
raises('7.10 规则条数超限 -> 报错',
       lambda: validate_auto_reply({'rules': [rule('R%d' % i) for i in range(LIMITS['rules'] + 1)]}))
raises('7.11 回复超长 -> 报错',
       lambda: validate_auto_reply({'rules': [rule(reply='x' * (LIMITS['reply_len'] + 1))]}))
raises('7.12 欢迎语超长 -> 报错',
       lambda: validate_auto_reply({'welcome': {'text': 'x' * (LIMITS['text_len'] + 1)}}))
raises('7.13 兜底文案超长 -> 报错',
       lambda: validate_auto_reply({'fallback': {'text': 'x' * (LIMITS['text_len'] + 1)}}))
raises('7.14 rules 不是列表 -> 报错', lambda: validate_auto_reply({'rules': 'abc'}))
raises('7.15 payload 不是 dict -> 报错', lambda: validate_auto_reply([1, 2]))

d = validate_auto_reply({'rules': [rule(keywords=('充值', '充值', 'CHONGZHI', 'chongzhi'))]})
check('7.16 关键词去重（忽略大小写）', d['rules'][0]['keywords'], ['充值', 'CHONGZHI'])
check('7.17 match 非法值归一化为 any', validate_auto_reply({'rules': [rule(match='xx')]})['rules'][0]['match'], 'any')
check('7.18 match=all 被保留', validate_auto_reply({'rules': [rule(match='all')]})['rules'][0]['match'], 'all')
check('7.19 冷却上限被截断',
      validate_auto_reply({'rules': [rule(cd=999999)]})['rules'][0]['cooldownMinutes'], float(LIMITS['cooldown']))
check('7.20 冷却负数被夹到 0', validate_auto_reply({'rules': [rule(cd=-5)]})['rules'][0]['cooldownMinutes'], 0.0)
check('7.21 冷却非数字被夹到 0', validate_auto_reply({'rules': [rule(cd='abc')]})['rules'][0]['cooldownMinutes'], 0.0)
check('7.22 缺 id 时自动生成', validate_auto_reply({'rules': [dict(rule(), id='')]})['rules'][0]['id'], 'R1')
dup = validate_auto_reply({'rules': [rule('X'), rule('X')]})
check('7.23 重复 id 被拆开', dup['rules'][0]['id'] != dup['rules'][1]['id'], True)
check('7.24 规则名被截断到 40 字', len(validate_auto_reply({'rules': [dict(rule(), name='n' * 100)]})['rules'][0]['name']), 40)
check('7.25 人工接管分钟数被夹到上限',
      validate_auto_reply({'humanTakeoverMinutes': 999999})['humanTakeoverMinutes'], float(LIMITS['cooldown']))
check('7.26 空规则列表可保存', validate_auto_reply({'rules': []})['rules'], [])

# 往返：validate 的输出可以直接喂给 decide_auto_reply
rt = validate_auto_reply({'enabled': True, 'rules': [rule('R1', ('充值',), '充值说明…')]})
check('7.27 validate 输出可被引擎直接消费',
      decide_auto_reply(rt, [umsg('怎么充值')], now=NOW), ('充值说明…', 'R1'))
# ★ 回归：默认配置里的 end='24:00' 曾被校验器拒掉，导致后台「保存」直接报错。
_default_round = validate_auto_reply(default_auto_reply())
check('7.28 内置默认配置必须能通过校验（回归：24:00）', _default_round['offHours']['end'], '24:00')
check('7.29 默认配置的开关状态保持关闭', _default_round['enabled'], False)
raises('7.30 开始时间写成 24:00 -> 报错', lambda: validate_auto_reply({'offHours': {'start': '24:00', 'end': '08:00'}}))
check('7.31 结束时间 24:00 合法', validate_auto_reply({'offHours': {'start': '12:00', 'end': '24:00'}})['offHours']['end'], '24:00')
check('7.32 结束时间 00:00 合法', validate_auto_reply({'offHours': {'start': '12:00', 'end': '00:00'}})['offHours']['end'], '00:00')

# ---------------------------------------------------------------- 8. 消息构造
m = chat_message('agent', '你好', auto=True)
check('8.1 自动回复 role 仍是 agent（不新增角色，保住气泡样式）', m['role'], 'agent')
check('8.2 自动回复带 auto 标记', m.get('auto'), True)
check('8.3 人工消息不带 auto 字段', 'auto' in chat_message('agent', '你好'), False)
check('8.4 用户消息不带 auto 字段', 'auto' in chat_message('user', '你好'), False)
check('8.5 消息包含 id/text/createdAt',
      sorted(k for k in m if k != 'auto'), ['createdAt', 'id', 'role', 'text'])

# ---------------------------------------------------------------- 汇总
print('自动回复引擎回归测试')
print('=' * 46)
if FAILURES:
    for item in FAILURES:
        print('  ✗ ' + item)
    print('-' * 46)
print('通过 %d 项，失败 %d 项' % (PASS, FAIL))
raise SystemExit(1 if FAIL else 0)
