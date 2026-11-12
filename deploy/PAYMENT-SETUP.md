# 支付接入配置与验收

文档：https://tsmch-ruiying.tsqqai.com/document （2026-09-24 核对）

## 2026-09-28 根因定位：缺 User-Agent 触发 Cloudflare 1010（已修复）

**结论先行：此前记录的 "Cloudflare 拦截 / 需平台客服放行 IP" 判断是错的。**
真正原因是 `payment_gateway.py` 的 `call_gateway()` 没发 `User-Agent` 头，
被支付平台 Cloudflare 边缘按 "browser signature" 规则拒绝（error 1010）。

从公网机器做的对照实验（同一 URL、同一时刻、仅改 UA）：

| User-Agent | HTTP | 结果 |
|---|---|---|
| 不发送（旧代码行为） | 403 | Cloudflare 1010 `browser_signature_banned` |
| `Python-urllib/3.13`（urllib 默认值） | 403 | 同样被拦截 |
| `curl/8.4.0` | 200 | `code=102` 进入业务层 |
| `Mozilla/5.0 ... Chrome/120` | 200 | `code=102` 进入业务层 |
| `ShortMax/1.0`（修复后使用） | 200 | `code=102` 进入业务层 |

要点：
- 拦截与 IP 白名单、商户密钥、签名实现**均无关**。IP `38.76.188.30` 从未被平台封禁。
- 无 UA 时 Cloudflare 返回 **纯文本** `error code: 1010`，不是 JSON，
  所以按 `error_code` 字段判定的旧诊断脚本会把此事误判为 "非 1010"。
- 修复：`call_gateway()` 显式发送 `User-Agent: ShortMax/1.0`，并补 `Accept`。

验证方式（任意机器可跑，无需服务器与密钥）：

```
python deploy/payment-integration/probe-live.py
```

该探针输出 L1 DNS / L2 TLS / L3 业务层 / L3b UA 对照 / L4 签名向量 五层证据并落盘 JSON。

回归：`python -m unittest discover -s tests -p test_payment_gateway.py -v`（9 项通过）。

**已完成**：商户 130 密钥验证通过，下单 / 查单 / 收银台全链路已实测打通
（报告见 `deploy/payment-integration/INTEGRATION-REPORT.md`）。
`enabled=false` 保持，待走完真实付款与回调闭环后再开启。

## 2026-09-28 线上交接补充

- 商户信息回读：`mchName=享剧`、`loginName=hengju`、`status=1`、`paymentStatus=1`、
  `transferStatus=0`（代付未开通，本项目不接代付）、`defaultCurrency=CNY`。
- 使用测试通道 **P0000**（1 元）实测：下单返回 `code=200`、平台单号正常、
  收银台页面可加载（标题「收银台-对接测试」）。多次重复结果一致。
- **回调闭环与真实付款尚未验证**。P0000 回调指向 `/api/payments/test-notify`（无处理逻辑），
  故本次联调不构成回调验收。生产通道 **9999** 的真实付款需人工完成。
- 该网关存在**间歇性连接超时**（重试即成功，非拦截）。生产代码的 20s 超时 +
  订单 `UNKNOWN` 兜底 + 主动查单机制应保留，勿移除。

## 2026-09-24 线上交接（以下诊断结论已被上方 09-28 记录推翻，保留存档）

2026-09-24 已发布支付关闭状态的接口与 H5，尚未启用真实支付。商户 130 登录成功，已确认网关与实际通道；密钥受平台 Google 身份验证保护，账号当时显示未绑定，等待账号持有人用自己手机绑定后读取。未做实际付款验收。

## 2026-09-24 线上交接

### P0000 专用测试通道验证

用户补充测试编码 P0000（金额 1～2000，仅供测试，禁止上分）。已通过 probe-payment-test.cjs 从服务器对正式下单 URL 发送一次 JSON POST，amount=100 分（1 元）、product=P0000。未将该通道加入 APP 或正式 channels；测试号不在 users.json/paymentOrders 中，回调使用没有开通处理逻辑的 /api/payments/test-notify，不会触发会员、本金或邀请奖励。测试是连通性探测，不是回调闭环测试。

请求号 TEST1306db6afa7d7bdb4bd885afe66，返回 Cloudflare 403/1010 browser_signature_banned，Ray ID a402646d9e57e2f5，未取得支付平台订单号或付款链接，未付款。记录保存在服务器 /var/lib/shortmax/payment-test-probes/，权限 0600。正式支付保持关闭。说明拦截也发生在实际 POST 下单入口，而非仅余额/商户查询接口。

