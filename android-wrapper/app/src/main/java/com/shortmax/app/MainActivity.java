package com.shortmax.app;

import android.annotation.SuppressLint;
import android.app.Activity;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.view.View;
import android.view.ViewGroup;
import android.webkit.CookieManager;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.webkit.WebSettings;
import android.widget.FrameLayout;
import android.widget.ProgressBar;
import android.widget.TextView;
import android.graphics.Color;
import android.view.Gravity;
import android.view.Window;

public class MainActivity extends Activity {
    // 2026-09-28: 从裸 IP 换成域名（同机解析）。用域名而非 IP 的好处：
    // 换服务器/加 CDN 时不必重新出包；且支付回调的 publicOrigin 也统一到这个域名，
    // 保证 APP 内页面 origin 与回调 returnUrl 一致。
    //
    // 2026-09-28 晚：改用 **HTTPS**（http:// → https://）。
    // 起因：实测发现部分国内设备（如福建电信 110.86.198.190，华为鸿蒙 CHZ-AL00）
    // 能取到 index.html，但**从不发起任何子资源请求**（日志里 /assets/*.js、/api/*、
    // /uploads/*.jpg 计数全为 0）——典型的中间设备按内容特征拦截。
    // 加密后中间设备只能看到 TLS 连接、看不到具体请求路径，可绕开此类拦截。
    //
    // ★ 2026-09-29：域名从 38.rqez.cn 换成 **dx70.axeb.cn**。
    //   原因：38.rqez.cn 的权威 DNS 被改指到 43.136.45.225（非本机），
    //   设备连过去得到 ERR_CONNECTION_RESET —— 域名层面已不可用。
    //   新域名解析到本机 206.187.222.44（2026-10-20 由 38.76.188.30 迁移），证书为 **RSA** 链
    //   （dx70.axeb.cn -> YR1 -> Root YR -> ISRG Root X1）。
    //   刻意选 RSA 而非 ECDSA：ISRG Root X1 自 2016 年起即在各大系统信任库中，
    //   老设备（含部分华为鸿蒙）兼容性最好；ECDSA 链以 ISRG Root X2 结尾，
    //   部分老设备不信任 X2，会直接 TLS 握手失败。
    private static final String APP_URL = "https://dx70.axeb.cn/";
    // App 自身的域名。用于把误入的 http 链接升级为 https（见 handleUrl）。
    private static final String APP_HOST = "dx70.axeb.cn";

    // ★ 2026-09-29：多入口自动降级 + 自动重试。
    //   背景：实测发现这台手机（110.86.198.190，福建电信 / 华为鸿蒙 CHZ-AL00）
    //   访问 https://dx70.axeb.cn/ 时**重试几次偶尔能进**——这不是 DNS / 端口被封的
    //   100% 拦截，而是 GFW 对 TLS ClientHello 中明文 SNI（域名）的**概率性 RST 注入**。
    //   443 上尤其严重；8443 是同一 server 块、同一证书，仅端口不同，绕开端口级拦截。
    //
    //   行为：
    //     1) 每次启动从记忆的"上次成功入口"开始（SharedPreferences）。
    //     2) 单个入口最多 MAX_RETRY_PER_URL 次失败重试（同入口重试，间隔 0.8s）。
    //     3) 单入口耗尽则降级到下一个。
    //     4) 全部失败 → 显示错误页"点击重试"，用户点一下回到第 1 步。
    //     5) 任一入口首次成功后立刻写入 SharedPreferences，下次启动优先用它。
    private static final String[] APP_URLS = {
            "https://dx70.axeb.cn/",        // 首选：443 + 域名
            "https://dx70.axeb.cn:8443/",   // 备选：8443 + 域名（绕端口级干扰）
            "http://206.187.222.44/"        // 兜底：裸 IP + 80（不依赖 DNS，但 origin 与支付回调不一致，仅作最后兜底）
    };
    private static final int MAX_RETRY_PER_URL = 2;
    private static final long RETRY_DELAY_MS = 800;
    private static final long NEXT_URL_DELAY_MS = 500;
    private static final String PREF_NAME = "shortmax_boot";
    private static final String PREF_KEY_URL = "last_ok_url";

    private WebView webView;
    private android.webkit.ValueCallback<Uri[]> fileCallback;
    private static final int PICK_IMAGE = 401;
    private FrameLayout root;
    private View fullscreenView;
    private WebChromeClient.CustomViewCallback fullscreenCallback;
    private ProgressBar progressBar;
    private TextView errorView;
    private android.os.Handler handler;
    // 当前尝试状态（多入口降级用）
    private int urlIndex = 0;
    private int retryCount = 0;
    // 本次 loadUrl 是否已被标记失败：防止 onPageFinished 在 ERR 页之后误判成功
    private boolean attemptFailed = false;

