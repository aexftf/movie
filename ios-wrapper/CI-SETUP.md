# iOS 云端出包配置指南（无需 Mac）

> 目标：在 **Windows 上完成全部配置**，用 **GitHub Actions** 的免费 macOS 机器编译出
> `.ipa`，再通过 **itms-services 网页分发**直接装到 iPhone。
> 全程**不需要 Mac**，也不需要数据线。

---

## 0. 总览

```
┌─ 一次性配置 ────────────────────────────────────────────┐
│                                                          │
│  两条路线选一条（见 §3）：                                │
│                                                          │
│  路线 A ★推荐（约 3 分钟）                                │
│    生成 App Store Connect Team API Key (.p8)              │
│    → base64 → 填 3 个 Secret                              │
│    → CI 里 Xcode 自动建证书 + 描述文件                     │
│                                                          │
│  路线 B（约 40 分钟）                                     │
│    Windows 生成 CSR → Apple 后台建分发证书 → 转 .p12       │
│    → 建 Ad Hoc 描述文件 → base64 → 填 5 个 Secret          │
│                                                          │
│  两条路都要先做：① 注册设备 UDID  ② 建 App ID              │
└──────────────────────────────────────────────────────────┘
                            ↓
┌─ 日常出包（每次 3 分钟，全自动）──────────────────────┐
│  改代码 → git push → Actions 自动编译 → 下载 ipa       │
│         → 上传到服务器 → iPhone 打开网页点安装         │
└────────────────────────────────────────────────────────┘
```

**需要准备的**：
- Apple Developer Program 会员（付费账号）
- GitHub 账号
- Windows 上已装 **Git Bash**（自带 OpenSSL，无需另装）

**本机实测环境**（本文所有命令均在此验证过）：
```
OpenSSL 3.5.7
base64 (GNU coreutils) 8.32   支持 -w0
openssl pkcs12 -export        导出 .p12 成功
```

---

## ⚠️ 0.1 安全须知（先读）

**绝对不要**把下面这些发到聊天窗口、提交进仓库、或写进任何文档：

- Apple ID 的**密码**
- `.p12` / `.p8` / `.key` 私钥文件本身
- `.mobileprovision` 文件本身
- 任何 Secret 的**明文值**

**正确的传递方式**只有一个：**直接填进 GitHub 仓库的 Secrets 里**
（`Settings → Secrets and variables → Actions`）。Secrets 一旦保存就再也读不出来，
CI 里只能用、不能看，这才是设计意图。

**可以放心告诉我 / 贴在聊天里的**（这些不是密钥）：

| 信息 | 用途 | 在哪看 |
|---|---|---|
| **Team ID**（10 位） | 填 `APPLE_TEAM_ID` | developer.apple.com/account → `Membership details` |
| **Bundle ID** | 本项目固定 `com.shortmax.app` | 已在 `project.pbxproj` 里 |
| **iPhone 的 UDID** | 注册设备用 | 见 §1 |
| **Key ID / Issuer ID** | 填 Secret 用 | 见 §3.1（这两个是标识符，不是密钥） |

> 如果你已经把密码或私钥发到过某个聊天窗口，**建议立刻改密码 / 吊销并重新生成密钥**。

---

## 1. 注册设备 UDID

Ad Hoc 分发要求设备 UDID 在 Apple 后台登记。

**获取 iPhone 的 UDID（Windows 上）**：
1. 用数据线连电脑
2. 装 **iTunes**（Apple 官网版，不是 Microsoft Store 版）或 **3uTools（爱思助手）**
3. iTunes：点设备图标 → 摘要页 → 点「序列号」文字会切换成 **UDID** → 右键复制
4. 3uTools：设备信息页直接显示 UDID，可一键复制

**登记到 Apple**：
1. 登录 https://developer.apple.com/account
2. `Certificates, Identifiers & Profiles` → 左侧 `Devices` → `+`
3. Platform 选 `iOS, tvOS, watchOS`，填名称（如 `My iPhone`）和 UDID → Continue → Register

> 个人账号额度 100 台/年，你只有一台，绰绰有余。

---

## 2. 创建 App ID

