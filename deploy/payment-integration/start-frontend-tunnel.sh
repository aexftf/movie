#!/usr/bin/env bash
# 前端演示隧道：把 5173(vite) 暴露到公网，页面上「打开收银台」可用。
# 必须清掉 HTTP_PROXY 等变量，否则 cpolar 会把自身数据通道塞进本地代理，外部访问 502。
cd /d/cpolar
unset HTTP_PROXY HTTPS_PROXY http_proxy https_proxy ALL_PROXY all_proxy NO_PROXY no_proxy
exec ./cpolar.exe http 5173 \
  -authtoken=YTliZjY0MDctMjgyMS00NzA3LThjZjYtMTA5MzNiYmRmMzY3 \
  -inspect-addr=127.0.0.1:4081 -log=stdout