    @SuppressLint("SetJavaScriptEnabled")
    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        root = new FrameLayout(this);
        webView = new WebView(this);
        root.addView(webView, new FrameLayout.LayoutParams(-1, -1));
        progressBar = new ProgressBar(this);
        FrameLayout.LayoutParams progressParams = new FrameLayout.LayoutParams(64, 64, Gravity.CENTER);
        root.addView(progressBar, progressParams);
        errorView = new TextView(this);
        errorView.setText("正在连接服务器…");
        errorView.setTextColor(Color.WHITE);
        errorView.setTextSize(16);
        errorView.setGravity(Gravity.CENTER);
        errorView.setBackgroundColor(Color.rgb(11, 14, 24));
        errorView.setVisibility(View.GONE);
        root.addView(errorView, new FrameLayout.LayoutParams(-1, -1));
        setContentView(root);

        webView.getSettings().setJavaScriptEnabled(true);
        webView.getSettings().setDomStorageEnabled(true);
        webView.getSettings().setMediaPlaybackRequiresUserGesture(false);
        webView.getSettings().setAllowFileAccess(true);
        webView.getSettings().setDatabaseEnabled(true);
        webView.getSettings().setCacheMode(WebSettings.LOAD_DEFAULT);
        webView.getSettings().setMixedContentMode(WebSettings.MIXED_CONTENT_ALWAYS_ALLOW);
        webView.setBackgroundColor(0xff0b0e18);
        CookieManager.getInstance().setAcceptCookie(true);
        CookieManager.getInstance().setAcceptThirdPartyCookies(webView, true);
        handler = new android.os.Handler(android.os.Looper.getMainLooper());
        webView.setWebViewClient(new WebViewClient() {
            @Override public void onPageStarted(WebView view, String url, android.graphics.Bitmap favicon) {
                progressBar.setVisibility(View.VISIBLE);
                attemptFailed = false;
            }
            @Override public void onPageFinished(WebView view, String url) {
                progressBar.setVisibility(View.GONE);
                if (attemptFailed) return; // 已失败：本帧由 retryOrAdvance 处理过，这里不再"算成功"。
                // 真的成功：记录该入口并隐藏错误页
                getSharedPreferences(PREF_NAME, MODE_PRIVATE).edit()
                        .putString(PREF_KEY_URL, APP_URLS[urlIndex]).apply();
                errorView.setVisibility(View.GONE);
                retryCount = 0;
                urlIndex = pickInitialIndex(); // 让成功入口下次排第一
            }
            // 收银台（第三方支付页）必须用系统浏览器打开：
            // 若留在 WebView 内，它会整页覆盖掉 App，而收银台页面本身没有"返回 App"入口，
            // 用户只能靠系统返回键，极易误以为 App 卡死。交给系统浏览器后，
            // 用户付款完成直接关掉浏览器/按返回键即可回到 App。
            @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                return handleUrl(request.getUrl());
            }
            // 老版本 Android(API < 24) 走这个重载，行为保持一致。
            @SuppressWarnings("deprecation")
            @Override public boolean shouldOverrideUrlLoading(WebView view, String url) {
                return handleUrl(Uri.parse(url));
            }
            @Override public void onReceivedError(WebView view, WebResourceRequest request, android.webkit.WebResourceError error) {
                super.onReceivedError(view, request, error);
                if (request.isForMainFrame()) {
                    // 只对主框架的失败做降级/重试，子资源失败忽略（避免误触发）。
                    // 注意：不能在这里显示错误页，否则会在 retryOrAdvance 触发 doLoad 时被覆盖；
                    // 真正的"全部失败"提示放在 retryOrAdvance 的最末分支。
                    attemptFailed = true;
                    retryOrAdvance();
                }
            }
            // 主框架返回 5xx（服务器临时挂）也按失败处理，降级到下一入口。
            @Override public void onReceivedHttpError(WebView view, WebResourceRequest request, android.webkit.WebResourceResponse errorResponse) {
                super.onReceivedHttpError(view, request, errorResponse);
                if (request.isForMainFrame() && errorResponse != null
                        && errorResponse.getStatusCode() >= 500) {
                    attemptFailed = true;
                    retryOrAdvance();
                }
            }
        });
        webView.setWebChromeClient(new WebChromeClient() {
            @Override public boolean onShowFileChooser(WebView view, android.webkit.ValueCallback<Uri[]> callback, FileChooserParams params) {
                if (fileCallback != null) fileCallback.onReceiveValue(null);
                fileCallback = callback;
                Intent picker = new Intent(Intent.ACTION_GET_CONTENT);
                picker.addCategory(Intent.CATEGORY_OPENABLE);
                picker.setType("image/*");
                try { startActivityForResult(Intent.createChooser(picker, "选择图片"), PICK_IMAGE); }
                catch (android.content.ActivityNotFoundException e) {
                    fileCallback.onReceiveValue(null); fileCallback = null;
                    android.widget.Toast.makeText(MainActivity.this, "未找到相册或文件选择器", android.widget.Toast.LENGTH_LONG).show();
                }
                return true;
            }
            @Override public void onShowCustomView(View view, CustomViewCallback callback) {
                if (fullscreenView != null) { callback.onCustomViewHidden(); return; }
                fullscreenView = view;
                fullscreenCallback = callback;
                webView.setVisibility(View.GONE);
                root.addView(view, new FrameLayout.LayoutParams(-1, -1));
            }
            @Override public void onHideCustomView() { exitFullscreen(); }
        });
        handler.post(this::loadApp);
    }

    // 启动加载：选择记忆中的"上次成功入口"作为起点（若曾成功），并重置重试计数。
    private void loadApp() {
        retryCount = 0;
        urlIndex = pickInitialIndex();
        doLoad();
    }

    // 根据 SharedPreferences 把"上次能进"的入口提到首位
    private int pickInitialIndex() {
        String last = getSharedPreferences(PREF_NAME, MODE_PRIVATE).getString(PREF_KEY_URL, null);
        if (last == null) return urlIndex;
        for (int i = 0; i < APP_URLS.length; i++) {
            if (APP_URLS[i].equals(last)) return i;
        }
        return urlIndex;
    }

    // 发起一次加载尝试（urlIndex/retryCount 当前值对应的入口）
    private void doLoad() {
        webView.stopLoading();
        // 非首次尝试时给用户一个状态提示，避免以为 App 卡死。
        // 注意：首次加载时不显示，由 progressBar 单独承担指示。
        if (urlIndex > 0 || retryCount > 0) {
            String status = "正在连接服务器" + (urlIndex > 0 ? "（备用线路 " + (urlIndex + 1) + "/" + APP_URLS.length + "）" : "")
                    + "\n第 " + (retryCount + 1) + " 次尝试";
            errorView.setText(status);
            errorView.setVisibility(View.VISIBLE);
            errorView.setOnClickListener(null);
        } else {
            errorView.setVisibility(View.GONE);
        }
        webView.loadUrl(APP_URLS[urlIndex] + "#/pages/index/index");
    }

    // 当前入口失败 → 同入口重试若干次 → 切到下一入口 → 全部失败则显示错误页
    private void retryOrAdvance() {
        webView.stopLoading();
        retryCount++;
        if (retryCount <= MAX_RETRY_PER_URL) {
            handler.postDelayed(this::doLoad, RETRY_DELAY_MS);
        } else {
            retryCount = 0;
            urlIndex++;
            if (urlIndex < APP_URLS.length) {
                handler.postDelayed(this::doLoad, NEXT_URL_DELAY_MS);
            } else {
                // 全部失败：把失败入口从记忆里清除，下次启动从第 0 个重新尝试。
                getSharedPreferences(PREF_NAME, MODE_PRIVATE).edit()
                        .remove(PREF_KEY_URL).apply();
                urlIndex = 0;
                errorView.setText("暂时无法连接服务器\n请检查网络后点击重试");
                errorView.setVisibility(View.VISIBLE);
                errorView.setOnClickListener(v -> loadApp());
            }
        }
    }

    // 收银台/支付网关主域白名单。命中则交给系统浏览器打开，避免覆盖 App 且无法返回。
    // 注意：只放行"收银台"这类必须外部完成的页面，App 自身的 http(s) 仍留在 WebView 内。
    //
    // 为什么用「主域」而不是「精确域名」：
    //   2026-09-28 实测多笔订单后发现收银台是「随机子域 + 多主域」结构——
    //     子域前缀随机：iz8nx.easycheckout.top / yh0pn.onepaycheckout.top / yh0pn.easycashier.top
    //     主域有多个：easycheckout.top、easycashier.top、onepaycheckout.top
    //                （三者同属一套 Cloudflare 系统：均解析到 172.66.x.x，
    //                  Server: cloudflare，路径均为 /pay/l/{token}，
    //                  对无效 token 一律返回 400 JSON——实测 DNS+响应头一致）
    //                 rain82.cn（另一套阿里云 WAF + ASP.NET 收银台）
    //   写精确域名必然漏配（easycashier.top 就是漏掉后实测才发现的），
    //   因此这里列主域，配合下面 CHECKOUT_PATH_PREFIXES 收紧路径。
    private static final String[] EXTERNAL_CHECKOUT_HOSTS = {
            "easycheckout.top",         // 收银台（随机子域，实测 iz8nx./yh0pn.）
            "easycashier.top",          // 收银台（同一套系统，实测 yh0pn.）
            "onepaycheckout.top",       // 收银台（同一套系统，实测 yh0pn.）
            "rain82.cn",                // 收银台（另一套 ASP.NET 系统，实测 r888.）
            "tsapi-ruiying.tsqqai.com", // 网关测试收银台 /api/test/cashier/*
            "alipay.com",
            "weixin.qq.com",
    };

    // 收银台页面路径特征，用于收紧通配放行范围。
    // 实测收银台路径：*.top → /pay/l/{token}；rain82.cn → /Page/Prepare；
    //              网关测试收银台 → /api/test/cashier/{id}.html
    private static final String[] CHECKOUT_PATH_PREFIXES = {
            "/pay/",
            "/Page/Prepare",
            "/api/test/cashier/",
            "/api/cashier/",
    };

    private boolean isExternalCheckout(Uri uri) {
        // 收银台实测全为 HTTPS，只放行 https，避免被 http 页面诱导跳转。
        if (!"https".equalsIgnoreCase(uri.getScheme())) return false;
        String host = uri.getHost();
        if (host == null) return false;
        host = host.toLowerCase();
        boolean hostOk = false;
        for (String allowed : EXTERNAL_CHECKOUT_HOSTS) {
            if (host.equals(allowed) || host.endsWith("." + allowed)) { hostOk = true; break; }
        }
        if (!hostOk) return false;
        // 主域命中后再校验路径，避免该主域下的任意页面都能把用户踢出 App。
        String path = uri.getPath();
        if (path == null) return false;
        for (String prefix : CHECKOUT_PATH_PREFIXES) {
            if (path.startsWith(prefix)) return true;
        }
        return false;
    }

    // 统一处理 WebView 内导航：决定是留在 WebView、外跳浏览器、还是交给系统拦截。
    // 返回 true 表示"已由本方法处理，WebView 不要再加载"。
    private boolean handleUrl(Uri uri) {
        String scheme = uri.getScheme();
        if (scheme == null) return false;
        scheme = scheme.toLowerCase();
        if ("http".equals(scheme) || "https".equals(scheme)) {
            // App 自身域名的 http 链接一律升级为 https 后再加载。
            // 场景：服务端某个页面里残留了 http 绝对链接（如分享文案、旧缓存页面），
            // 或用户在旧版 App 里打开的链接被传递过来。不升级的话会在 App 内
            // 跑出一个明文 http 页面，既失去加密保护、也与站点 origin 不一致（Cookie 分家）。
            if ("http".equals(scheme) && APP_HOST.equalsIgnoreCase(uri.getHost())) {
                Uri upgraded = uri.buildUpon().scheme("https").build();
                webView.loadUrl(upgraded.toString());
                return true;
            }
            // 收银台类页面交给系统浏览器，其余（App 自身页面）留在 WebView。
            if (isExternalCheckout(uri)) { openExternally(uri); return true; }
            return false;
        }
        // 非 http(s)：支付 App 深链（alipays://、weixin://）、电话、短信等交给系统。
        // 但不能把 javascript:/about:/data: 也丢出去——那是页面内部资源，交给系统会报错。
        if ("javascript".equals(scheme) || "about".equals(scheme)
                || "data".equals(scheme) || "blob".equals(scheme)) {
            return false;
        }
        openExternally(uri);
        return true;
    }

    private void openExternally(Uri uri) {
        try {
            Intent intent = new Intent(Intent.ACTION_VIEW, uri);
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            startActivity(intent);
        } catch (Exception ignored) {
            android.widget.Toast.makeText(MainActivity.this,
                    "未找到可用的浏览器，请先安装浏览器后重试", android.widget.Toast.LENGTH_LONG).show();
        }
    }

    private void exitFullscreen() {
        if (fullscreenView == null) return;
        root.removeView(fullscreenView);
        fullscreenView = null;
        webView.setVisibility(View.VISIBLE);
        if (fullscreenCallback != null) fullscreenCallback.onCustomViewHidden();
        fullscreenCallback = null;
    }

    @Override protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode == PICK_IMAGE && fileCallback != null) {
            android.webkit.ValueCallback<Uri[]> callback = fileCallback;
            fileCallback = null;
            callback.onReceiveValue(WebChromeClient.FileChooserParams.parseResult(resultCode, data));
        }
    }

    @Override protected void onDestroy() {
        if (fileCallback != null) { fileCallback.onReceiveValue(null); fileCallback = null; }
        super.onDestroy();
    }

    @Override public void onBackPressed() {
        if (fullscreenView != null) { exitFullscreen(); return; }
        if (webView.canGoBack()) webView.goBack(); else super.onBackPressed();
    }
}
