// اختبار آلي لتطبيق أندرويد على محاكي حقيقي (يُشغَّل في GitHub Actions):
// معالج البدء، وإضافة مصروف، وزر الرجوع، وبقاء البيانات بعد إغلاق التطبيق، والتصدير، والمظهر الداكن،
// والاستثمار والديون بالعملات والتقارير وتصديرها إلى Excel وPDF.
const { _android: android } = require("playwright");
const fs = require("fs");
const path = require("path");

const PKG = "io.github.mohwfa.pfm";
const OUT = path.join(__dirname, "out");
fs.mkdirSync(OUT, { recursive: true });
const sleep = ms => new Promise(r => setTimeout(r, ms));
const results = [];
const check = (name, ok, extra = "") => { results.push({ name, ok }); console.log(`${ok ? "✓" : "✗"} ${name} ${extra}`); };

(async () => {
  const [device] = await android.devices();
  console.log("device:", device.model(), device.serial());
  const errors = [];
  const launch = async (extra = "") => {
    await device.shell(`am force-stop ${PKG}`);
    await device.shell(`am start -W -n ${PKG}/.MainActivity ${extra}`);
    // ننتظر واجهة العملية الجديدة نفسها، لا بقايا العملية التي أُغلقت للتو
    let wv = await device.webView({ pkg: PKG }, { timeout: 60000 });
    for (let i = 0; i < 60; i++) {
      const pid = String(await device.shell(`pidof ${PKG}`)).trim();
      if (String(wv.pid()) === pid) break;
      await sleep(500);
      wv = await device.webView({ pkg: PKG }, { timeout: 60000 });
    }
    const page = await wv.page();
    page.on("pageerror", e => errors.push("pageerror: " + e.message));
    // أخطاء الاتصال (مثل التحقق من التحديث والمحاكي بلا إنترنت) ليست أخطاء في التطبيق
    page.on("console", m => { if (m.type() === "error" && !/net::ERR_/.test(m.text())) errors.push("console: " + m.text()); });
    await page.waitForSelector("nav.bottom, .wizard, .lock", { timeout: 60000 });
    // تنبيه الزكاة قد يظهر عند التشغيل في مواسمه، فنوقفه حتى لا يغطي أزرار الاختبار
    await page.evaluate(() => window.db && setSetting("zakat_reminder", "0"));
    await sleep(800);
    return page;
  };
  const shot = async name => fs.writeFileSync(path.join(OUT, name + ".png"), await device.screenshot());

  // 1) أول تشغيل: المعالج والعملة الافتراضية والأرصدة الافتتاحية
  await device.shell(`pm clear ${PKG}`);
  let page = await launch();
  await page.waitForSelector(".wizard");
  await shot("1_wizard");
  check("العملة الافتراضية د.ل", (await page.inputValue("#wz-cur")) === "د.ل");
  await page.click('[data-act="wz-next"]');
  await page.waitForSelector("#wz-bal0");
  await page.fill("#wz-bal0", "1500");
  await page.click('[data-act="wz-addacc"]');
  await page.fill("#wz-bal1", "20000");
  await shot("2_wizard_balances");
  await page.click('[data-act="wz-next"][data-step="1"]');
  await page.click('[data-act="wz-next"][data-step="2"]');   // ينتظر ظهور الخطوة الأخيرة قبل الضغط
  await page.waitForSelector(".sheet-wrap", { state: "detached" });
  await sleep(500);
  const accs = await page.evaluate(() => balances().map(a => [a.name, a.balance]));
  check("الأرصدة الافتتاحية", JSON.stringify(accs) === JSON.stringify([["النقد", 1500], ["البنك", 20000]]), JSON.stringify(accs));
  check("جسر أندرويد", await page.evaluate(() => !!window.AndroidApp && AndroidApp.versionCode() > 0),
    await page.evaluate(() => window.AndroidApp && AndroidApp.versionName()));

  // 2) إضافة مصروف عبر الواجهة
  await page.click(".fab");
  await page.waitForSelector("#f-amount");
  await page.fill("#f-amount", "250");
  await page.click('[data-act="f-cat"] >> nth=0');
  await page.click('[data-act="f-nec"][data-v="1"]');
  await shot("3_add");
  await page.click('[data-act="f-save"]');
  await sleep(600);
  check("إضافة مصروف", (await page.evaluate(() => val("SELECT COUNT(*) FROM expenses"))) === 1);
  await shot("4_home");

  // 3) زر الرجوع: يغلق النافذة، ثم يعود للرئيسية
  await page.click(".fab");
  await page.waitForSelector(".sheet-wrap");
  await sleep(800);
  // الضغطة الأولى قد تُخفي لوحة المفاتيح فقط (سلوك أندرويد المعتاد)، والثانية تغلق النافذة
  let presses = 0;
  while ((await page.$(".sheet-wrap")) && presses < 3) {
    await device.shell("input keyevent KEYCODE_BACK"); presses++;
    await sleep(800);
  }
  check("الرجوع يغلق النافذة", !(await page.$(".sheet-wrap")), `(${presses} ضغطة)`);
  check("التطبيق ما زال مفتوحاً", String(await device.shell("dumpsys activity activities | grep -i resumed")).includes(PKG));
  await page.click('[data-act="tab"][data-tab="more"]'); await page.click('[data-act="tab"][data-tab="settings"]');
  await sleep(400);
  await shot("5_settings");
  await device.shell("input keyevent KEYCODE_BACK");
  await sleep(500);
  check("الرجوع من الإعدادات إلى «المزيد»", await page.evaluate(() => state.tab === "more"));
  await device.shell("input keyevent KEYCODE_BACK");
  await sleep(500);
  check("الرجوع إلى الرئيسية", await page.evaluate(() => state.tab === "home"));

  // 4) التصدير: نافذة الحفظ/المشاركة ثم قائمة المشاركة في النظام
  await page.click('[data-act="tab"][data-tab="more"]'); await page.click('[data-act="tab"][data-tab="settings"]');
  await sleep(300);
  await page.click('.card [data-act="export"]');
  await page.waitForSelector('[data-act="and-share"]');
  await shot("6_export_sheet");
  await page.click('[data-act="and-share"]');
  await sleep(2500);
  await shot("7_share_chooser");
  const focused = await device.shell("dumpsys window | grep -E 'mCurrentFocus|mFocusedApp' | head -2");
  console.log("النافذة الظاهرة بعد المشاركة:", String(focused).trim().replace(/\s+/g, " "));
  await device.shell("input keyevent KEYCODE_BACK");
  await sleep(1000);
  check("تسجيل النسخة الاحتياطية", !!(await page.evaluate(() => getSetting("mobile_last_backup"))));

  // 5) البيانات تبقى بعد إغلاق التطبيق كلياً
  page = await launch();
  const n = await page.evaluate(() => [val("SELECT COUNT(*) FROM expenses"), getSetting("currency")]);
  check("بقاء البيانات بعد إعادة التشغيل", n[0] === 1 && n[1] === "د.ل", JSON.stringify(n));
  await shot("8_after_restart");

  // 6) المظهر الداكن
  await device.shell("cmd uimode night yes");
  await sleep(1500);
  page = await launch();
  check("المظهر الداكن", (await page.evaluate(() => document.documentElement.dataset.theme)) === "dark",
    JSON.stringify(await page.evaluate(() => [AndroidApp.systemDark(), matchMedia("(prefers-color-scheme: dark)").matches])));
  await shot("9_dark");
  await device.shell("cmd uimode night no");
  await sleep(1500);
  page = await launch();

  // 7) ميزات برنامج الكمبيوتر: الاستثمار، والدين بعملة أجنبية، والتقارير والتصدير
  const C = async s => { await page.click(s); await sleep(250); };
  await C('[data-act="tab"][data-tab="wealth"]'); await C('[data-act="wseg"][data-v="inv"]');
  await C('[data-act="as-new"]'); await C('[data-act="as-kind"][data-v="عملات أجنبية"]'); await C('[data-act="as-save"]');
  await page.fill("#ao-qty", "100"); await page.fill("#ao-price", "5"); await C('[data-act="ao-save"]');
  check("شراء عملة أجنبية", await page.evaluate(() => holding(1).qty === 100));
  await C('[data-act="close"]'); await C('[data-act="wseg"][data-v="loan"]');
  await C('[data-act="loan-new"]'); await page.fill("#l-person", "أحمد"); await page.fill("#l-amount", "40");
  await page.selectOption("#l-cur", "دولار"); await sleep(300);
  await page.selectOption("#l-src", { label: "مدخراتي: دولار" }); await C('[data-act="loan-save"]');
  check("دين بالدولار من المدخرات", await page.evaluate(() => holding(1).qty === 60 && Math.abs(netWorth().recv - 200) < 0.01),
    JSON.stringify(await page.evaluate(() => [holding(1).qty, netWorth().recv])));
  await shot("10_loan");
  await C('[data-act="close"]');
  await C('[data-act="tab"][data-tab="more"]'); await C('[data-act="tab"][data-tab="reports"]');
  check("صفحة التقارير", !!(await page.$(".stats")));
  await shot("11_reports");
  await C('[data-act="export-data"]'); await C('[data-act="exp-xlsx"]');
  await sleep(2500);
  await shot("12_xlsx_picker");
  const pick = String(await device.shell("dumpsys window | grep -E 'mCurrentFocus' | head -1"));
  console.log("بعد تصدير Excel:", pick.trim());
  check("نافذة حفظ ملف Excel", /documentsui|DocumentsActivity|files/i.test(pick), pick.trim());
  // الرجوع حتى يعود التطبيق إلى الواجهة (نافذة الملفات قد تحتاج أكثر من ضغطة)
  const focusApp = async () => {
    for (let i = 0; i < 4; i++) {
      if (String(await device.shell("dumpsys window | grep -E 'mCurrentFocus' | head -1")).includes(PKG)) return true;
      await device.shell("input keyevent KEYCODE_BACK"); await sleep(1200);
    }
    return String(await device.shell("dumpsys window | grep -E 'mCurrentFocus' | head -1")).includes(PKG);
  };
  check("العودة إلى التطبيق بعد نافذة الحفظ", await focusApp());
  await C('[data-act="export-data"]'); await C('[data-act="exp-pdf"]');
  await sleep(3500);
  await shot("13_print");
  const pr = String(await device.shell("dumpsys window | grep -E 'mCurrentFocus' | head -1"));
  console.log("بعد تقرير PDF:", pr.trim());
  check("نافذة الطباعة / PDF", /print/i.test(pr), pr.trim());
  await device.shell("input keyevent KEYCODE_BACK"); await sleep(1200);
  check("التطبيق ما زال يعمل بعد التصدير", String(await device.shell("dumpsys activity activities | grep -i resumed")).includes(PKG));

  // 8) التحديث التلقائي للواجهة دون إعادة تثبيت (من خادم محلي يحاكي صفحة الإصدارات)
  const ROOT = path.join(__dirname, "..", "..");
  const makeBundle = (v, appJs) => {
    const d = path.join(OUT, "bundle-" + v), zip = path.join(OUT, `web-${v}.zip`);
    fs.rmSync(d, { recursive: true, force: true }); fs.mkdirSync(d, { recursive: true });
    for (const f of ["index.html", "app.js", "zakat.js", "features.js", "style.css", "sql-wasm.js", "sql-wasm.wasm", "manifest.webmanifest"])
      fs.copyFileSync(path.join(ROOT, f), path.join(d, f));
    fs.cpSync(path.join(ROOT, "icons"), path.join(d, "icons"), { recursive: true });
    fs.writeFileSync(path.join(d, "app.js"), appJs(fs.readFileSync(path.join(d, "app.js"), "utf8")));
    fs.rmSync(zip, { force: true });
    require("child_process").execSync(`cd "${d}" && zip -qrX "${zip}" .`);
    const data = fs.readFileSync(zip);
    return { zip: data, meta: JSON.stringify({ version: v, minNative: 1, sha256: require("crypto").createHash("sha256").update(data).digest("hex") }) };
  };
  const bundles = {
    900000: makeBundle(900000, js => js + "\nwindow.PFM_WEB_TEST = 1;\n"),
    900001: makeBundle(900001, () => 'throw new Error("PFM_TEST_BROKEN");\n'),
  };
  let latest = 900000;
  const server = require("http").createServer((req, res) => {
    const m = /^\/releases\/download\/android-(\d+)\/(PFM-Web\.zip|web-bundle\.json)$/.exec(req.url);
    if (req.url === "/api") { res.end(JSON.stringify([{ tag_name: "android-" + latest }, { tag_name: "desktop-1" }])); return; }
    if (m && bundles[m[1]]) { res.end(m[2] === "PFM-Web.zip" ? bundles[m[1]].zip : bundles[m[1]].meta); return; }
    res.statusCode = 404; res.end();
  });
  await new Promise(r => server.listen(8099, "0.0.0.0", r));
  const UPD = "--es updateBase http://10.0.2.2:8099";
  const askUpdate = async () => {
    await page.evaluate(() => { window.__lastUpdate = null; checkAndroidUpdate(true); });
    await page.waitForFunction(() => window.__lastUpdate && __lastUpdate.state !== "busy", null, { timeout: 90000 });
    return page.evaluate(() => window.__lastUpdate);
  };
  // إعادة تحميل الواجهة داخل التطبيق قد تنشئ صفحة جديدة في أدوات المطور، فنبحث عنها من جديد
  const findPage = async (cond, timeout = 90000) => {
    const end = Date.now() + timeout;
    while (Date.now() < end) {
      const pid = String(await device.shell(`pidof ${PKG}`)).trim();
      try { await device.webView({ pkg: PKG }, { timeout: 5000 }); } catch (e) { }   // يحدّث قائمة الواجهات
      for (const w of device.webViews().filter(w => w.pkg() === PKG && String(w.pid()) === pid)) {
        try {
          const pg = await w.page();
          for (const cand of [pg, ...pg.context().pages()]) {
            try { if (await cand.evaluate(cond)) return cand; } catch (e) { }
          }
        } catch (e) { }
      }
      await sleep(1000);
    }
    throw new Error("لم تظهر الواجهة المطلوبة");
  };
  const vc = await page.evaluate(() => AndroidApp.versionCode());
  page = await launch(UPD);
  let up = await askUpdate();
  check("تنزيل تحديث الواجهة", up.state === "ready" && up.version === 900000, JSON.stringify(up));
  await sleep(500);
  check("زر «تطبيق الآن»", !!(await page.$('[data-act="and-apply"]')));
  await shot("14_update_ready");
  await page.click('[data-act="and-apply"]');
  page = await findPage(() => window.PFM_WEB_TEST === 1 && !!document.querySelector("nav.bottom"));
  check("تطبيق التحديث فوراً مع بقاء البيانات", await page.evaluate(() => AndroidApp.webVersion() === 900000 && val("SELECT COUNT(*) FROM expenses") === 1),
    JSON.stringify(await page.evaluate(() => [AndroidApp.webVersion(), val("SELECT COUNT(*) FROM expenses")])));
  page = await launch();
  await page.waitForFunction(() => window.PFM_WEB_TEST === 1 && AndroidApp.webVersion() === 900000, null, { timeout: 20000 }).catch(() => { });
  check("التحديث باقٍ بعد إعادة التشغيل", await page.evaluate(() => window.PFM_WEB_TEST === 1 && AndroidApp.webVersion() === 900000),
    JSON.stringify(await page.evaluate(() => [window.PFM_WEB_TEST || 0, AndroidApp.webVersion(), location.href])));
  await shot("15_updated");
  // نسخة معطوبة: يجب أن يعود التطبيق تلقائياً إلى النسخة المدمجة ولا يعيد تنزيلها
  latest = 900001;
  page = await launch(UPD);
  up = await askUpdate();
  check("تنزيل النسخة المعطوبة", up.state === "ready" && up.version === 900001, JSON.stringify(up));
  await device.shell(`am force-stop ${PKG}`);
  await device.shell(`am start -W -n ${PKG}/.MainActivity`);   // تفشل النسخة المعطوبة ثم يعود التطبيق إلى المدمجة خلال ثوانٍ
  page = await findPage(() => !!document.querySelector("nav.bottom") && !!window.AndroidApp && AndroidApp.webVersion() < 900000, 120000);
  check("العودة التلقائية إلى النسخة المدمجة", await page.evaluate(v => !window.PFM_WEB_TEST && AndroidApp.webVersion() === v && val("SELECT COUNT(*) FROM expenses") === 1, vc),
    JSON.stringify(await page.evaluate(() => [AndroidApp.webVersion(), window.PFM_WEB_TEST || 0])));
  await shot("16_reverted");
  page = await launch(UPD);
  up = await askUpdate();
  check("لا يعيد تنزيل النسخة المعطوبة", up.state === "none", JSON.stringify(up));
  server.close();

  check("لا أخطاء في الصفحة", errors.length === 0, errors.join(" | "));
  if (results.some(r => !r.ok)) console.log("سجل الأعطال:\n" + String(await device.shell("logcat -d -b crash")).slice(-4000) +
    "\n" + String(await device.shell(`logcat -d -t 400 | grep -iE 'AndroidRuntime|${PKG}|printspooler|chromium' | tail -60`)));
  fs.writeFileSync(path.join(OUT, "results.json"), JSON.stringify({ results, errors }, null, 2));
  await device.close();
  const failed = results.filter(r => !r.ok);
  console.log(failed.length ? `فشل ${failed.length} اختبار` : "نجحت كل الاختبارات");
  process.exit(failed.length ? 1 : 0);
})().catch(async e => {
  console.error(e);
  try {
    const sh = c => require("child_process").execSync("adb shell " + JSON.stringify(c)).toString();
    console.log("سجل الأعطال:\n" + sh("logcat -d -b crash").slice(-5000) + "\n" +
      sh(`logcat -d -t 600 | grep -iE 'AndroidRuntime|${PKG}|chromium|pfm' | tail -80`));
  } catch (x) { console.log("تعذر قراءة السجل", x.message); }
  process.exit(1);
});
