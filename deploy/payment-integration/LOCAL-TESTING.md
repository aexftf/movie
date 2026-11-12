# 本地联调指南（四方支付）

在**你本机**跑通支付全链路，不依赖服务器。
代码路径与线上**完全一致** —— `payment_gateway.py` 是被原样复用的。

---

## 一、启动

### 1) 后端（必须先起）

```bash
cd "E:/B/海外短剧app (2)/deploy/payment-integration"
python local-server.py --port 3180
```

启动后打印：

```
监听      : http://127.0.0.1:3180
支付配置  : payment-config.130.live.json  (enabled=true, channel=bank/9999)
测试账号  : tester / test1234
```

### 2) 前端（浏览器测试）

```bash
cd "E:/B/海外短剧app (2)"
node node_modules/vite/bin/vite.js --config vite.config.local.ts --port 5173
```

打开 **http://127.0.0.1:5173/#/pages/recharge/recharge**

`vite.config.local.ts` 把 `/api` 代理到 `127.0.0.1:3180`，前端代码**一行没改**
（前端本来就用相对路径 `/api/...`）。代理超时设为 120 秒，适配该网关的慢响应。

> 顶部「首页 / 剧场」等页面在本地只有接口、没有真实短剧数据，属正常。
> 测支付走「充值」页即可。

> ⚠️ 用 **Python 3.12** 跑会更稳（3.13 把 `cgi` 模块删了，生产代码里用到）。
> 本地服务本身在 3.13 也能跑，因为没加载 `access_control.py`。


---

## 二、为什么需要 `local-server.py`

`upload-server.py` **无法直接在 Windows 跑**，因为：

1. 硬编码 Linux 路径：`/var/lib/shortmax`、`/data/shortmax-uploads`
2. 导入时就调用 `assert_storage()`，它检查 `/dev/disk/by-uuid/<uuid>` 块设备
3. 导入时就绑定 3100 端口

所以 `local-server.py` 只做了两件"垫片"：

| 垫片 | 作用 |
|---|---|
| 路径重定向 | 把 `/var/lib/shortmax` 指向本地 `local-data/` |
| `assert_storage` 置空 | 笔记本上没有视频数据盘 |

**业务逻辑一行没改**：签名、验签、金额校验、防重放、会员开通全部走真实
`payment_gateway.py`。你在这里测到的行为，就是线上的行为。

---

## 三、接口

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/api/login` | `{"account":"tester","password":"test1234"}` |
| GET | `/api/payments/config` | 返回 `{"enabled":true,"methods":["bank"],...}` |
| POST | `/api/payments/orders` | `{"level":"gold","method":"bank"}` 创建订单 |
| GET | `/api/payments/order?id=SM...` | 查询订单 |
| POST | `/api/payments/notify` | 支付回调（需正确签名，返回纯文本 `SUCCESS`）|

会员价格（**服务端定价，前端传价格无效**）：

| 等级 | 金额 |
|---|---|
| experience 体验 | 30000 分 = 300 元 |
| gold 黄金 | 300000 分 = 3000 元 |
| diamond 钻石 | 600000 分 = 6000 元 |
| honor 荣耀 | 1500000 分 = 15000 元 |

---

## 四、自动化测试脚本

```bash
# 完整流程 + 安全校验（推荐先跑这个）
python test-local.py

# 创建订单并打开收银台
python open-cashier.py          # 默认 gold
python open-cashier.py honor    # 指定等级
```

`test-local.py` 覆盖 9 步：

```
[1] 读取支付配置              [2] 登录
[3] 创建订单（真实网关下单）   [4] 查询订单
[5] 重复下单（复用订单）       [6] 篡改签名回调 → 403
[7] 金额篡改回调 → 拒绝        [8] 正确回调 → 开通会员 + 返回 SUCCESS
[8b] 重放回调（不重复开通）    [8c] 已达等级再下单 → 拒绝
```

实测结果（全绿）：

```
回调返回 SUCCESS : ✅
篡改签名被拒     : ✅
会员已开通       : ✅
```

---

## 五、手工测（浏览器 / Postman）

```bash
# 1. 登录拿 token
curl -X POST http://127.0.0.1:3180/api/login \
  -H "Content-Type: application/json" \
  -d '{"account":"tester","password":"test1234"}'

# 2. 创建订单（把 <TOKEN> 换成上一步的 token）
curl -X POST http://127.0.0.1:3180/api/payments/orders \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <TOKEN>" \
  -d '{"level":"gold","method":"bank"}'
```

返回里的 `payUrl` 就是**真实收银台**，浏览器打开可看到
「支付宝收银台」页面（含扫码/金额）。**真实付款前请确认金额再操作。**

---

## 六、重置测试数据

```bash
rm -f local-data/users.json     # 然后重启 local-server.py 会重新建号
```

---

## 七、已知行为（不是 bug）

1. **下单可能返回 `UNKNOWN`**
   网关偶尔响应超时（实测 5～40 秒）。此时订单**已在平台创建成功**，
   只是我们没及时拿到 `payUrl`。回查一次订单即可拿到收银台链接。
   这是设计好的兜底：超时不会重复扣款，订单可查可补。

2. **收银台链接会过期**
   网关返回的 `expire` 约 30 分钟内有效，过期后打开显示「订单已过期」。
   重新下单即可。

3. **接口偶发连接重置**
   该网关对本机存在间歇性不稳（`WinError 10054` / 超时），重试即可。

4. **控制台若报 `upstream connect failed`**
   本机设了 `HTTP_PROXY`，把请求转给代理了。
   用 `curl --noproxy '*'` 或直接跑 Python 脚本（脚本内已禁用代理）。

---

## 八、这套改动要不要上服务器

`payment_gateway.py` 有两处修复，都是线上需要的：

1. **补 `User-Agent`** —— 不加会被 Cloudflare 拒绝（1010），这是之前"接不通"的真正原因。
2. **超时 20s → 45s 且重试 3 次** —— 网关慢，原来的 20s 太短，会把已创建的订单误判为失败。

部署脚本见 `deploy-130.sh`（含备份与自动回滚），需要服务器 SSH 权限。