1. `Identifiers` → `+` → 选 `App IDs` → `App`
2. **Description**：随便填，如 `ShortMax`
3. **Bundle ID**：选 `Explicit`，填 **`com.shortmax.app`**
   ⚠️ 必须和 `project.pbxproj` 里的 `PRODUCT_BUNDLE_IDENTIFIER` **完全一致**
4. Capabilities 全都不用勾（本项目是纯 WebView 壳，无推送/无内购）
5. Register

---

## 3. ★ 签名路线选择（先做这个决定）

两条路都能出包，**绝大多数人选路线 A**：

| | **路线 A：API Key**（推荐） | 路线 B：手工 .p12 |
|---|---|---|
| 一次性配置 | **约 3 分钟** | 约 40 分钟 |
| 需要几个 Secret | **3 个** | 5 个 |
| 要自己生成 .p12 / 描述文件 | ❌ 不用 | ✅ 要 |
| 证书满 1 年到期后 | 不用管，Xcode 自动续 | 要重新走一遍 §5~§7 |
| 原理 | CI 拿 API Key 让 Xcode 自动建证书 + Profile | 你手工建好再塞给 CI |

> 本文档 §4 起的步骤是**路线 B**。走路线 A 的话，做完下面 3.1~3.3 就可以直接跳到 §9 推代码。

### 3.1 路线 A：生成 App Store Connect Team API Key

1. 登录 https://appstoreconnect.apple.com/
2. 左侧 **用户与访问**（Users and Access）→ 顶部 **集成**（Integrations）标签
3. 左栏选 **App Store Connect API**
4. **确认在 `Team Keys` 标签页**（不是 Individual Keys）

   > ⚠️ Apple 官方文档明确：*Individual keys aren't able to use Provisioning endpoints.*
   > 用 Individual Key 一定失败，必须是 **Team Key**。

5. 点 `+` 生成。名称随便填（如 `shortmax-ci`），**Access 角色选 `Admin`**
6. 生成后记下两个值：
   - **Key ID** —— 10 位，如 `2X9ABCD3EF`
   - **Issuer ID** —— 一串 UUID，显示在 `App Store Connect API` 页面顶部
7. 点 `Download API Key` 下载 `.p8` 文件

   > ⚠️ **`.p8` 只能下载一次**，Apple 不留副本。丢了只能删掉重新生成一把。

> 个人开发者账号也能生成 Team Key —— 账号持有人（Account Holder）本身就是 Admin。

### 3.2 路线 A：把 .p8 转成 Base64

```bash
cd ~/Downloads
base64 -w0 AuthKey_XXXXXXXXXX.p8 > p8.b64
wc -c p8.b64          # 确认非空，约 1KB
```

> macOS 上 `base64 -i AuthKey.p8` 会带换行，要手动删掉；本机 Git Bash 的
> `base64 -w0` 实测支持，直接出单行。

### 3.3 路线 A：填 4 个 Secret

| Secret | 内容 |
|---|---|
| `ASC_KEY_P8_BASE64` | `p8.b64` 的全部内容（**一整行**，别带换行） |
| `ASC_KEY_ID` | 上面记的 Key ID（10 位） |
| `ASC_ISSUER_ID` | 上面记的 Issuer ID（UUID） |
| `APPLE_TEAM_ID` | Team ID（10 位） |

**Team ID 在哪**：https://developer.apple.com/account → `Membership details` → **Team ID**。

填完 → 跳到 **§9 推代码** → **§10 跑构建**，触发时签名方式选 **`apikey`**。

> ⚠️ 走路线 A 也**必须先做 §1（注册 UDID）和 §2（建 App ID）**。
> 原因：Xcode 自动建 Profile 需要 App ID 已存在；而 CI 上没有物理设备，
> **UDID 不会被自动登记**，仍要手工加，否则装不上。

---

## 4. 在 Windows 上生成 CSR

Git Bash 里执行（**本机已实测通过**）：

