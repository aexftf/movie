//
//  AppDelegate.swift
//  剧享 ShortMax — iOS WebView 外壳
//
//  设计目标与 Android 侧 MainActivity.java 一一对应，保持两端行为一致：
//    1. 全屏加载 Web 站，不显示地址栏/工具栏（等价 Android 的无 ActionBar WebView）
//    2. 收银台（第三方支付页）交给系统 Safari 打开，而不是留在 App 内
//       —— 理由同 Android：收银台页面本身没有「返回 App」入口，
//          留在 WebView 里会整页覆盖 App，用户只能杀进程，极像卡死。
//    3. 非 http(s) 的深链（alipays://、weixin://、tel:）交给系统处理。
//    4. 主域白名单 + 路径前缀双重收敛（避免子域随机导致漏配）。
//
//  工程配置说明见同目录 README-iOS.md。
//

import UIKit
import WebKit

@main
class AppDelegate: UIResponder, UIApplicationDelegate {

    var window: UIWindow?

    func application(
        _ application: UIApplication,
        didFinishLaunchingWithOptions launchOptions: [UIApplication.LaunchOptionsKey: Any]? = nil
    ) -> Bool {
        let window = UIWindow(frame: UIScreen.main.bounds)
        window.rootViewController = WebShellViewController()
        window.makeKeyAndVisible()
        self.window = window
        return true
    }
}

/// WebView 外壳主控制器。
/// 不继承 UINavigationController —— 站内路由由 H5 的 hash router 自己管，
/// 原生层只负责「一个全屏 WebView + 外跳策略」。
final class WebShellViewController: UIViewController, WKNavigationDelegate, WKUIDelegate {

    // MARK: - 站点地址
    //
    // 与 Android 侧 APP_URL 保持一致，统一用域名（而非裸 IP），
    // 这样换服务器 / 上 CDN 时无需重新出包。
    //
    // ✅ 2026-09-28 起已是 **HTTPS**（服务器已签发 Let's Encrypt 证书）。
    //    因此 Info.plist 里**不再需要** NSAllowsArbitraryLoads，
    //    ATS 已可全部走默认严格策略 —— 这是 App Store 上架的前置条件。
    //    （改 HTTPS 的动因：实测部分国内设备能取到 HTML 却从不请求任何子资源，
    //      疑为中间设备按内容特征拦截；加密后中间设备看不到具体请求路径。）
    //
    // ★ 2026-09-29：域名从 38.rqez.cn 换成 **dx70.axeb.cn**。
    //   原因：38.rqez.cn 的权威 DNS 被改指到 43.136.45.225（非本机），
    //   设备连过去得到 ERR_CONNECTION_RESET —— 域名层面已不可用。
    //   新域名解析到本机 38.76.188.30，证书为 **RSA** 链
    //   （dx70.axeb.cn -> YR1 -> Root YR -> ISRG Root X1）。
    //   刻意选 RSA 而非 ECDSA：ISRG Root X1 自 2016 年起即在各大系统信任库中，
    //   老设备（含部分华为鸿蒙）兼容性最好；ECDSA 链以 ISRG Root X2 结尾，
    //   部分老设备不信任 X2，会直接 TLS 握手失败。
    private static let appURL = "https://dx70.axeb.cn/"
    private static let startPath = "#/pages/index/index"

    /// App 自身域名。用于把误入的 http 链接升级为 https（见 decidePolicyFor）。
    private static let appHost = "dx70.axeb.cn"

