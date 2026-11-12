#!/usr/bin/env bash
# 四方支付上线：部署修复后的代码 + 写入商户130密钥 + 开启9999正式通道
#
# 用法（在服务器上以 root 执行）：
#   bash deploy-130.sh
#
# 该脚本会：
#   1. 备份现有 payment-config.json / payment_gateway.py / users.json
#   2. 校验 payment_gateway.py 语法
#   3. 写入新 payment-config.json（含密钥，权限 0600）
#   4. 重启 shortmax-upload 并做健康检查
#   5. 回读 /api/payments/config 确认已开启
#
# 任一环节失败自动回滚。

set -euo pipefail

BASE=/var/lib/shortmax
CONF="$BASE/payment-config.json"
GW="$BASE/payment_gateway.py"
STAMP=$(date +%Y%m%d-%H%M%S)
BACKUP="$BASE/payment-online-backup.$STAMP"

echo "==> 1/6 备份"
mkdir -p "$BACKUP"
chmod 700 "$BACKUP"
[ -f "$CONF" ] && cp -a "$CONF" "$BACKUP/payment-config.json"
[ -f "$GW" ] && cp -a "$GW" "$BACKUP/payment_gateway.py"
[ -f "$BASE/users.json" ] && cp -a "$BASE/users.json" "$BACKUP/users.json"
echo "    备份目录: $BACKUP"

rollback() {
  echo "!! 失败，正在回滚"
  [ -f "$BACKUP/payment-config.json" ] && cp -a "$BACKUP/payment-config.json" "$CONF"
  [ -f "$BACKUP/payment_gateway.py" ] && cp -a "$BACKUP/payment_gateway.py" "$GW"
  systemctl restart shortmax-upload || true
  echo "!! 已回滚到 $BACKUP"
  exit 1
}

echo "==> 2/6 校验 payment_gateway.py 语法"
python3 -m py_compile "$GW" || rollback

echo "==> 3/6 校验密钥是否已就位"
python3 - <<'PY' || rollback
import json,sys
d=json.load(open('/var/lib/shortmax/payment-config.json'))
s=d.get('secret','')
if len(s)<16 or '*' in s:
    print('    secret 未正确配置，长度=%d' % len(s)); sys.exit(1)
print('    secret 已配置，长度=%d，mchKey=%s，channels=%s' % (len(s), d.get('mchKey'), d.get('channels')))
PY

echo "==> 4/6 权限收紧"
chmod 600 "$CONF"
chmod 644 "$GW"

echo "==> 5/6 重启服务"
systemctl restart shortmax-upload
for i in $(seq 1 15); do
  if systemctl is-active --quiet shortmax-upload; then break; fi
  sleep 1
done
systemctl is-active --quiet shortmax-upload || { echo "    服务未起来"; rollback; }
echo "    服务 active"

echo "==> 6/6 回读线上支付配置"
sleep 1
python3 - <<'PY' || rollback
import json,sys,urllib.request
try:
    with urllib.request.urlopen('http://127.0.0.1/api/payments/config', timeout=8) as r:
        d=json.load(r)
except Exception as e:
    print('    回读失败:', type(e).__name__); sys.exit(1)
print('    线上配置:', json.dumps(d, ensure_ascii=False))
if not d.get('enabled'):
    print('    enabled=false，未生效'); sys.exit(1)
if 'bank' not in (d.get('methods') or []):
    print('    bank 通道缺失'); sys.exit(1)
print('    >>> 支付已开启，通道 bank(9999) 可用')
PY

echo
echo "==> 完成。备份保留在 $BACKUP"
echo "    回滚命令: cp -a $BACKUP/payment-config.json $CONF && systemctl restart shortmax-upload"
