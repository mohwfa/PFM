package io.github.mohwfa.pfm;

import android.content.Context;
import android.content.SharedPreferences;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.security.MessageDigest;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;

/**
 * التحديث التلقائي لواجهة التطبيق دون إعادة تثبيت:
 * كل إصدار android-N في صفحة Releases يحمل ملف PFM-Web.zip (ملفات الواجهة) وملف web-bundle.json
 * (رقم النسخة، وأقل إصدار من الجزء الأصلي يحتاجه، وبصمة SHA-256). ينزّل التطبيق الملف في الخلفية،
 * ويتحقق من بصمته واكتماله، ثم يستخدمه من التشغيل التالي. البيانات لا تتأثر لأن عنوان الصفحة لا يتغير.
 * وإن لم تعمل النسخة الجديدة (لم تُبلغ بنجاح التشغيل) يعود التطبيق تلقائياً إلى النسخة المدمجة فيه.
 */
final class WebUpdater {
    /** إصدار الجزء الأصلي (دوال الجسر AndroidApp). يُرفع فقط عند إضافة دالة جديدة تحتاجها الواجهة. */
    static final int NATIVE_API = 1;
    static final String REPO = "https://github.com/mohwfa/PFM";
    static final String RELEASES_API = "https://api.github.com/repos/mohwfa/PFM/releases?per_page=20";
    static final long MAX_ZIP = 30L * 1024 * 1024;

    private final SharedPreferences prefs;
    private final File root;
    private final int bundled;
    private final AtomicBoolean busy = new AtomicBoolean(false);
    String base = REPO, apiUrl = RELEASES_API;   // يتغيران في نسخة الاختبار فقط
    File active;          // مجلد الواجهة المستخدمة الآن (null = المدمجة في التطبيق)
    int activeVersion;

    WebUpdater(Context ctx, int bundledVersion) {
        prefs = ctx.getSharedPreferences("web_update", Context.MODE_PRIVATE);
        root = new File(ctx.getFilesDir(), "web");
        bundled = bundledVersion;
        activeVersion = bundledVersion;
    }

    /** يختار الواجهة عند التشغيل: آخر نسخة منزّلة إن كانت أحدث وسليمة، وإلا المدمجة. */
    synchronized File select() {
        int v = prefs.getInt("installed", 0);
        File dir = new File(root, String.valueOf(v));
        File chosen = null;
        if (v > bundled && v != prefs.getInt("bad", 0) && prefs.getInt("min_native", Integer.MAX_VALUE) <= NATIVE_API
                && new File(dir, "index.html").isFile() && new File(dir, "app.js").isFile()) {
            if (prefs.getInt("trying", 0) == v && prefs.getInt("ok", 0) != v) {
                markBad(v);                      // جُرّبت سابقاً ولم تعمل: لا نعيد تجربتها
            } else {
                chosen = dir;
                prefs.edit().putInt("trying", v).commit();   // commit: يُكتب فوراً حتى لو أُغلق التطبيق بعده مباشرة
            }
        }
        if (chosen == null && v != 0) prefs.edit().remove("installed").remove("min_native").commit();   // commit: يُكتب فوراً حتى لو أُغلق التطبيق بعده مباشرة
        File[] all = root.listFiles();
        if (all != null) for (File f : all) if (!f.equals(chosen)) deleteTree(f);
        active = chosen;
        activeVersion = chosen != null ? v : bundled;
        return chosen;
    }

    boolean onTrial() {
        return active != null && prefs.getInt("ok", 0) != activeVersion;
    }

    /** الواجهة أبلغت أنها اشتغلت بنجاح. */
    void confirm() {
        if (active != null) prefs.edit().putInt("ok", activeVersion).commit();   // commit: يُكتب فوراً حتى لو أُغلق التطبيق بعده مباشرة
    }

    /** الواجهة الحالية لا تعمل: نتركها ونعود إلى المدمجة. */
    synchronized void revert() {
        if (active == null) return;
        markBad(activeVersion);
        select();
    }

    private void markBad(int v) {
        prefs.edit().putInt("bad", v).remove("installed").remove("min_native").remove("trying").commit();   // commit: يُكتب فوراً حتى لو أُغلق التطبيق بعده مباشرة
    }

    /** ملف من الواجهة المنزّلة، أو null لاستخدام المدمج. */
    InputStream open(String rel) {
        File a = active;
        if (a == null) return null;
        try {
            File f = new File(a, rel);
            if (!f.getCanonicalPath().startsWith(a.getCanonicalPath() + File.separator) || !f.isFile()) return null;
            return new FileInputStream(f);
        } catch (IOException e) {
            return null;
        }
    }