    // MARK: - 失败自动重试
    //
    // ★ 2026-09-29：为什么 iOS 端是「重试」而不是像 Android 那样「多入口降级」？
    //
    //   Android 侧 MainActivity 用的是三入口 [443 域名 / 8443 域名 / 裸 IP http]。
    //   但 iOS 的 Info.plist 里 **ATS 已整段移除**（App Store 上架前置条件），
    //   结果是：**明文 http 会被 ATS 直接拒绝**，那两个备用入口在 iOS 上根本用不了。
    //   https 的备用入口又受限于证书 SAN —— 只有一个域名，无从降级。
    //
    //   所以 iOS 侧采用**同入口自动重试**：这对症「概率性连接失败」——
    //   实测该链路是「重试几次偶尔能进」，重试正是最直接的解法。
    //
    //   实测依据：2026-09-29 该域名已接入腾讯云 EdgeOne CDN（CNAME → *.eo.dnse2.com），
    //   TLS 握手在境内边缘节点完成，成功率已大幅提升；重试是最后一道保险。
    private static let maxRetry = 3
    private static let retryDelay: TimeInterval = 1.2

    private var retryCount = 0

    // MARK: - 外跳白名单
    //
    // 这里必须用「主域 + 后缀匹配」而不是精确域名。
    // 实测收银台是「随机子域 + 多主域」结构：
    //   iz8nx.easycheckout.top / yh0pn.onepaycheckout.top / r888.rain82.cn
    // 子域前缀是 6 位随机的，写精确域名必漏。
    private static let checkoutHosts: [String] = [
        "easycheckout.top",          // 收银台（Cloudflare，随机子域）
        "easycashier.top",           // 收银台（同一套系统）
        "onepaycheckout.top",        // 收银台（同一套系统）
        "rain82.cn",                 // 收银台（另一套 ASP.NET 系统）
        "tsapi-ruiying.tsqqai.com",  // 网关测试收银台 /api/test/cashier/*
        "alipay.com",
        "weixin.qq.com",
    ]

    /// 主域命中后还要看路径，避免该主域下任意页面都能把用户踢出 App。
    private static let checkoutPathPrefixes: [String] = [
        "/pay/",
        "/Page/Prepare",
        "/api/test/cashier/",
        "/api/cashier/",
    ]

    private var webView: WKWebView!
    private var progressView: UIProgressView!
    private var errorLabel: UILabel!
    private var retryButton: UIButton!
    private var observation: NSKeyValueObservation?

    // MARK: - 生命周期

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = UIColor(red: 0.043, green: 0.055, blue: 0.094, alpha: 1) // #0b0e18

        // 允许 App 内容延伸到状态栏/Home Indicator 区域（配合 H5 的 viewport-fit=cover 与 env(safe-area-inset-*)）
        extendedLayoutIncludesOpaqueBars = true

