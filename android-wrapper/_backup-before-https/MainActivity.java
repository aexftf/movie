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
    // 2026-09-28: 从裸 IP 换成域名 38.rqez.cn（同机解析）。用域名而非 IP 的好处：
    // 换服务器/加 CDN 时不必重新出包；且支付回调的 publicOrigin 也统一到这个域名，
    // 保证 APP 内页面 origin 与回调 returnUrl 一致。
    private static final String APP_URL = "http://38.rqez.cn/";
    private WebView webView;
    private android.webkit.ValueCallback<Uri[]> fileCallback;
    private static final int PICK_IMAGE = 401;
    private FrameLayout root;
    private View fullscreenView;
    private WebChromeClient.CustomViewCallback fullscreenCallback;
    private ProgressBar progressBar;
    private TextView errorView;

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
        webView.setWebViewClient(new WebViewClient() {
            @Override public void onPageStarted(WebView view, String url, android.graphics.Bitmap favicon) {
                progressBar.setVisibility(View.VISIBLE);
                errorView.setVisibility(View.GONE);
            }
            @Override public void onPageFinished(WebView view, String url) {
                progressBar.setVisibility(View.GONE);
                errorView.setVisibility(View.GONE);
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
                    progressBar.setVisibility(View.GONE);
                    errorView.setText("暂时无法连接服务器\n请检查网络后点击重试");
                    errorView.setVisibility(View.VISIBLE);
                    errorView.setOnClickListener(v -> view.loadUrl(APP_URL));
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
        webView.loadUrl(APP_URL + "#/pages/index/index");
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