    /**
     * يتحقق من وجود نسخة أحدث وينزّلها إن أمكن (يُستدعى في الخلفية).
     * النتيجة: none (لا جديد) أو ready (نُزّلت وتُطبَّق عند التشغيل التالي) أو apk (تحتاج تثبيت التطبيق الجديد) أو error.
     */
    JSONObject check() {
        JSONObject r = new JSONObject();
        if (!busy.compareAndSet(false, true)) return put(r, "state", "busy");
        try {
            int latest = latestRelease();
            int installed = prefs.getInt("installed", 0);
            if (latest <= activeVersion) return put(r, "state", "none");
            if (latest == installed) return put(put(r, "state", "ready"), "version", latest);
            JSONObject meta = fetchJson(base + "/releases/download/android-" + latest + "/web-bundle.json");
            if (meta == null || meta.optInt("minNative", Integer.MAX_VALUE) > NATIVE_API) {
                return latest > bundled ? put(put(r, "state", "apk"), "version", latest) : put(r, "state", "none");
            }
            if (latest == prefs.getInt("bad", 0) || meta.optInt("version") != latest) return put(r, "state", "none");
            install(latest, meta);
            return put(put(r, "state", "ready"), "version", latest);
        } catch (Exception e) {
            put(r, "state", "error");
            return put(r, "message", String.valueOf(e.getMessage()));
        } finally {
            busy.set(false);
        }
    }

    private int latestRelease() throws Exception {
        JSONArray a = new JSONArray(new String(get(apiUrl, 2L * 1024 * 1024), "UTF-8"));
        Pattern p = Pattern.compile("^android-(\\d+)$");
        int best = 0;
        for (int i = 0; i < a.length(); i++) {
            Matcher m = p.matcher(a.getJSONObject(i).optString("tag_name"));
            if (m.matches()) best = Math.max(best, Integer.parseInt(m.group(1)));
        }
        return best;
    }

    private JSONObject fetchJson(String url) throws Exception {
        try {
            return new JSONObject(new String(get(url, 64 * 1024), "UTF-8"));
        } catch (NotFound e) {
            return null;   // إصدار قديم لا يحمل ملف الواجهة
        }
    }

    private void install(int v, JSONObject meta) throws Exception {
        if (!root.exists() && !root.mkdirs()) throw new IOException("mkdirs");
        byte[] zip = get(base + "/releases/download/android-" + v + "/PFM-Web.zip", MAX_ZIP);
        if (!hex(MessageDigest.getInstance("SHA-256").digest(zip)).equalsIgnoreCase(meta.getString("sha256"))) {
            throw new IOException("checksum");
        }
        File tmp = new File(root, "tmp-" + v), dest = new File(root, String.valueOf(v));
        deleteTree(tmp);
        String top = tmp.getCanonicalPath() + File.separator;
        try (ZipInputStream z = new ZipInputStream(new java.io.ByteArrayInputStream(zip))) {
            ZipEntry e;
            byte[] buf = new byte[16384];
            while ((e = z.getNextEntry()) != null) {
                File f = new File(tmp, e.getName());
                if (!f.getCanonicalPath().startsWith(top)) throw new IOException("bad entry");
                if (e.isDirectory()) {
                    if (!f.isDirectory() && !f.mkdirs()) throw new IOException("mkdirs");
                    continue;
                }
                File parent = f.getParentFile();
                if (parent != null && !parent.isDirectory() && !parent.mkdirs()) throw new IOException("mkdirs");
                try (OutputStream out = new FileOutputStream(f)) {
                    int n;
                    while ((n = z.read(buf)) > 0) out.write(buf, 0, n);
                }
            }
        }
        for (String need : new String[]{"index.html", "app.js", "features.js", "style.css", "sql-wasm.js", "sql-wasm.wasm"}) {
            if (!new File(tmp, need).isFile()) {
                deleteTree(tmp);
                throw new IOException("missing " + need);
            }
        }
        synchronized (this) {
            if (dest.exists() && !dest.equals(active)) deleteTree(dest);
            if (!tmp.renameTo(dest)) throw new IOException("rename");
            prefs.edit().putInt("installed", v).putInt("min_native", meta.optInt("minNative")).commit();   // commit: يُكتب فوراً حتى لو أُغلق التطبيق بعده مباشرة
        }
    }

    static class NotFound extends IOException {
        NotFound() { super("404"); }
    }

    private static byte[] get(String url, long max) throws IOException {
        HttpURLConnection c = (HttpURLConnection) new URL(url).openConnection();
        c.setConnectTimeout(15000);
        c.setReadTimeout(30000);
        c.setInstanceFollowRedirects(true);
        c.setRequestProperty("User-Agent", "PFM-Android");
        c.setRequestProperty("Accept", url.contains("api.github.com") ? "application/vnd.github+json" : "*/*");
        try {
            int code = c.getResponseCode();
            if (code == 404) throw new NotFound();
            if (code != 200) throw new IOException("HTTP " + code);
            try (InputStream in = c.getInputStream()) {
                ByteArrayOutputStream b = new ByteArrayOutputStream();
                byte[] buf = new byte[16384];
                int n;
                while ((n = in.read(buf)) > 0) {
                    b.write(buf, 0, n);
                    if (b.size() > max) throw new IOException("too large");
                }
                return b.toByteArray();
            }
        } finally {
            c.disconnect();
        }
    }

    private static String hex(byte[] d) {
        StringBuilder s = new StringBuilder();
        for (byte x : d) s.append(String.format("%02x", x));
        return s.toString();
    }

    private static JSONObject put(JSONObject o, String k, Object v) {
        try {
            o.put(k, v);
        } catch (Exception ignored) {
        }
        return o;
    }

    static void deleteTree(File f) {
        if (f == null || !f.exists()) return;
        File[] kids = f.isDirectory() ? f.listFiles() : null;
        if (kids != null) for (File k : kids) deleteTree(k);
        //noinspection ResultOfMethodCallIgnored
        f.delete();
    }
}