### 回调 IP 更正及再次验证

用户确认最后一个回调 IP 为 95.40.200.47；已将线上 Nginx 白名单和 payment-config.json 的 callbackIPs 从 95.40.200.4 替换为该地址，Nginx 配置检查与重载成功。备份位于 `/var/lib/shortmax/callback-ip-backup.misvr1vr`，含私密配置，应保持目录权限 0700。再次从服务器执行带签名的商户信息只读请求，仍被 Cloudflare HTTP 403 / 1010 browser_signature_banned 拦截，Ray ID `a4020ae0787bb430`。支付保持关闭，未创建订单或扣款。更正入站回调 IP 不会解除支付平台对出站 API 请求的拦截。

### 20:51 已配置完整密钥，网关被 Cloudflare 拦截

用户提供完整商户密钥后，通过 SSH 标准输入传到服务器，保存于 `/var/lib/shortmax/payment-config.json`（0600），未写入前端或代码库。enabled=false 保持不变。配置脚本为 configure-payment-merchant.cjs / .py；本地进程临时环境传值，远程不在命令行参数中携带密钥，日志不打印密钥或完整签名 URL。

从服务器调用 HTTPS `/api/v1/merchant/info` 的带签名只读请求，收到 Cloudflare HTTP 403、error_code=1010、error_name=browser_signature_banned，信息为站点所有者按客户端签名拒绝访问。Ray ID：`a401eb49faaeb178`，UTC `2026-09-24T12:51:11Z`。该响应在商户 API 处理之前返回，不能据此判定密钥无效或断言商户 IP 白名单已放行。

需支付平台客服确认将 38.76.188.30 加入商户接口白名单，并为服务器访问 tsapi-ruiying.tsqqai.com 的 API 请求调整 Cloudflare 防护或提供官方服务端网关。未伪装浏览器、绕过防护或反复重试封禁请求；未创建真实订单或扣款。完整密钥已具备，下一步只读认证通过后才可继续下单联调与启用。

### 20:30 后续核实

账号持有人已完成 Google 绑定；使用其当次验证码登录成功，后台显示已验证。查看密钥的二次安全验证也成功（getApiToken 返回 code=0000），但平台返回的 apiToken 本身含星号掩码；页面显示和复制所得均是 23 字符的掩码字符串。未将掩码保存为真实密钥、未重置商户密钥。

再次通过后台添加服务器 IP 38.76.188.30，平台明确返回 code=233：「当前禁止配置IP，请联系客服配置！」。因此白名单未配置成功，需要支付平台客服处理。同时需平台提供完整 API 密钥或说明其获取方式。线上 enabled=false 不变，不能宣称真实支付已接通。

商户会话 merchant-setup 停留在商户信息页的添加白名单窗口。不要再次盲目提交相同 IP 或重复请求验证码；先解决平台限制。

- 实际网关：`https://tsapi-ruiying.tsqqai.com`，来自平台文档 generateParam 的下单/查询配置，不是商户后台域名。
- 商户：130；已开通编码 9999「资金转账确认单（100-20000）」，费率 5.20%，单笔 100～20000 元。APP 对应 bank，显示「转账支付」，没有启用未证实存在的独立微信/支付宝通道。
- 服务器出口 IP 已核实为 `38.76.188.30`。在商户后台提交添加此白名单后页面回到登录页，保存是否成功尚未复核；下次登录须先检查是否已有，勿重复添加。
- 回调 Nginx 白名单已配置：95.40.103.220、43.199.86.186、95.40.162.78、95.40.200.4（另允许服务器本机健康检查）。回调仅接受 POST；仍必须验签、校验实际金额。
- 服务器配置文件 `/var/lib/shortmax/payment-config.json` 已保存非敏感待配置项，权限 600，enabled=false、secret 为空。启用前由持有人完成绑定并读取密钥，服务端保存后再做认证接口和真实支付联调。
- 备份：`/var/lib/shortmax/payment-release.Rv5GJY/backup`。包含程序、Nginx、首页和发布时的 users.json 快照；程序回滚不能直接恢复旧用户账本。
- 首次发布因 Nginx 重载就绪竞态触发了自动程序回滚；补上重载后的就绪重试后，第二次发布成功，服务 active。
- 验证：9 项支付测试通过、H5 构建通过；线上首页与本地构建完全一致；下载页 200；未登录 profile/查单 401；非平台来源回调 403；支付配置返回 enabled=false。浏览器实看荣耀充值页显示 15000 元、每日上限 500 元及未开通提示。
- 未创建真实支付订单，未支付，未扣款；未验证 Google 绑定后的密钥、真实支付回调、手机唤起支付及返回。不要据此宣称真实收款已启用。

