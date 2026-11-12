#!/bin/bash
# 只读诊断：反复打 POST，抓到一个 521 就打印完整响应头
# 用法: bash deploy/_catch521.sh [次数] [URL] [body]
N=${1:-40}
URL=${2:-https://dx70.axeb.cn/api/access/login}
BODY=${3:-'{"username":"__nobody__","password":"x"}'}
hit=0
for i in $(seq 1 "$N"); do
  out=$(curl --noproxy '*' -s -D - --max-time 15 -X POST \
    -H "Content-Type: application/json" \
    -d "$BODY" \
    "$URL" 2>&1)
  code=$(printf '%s' "$out" | head -1 | tr -d '\r')
  if printf '%s' "$code" | grep -q " 521"; then
    echo "=== 命中 521（第 $i/$N 次）==="
    printf '%s\n' "$out"
    hit=$((hit+1))
    [ "$hit" -ge 2 ] && break
  else
    printf '第%02d次: %s\n' "$i" "$code"
  fi
done
echo "--- 结束，命中 $hit 次 ---"
