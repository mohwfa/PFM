package io.github.mohwfa.pfm;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.content.pm.ApplicationInfo;
import android.content.pm.PackageInfo;
import android.content.res.Configuration;
import android.graphics.Color;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.print.PrintAttributes;
import android.print.PrintManager;
import android.util.Base64;
import android.view.View;
import android.view.Window;
import android.webkit.JavascriptInterface;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Toast;

import androidx.core.content.FileProvider;
import androidx.webkit.WebViewAssetLoader;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;

/**
 * تطبيق «المدير المالي الشخصي» لأندرويد: يعرض نسخة الهاتف نفسها (الملفات مضمّنة داخل التطبيق
 * ويعمل دون إنترنت)، ويضيف ما لا يتيحه المتصفح داخل التطبيق: حفظ النسخة الاحتياطية ومشاركتها،
 * واختيار ملف للاستيراد، وزر الرجوع، وفتح الروابط الخارجية في تطبيقاتها.
 */
public class MainActivity extends Activity {
    static final String HOST = "appassets.androidplatform.net";
    static final String START_URL = "https://" + HOST + "/assets/www/index.html";
    static final int REQ_PICK = 1, REQ_SAVE = 2;

    private WebView web;
    private ValueCallback<Uri[]> pickCallback;
    private byte[] pendingBytes;
    private WebView printView;   // يبقى موجوداً حتى تنتهي الطباعة
    private WebUpdater updater;
    private final Handler ui = new Handler(Looper.getMainLooper());
    /** إن لم تُبلغ الواجهة المنزّلة بنجاح تشغيلها خلال هذه المدة نعود إلى المدمجة. */
    static final long TRIAL_TIMEOUT = 20000;

    /** نوع الملف حسب امتداده (للحفظ والمشاركة). */
    static String mimeOf(String name) {
        String n = name.toLowerCase();
        if (n.endsWith(".xlsx")) return "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet";
        if (n.endsWith(".html")) return "text/html";
        if (n.endsWith(".csv")) return "text/csv";
        return "application/octet-stream";
    }

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        if (isDebug()) {
            WebView.setWebContentsDebuggingEnabled(true);
        }
        updater = new WebUpdater(this, bundledVersion());
        if (isDebug() && getIntent() != null && getIntent().getStringExtra("updateBase") != null) {
            // للاختبار الآلي فقط: خادم تحديثات محلي بدل GitHub
            updater.base = getIntent().getStringExtra("updateBase");
            updater.apiUrl = updater.base + "/api";
        }
        updater.select();
        web = new WebView(this);
        web.setBackgroundColor(Color.TRANSPARENT);
        setContentView(web);

        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setDatabaseEnabled(true);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        s.setSupportMultipleWindows(false);

        final WebViewAssetLoader loader = new WebViewAssetLoader.Builder()
                .setDomain(HOST)
                .addPathHandler("/assets/", this::openAsset)
                .build();

