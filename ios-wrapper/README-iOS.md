# iOS 打包交接说明（给 Mac 上的同事）

> 对象：`ios-wrapper/` 目录
> 目标产物：可在 iPhone 上安装运行的 `.ipa`
> 工程已完整生成，**不需要在 Mac 上新建工程**，直接打开即可编译。

---

## 0. 一句话流程

```
把 ios-wrapper 拷到 Mac
      ↓
Xcode 打开 ShortMax.xcodeproj
      ↓
填 Team（你的 Apple 开发者账号）+ Bundle ID
      ↓
连上 iPhone，点 Run
```

---

## 1. 先确认两件事（决定了能不能装）

### 1.1 打包人必须有一个 Apple 开发者账号

| 账号类型 | 能否装到真机 | 限制 |
|---|---|---|
| **免费 Apple ID** | ✅ 能 | **有效期仅 7 天**，最多 3 台设备，必须用 Xcode 连数据线装 |
| **Apple Developer Program（$99/年）** | ✅ 能 | Ad Hoc 可分发 100 台设备，有效期 1 年 |
| **企业账号（$299/年）** | ✅ 能 | 可任意分发，但**签名容易被 Apple 吊销** |

> 免费账号也能跑起来（验证功能够了），但**给别人用必须用 $99 账号**。
> 若团队没人有 $99 账号，先申请，通常 1~2 天审批完。

### 1.2 Bundle ID 必须唯一且未被占用

工程里预设的是 **`com.shortmax.app`**。

- 如果这个 ID 已被别人在 App Store 注册，Xcode 会报错
- 解决：改成你自己的，比如 `com.你的公司.shortmax`
  - 位置：Xcode 里选中 target → **Signing & Capabilities** → **Bundle Identifier**

---

## 2. 打开与配置（约 3 分钟）

1. 把整个 `ios-wrapper` 文件夹拷到 Mac（U 盘 / 网盘 / `scp` 都行）
2. 双击 **`ShortMax.xcodeproj`**（不要双击 `project.pbxproj`）
3. 左侧选中蓝色项目图标 **ShortMax** → 右侧选 **TARGETS → ShortMax**
4. 切到 **Signing & Capabilities** 标签页：
   - ✅ 勾选 **Automatically manage signing**
   - **Team**：下拉选你的开发者账号
     - 如果下拉是空的 → **Xcode → Settings → Accounts → 左下 `+` → Apple ID → 登录**
   - **Bundle Identifier**：若报红就改成唯一的，如 `com.yourname.shortmax`
5. 左上角设备选择器选你的 iPhone（先用数据线连上）
   - 手机上如弹「信任此电脑」→ 点**信任**，并输入锁屏密码

---

## 3. 编译运行

按 **⌘R**。

**首次运行手机会弹：**

> 「不受信任的开发者」
> 设置 → 通用 → VPN与设备管理 → 点你的开发者账号 → **信任**

（这一步每台新设备都要做一次，免费账号 7 天后需重新信任+重装）

---

## 4. 出 `.ipa` 给别人（正式分发）

需要 $99 账号，且已在 Apple Developer 后台注册好 **App ID** 和 **设备 UDID**。

**方式一：Xcode 归档（推荐）**

1. 顶部设备选择器改为 **Any iOS Device (arm64)**
2. 菜单 **Product → Archive**（等编译，可能几分钟）
3. 弹出 Organizer → 点 **Distribute App**
4. 选 **Ad Hoc**（指定 UDID 的设备）或 **Enterprise**（企业账号）
5. 一路 Next → **Export** → 得到 `ShortMax.ipa`

**方式二：命令行（适合自动化）**

```bash
cd ios-wrapper

xcodebuild -project ShortMax.xcodeproj \
  -scheme ShortMax \
  -configuration Release \
  -sdk iphoneos \
  -archivePath build/ShortMax.xcarchive \
  archive

xcodebuild -exportArchive \
  -archivePath build/ShortMax.xcarchive \
  -exportPath build/ipa \
  -exportOptionsPlist ExportOptions.plist
```

`ExportOptions.plist` 参考（Ad Hoc）：

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>method</key>
    <string>ad-hoc</string>
    <key>teamID</key>
    <string>你的10位TeamID</string>
    <key>compileBitcode</key>
    <false/>
    <key>signingStyle</key>
    <string>automatic</string>
