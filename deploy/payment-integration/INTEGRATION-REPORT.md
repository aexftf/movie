# 四方支付联调报告 — 商户 130（享剧）

日期：2026-09-28
网关：`https://tsapi-ruiying.tsqqai.com`
结论：**全链路已打通，密钥有效，下单/查单/收银台全部通过。**

---

## 一、之前为什么"接不通"

`deploy/PAYMENT-SETUP.md` 原记录把问题归因为
「Cloudflare 拦截，需平台客服放行服务器 IP」。**这个判断是错的。**

真实根因：`payment_gateway.py` 的 `call_gateway()` **没有发送 `User-Agent` 请求头**，
被支付平台的 Cloudflare 边缘按 browser-signature 规则拒绝，返回
`403 / error 1010 browser_signature_banned`。

对照实验（同一 URL、同一时刻，仅改 UA）：

| User-Agent | HTTP | 结果 |
|---|---|---|
| 不发送（旧代码） | 403 | Cloudflare 1010 |
| `Python-urllib/3.13`（urllib 默认） | 403 | Cloudflare 1010 |
| `curl/8.4.0` | 200 | `code=102` 进入业务层 |
| `Mozilla/5.0 ...Chrome/120` | 200 | `code=102` 进入业务层 |
| `ShortMax/1.0`（修复后） | 200 | `code=102` 进入业务层 |

**关键细节**：无 UA 时 Cloudflare 返回的是**纯文本** `error code: 1010`，不是 JSON。
旧的诊断脚本按 `error_code` 字段判断，因此把这件事误读为"不是 1010 拦截"，
导致长期往"平台封 IP / 需要客服白名单"的错误方向排查。

与 IP 白名单、商户密钥、签名算法**均无关**。IP `38.76.188.30` 从未被封。

---

## 二、已做的修复

`deploy/payment_gateway.py` → `call_gateway()`：

```python
# The provider's Cloudflare edge rejects requests without a User-Agent
# (error 1010 browser_signature_banned). Python's urllib default UA is
# blocked as well, so a stable identifier must be set explicitly.
request = Request(url, data=body, method=method,
                  headers={'Content-Type': 'application/json',
                           'Accept': 'application/json',
                           'User-Agent': 'ShortMax/1.0'})
```

回归测试：`python -m unittest discover -s tests -p test_payment_gateway.py -v` → 9 项全部通过。

---

## 三、实测结果（真实请求，非推断）

使用**测试通道 P0000**（金额 1～2000 分，仅供联调，不结算），1 元下单。
该通道不进入生产 `channels`，回调地址指向不存在的 `/api/payments/test-notify`，
**不会开通会员、不会加余额、不会发邀请奖励**。

```
[1/4] 商户账户查询     HTTP 200  code=200  商户=享剧 状态=1 支付网关=1 CNY
[2/4] 发起支付（下单）  HTTP 200  code=200  平台单号=P09281129... 状态=PROCESSING
[3/4] 订单查询         HTTP 200  code=200  状态=PROCESSING 金额=100 一致性=通过
[4/4] 收银台页面       HTTP 200  长度=6952  标题「收银台-对接测试」，页面含「1.00」「享剧」
```

多次重复运行结果一致，全链路 ✅ 打通。

商户信息回读确认：
- `mchName` = 享剧，`loginName` = hengju
- `status` = 1（启用），`paymentStatus` = 1（支付网关启用）
- `transferStatus` = 0（**代付未开通** —— 本项目不做代付，符合预期）
- `defaultCurrency` = CNY

---

## 四、如何配置到线上

密钥**不要**写入代码库、前端或网页目录。放到服务器：

```
/var/lib/shortmax/payment-config.json   （权限 0600）
```

内容参考 `payment-config.130.pending.json`，需补齐 `secret` 并把 `enabled` 按需开启：

```json
{
  "enabled": true,
  "gateway": "https://tsapi-ruiying.tsqqai.com",
  "mchKey": "130",
  "secret": "<商户密钥，向平台客服索取，勿入库>",
  "publicOrigin": "http://38.76.188.30",
  "channels": {"bank": "9999"},
  "methodLabels": {"bank": "转账支付"},
  "callbackIPs": ["95.40.103.220", "43.199.86.186", "95.40.162.78", "95.40.200.47"]
}
```

注意：
- 生产通道是 **9999**「资金转账确认单（100-20000 元）」费率 5.20%，**不是** P0000。
- P0000 只能用于联调，绝不能加入 `channels`。
- `publicOrigin` 必须是支付平台允许的回调地址；回调 = `publicOrigin + /api/payments/notify`。
- 回调 Nginx 白名单见 `deploy/shortmax-payments.nginx.conf`。

---

## 五、联调工具

```bash
# 五层证据链诊断（无需密钥，可脱离服务器运行）
python deploy/payment-integration/probe-live.py

# 端到端联调（密钥通过命令行传入，不落盘）
python deploy/payment-integration/e2e-live.py --secret <商户密钥>
```

两者都会输出 JSON 报告，便于留档与比对。

---

## 六、上线前还需人工确认

1. **真实付款一笔**：用生产通道 9999 走一次真实支付，核对平台单号、实际到账金额、
   APP 会员状态、充值记录、邀请奖励（只发一次）。
2. **回调闭环**：确认平台回调能到达 `/api/payments/notify` 并验签成功。
   本次联调**未验证回调**（测试通道指向的 test-notify 无处理逻辑）。
3. **WebView 跳转**：实测 Android WebView / iOS Web Clip 唤起收银台并返回 APP。
4. 重放同一回调不得重复入账；篡改金额/签名/商户号必须失败。

未完成以上验证前，不要对外宣称真实收款已上线。

---

## 七、已知环境特性

从公网访问该网关存在**间歇性连接超时**（非拦截，重试即成功）。
生产代码已有 20s 超时与订单状态兜底（超时置 `UNKNOWN`，可通过查单补单），
建议保留重试与主动查单机制。
