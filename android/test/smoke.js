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
  const launch = async () => {
    await device.shell(`am force-stop ${PKG}`);
    await device.shell(`am start -W -n ${PKG}/.MainActivity`);
    const wv = await device.webView({ pkg: PKG }, { timeout: 60000 });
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

  check("لا أخطاء في الصفحة", errors.length === 0, errors.join(" | "));
  if (results.some(r => !r.ok)) console.log("سجل الأعطال:\n" + String(await device.shell("logcat -d -b crash")).slice(-4000) +
    "\n" + String(await device.shell(`logcat -d -t 400 | grep -iE 'AndroidRuntime|${PKG}|printspooler|chromium' | tail -60`)));
  fs.writeFileSync(path.join(OUT, "results.json"), JSON.stringify({ results, errors }, null, 2));
  await device.close();
  const failed = results.filter(r => !r.ok);
  console.log(failed.length ? `فشل ${failed.length} اختبار` : "نجحت كل الاختبارات");
  process.exit(failed.length ? 1 : 0);
})().catch(e => { console.error(e); process.exit(1); });