</dict>
</plist>
```

> 没有 `ExportOptions.plist` 也行 —— 用方式一的图形界面更省事。

---

## 5. 关于「证书下载」（原问题）

**结论：Apple Developer 后台下载不到能直接用的签名文件。**

| 想要的东西 | 后台能下吗 | 说明 |
|---|---|---|
| `.cer` 证书 | ✅ 能 | 只有公钥，**必须**配上当初生成它的私钥才是 `.p12` |
| `.p12`（证书+私钥） | ❌ **不能** | 私钥只在生成 CSR 的那台 Mac 钥匙串里，Apple 从未持有 |
| Provisioning Profile | ✅ 能 | 依赖上面的证书 |

**所以正确做法分三种：**

- **A. 如果你同事的 Mac 就是当初创建证书的那台**
  → 不用下证书。Xcode 的 `Automatically manage signing` 会自动从钥匙串取用。
  → 需要手动导出时：**钥匙串访问** → 找到 `Apple Development: xxx` →
  右键 → **导出** → 存为 `.p12` → 设一个密码。

- **B. 证书是别人电脑上创建后给你的**
  → 让**那个人**按上面 A 的方式从他机器导出 `.p12` 给你。
  → 你双击 `.p12` 输入密码导入到钥匙串即可。

- **C. 谁都没有私钥了（最干净）**
  → 在 Apple Developer 后台 **Certificates** 页把旧证书 **Revoke** →
  在 Mac 上用 **钥匙串访问 → 证书助理 → 从证书颁发机构请求证书** 生成新 CSR →
  上传后台 → 生成新证书 → 下载 `.cer` 双击导入。
  → 这样私钥就在你同事手上，之后打包畅通无阻。

> **最省事的建议**：直接用 **Xcode 的 `Automatically manage signing`**，
> 它会自动创建/管理证书和描述文件，**完全不用手动碰证书**。
> 上面那套手动流程只在「需要把签名材料交给别人」时才必要。

---

## 6. 工程内容说明

```
ios-wrapper/
├── ShortMax.xcodeproj/project.pbxproj    ← Xcode 工程（已配好）
└── ShortMax/
    ├── AppDelegate.swift                 ← WebView 外壳主逻辑
    ├── Info.plist                        ← ✅ ATS 例外已移除（站点已 HTTPS）
    └── Assets.xcassets/
        ├── AppIcon.appiconset/           ← 13 个尺寸图标（无 alpha，符合 iOS）
        └── LaunchBackground.colorset     ← 启动底色 #0b0e18
```

### AppDelegate.swift 做了什么

与 Android 侧 `MainActivity.java` **行为一一对应**：

| 能力 | 实现 |
|---|---|
| 加载站点 | `WKWebView` → `https://dx70.axeb.cn/#/pages/index/index` |
| http→https 升级 | 本站域名的 http 链接自动升级为 https（`httpsUpgraded()`），避免明文页面导致 Cookie 分家 |
| 收银台外跳 | 主域白名单（`easycheckout.top`/`easycashier.top`/`onepaycheckout.top`/`rain82.cn` 等）+ 路径前缀（`/pay/`、`/Page/Prepare` 等）双重判定 → 交给 Safari |
| 深链处理 | `alipays://`/`weixin://`/`tel:` 交给系统 |
| `window.open` 兜底 | 实现 `WKUIDelegate.createWebViewWith`（H5 的 `openCashier()` 走 `_blank`，不接住会静默失败） |
| 加载失败 | **自动重试 3 次（间隔 1.2s）**，全失败才显示「暂时无法连接服务器 + 重试」按钮 |
| 加载进度 | 顶部金色细条 |

> ⚠️ **为什么白名单要用"主域后缀匹配"而不是精确域名**：
> 支付收银台是「**随机 6 位子域 + 多个主域**」结构
> （实测 `iz8nx.easycheckout.top`、`yh0pn.onepaycheckout.top`、`r888.rain82.cn`）。
> 写精确域名必漏配，且主域清单还在增加。

---

## 7. ✅ HTTPS 已就绪（ATS 例外已移除）

**2026-09-28 更新：本节原为「上线前必须处理 HTTP 明文」，现已完成。**

站点已切换到 `https://dx70.axeb.cn`（Let's Encrypt 证书，**2026-12-28 到期**，
服务器侧 certbot 自动续期 + 续期后自动 reload nginx）。

因此：

| 项 | 处理 |
|---|---|
| `AppDelegate.swift` 的 `appURL` | 已改为 `https://dx70.axeb.cn/` |
| `Info.plist` 的 `NSAppTransportSecurity` | **已整段删除** |
| ATS 策略 | 全部走 iOS 默认严格校验 |

**这意味着 App Store 上架的一个硬性障碍已经清除**（原先的 ATS 例外会以
ITMS-90809 被拒）。

> ⚠️ **新的运维依赖**：现在 App 内没有明文兜底了。
> 若服务器证书**过期**或 https 不可用，WebView 会直接白屏。
> 请确保 `snap.certbot.renew.timer` 正常运行，并定期用
> `certbot certificates` 确认到期日。
> 同时服务器 **80 端口的 `/.well-known/` 目录不能被删除**，
> 否则 certbot 的 webroot 校验失败 → 续期失败
> （项目的 `deploy/publish-static-safe.cjs` 已保证不会误删它）。

---

## 8. 常见报错速查

