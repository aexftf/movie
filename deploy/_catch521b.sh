#!/bin/bash
# 只读诊断：抓 521 完整响应。用 /api/access/action（就是弹 toast 的那个接口），
# 带无效 token → 正常应回 401，不会触发登录限流。
# 用法: bash deploy/_catch521b.sh [次数] [--http1.1]
N=${1:-30}
VER=${2:-}
URL="https://dx70.axeb.cn/api/access/action"
hit=0; ok=0; other=0
for i in $(seq 1 "$N"); do
  out=$(curl --noproxy '*' $VER -s -D - --max-time 20 -X POST \
    -H "Content-Type: application/json" \
    -H "Authorization: Bearer 0000000000000000000000000000000000000000000000000000000000000000" \
    -d '{"permission":"app.home"}' \
    "$URL" 2>&1)
  code=$(printf '%s' "$out" | head -1 | tr -d '\r')
  if printf '%s' "$code" | grep -q " 521"; then
    hit=$((hit+1))
    echo "=== 命中 521（第 $i/$N 次）完整响应 ==="
    printf '%s\n' "$out"
    echo "=== 命中结束 ==="
    [ "$hit" -ge 1 ] && break
  else
    case "$code" in
      *" 401"*|*" 200"*) ok=$((ok+1));;
      *) other=$((other+1));;
    esac
    printf '第%02d次: %s\n' "$i" "$code"
  fi
done
echo "--- 结束: 正常 $ok / 521 $hit / 其他 $other ---"