```bash
# 建个工作目录，别放在项目里
mkdir -p ~/ios-signing && cd ~/ios-signing

# 生成私钥 + CSR（一条命令同时产出两个文件）
openssl req -new -newkey rsa:2048 -nodes \
  -keyout shortmax.key \
  -out shortmax.certSigningRequest \
  -subj "/emailAddress=你的邮箱@example.com/CN=ShortMax Distribution/C=CN"
```

产出两个文件：

| 文件 | 用途 | 重要性 |
|---|---|---|
| `shortmax.key` | **私钥** | ★★★ 丢了就作废，**绝不外传、绝不提交仓库** |
| `shortmax.certSigningRequest` | 证书签名请求 | 上传给 Apple |

> `-nodes` 表示私钥不加密。CI 里用起来方便，代价是文件本身无保护 ——
> 所以务必保管好，别放网盘、别进 git。

---

## 5. 创建分发证书

1. Apple 后台 → `Certificates` → `+`
2. 选 **`Apple Distribution`**
   （要装到自己设备上也可以用 `Apple Development`，但 Distribution + Ad Hoc 更通用，能给别人装）
3. 点 `Choose File` → 上传上一步的 **`shortmax.certSigningRequest`**
4. Continue → Download → 得到 **`distribution.cer`**
5. 把 `distribution.cer` 放到 `~/ios-signing/`

---

## 6. 创建 Ad Hoc 描述文件

1. Apple 后台 → `Profiles` → `+`
2. 选 **`Ad Hoc`**（Distribution 分类下）
3. App ID 选刚建的 **`com.shortmax.app`**
4. 选证书 → 勾选刚创建的 **Apple Distribution** 证书
5. 选设备 → 勾选第 1 步登记的 iPhone
6. 填 Profile Name，**建议就叫 `ShortMax AdHoc`**（CI 会自动读取这个名字）
7. Generate → Download → 得到 **`ShortMax_AdHoc.mobileprovision`**
8. 放到 `~/ios-signing/`

---

## 7. 把证书合成 .p12

CI 需要「私钥 + 证书」打包在一起的 `.p12`。继续在 `~/ios-signing/` 里执行：

```bash
cd ~/ios-signing

# ① DER 格式的 .cer 转成 PEM
openssl x509 -inform DER -in distribution.cer -out distribution.pem

# ② 私钥 + 证书 → p12（会要求设置一个密码，记牢它！）
openssl pkcs12 -export \
  -inkey shortmax.key \
  -in distribution.pem \
  -out shortmax.p12 \
  -passout pass:换成你自己的密码

# ③ 验证 p12 内容（应能看到证书和私钥各一条）
openssl pkcs12 -info -in shortmax.p12 -passin pass:换成你自己的密码 -noout
```

---

## 8. 编码成 Base64（GitHub Secret 只能存文本）

```bash
cd ~/ios-signing

# p12 → base64（-w0 表示不换行，本机实测支持）
base64 -w0 shortmax.p12 > CERT_P12_BASE64.txt

# mobileprovision → base64
base64 -w0 ShortMax_AdHoc.mobileprovision > PROVISIONING_PROFILE_BASE64.txt

# 看下大小，确认非空
ls -la *.txt
```

打开这两个 `.txt`，里面的**整行内容**就是后面要填的 Secret 值。

> 复制时注意：这些字符串很长（几千字符），用编辑器全选复制，别漏字符。

---

## 9. 建 GitHub 仓库并填 Secrets

### 9.1 推代码

**推荐做法：把 `ios-wrapper/` 单独建一个仓库**（干净，不含项目其他部分和服务器密码）。

```bash
cd "E:/B/海外短剧app (2)/ios-wrapper"

git init
git add .
git commit -m "ShortMax iOS shell 1.0.9 (CI ready)"

# 在 GitHub 上新建一个 Private 仓库，比如 shortmax-ios，然后：
git remote add origin https://github.com/<你的用户名>/shortmax-ios.git
git branch -M main
git push -u origin main
```

⚠️ **推送前务必确认 `.gitignore` 生效**，签名材料绝不能进仓库：

```bash
git status --short | grep -E "\.p12|\.key|\.cer|mobileprovision" && echo "!!! 有敏感文件，停下来！" || echo "干净，可以推"
```

### 9.2 填 Secrets