        web.setWebViewClient(new WebViewClient() {
            @Override
            public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest req) {
                return loader.shouldInterceptRequest(req.getUrl());
            }

            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest req) {
                Uri u = req.getUrl();
                if (HOST.equals(u.getHost())) return false;
                openExternal(u);   // واتساب، صفحة التنزيل... تُفتح في تطبيقاتها
                return true;
            }
        });

        web.setWebChromeClient(new WebChromeClient() {
            @Override
            public boolean onShowFileChooser(WebView view, ValueCallback<Uri[]> callback, FileChooserParams params) {
                if (pickCallback != null) pickCallback.onReceiveValue(null);
                pickCallback = callback;
                Intent i = new Intent(Intent.ACTION_GET_CONTENT);
                i.addCategory(Intent.CATEGORY_OPENABLE);
                i.setType("*/*");
                try {
                    startActivityForResult(Intent.createChooser(i, "اختر ملف النسخة الاحتياطية (.db)"), REQ_PICK);
                } catch (ActivityNotFoundException e) {
                    pickCallback = null;
                    return false;
                }
                return true;
            }
        });

        web.addJavascriptInterface(new Bridge(), "AndroidApp");
        loadApp();
    }

    private boolean isDebug() {
        return (getApplicationInfo().flags & ApplicationInfo.FLAG_DEBUGGABLE) != 0;
    }

    private int bundledVersion() {
        try {
            PackageInfo p = getPackageManager().getPackageInfo(getPackageName(), 0);
            return Build.VERSION.SDK_INT >= 28 ? (int) p.getLongVersionCode() : p.versionCode;
        } catch (Exception e) {
            return 0;
        }
    }

    /** تحميل الواجهة، ومراقبة النسخة المنزّلة في أول تشغيل لها. */
    private void loadApp() {
        ui.removeCallbacks(trialCheck);
        web.clearCache(true);
        web.loadUrl(START_URL);
        if (updater.onTrial()) ui.postDelayed(trialCheck, TRIAL_TIMEOUT);
    }

    private final Runnable trialCheck = () -> {
        if (updater.onTrial()) revertWeb();
    };

    private void revertWeb() {
        updater.revert();
        loadApp();
    }

    /** ملفات التطبيق من مجلد assets، مع نوع wasm الصحيح لمكتبة sql.js. */
    private WebResourceResponse openAsset(String path) {
        try {
            InputStream in = path.startsWith("www/") ? updater.open(path.substring(4)) : null;
            if (in == null) in = getAssets().open(path);
            String mime = path.endsWith(".html") ? "text/html"
                    : path.endsWith(".js") ? "application/javascript"
                    : path.endsWith(".css") ? "text/css"
                    : path.endsWith(".wasm") ? "application/wasm"
                    : path.endsWith(".png") ? "image/png"
                    : path.endsWith(".json") || path.endsWith(".webmanifest") ? "application/json"
                    : "application/octet-stream";
            String enc = mime.startsWith("text/") || mime.endsWith("javascript") || mime.endsWith("json") ? "utf-8" : null;
            return new WebResourceResponse(mime, enc, in);
        } catch (IOException e) {
            return new WebResourceResponse("text/plain", "utf-8", 404, "Not Found", null, null);
        }
    }

    private void openExternal(Uri u) {
        try {
            startActivity(new Intent(Intent.ACTION_VIEW, u));
        } catch (ActivityNotFoundException e) {
            Toast.makeText(this, "لا يوجد تطبيق لفتح هذا الرابط", Toast.LENGTH_SHORT).show();
        }
    }

    private void notifyJs(boolean ok) {
        web.post(() -> web.evaluateJavascript("window.onAndroidFileDone && onAndroidFileDone(" + ok + ")", null));
    }

    /** الدوال المتاحة لكود الصفحة باسم window.AndroidApp */
    class Bridge {
        @JavascriptInterface
        public int versionCode() {
            try {
                PackageInfo p = getPackageManager().getPackageInfo(getPackageName(), 0);
                return Build.VERSION.SDK_INT >= 28 ? (int) p.getLongVersionCode() : p.versionCode;
            } catch (Exception e) {
                return 0;
            }
        }

        @JavascriptInterface
        public String versionName() {
            try {
                return getPackageManager().getPackageInfo(getPackageName(), 0).versionName;
            } catch (Exception e) {
                return "";
            }
        }

        /** إصدار الجزء الأصلي، لتعرف الواجهة ما تدعمه دوال الجسر. */
        @JavascriptInterface
        public int nativeApi() {
            return WebUpdater.NATIVE_API;
        }

        /** رقم نسخة الواجهة المستخدمة الآن (المدمجة = رقم إصدار التطبيق). */
        @JavascriptInterface
        public int webVersion() {
            return updater.activeVersion;
        }

        /** الواجهة اشتغلت بنجاح. */
        @JavascriptInterface
        public void webReady() {
            updater.confirm();
            ui.post(() -> ui.removeCallbacks(trialCheck));
        }

        /** الواجهة فشلت في التشغيل: إن كانت منزّلة نعود إلى المدمجة. */
        @JavascriptInterface
        public void webFailed(String why) {
            ui.post(() -> {
                if (updater.onTrial()) revertWeb();
            });
        }

        /** التحقق من التحديثات وتنزيلها في الخلفية؛ النتيجة تصل إلى window.onAndroidUpdate. */
        @JavascriptInterface
        public void checkUpdates() {
            new Thread(() -> {
                String r = updater.check().toString();
                web.post(() -> web.evaluateJavascript("window.onAndroidUpdate && onAndroidUpdate(" + r + ")", null));
            }, "pfm-update").start();
        }

        /** تطبيق التحديث المنزّل الآن (إعادة تحميل الواجهة). */
        @JavascriptInterface
        public void applyUpdate() {
            ui.post(() -> {
                updater.select();
                loadApp();
            });
        }

        /** حفظ ملف في مكان يختاره المستخدم (التنزيلات، Google Drive...). */
        @JavascriptInterface
        public void saveFile(String name, String base64) {
            pendingBytes = Base64.decode(base64, Base64.DEFAULT);
            runOnUiThread(() -> {
                Intent i = new Intent(Intent.ACTION_CREATE_DOCUMENT);
                i.addCategory(Intent.CATEGORY_OPENABLE);
                i.setType(mimeOf(name));
                i.putExtra(Intent.EXTRA_TITLE, name);
                try {
                    startActivityForResult(i, REQ_SAVE);
                } catch (ActivityNotFoundException e) {
                    notifyJs(false);
                }
            });
        }

        /** مشاركة ملف عبر التطبيقات الأخرى (واتساب، البريد، Drive...). */
        @JavascriptInterface
        public void shareFile(String name, String base64) {
            try {
                File dir = new File(getCacheDir(), "backups");
                if (!dir.exists() && !dir.mkdirs()) throw new IOException("mkdirs");
                File f = new File(dir, name.replaceAll("[^\\w.\\-]", "_"));
                try (FileOutputStream out = new FileOutputStream(f)) {
                    out.write(Base64.decode(base64, Base64.DEFAULT));
                }
                Uri uri = FileProvider.getUriForFile(MainActivity.this, getPackageName() + ".files", f);
                Intent send = new Intent(Intent.ACTION_SEND);
                send.setType(mimeOf(name));
                send.putExtra(Intent.EXTRA_STREAM, uri);
                send.putExtra(Intent.EXTRA_SUBJECT, name);
                send.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
                runOnUiThread(() -> {
                    startActivity(Intent.createChooser(send, "مشاركة الملف"));
                    notifyJs(true);
                });
            } catch (Exception e) {
                notifyJs(false);
            }
        }

        /** طباعة تقرير أو حفظه ملف PDF عبر خدمة الطباعة في أندرويد. */
        @JavascriptInterface
        public void printHtml(String title, String html) {
            runOnUiThread(() -> {
                WebView v = new WebView(MainActivity.this);
                v.getSettings().setJavaScriptEnabled(false);
                v.setWebViewClient(new WebViewClient() {
                    @Override
                    public void onPageFinished(WebView view, String url) {
                        PrintManager pm = (PrintManager) getSystemService(PRINT_SERVICE);
                        if (pm != null) {
                            pm.print(title, view.createPrintDocumentAdapter(title),
                                    new PrintAttributes.Builder().setMediaSize(PrintAttributes.MediaSize.ISO_A4).build());
                        }
                    }
                });
                v.loadDataWithBaseURL(null, html, "text/html", "utf-8", null);
                printView = v;
            });
        }

        /** هل الهاتف على الوضع الداكن؟ (أدق من استعلام المتصفح داخل التطبيق) */
        @JavascriptInterface
        public boolean systemDark() {
            return (getResources().getConfiguration().uiMode & Configuration.UI_MODE_NIGHT_MASK)
                    == Configuration.UI_MODE_NIGHT_YES;
        }

        /** لون شريط الحالة ليطابق مظهر التطبيق (فاتح / داكن). */
        @JavascriptInterface
        public void setDark(boolean dark) {
            runOnUiThread(() -> {
                Window w = getWindow();
                int c = Color.parseColor(dark ? "#0f172a" : "#f3f5f9");
                w.setStatusBarColor(c);
                w.setNavigationBarColor(c);
                View d = w.getDecorView();
                int flags = d.getSystemUiVisibility();
                flags = dark ? flags & ~View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR : flags | View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR;
                if (Build.VERSION.SDK_INT >= 26) {
                    flags = dark ? flags & ~View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR : flags | View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR;
                }
                d.setSystemUiVisibility(flags);
            });
        }
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode == REQ_PICK) {
            if (pickCallback != null) {
                Uri u = resultCode == RESULT_OK && data != null ? data.getData() : null;
                pickCallback.onReceiveValue(u != null ? new Uri[]{u} : null);
                pickCallback = null;
            }
        } else if (requestCode == REQ_SAVE) {
            boolean ok = false;
            if (resultCode == RESULT_OK && data != null && data.getData() != null && pendingBytes != null) {
                try (OutputStream out = getContentResolver().openOutputStream(data.getData(), "wt")) {
                    if (out != null) {
                        out.write(pendingBytes);
                        ok = true;
                    }
                } catch (IOException e) {
                    ok = false;
                }
            }
            pendingBytes = null;
            if (resultCode == RESULT_OK) notifyJs(ok);
        }
    }

    @Override
    @SuppressWarnings("deprecation")
    public void onBackPressed() {
        web.evaluateJavascript("window.androidBack ? androidBack() : false", v -> {
            if (!"true".equals(v)) MainActivity.super.onBackPressed();
        });
    }

    @Override
    protected void onPause() {
        super.onPause();
        web.onPause();
    }

    @Override
    protected void onResume() {
        super.onResume();
        web.onResume();
    }
}