        configureWebView()
        configureOverlay()
        loadStartPage()
    }

    deinit {
        observation?.invalidate()
    }

    // MARK: - 组装

    private func configureWebView() {
        let config = WKWebViewConfiguration()
        // 与 Android 的 DomStorage / Database 对齐：站点用 localStorage 存登录态
        config.websiteDataStore = .default()

        // 允许 video 标签内联自动播放（短剧播放页依赖）
        config.allowsInlineMediaPlayback = true
        config.mediaTypesRequiringUserActionForPlayback = []

        // H5 需要模拟"桌面"级别的 UA 能力；这里不覆盖 UA，
        // 保留 WKWebView 默认 UA（含 Safari 标识），站点据此走 H5 分支。
        let webView = WKWebView(frame: .zero, configuration: config)
        webView.navigationDelegate = self
        webView.uiDelegate = self
        webView.allowsBackForwardNavigationGestures = true
        webView.scrollView.bounces = false
        webView.scrollView.contentInsetAdjustmentBehavior = .never
        webView.isOpaque = false
        webView.backgroundColor = view.backgroundColor
        webView.scrollView.backgroundColor = view.backgroundColor
        webView.translatesAutoresizingMaskIntoConstraints = false
        view.addSubview(webView)
        NSLayoutConstraint.activate([
            webView.topAnchor.constraint(equalTo: view.topAnchor),
            webView.bottomAnchor.constraint(equalTo: view.bottomAnchor),
            webView.leadingAnchor.constraint(equalTo: view.leadingAnchor),
            webView.trailingAnchor.constraint(equalTo: view.trailingAnchor),
        ])
        self.webView = webView

        // 加载进度条：Android 侧用 ProgressBar，这里用顶部细条，观感更接近原生 App
        let progress = UIProgressView(progressViewStyle: .bar)
        progress.progressTintColor = UIColor(red: 0.92, green: 0.75, blue: 0.26, alpha: 1) // 金色
        progress.trackTintColor = .clear
        progress.translatesAutoresizingMaskIntoConstraints = false
        view.addSubview(progress)
        NSLayoutConstraint.activate([
            progress.topAnchor.constraint(equalTo: view.safeAreaLayoutGuide.topAnchor),
            progress.leadingAnchor.constraint(equalTo: view.leadingAnchor),
            progress.trailingAnchor.constraint(equalTo: view.trailingAnchor),
            progress.heightAnchor.constraint(equalToConstant: 2),
        ])
        self.progressView = progress

        observation = webView.observe(\.estimatedProgress, options: [.new]) { [weak self] webView, _ in
            guard let self else { return }
            let value = Float(webView.estimatedProgress)
            self.progressView.setProgress(value, animated: true)
            self.progressView.isHidden = value >= 1.0
        }
    }

    private func configureOverlay() {
        let label = UILabel()
        label.text = "暂时无法连接服务器\n请检查网络后点击重试"
        label.numberOfLines = 0
        label.textAlignment = .center
        label.textColor = .white
        label.font = .systemFont(ofSize: 16)
        label.translatesAutoresizingMaskIntoConstraints = false
        view.addSubview(label)
        NSLayoutConstraint.activate([
            label.centerXAnchor.constraint(equalTo: view.centerXAnchor),
            label.centerYAnchor.constraint(equalTo: view.centerYAnchor),
            label.leadingAnchor.constraint(greaterThanOrEqualTo: view.leadingAnchor, constant: 32),
        ])
        label.isHidden = true
        self.errorLabel = label

        var conf = UIButton.Configuration.filled()
        conf.title = "重试"
        conf.baseBackgroundColor = UIColor(red: 0.92, green: 0.75, blue: 0.26, alpha: 1)
        conf.baseForegroundColor = UIColor(red: 0.1, green: 0.07, blue: 0.03, alpha: 1)
        let button = UIButton(configuration: conf)
        button.translatesAutoresizingMaskIntoConstraints = false
        button.addTarget(self, action: #selector(retryTapped), for: .touchUpInside)
        view.addSubview(button)
        NSLayoutConstraint.activate([
            button.topAnchor.constraint(equalTo: label.bottomAnchor, constant: 24),
            button.centerXAnchor.constraint(equalTo: view.centerXAnchor),
        ])
        button.isHidden = true
        self.retryButton = button
    }

    private func loadStartPage() {
        guard let url = URL(string: Self.appURL + Self.startPath) else { return }
        hideError()
        webView.load(URLRequest(url: url))
    }

    /// 一次加载失败后的处理：先同入口重试 maxRetry 次，全失败才显示错误页。
    /// 注意：不要在这里直接 showError()，否则会把「重试中」的提示盖掉。
    private func retryOrShowError() {
        if retryCount < Self.maxRetry {
            retryCount += 1
            showStatus("正在重试连接…（第 \(retryCount) 次）")
            DispatchQueue.main.asyncAfter(deadline: .now() + Self.retryDelay) { [weak self] in
                self?.loadStartPage()
            }
        } else {
            retryCount = 0
            showError()
        }
    }

    /// 重试过程中的状态提示（复用错误页的 label，但不显示重试按钮）
    private func showStatus(_ text: String) {
        progressView.isHidden = true
        errorLabel.text = text
        errorLabel.isHidden = false
        retryButton.isHidden = true
    }

    private func showError() {
        progressView.isHidden = true
        errorLabel.text = "暂时无法连接服务器\n请检查网络后点击重试"
        errorLabel.isHidden = false
        retryButton.isHidden = false
    }

    private func hideError() {
        errorLabel.isHidden = true
        retryButton.isHidden = true
    }

    @objc private func retryTapped() {
        retryCount = 0
        loadStartPage()
    }

    // MARK: - 外跳判定（与 Android isExternalCheckout 同构）

    private func isExternalCheckout(_ url: URL) -> Bool {
        // 收银台实测全为 HTTPS，只放行 https，避免被 http 页面诱导跳转
        guard url.scheme?.lowercased() == "https" else { return false }
        guard let host = url.host?.lowercased() else { return false }

        var hostMatched = false
        for allowed in Self.checkoutHosts {
            if host == allowed || host.hasSuffix("." + allowed) {
                hostMatched = true
                break
            }
        }
        guard hostMatched else { return false }

        let path = url.path
        for prefix in Self.checkoutPathPrefixes where path.hasPrefix(prefix) {
            return true
        }
        return false
    }

    /// 决定一次导航是「留在 App 内」还是「交给系统」。
    /// 返回 nil 表示放行给 WebView 自己加载。
    /// 把本站域名的 http URL 升级为 https。非本站或已是 https 则返回 nil。
    private func httpsUpgraded(_ url: URL) -> URL? {
        guard url.scheme?.lowercased() == "http" else { return nil }
        guard (url.host ?? "").lowercased() == Self.appHost else { return nil }
        var comps = URLComponents(url: url, resolvingAgainstBaseURL: false)
        comps?.scheme = "https"
        return comps?.url
    }

    private func policyDecision(for url: URL) -> WKNavigationActionPolicy {
        guard let scheme = url.scheme?.lowercased() else { return .allow }

        if scheme == "http" || scheme == "https" {
            // App 自身域名的 http 链接一律升级为 https。
            // 场景：服务端某页残留 http 绝对链接（如分享文案，hash 路由的分享文案里
            // 出现过 http://<域名>/app），不升级会在 App 内跑出明文页面，
            // 既失去 ATS 保护、也与站点 origin 不一致（Cookie 分家 → 登录态丢失）。
            if let upgraded = httpsUpgraded(url) {
                webView?.load(URLRequest(url: upgraded))
                return .cancel
            }
            if isExternalCheckout(url) {
                UIApplication.shared.open(url, options: [:], completionHandler: nil)
                return .cancel
            }
            return .allow
        }

        // 页面内部资源协议，交给 WebView，丢给系统会报错
        if ["javascript", "about", "data", "blob", "file"].contains(scheme) {
            return .allow
        }

        // 支付 App 深链（alipays:// / weixin://）、tel:、mailto: 等交给系统
        UIApplication.shared.open(url, options: [:]) { [weak self] ok in
            if !ok { self?.showAlert("未找到可用的应用，请先安装对应 App 后重试") }
        }
        return .cancel
    }

    private func showAlert(_ message: String) {
        let alert = UIAlertController(title: nil, message: message, preferredStyle: .alert)
        alert.addAction(UIAlertAction(title: "知道了", style: .default))
        present(alert, animated: true)
    }

    // MARK: - WKNavigationDelegate

    func webView(
        _ webView: WKWebView,
        decidePolicyFor navigationAction: WKNavigationAction,
        decisionHandler: @escaping (WKNavigationActionPolicy) -> Void
    ) {
        guard let url = navigationAction.request.url else {
            decisionHandler(.allow)
            return
        }

        // 用户点击的链接才做外跳判定；iframe / 资源加载（非 mainFrame）一律放行，
        // 否则站内嵌的播放器、图片 CDN 会被误判。
        if navigationAction.targetFrame?.isMainFrame == false {
            decisionHandler(.allow)
            return
        }

        decisionHandler(policyDecision(for: url))
    }

    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        retryCount = 0
        progressView.isHidden = true
        hideError()
    }

    func webView(
        _ webView: WKWebView,
        didFailProvisionalNavigation navigation: WKNavigation!,
        withError error: Error
    ) {
        // 主动取消（外跳支付页）不算错误
        let nsError = error as NSError
        if nsError.domain == NSURLErrorDomain, nsError.code == NSURLErrorCancelled { return }
        // 不直接 showError()：先同入口重试若干次，全失败才显示错误页
        retryOrShowError()
    }

    func webView(_ webView: WKWebView, didFail navigation: WKNavigation!, withError error: Error) {
        let nsError = error as NSError
        if nsError.domain == NSURLErrorDomain, nsError.code == NSURLErrorCancelled { return }
        retryOrShowError()
    }

    /// 主框架返回 5xx（CDN 回源失败 / 服务器临时故障）也按失败处理，触发重试。
    /// 注意：didFinish 在收到 4xx/5xx 时**也会**被调用，光靠它无法区分成败。
    func webView(
        _ webView: WKWebView,
        decidePolicyFor navigationResponse: WKNavigationResponse,
        decisionHandler: @escaping (WKNavigationResponsePolicy) -> Void
    ) {
        if navigationResponse.isForMainFrame,
           let http = navigationResponse.response as? HTTPURLResponse,
           http.statusCode >= 500 {
            decisionHandler(.cancel)
            retryOrShowError()
            return
        }
        decisionHandler(.allow)
    }

    // MARK: - WKUIDelegate（target="_blank" 兜底）
    //
    // H5 里 openCashier() 优先走 window.open(url, '_blank')。
    // WKWebView 默认不处理 _blank，会静默失败 —— 这里把它接住：
    // 若目标是收银台则外部打开，否则在当前 WebView 内加载。
    func webView(
        _ webView: WKWebView,
        createWebViewWith configuration: WKWebViewConfiguration,
        for navigationAction: WKNavigationAction,
        windowFeatures: WKWindowFeatures
    ) -> WKWebView? {
        if let url = navigationAction.request.url {
            // 先处理 http→https 升级（不依赖 policyDecision 的副作用，逻辑更清晰）
            if let upgraded = httpsUpgraded(url) {
                webView.load(URLRequest(url: upgraded))
            } else if policyDecision(for: url) == .allow {
                webView.load(navigationAction.request)
            }
        }
        return nil
    }

    /// 支持 H5 的 <input type="file">（上传头像等）
    func webView(
        _ webView: WKWebView,
        runJavaScriptAlertPanelWithMessage message: String,
        initiatedByFrame frame: WKFrameInfo,
        completionHandler: @escaping () -> Void
    ) {
        let alert = UIAlertController(title: nil, message: message, preferredStyle: .alert)
        alert.addAction(UIAlertAction(title: "好", style: .default) { _ in completionHandler() })
        present(alert, animated: true)
    }

    func webView(
        _ webView: WKWebView,
        runJavaScriptConfirmPanelWithMessage message: String,
        initiatedByFrame frame: WKFrameInfo,
        completionHandler: @escaping (Bool) -> Void
    ) {
        let alert = UIAlertController(title: nil, message: message, preferredStyle: .alert)
        alert.addAction(UIAlertAction(title: "取消", style: .cancel) { _ in completionHandler(false) })
        alert.addAction(UIAlertAction(title: "确定", style: .default) { _ in completionHandler(true) })
        present(alert, animated: true)
    }

    // MARK: - 状态栏

    override var preferredStatusBarStyle: UIStatusBarStyle { .lightContent }

    /// 竖屏锁定候选：短剧 App 通常锁竖屏，避免横屏时 H5 的 rpx 基准错乱。
    /// 如需允许横屏，把下面两个方法删掉，并在 Info.plist 的
    /// UISupportedInterfaceOrientations 里加上 Landscape 两项。
    override var supportedInterfaceOrientations: UIInterfaceOrientationMask { .portrait }
}
