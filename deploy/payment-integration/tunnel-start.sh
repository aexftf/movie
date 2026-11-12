#!/usr/bin/env bash
# 本地支付联调：一键启动隧道 + 后端 + 前端
#
# 背景：本机出网只能走 HTTP 代理(127.0.0.1:61407)，裸 TCP 隧道工具
# (localtunnel/bore)走不通；cpolar 走 HTTPS/WSS 长连接因此可用。
# 四方网关的回调(notifyUrl)必须公网可达，否则付款后无法自动开通会员。
#
# 用法：
#   ./tunnel-start.sh           # 启动两条隧道（后端3180 + 前端5173）
#   ./tunnel-start.sh config    # 只打印当前隧道地址与应填配置
#
# 注意：cpolar 免费版域名每次启动可能变化，变了必须同步更新
#       payment-config.130.live.json 的 publicOrigin。

set -u

CPOLAR="D:/cpolar/cpolar.exe"
TOKEN="YTliZjY0MDctMjgyMS00NzA3LThjZjYtMTA5MzNiYmRmMzY3"
HERE="$(cd "$(dirname "$0")" && pwd)"
CFG="$HERE/payment-config.130.live.json"

if [ "${1:-}" = "config" ]; then
  echo "当前支付配置："
  grep -o '"publicOrigin"[^,]*' "$CFG"
  grep -o '"gateway"[^,]*' "$CFG"
  echo
  echo "回调地址 = <publicOrigin>/api/payments/notify"
  exit 0
fi

echo "=============================================================="
echo " cpolar 隧道启动（后端 3180 / 前端 5173）"
echo "=============================================================="

# 后端隧道（承载 /api/payments/notify 回调）
echo
echo "[1/2] 启动后端隧道 -> 3180 ..."
"$CPOLAR" http 3180 -authtoken="$TOKEN" -inspect-addr=127.0.0.1:4050 \
  -log=stdout -log-level=INFO > /tmp/cpolar-backend.log 2>&1 &
BPID=$!
sleep 15
BACKEND_URL=$(grep -o 'Tunnel established at https://[^ ]*' /tmp/cpolar-backend.log | tail -1 | sed 's/.*at //')
echo "      $BACKEND_URL"

# 前端隧道（承载页面 + 经 vite 代理转发 /api）
echo
echo "[2/2] 启动前端隧道 -> 5173 ..."
"$CPOLAR" http 5173 -authtoken="$TOKEN" -inspect-addr=127.0.0.1:4051 \
  -log=stdout -log-level=INFO > /tmp/cpolar-frontend.log 2>&1 &
FPID=$!
sleep 15
FRONTEND_URL=$(grep -o 'Tunnel established at https://[^ ]*' /tmp/cpolar-frontend.log | tail -1 | sed 's/.*at //')
echo "      $FRONTEND_URL"

echo
echo "=============================================================="
echo " 隧道地址"
echo "=============================================================="
echo "  后端(回调) : $BACKEND_URL"
echo "  前端(页面) : $FRONTEND_URL"
echo
echo " ⚠️  请确认 $CFG 的 publicOrigin 为："
echo "     $FRONTEND_URL"
echo "     改完后需重启 local-server.py 才生效。"
echo
echo " 访问页面：$FRONTEND_URL/#/pages/account/account"
echo " 后端 PID : $BPID   前端隧道 PID : $FPID"
echo "=============================================================="
