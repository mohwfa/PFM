// اختبارات حاسبة الزكاة (zakat.js): أمثلة دليل المذهب المالكي وحالات إضافية.
// التشغيل: node tests/zakat.test.js
"use strict";
const { Zakat, addHijriYears, hijriLabel } = require("../zakat.js");

const D = "2026-12-23", GP = 1359, SP = 17.5;   // النصاب 85 × 1,359 = 115,515
let failed = 0, passed = 0;
// كل حالة تُحفظ في desktop/tests/zakat_cases.json (عند ZK_DUMP=1) لتتحقق اختبارات الكمبيوتر أن pfm_core.py يعطي الأرقام نفسها
const cases = [];
const compute = inp => { const out = Zakat.compute(JSON.parse(JSON.stringify(inp))); cases.push({ inp: JSON.parse(JSON.stringify(inp)), out }); return out; };
const near = (a, b, eps = 0.01) => Math.abs(a - b) <= eps;
function check(name, ok, info = "") {
  if (ok) passed++; else failed++;
  console.log(`${ok ? "✓" : "✗"} ${name}${ok ? "" : "  ← " + info}`);
}

// الأساس: نقد 20,000 ومصرف 100,000 طوال السنة، وسبيكة 20 غراماً خالصاً، وبيت سكن، وحلي للبس، وقرض 8,000 على معسر
function base(extra = {}) {
  const inp = {
    date: D, goldPrice: GP, silverPrice: SP,
    accounts: [
      { id: 1, name: "النقد", opening: 20000, openingDate: "2026-11-01", heldSince: "2024-01-01" },
      { id: 2, name: "المصرف", opening: 100000, openingDate: "2026-11-01", heldSince: "2024-01-01" },
    ],
    assets: [
      { id: 1, name: "سبيكة ذهب", kind: "ذهب", unit: "غرام", purpose: "save", purity: 24, price: null },
      { id: 2, name: "بيت السكن", kind: "أرض / عقار", unit: "متر مربع", purpose: "home", acquired: "buy", price: 2000 },
      { id: 3, name: "حلي للبس", kind: "ذهب", unit: "غرام", purpose: "wear_f", purity: 21, price: null },
    ],
    loans: [{ id: 1, dir: "lent", person: "معسر", date: "2025-03-01", remaining: 8000, rateNow: 1, zakatKind: "qard", hope: "bad" }],
    events: [
      { date: "2024-01-01", t: "abuy", a: 1, qty: 20, amt: 20000, cash: false },
      { date: "2019-05-01", t: "abuy", a: 2, qty: 200, amt: 300000, cash: false },
      { date: "2022-05-01", t: "abuy", a: 3, qty: 60, amt: 9000, cash: false },
      { date: "2025-03-01", t: "lend", l: 1, amt: 8000, src: "none" },
    ],
    debts: [],
  };
  for (const [k, v] of Object.entries(extra)) inp[k] = Array.isArray(inp[k]) ? [...inp[k], ...v] : v;
  return inp;
}
const land = (id, value, purpose = "use") => ({ id, name: `أرض ${value}`, kind: "أرض / عقار", unit: "متر مربع", purpose, acquired: "buy", price: value / 100 });
const landBuy = (id, value, date = "2023-01-01") => ({ date, t: "abuy", a: id, qty: 100, amt: value, cash: false });

// 1) بلا ديون عليّ
let r = compute(base());
check("1) الوعاء 147,180", near(r.base, 147180), r.base);
check("1) الزكاة 3,679.50", near(r.zakat, 3679.5), r.zakat);
check("1) الحكم: زكاتك كذا", r.verdict.type === "due", JSON.stringify(r.verdict));
check("1) لا معلومات ناقصة", r.missing.length === 0, JSON.stringify(r.missing));
check("1) حلي اللبس والبيت والقرض المتعثر خارج الحساب",
  ["حلي للبس", "بيت السكن"].every(n => r.rows.find(x => x.label === n && !x.inc)) && r.rows.some(x => /معسر/.test(x.label) && !x.inc));