仓库 → `Settings` → `Secrets and variables` → `Actions` → `New repository secret`

**只填你选的那条路线需要的：**

**路线 A（推荐）—— 4 个**

| Secret 名称 | 值 | 说明 |
|---|---|---|
| `ASC_KEY_P8_BASE64` | `p8.b64` 全文（**一整行**） | §3.2 产出 |
| `ASC_KEY_ID` | API Key 的 Key ID（10 位） | §3.1 第 6 步 |
| `ASC_ISSUER_ID` | API Key 的 Issuer ID（UUID） | §3.1 第 6 步 |
| `APPLE_TEAM_ID` | 你的 Team ID | 见下方获取方式 |

**路线 B —— 5 个**

| Secret 名称 | 值 | 说明 |
|---|---|---|
| `CERT_P12_BASE64` | `CERT_P12_BASE64.txt` 全文 | §8 产出 |
| `CERT_P12_PASSWORD` | §7 设的 p12 密码 | |
| `PROVISIONING_PROFILE_BASE64` | `PROVISIONING_PROFILE_BASE64.txt` 全文 | §8 产出 |
| `KEYCHAIN_PASSWORD` | 随便设一个强密码 | 只用于 CI 临时钥匙串，用完即弃 |
| `APPLE_TEAM_ID` | 你的 Team ID | 见下方获取方式 |

**Team ID 在哪看**：Apple 开发者后台 → `Membership details` → **Team ID**
（10 位，形如 `A1B2C3D4E5`）

---

## 10. 跑一次构建

1. 仓库 → `Actions` 标签 → 左侧 `Build iOS IPA` → 右侧 `Run workflow`
2. **签名方式下拉框**：选 `apikey`（路线 A）或 `p12`（路线 B）
   —— 对应上一步你填的是哪一组 Secret
3. 等 2-4 分钟
4. 绿勾 = 成功。点进这次运行 → 页面底部 **Artifacts** → 下载 **`ShortMax-ipa`**
5. 解压得到 `ShortMax.ipa`

**构建日志最后会自动打出自检信息**（版本号、签名、内嵌描述文件、已注册设备数），
不用下载 ipa 就能先核对：
```
=== ipa 自检：ShortMax.ipa 1234567 字节 ===
--- 版本 ---
1.0.9
109
--- 内嵌描述文件 ---
名称: ShortMax AdHoc
AppID: A1B2C3D4E5.com.shortmax.app
已注册设备数: 1          ← 这里必须是 ≥1，否则装不上
```

**如果红了**，看 §12 常见报错。

---

## 11. 装到 iPhone（两种方式）

### 方式 A：网页直接安装（推荐，无需数据线）

把 ipa 传到服务器，做一个安装页，iPhone 用 Safari 打开就能装。

**这需要服务器配合**（我们已经有 `dx70.axeb.cn` + 有效 https 证书，
满足 itms-services 的硬性要求）。流程：

1. 把 `ShortMax.ipa` 上传到 `https://dx70.axeb.cn/downloads/`
2. 生成配套的 `manifest.plist`（记录 ipa 的下载地址和 bundle id）
3. iPhone Safari 打开安装页 → 点「安装」→ 系统弹窗确认 → 装到桌面

> 具体脚本待补（可在项目 `deploy/` 下做一个 `deploy-ios-ipa.cjs`，
> 与现有的 `deploy-apk.cjs` 对称）。

### 方式 B：用数据线 + 工具

Windows 上用 **3uTools（爱思助手）** 或 **iMazing**：
1. 连上 iPhone
2. 找到「安装 ipa」/「安装应用」入口
3. 选 `ShortMax.ipa`
4. 装完如果提示「未受信任的开发者」：
   **设置 → 通用 → VPN与设备管理 → 找到你的开发者证书 → 信任**

---

## 12. 常见报错

### 路线 A（apikey）相关

