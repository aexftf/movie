#!/usr/bin/env python3
"""部署「邀请每日补贴」时的服务器端辅助脚本（以 www-data 身份执行）。

做两件事：
  ① 用 ast.parse 校验 upload-server.py 语法
     （不用 py_compile —— 它会写 __pycache__，而 www-data 对 /var/lib/shortmax 无写权限）
  ② 预置 users.json 的 referralSettleDay = 部署当天
     ★ 这一步是「上线次日起算」的保证：当天视为「已结算」，所以部署当天不会发钱，
       从次日 00:30 起才开始真正发放。

用法：
  sudo -u www-data python3 /tmp/xxx.py [YYYY-MM-DD]
"""
import ast
import json
import os
import sys

BASE = '/var/lib/shortmax'

# ① 语法校验
for name in ('upload-server.py',):
    target = os.path.join(BASE, name)
    ast.parse(open(target, encoding='utf-8').read())
    print('    语法 OK  %s' % target)

# ② 预置结算日
if len(sys.argv) > 1:
    day = sys.argv[1]
    path = os.path.join(BASE, 'users.json')
    with open(path, encoding='utf-8') as source:
        data = json.load(source)
    before = data.get('referralSettleDay')
    data['referralSettleDay'] = day
    temp = path + '.tmp'
    with open(temp, 'w', encoding='utf-8') as target:
        json.dump(data, target, ensure_ascii=False)
    os.replace(temp, path)
    print('    referralSettleDay: %r -> %r（部署当天不发钱，次日 00:30 起算）' % (before, day))
else:
    print('    未传日期参数，跳过 referralSettleDay 预置')
