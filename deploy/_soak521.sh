#!/bin/bash
# 只读诊断：10 分钟持续采样，每轮 GET+POST+GET，记录每次结果与时间，
# 用于判断 521 是「POST 特有」还是「整条链路抖动」。
# 用法: bash deploy/_soak521.sh [轮数]
N=${1:-120}
GURL="https://dx70.axeb.cn/api/config"
PURL="https://dx70.axeb.cn/api/access/action"
HDR='Authorization: Bearer 0000000000000000000000000000000000000000000000000000000000000000'
gok=0; gbad=0; pok=0; pbad=0
for i in $(seq 1 "$N"); do
  ts=$(date '+%H:%M:%S')
  g1=$(curl --noproxy '*' -s -o /dev/null -w '%{http_code}' --max-time 20 "$GURL" 2>/dev/null)
  p1=$(curl --noproxy '*' -s -o /dev/null -w '%{http_code}' --max-time 20 -X POST \
        -H "Content-Type: application/json" -H "$HDR" -d '{"permission":"app.home"}' "$PURL" 2>/dev/null)
  g2=$(curl --noproxy '*' -s -o /dev/null -w '%{http_code}' --max-time 20 "$GURL" 2>/dev/null)

  [ "$g1" = "200" ] && gok=$((gok+1)) || { gbad=$((gbad+1)); echo "  !! $ts GET1=$g1"; }
  [ "$g2" = "200" ] && gok=$((gok+1)) || { gbad=$((gbad+1)); echo "  !! $ts GET2=$g2"; }
  [ "$p1" = "401" ] && pok=$((pok+1)) || { pbad=$((pbad+1)); echo "  !! $ts POST=$p1"; }

  # 只在异常时打行，正常静默
  if [ "$g1" != "200" ] || [ "$p1" != "401" ] || [ "$g2" != "200" ]; then
    echo "$ts  GET1=$g1  POST=$p1  GET2=$g2"
  fi
  sleep 3
done
echo "==================================================="
tot=$((N*2))
printf 'GET  成功 %3d / 失败 %3d   失败率 %d%%\n' "$gok" "$gbad" $((gbad*100/tot))
printf 'POST 成功 %3d / 失败 %3d   失败率 %d%%\n' "$pok" "$pbad" $((pbad*100/N))