| 报错 | 原因 | 解决 |
|---|---|---|
| `缺少 Secret ASC_KEY_P8_BASE64` | 没填这个 Secret | 按 §3.3 补齐 4 个 Secret |
| `No Accounts with App Store Connect access` | 用的是 **Individual Key**（不是 Team Key），或 Key ID / Issuer ID 填错 | 回 §3.1 重新生成 **Team Keys** 标签下的密钥，角色选 Admin |
| `Authentication credentials are missing or invalid` | `.p8` base64 时带了换行，或 Secret 值被截断 | 重新 `base64 -w0` 生成**单行**内容；确认粘贴时没漏字符 |
| `Unable to authenticate with App Store Connect` | API Key 被吊销，或 Issuer ID 是别的团队的 | 回后台确认密钥还在、Issuer ID 正确 |
| `Cloud signing permission error` / `requires a role with permission` | API Key 角色不是 Admin | 重新生成密钥，Access 选 **Admin** |

### 通用 / 路线 B 相关

| 报错 | 原因 | 解决 |
|---|---|---|
| `No signing certificate "iOS Distribution" found` | ① 路线 B：Secret 里的 p12 是 Development 证书；② 路线 A：API Key 角色权限不够 | 路线 B 确认 p12 是 **Apple Distribution**；路线 A 检查密钥角色是否 Admin |
| `No profiles for 'com.shortmax.app' were found` | Bundle ID 不一致，或 Profile 没选对 App ID | 核对后台 App ID 与 `project.pbxproj` 的 `PRODUCT_BUNDLE_IDENTIFIER` |
| `Provisioning profile doesn't include signing certificate` | 建 Profile 时没勾上那张证书 | 回后台编辑 Profile，重新勾选证书后重新下载 |
| `Provisioning profile doesn't include the currently selected device` | 设备 UDID 没登记，或登记了但没勾进 Profile | 后台 Devices 确认 UDID 在列表里，再回 Profile 重新勾选 |
| `xcodebuild: error: The project does not contain a scheme named "ShortMax"` | shared scheme 没提交 | 确认 `ShortMax.xcodeproj/xcshareddata/xcschemes/ShortMax.xcscheme` 在仓库里 |
| `User interaction is not allowed` | 漏了 `set-key-partition-list` | 用仓库里的 workflow，已包含这一步 |
| 装到手机后闪退 | 通常是 Profile 与证书不匹配 | 重做 §5~§7，确保证书和 Profile 是配套的 |
| 提示「未受信任的开发者」 | 正常现象，Ad Hoc 首次安装都要信任 | 设置 → 通用 → VPN与设备管理 → 信任 |

---

## 13. 日常出包流程（配置完成后）

```bash
# 1. 改完代码
cd "E:/B/海外短剧app (2)/ios-wrapper"

# 2. 改版本号（两个文件都要改，否则不一致）
#    ShortMax/Info.plist          → CFBundleShortVersionString / CFBundleVersion
#    ShortMax.xcodeproj/project.pbxproj → MARKETING_VERSION / CURRENT_PROJECT_VERSION

# 3. 提交推送
git add . && git commit -m "bump to 1.0.10" && git push

# 4. Actions 自动编译（或手动触发），下载 ipa
```

**注意（路线 B）**：手工建的 Ad Hoc 描述文件和证书**有效期 1 年**。
到期前 Apple 会发邮件提醒，届时回到 §5~§8 重新生成并更新 Secrets 即可。

**注意（路线 A）**：证书由 Xcode 自动管理，**到期不用管**。
唯一要留意的是 API Key 本身不会过期（除非手动吊销）。
但 **Ad Hoc 描述文件里的 UDID 上限 100 台/年**，换手机要回后台重新登记。

---

## 14. 与 Android 侧的差异对照

| 项 | Android | iOS |
|---|---|---|
| 产物 | APK | IPA |
| 本机能否出包 | ✅ 能（`build-apk.bat`） | ❌ 不能（需 macOS） |
| 出包方式 | 本地 gradle | GitHub Actions（macOS runner） |
| 签名 | keystore（本机持有） | Apple 证书 + Profile（Apple 后台） |
| 签名有效期 | 长期（指纹不变即可覆盖安装） | 证书/Profile 各 1 年 |
| 分发 | 网页下载 APK | itms-services 网页 / 数据线 |
| 入口降级 | 三入口（含 http） | **只能 https**（ATS 限制），改为自动重试 |