## 商户配置

将 payment-config.example.json 填写后保存到服务器 `/var/lib/shortmax/payment-config.json`，权限设为 `600`。不要放入 public、dist、网页目录或版本库。

- mchKey、secret：商户管理 → 商户信息。
- gateway：向支付平台客服获取的 HTTPS 网关根地址，不是文档网址，不含 `/api/v1/payment/init`。
- channels：例如 `{"wechat":"实际通道编码","alipay":"实际通道编码"}`。仅填写已开通通道，不能把示例编码当成真实编码。
- publicOrigin：用户网站外网地址。生产建议使用 HTTPS 域名；须与支付平台允许的回调地址一致。
- enabled：配置完成并准备联调后才设为 true。

回调地址为 `publicOrigin + /api/payments/notify`。将服务器出口 IP 加入支付平台的接口白名单（如该平台要求）。不接代付，不自动提现。

## 部署依赖

发布服务端时必须一起携带 `upload-server.py`、`payment_gateway.py`、`access_control.py`、`storage_guard.py`，保留现有 storage-config.json、权限配置和业务数据。先备份线上程序与 users.json，再验证 Python 语法，重启 shortmax-upload 并检查服务健康。不要仅覆盖 upload-server.py；新文件依赖 payment_gateway.py。此次使用 publish-payment-release.cjs（仅首次关闭态部署使用，存在支付配置时会拒绝覆盖），部署前与线上代码快照比对，只允许预期支付变更。

前端构建 `npm run build:h5` 后增量发布 assets 和 index.html，保留旧哈希资源、下载页、APK、Web Clip 及媒体。未配置支付时前端仍显示联系客服，不会显示模拟成功。Nginx 新增接口使用 deploy/shortmax-payments.nginx.conf。

## 数据与校验

价格由服务器确定：体验 30000 分、黄金 300000 分、钻石 600000 分、荣耀 1500000 分。请求不接受客户端价格。相同用户 30 分钟内复用待确认订单，避免网络重试反复下单。

所有非空参数按 ASCII 字段名排序，以 `k=v&k=v` 拼接后直接追加商户密钥，UTF-8 MD5；sign 本身不参与。回调验签后还需核对商户号、订单号、流水号、订单金额、实际到账金额、支付状态；TEST 不开通会员。主动查单使用 HTTPS，不跟随重定向泄漏签名参数。

注意：文档签名算法页的示例摘要 acb4… 与其参数不符。2026-09-24 用文档公开的虚拟参数调用平台 generatePaymentSign 工具，确认正确摘要为 `14299aaa6bcb2a4e8bcbbf3f764782c9`，与本地实现一致。未使用真实密钥，也未创建支付订单。

支付订单保存在 users.json 的 paymentOrders 字段。订单成功、会员、充值记录和邀请奖励在 USER_LOCK 下通过同一次原子保存落盘。重复回调不会重复开通或发奖励；晚到的订单不会降级会员。会员本金不在本改动中重复加到可提现收益余额。

APP 返回充值页会恢复当前账号的订单并查询；页面显示期间每 12 秒查一次，服务端限频 10 秒。支付回调漏收时可主动查询补单。当前没有离线后台定时对账任务，也没有退款、冲正扣回自动处理；此类账务需人工核对。密钥轮换前应处理未结订单，保留备份。

## 上线前验收

1. 先用平台沙盒配置核对签名、通道、回调可达性和收银台。不能为测试将正式会员售价改成小额。
2. 实际支付一笔经确认的测试订单，核对支付平台订单号、实际金额、APP 会员、充值记录和一次性邀请奖励。
3. 重放同一回调不能重复入账；篡改金额、签名、商户号必须失败。关闭收银台不能开通。
4. 实测 Android WebView、iOS Web Clip 的外部支付跳转及返回；手机实际支付未验证前不能宣称全链路已完成。

本地验证：`python -m unittest discover -s tests -p test_payment_gateway.py -v`，`npm run build:h5`。