// 2) دين 50,000 مع أرض بناء قيمتها 50,000
r = compute(base({ assets: [land(9, 50000)], events: [landBuy(9, 50000)], debts: [{ label: "دين", value: 50000 }] }));
check("2) الأرض تقابل الدين: الزكاة 3,679.50", near(r.zakat, 3679.5), r.zakat);
check("2) لا يُخصم شيء", near(r.uncovered, 0), r.uncovered);

// 3) دين 50,000 مع أرض قيمتها 30,000
r = compute(base({ assets: [land(9, 30000)], events: [landBuy(9, 30000)], debts: [{ label: "دين", value: 50000 }] }));
check("3) الوعاء 127,180", near(r.base, 127180), r.base);
check("3) الزكاة 3,179.50", near(r.zakat, 3179.5), r.zakat);

// 4) دين 50,000 بلا مقابل
r = compute(base({ debts: [{ label: "دين", value: 50000 }] }));
check("4) الباقي 97,180", near(r.base, 97180), r.base);
check("4) لا زكاة", near(r.zakat, 0) && r.verdict.type === "debt", JSON.stringify(r.verdict));

// 5) الأساس مع راتب 10,000 منذ شهرين
r = compute(base({ events: [{ date: "2026-10-23", t: "cash+", amt: 10000, src: "راتب" }] }));
check("5) الزكاة الآن 3,679.50", near(r.zakat, 3679.5), r.zakat);
check("5) الـ10,000 لم يكتمل حولها", near(r.notCompleted, 10000) && r.upcoming.some(u => near(u.value, 10000) && u.date === addHijriYears("2026-10-23", 1)),
  JSON.stringify(r.upcoming));

// 6) ذهب 51 غراماً خالصاً مع فضة 238 غراماً
const metals = (gold, silver, karat = 24) => ({
  date: D, goldPrice: GP, silverPrice: SP, accounts: [], loans: [], debts: [],
  assets: [{ id: 1, name: "ذهب", kind: "ذهب", unit: "غرام", purpose: "save", purity: karat },
    ...(silver ? [{ id: 2, name: "فضة", kind: "فضة", unit: "غرام", purpose: "save", purity: 1000 }] : [])],
  events: [{ date: "2024-01-01", t: "abuy", a: 1, qty: gold, amt: 1, cash: false },
    ...(silver ? [{ date: "2024-01-01", t: "abuy", a: 2, qty: silver, amt: 1, cash: false }] : [])],
});
r = compute(metals(51, 238));
check("6) اكتمل النصاب تماماً بالأجزاء", near(r.parts, 1, 1e-9) && r.reached && r.zakat > 0, `${r.parts} ${r.zakat}`);
check("6) الزكاة 2.5% من قيمتهما", near(r.zakat, (51 * GP + 238 * SP) * 0.025), r.zakat);

// 7) ذهب 100 غرام عيار 18
r = compute(metals(100, 0, 18));
check("7) يُحسب 75 غراماً خالصاً", near(r.rows.find(x => x.label.startsWith("ذهب")).grams, 75), JSON.stringify(r.rows));
check("7) دون النصاب، لا زكاة", near(r.zakat, 0) && r.verdict.type === "below", JSON.stringify(r.verdict));

// 8) أرض للتربص بيعت بعد 5 سنوات بـ200,000
r = compute({ date: D, goldPrice: GP, accounts: [{ id: 1, name: "المصرف", opening: 0, openingDate: "2020-01-01" }], loans: [], debts: [],
  assets: [{ id: 1, name: "أرض التربص", kind: "أرض / عقار", unit: "متر مربع", purpose: "wait", acquired: "buy", price: 2000 }],
  events: [{ date: "2021-12-01", t: "abuy", a: 1, qty: 100, amt: 100000, cash: false },
    { date: "2026-12-01", t: "asell", a: 1, qty: 100, amt: 200000, cash: true }] });