| 报错 | 原因 | 解决 |
|---|---|---|
| `Signing for "ShortMax" requires a development team` | 没选 Team | Signing & Capabilities → 选 Team |
| `No profiles for 'com.shortmax.app' were found` | Bundle ID 被占用 | 改成唯一的 Bundle ID |
| `Unable to install "ShortMax"` / 手机提示不受信任 | 未信任开发者 | 设置 → 通用 → VPN与设备管理 → 信任 |
| **App 打开一片漆黑/白屏** | ①服务器证书过期/失效 ②网络问题 | 手机 Safari 开 `https://dx70.axeb.cn` 验证；若 Safari 报证书错误，需在服务器续期证书 |
| App 打开显示"无法连接服务器" | 域名不可达 | 手机 Safari 开 `https://dx70.axeb.cn` 验证网络 |
| `Command CodeSign failed` | 钥匙串里证书失效 | 钥匙串访问 → 删掉过期证书 → 重新 `Automatically manage signing` |
| 打开工程提示版本过低 | Xcode 太老 | 需要 **Xcode 14+**（`objectVersion 54`） |

---

## 9. 需要向打包人索取的信息

打包完成后，请对方提供：

- [ ] `.ipa` 文件
- [ ] 使用的 **Bundle ID**（确认和安卓侧 `com.shortmax.app` 是否要保持一致）
- [ ] 签名类型（Development / Ad Hoc / Enterprise）与**有效期**
- [ ] 若走 Ad Hoc：**已注册的设备 UDID 清单**（超出则装不上）

---

## 10. 已知限制（打包也解决不了）

| 限制 | 说明 |
|---|---|
| **上架 App Store 极难** | 这类「WebView 套壳 + 会员返利」模式，加上需要 ICP 备案、App Store 要求境内 App 提供备案号；审核通过率极低 |
| **返利类内容有政策风险** | Apple 审核指南对「观看收益 / 邀请返利」类功能审核严格 |
| 企业签易被吊销 | Apple 会批量封禁滥用企业证书的 App，突发失效会导致所有用户无法打开 |
| 无推送通知 | 需要 APNs 证书 + 服务端接入，当前未做 |
| 无法调用部分原生能力 | 支付只能跳外部浏览器，iOS 内购规则下虚拟商品走外部支付本身就有合规风险 |

> **建议**：iOS 端定位为**内部/小范围测试或已有用户的备用入口**，
> 主渠道仍以 Android APK + PWA 为主。

---

## 9. ★ 1.0.9 变更（2026-09-29）

### 改了什么

| 项 | 1.0.8 | 1.0.9 |
|---|---|---|
| 版本号 | `CFBundleShortVersionString 1.0.8` / `CFBundleVersion 108` | **1.0.9 / 109** |
| Xcode 工程 | `MARKETING_VERSION 1.0.6`（与 plist 不一致） | **已统一为 1.0.9** |
| 加载失败 | 直接显示错误页 | **先同入口自动重试 3 次（间隔 1.2s），全失败才显示错误页** |
| 5xx 处理 | 未处理（`didFinish` 在 5xx 时也会触发，无法区分成败） | **新增 `decidePolicyFor navigationResponse`，主框架 ≥500 触发重试** |

### ★★ 为什么 iOS 端是「重试」而不是像 Android 那样「多入口降级」

Android 侧 `MainActivity.java` 用的是三入口：
```
[0] https://dx70.axeb.cn/        443 + 域名
[1] https://dx70.axeb.cn:8443/   8443 + 域名
[2] http://38.76.188.30/         裸 IP + 明文 http
```

**这套方案在 iOS 上直接不可用**，两个独立原因：

1. **ATS 已整段移除**（App Store 上架前置条件，见 §7）→ **明文 http 会被 ATS 拒绝**。
   入口 [2] 在 iOS 上必然失败。
2. **CDN 接入后，入口 [1] 也废了** —— 2026-09-29 该域名已 CNAME 到腾讯云 EdgeOne
   （`*.eo.dnse2.com`），而 **CDN 只代理 80/443**，非标端口 8443 连不上边缘节点。

剩下的 https 入口只有一个域名，受证书 SAN 限制，**无从降级**。

→ 所以 iOS 侧改为**同入口自动重试**。这正好对症实际观察到的现象：
链路是「**重试几次偶尔能进**」的概率性失败，而不是 100% 拦截。

### 如果将来要做 iOS 多入口降级

必须同时满足：
1. 每个入口都是 **https**（ATS 限制）
2. 证书 SAN 覆盖该入口的域名

最省事的做法：**再加一个域名**（如 `app.axeb.cn`），两个域名都接入 CDN，
`AppDelegate.swift` 里做成 `appURLs: [String]` + 失败降级 —— 与 Android 同构。
**不要**试图用「https + 裸 IP」，证书不匹配会被 WKWebView 直接拒绝。

### 编译与分发

本仓库**不含**可执行的 .app/.ipa —— iOS 必须用 **Mac + Xcode** 编译。
交接流程见 §8（或本文件开头的「快速开始」）。
