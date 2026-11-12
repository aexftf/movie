#!/bin/bash
# 只读诊断：同一时间窗内交替打 GET / POST，判断 521 是「POST 特有」还是「链路整体抖动」
# 用法: bash deploy/_catch521c.sh [轮数]
N=${1:-25}
gok=0; gbad=0; pok=0; pbad=0
for i in $(seq 1 "$N"); do
  ts=$(date +%H:%M:%S)

  g=$(curl --noproxy '*' -s -o /dev/null -w '%{http_code}' --max-time 20 \
      "https://dx70.axeb.cn/api/config" 2>/dev/null)

  p=$(curl --noproxy '*' -s -o /dev/null -w '%{http_code}' --max-time 20 -X POST \
      -H "Content-Type: application/json" \
      -H "Authorization: Bearer 0000000000000000000000000000000000000000000000000000000000000000" \
      -d '{"permission":"app.home"}' \
      "https://dx70.axeb.cn/api/access/action" 2>/dev/null)

  [ "$g" = "200" ] && gok=$((gok+1)) || gbad=$((gbad+1))
  [ "$p" = "401" ] && pok=$((pok+1)) || pbad=$((pbad+1))

  printf '%02d %s  GET=%-4s POST=%-4s\n' "$i" "$ts" "$g" "$p"
done
echo "==================================================="
printf 'GET  成功 %2d / 失败 %2d   失败率 %s%%\n' "$gok" "$gbad" $((gbad*100/N))
printf 'POST 成功 %2d / 失败 %2d   失败率 %s%%\n' "$pok" "$pbad" $((pbad*100/N))