check("8) زكاة سنة واحدة 5,000", near(r.zakat, 5000), r.zakat);
check("8) والثمن يبدأ له حول جديد", near(r.notCompleted, 200000) && r.upcoming[0].date === addHijriYears("2026-12-01", 1), JSON.stringify(r.upcoming));

// 9) قرض 150,000 قُبض بعد 3 سنوات
r = compute({ date: D, goldPrice: GP, debts: [], assets: [],
  accounts: [{ id: 1, name: "المصرف", opening: 150000, openingDate: "2023-06-01", heldSince: "2023-01-01" }],
  loans: [{ id: 1, dir: "lent", person: "صديق", date: "2023-12-01", remaining: 0, rateNow: 1, zakatKind: "qard", hope: "good" }],
  events: [{ date: "2023-12-01", t: "lend", l: 1, amt: 150000, src: "cash" },
    { date: "2026-12-01", t: "repaid", l: 1, amt: 150000, part: 1, dest: "cash" }] });
check("9) زكاة سنة واحدة 3,750", near(r.zakat, 3750), r.zakat);
check("9) لا تتكرر من رصيد الحساب", near(r.poolZakat, 0) && r.items.length === 1, `${r.poolZakat} ${r.items.length}`);

/* ---------------- حالات إضافية */
// الإنفاق من أحدث مال أولاً
r = compute(base({ events: [{ date: "2026-10-23", t: "cash+", amt: 10000, src: "راتب" }, { date: "2026-11-15", t: "cash-", amt: 10000 }] }));
check("الإنفاق من أحدث مال: لا يبقى مال لم يحل حوله", near(r.notCompleted, 0) && near(r.zakat, 3679.5), `${r.notCompleted} ${r.zakat}`);

// تحويل النقد إلى ذهب لا يقطع الحول
r = compute(base({ assets: [{ id: 7, name: "ذهب جديد", kind: "ذهب", unit: "غرام", purpose: "save", purity: 24 }],
  events: [{ date: "2026-11-01", t: "abuy", a: 7, qty: 10, amt: 13000, cash: true }] }));
check("التحويل إلى ذهب لا يقطع الحول", near(r.notCompleted, 0) && near(r.base, 147180 - 13000 + 10 * GP), `${r.notCompleted} ${r.base}`);

// النقص عن النصاب يبدأ الحول من يوم اكتماله
r = compute({ date: D, goldPrice: GP, assets: [], loans: [], debts: [],
  accounts: [{ id: 1, name: "المصرف", opening: 120000, openingDate: "2024-01-01", heldSince: "2024-01-01" }],
  events: [{ date: "2026-03-01", t: "cash-", amt: 50000 }, { date: "2026-06-01", t: "cash+", amt: 60000, src: "هبة" }] });
check("النقص عن النصاب: يبدأ الحول يوم اكتماله", near(r.zakat, 0) && r.verdict.type === "wait" && r.verdict.date === addHijriYears("2026-06-01", 1),
  JSON.stringify(r.verdict));

// ربح التجارة يتبع حول أصله
r = compute(base({ events: [{ date: "2026-11-01", t: "cash+", amt: 5000, profit: true }] }));
check("ربح التجارة يتبع حول أصله", near(r.base, 152180) && near(r.notCompleted, 0), `${r.base} ${r.notCompleted}`);

// السجل السابق يغطي ما زُكّي
r = compute(base({ coveredUntil: addHijriYears(D, 0) === D ? "2026-12-01" : "2026-12-01" }));
const rCovered = r;
check("سجل سابق قبل أيام: لا زكاة الآن حتى الحول القادم", near(r.zakat, 0) && r.verdict.type === "wait", JSON.stringify(r.verdict));

// قرض حسن يعود قبل سنة: يُكمل حول أصله
r = compute({ date: D, goldPrice: GP, assets: [], debts: [],
  accounts: [{ id: 1, name: "المصرف", opening: 130000, openingDate: "2024-01-01", heldSince: "2024-01-01" }],
  loans: [{ id: 1, dir: "lent", person: "أخي", date: "2026-06-01", remaining: 0, rateNow: 1, zakatKind: "qard", hope: "good" }],
  events: [{ date: "2026-06-01", t: "lend", l: 1, amt: 20000, src: "cash" }, { date: "2026-09-01", t: "repaid", l: 1, amt: 20000, part: 1, dest: "cash" }] });
check("قرض حسن عاد قبل سنة: يُكمل حول أصله", near(r.base, 130000) && near(r.zakat, 3250), `${r.base} ${r.zakat}`);

// دين تجارة مؤجل: يُسأل عن قيمته الحالية
r = compute(base({ loans: [{ id: 2, dir: "lent", person: "زبون", date: "2025-01-01", due: "2027-06-01", remaining: 20000, rateNow: 1, zakatKind: "trade", hope: "good" }],
  events: [{ date: "2025-01-01", t: "lend", l: 2, amt: 20000, src: "none" }] }));
check("دين تجارة مؤجل بلا قيمة: يُسأل عنه", r.missing.some(m => m.type === "loan" && m.field === "value"), JSON.stringify(r.missing));
r = compute(base({ loans: [{ id: 2, dir: "lent", person: "زبون", date: "2025-01-01", due: "2027-06-01", remaining: 20000, rateNow: 1, zakatKind: "trade", hope: "good", zakatValue: 17000 }],
  events: [{ date: "2025-01-01", t: "lend", l: 2, amt: 20000, src: "none" }] }));
check("دين تجارة مؤجل بقيمته الحالية 17,000", near(r.base, 147180 + 17000), r.base);

// المعلومات الناقصة: الغرض والعيار وتاريخ التملك وسعر الذهب
r = compute({ date: D, goldPrice: 0, loans: [], debts: [],
  accounts: [{ id: 1, name: "المصرف", opening: 5000, openingDate: "2026-01-01" }],
  assets: [{ id: 1, name: "ذهب", kind: "ذهب", unit: "غرام" }, { id: 2, name: "أرض", kind: "أرض / عقار", unit: "متر مربع" }],
  events: [{ date: "2025-01-01", t: "abuy", a: 1, qty: 5, amt: 1, cash: false }, { date: "2025-01-01", t: "abuy", a: 2, qty: 5, amt: 1, cash: false }] });
const types = r.missing.map(m => m.type + (m.field ? "." + m.field : m.metal ? "." + m.metal : ""));
check("الناقص: السعر والحساب وغرض الذهب وعياره وغرض الأرض وتملكها",
  ["price.gold", "account", "asset.purpose", "asset.purity", "asset.acquired"].every(t => types.includes(t)) && r.verdict.type === "missing", types.join(","));

// الوحدات: الأونصة والمثقال
check("الأونصة 31.1035 غ والمثقال 4.25 غ", near(Zakat.pureGrams({ kind: "ذهب", unit: "أونصة", purity: 24 }, 1), 31.1035, 1e-9) &&
  near(Zakat.pureGrams({ kind: "ذهب", unit: "مثقال", purity: 21 }, 4), 4 * 4.25 * 21 / 24, 1e-9));
check("نقاء الفضة بالألف", near(Zakat.pureGrams({ kind: "فضة", unit: "غرام", purity: 925 }, 100), 92.5, 1e-9));
check("إضافة سنة هجرية", hijriLabel(addHijriYears("2026-12-23", 1)).endsWith("1449 هـ"), hijriLabel(addHijriYears("2026-12-23", 1)));

if (process.env.ZK_DUMP) require("fs").writeFileSync(require("path").join(__dirname, "..", "desktop", "tests", "zakat_cases.json"), JSON.stringify(cases, null, 1) + "\n");
console.log(failed ? `\nفشل ${failed} من ${passed + failed}` : `\nنجحت كل الاختبارات (${passed})`);
process.exit(failed ? 1 : 0);
