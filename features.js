/* المدير المالي الشخصي — بقية ميزات برنامج الكمبيوتر في نسخة الهاتف:
 * التصنيفات والميزانيات، العمليات المتكررة، المشاريع، التقارير، الملخص الشهري، الزكاة،
 * كشف الحساب والتحويلات، الادخار والاستثمار، الديون بالعملات، والتصدير إلى Excel وPDF.
 * المنطق منقول من برنامج الكمبيوتر (pfm_core.py) حتى تتطابق الأرقام في الجهازين. */
"use strict";

/* ================================================================ ثوابت مطابقة لبرنامج الكمبيوتر */
const ASSET_KIND_INFO = {
  "ذهب": [["غرام", "أونصة", "مثقال"], "الوزن"],
  "فضة": [["غرام", "أونصة"], "الوزن"],
  "عملات أجنبية": [["دولار", "يورو", "جنيه إسترليني", "ريال سعودي", "درهم إماراتي", "ليرة تركية"], "المبلغ"],
  "أرض / عقار": [["متر مربع", "دونم"], "المساحة"],
  "عملات رقمية": [["BTC", "ETH", "USDT"], "الكمية"],
  "أسهم": [["سهم"], "عدد الأسهم"],
  "أخرى": [["قطعة", "وحدة"], "الكمية"],
};
const ASSET_KINDS = Object.keys(ASSET_KIND_INFO);
const UNIT_PRICE_LABEL = { "غرام": "سعر الغرام", "أونصة": "سعر الأونصة", "مثقال": "سعر المثقال",
  "متر مربع": "سعر المتر", "دونم": "سعر الدونم", "سهم": "سعر السهم", "قطعة": "سعر القطعة" };
const assetQtyLabel = (kind, unit) => `${(ASSET_KIND_INFO[kind] || [[], "الكمية"])[1]} (${unit})`;
const assetPriceLabel = (kind, unit) => kind === "عملات أجنبية" ? `سعر صرف ${unit}` : (UNIT_PRICE_LABEL[unit] || `سعر ${unit}`);
function assetDisplayName(kind, unit) {
  const units = (ASSET_KIND_INFO[kind] || [[""]])[0];
  if (kind === "عملات أجنبية" || kind === "عملات رقمية") return unit;
  return unit === units[0] ? kind : `${kind} (${unit})`;
}
const LOCAL_CURRENCY = "العملة المحلية";
const FOREIGN_CURRENCIES = ASSET_KIND_INFO["عملات أجنبية"][0];
const LOAN_DIRS = { lent: "أقرضتُ", borrowed: "اقترضتُ" };
const NEC_LABELS = { 1: "ضروري", 0: "غير ضروري" };
const PERIOD_EXPR = {
  "يومي": "e.date",
  "أسبوعي": "date(e.date, '-' || ((CAST(strftime('%w', e.date) AS INTEGER) + 1) % 7) || ' days')",
  "شهري": "substr(e.date,1,7)",
  "سنوي": "substr(e.date,1,4)",
};
const g6 = n => String(+(+n).toPrecision(6));            // مثل ‎:g‎ في بايثون
const loanAmountText = (a, cur) => cur ? `${fmt(a)} ${cur}` : fmt(a);
const moneyTxt = n => { const c = getSetting("currency", ""); return `${fmt(n)}${c ? " " + c : ""}`; };
const MONTHS_SHORT = m => MONTHS[m - 1];
function addDays(iso, k) {
  const [y, m, d] = iso.split("-").map(Number);
  return new Date(Date.UTC(y, m - 1, d) + k * 864e5).toISOString().slice(0, 10);
}
const daysBetween = (a, b) => Math.round((Date.parse(b + "T00:00:00Z") - Date.parse(a + "T00:00:00Z")) / 864e5);
const validDate = s => /^\d{4}-\d{2}-\d{2}$/.test(s || "") && !isNaN(Date.parse(s + "T00:00:00Z"));
const validYm = s => /^\d{4}-(0[1-9]|1[0-2])$/.test(s || "");
function parseNum(s) {   // رقم موجب أو صفر (للميزانيات والأرصدة)، أو null إذا كان غير صحيح
  s = String(s ?? "").trim().replace(/[٠-٩]/g, d => "٠١٢٣٤٥٦٧٨٩".indexOf(d)).replace(/[,،\s]/g, "").replace("٫", ".");
  if (!s) return 0;
  const v = Number(s);
  return isFinite(v) && v >= 0 ? v : null;
}
function periodLabel(period, key) {
  if (period === "أسبوعي") return `${key}  ←  ${addDays(key, 6)}`;
  if (period === "شهري") return ymLabel(key);
  return key;
}

/* التقويم الهجري (أم القرى) في zakat.js */
function todayLabel() {
  const t = todayISO(), [y, m, d] = t.split("-").map(Number);
  return `${WEEKDAYS[new Date(y, m - 1, d).getDay()]} ${d} ${MONTHS[m - 1]} ${y} م • ${hijriLabel(t)}`;
}

/* ---------- مواعيد تنبيه الزكاة والصدقة (مطابقة لبرنامج الكمبيوتر) */
function zakatEvents(today) {
  const hy = hijriFrom(today)[0], out = [];
  for (const y of [hy - 1, hy, hy + 1]) {
    const newYear = hijriTo(y + 1, 1, 1);
    out.push(
      [`ramadan_start_${y}`, hijriTo(y, 9, 1), hijriTo(y, 9, 3), "🌙  رمضان مبارك",
        "أهلّ شهر رمضان المبارك، شهر الجود والإحسان.\nفرصة طيبة لإخراج زكاة مالك والإكثار من الصدقة، " +
        "فقد قال ﷺ: «ما نقصت صدقةٌ من مال»."],
      [`laylat27_${y}`, hijriTo(y, 9, 26), hijriTo(y, 9, 27), "✨  ليلة السابع والعشرين من رمضان",
        "ليلة السابع والعشرين من الليالي التي تُرجى فيها ليلة القدر، " +
        "و«ليلة القدر خير من ألف شهر».\nلا تنسَ نصيبك من الصدقة فيها."],
      [`dhulhijjah5_${y}`, hijriTo(y, 12, 5), hijriTo(y, 12, 9), "🕋  العشر الأوائل من ذي الحجة",
        "نحن في أيام العشر من ذي الحجة، أفضل أيام الدنيا، وعيد الأضحى بعد أيام.\n" +
        "تذكّر الصدقة والأضحية والإحسان إلى المحتاجين."],
      [`hijri_end_${y}`, addDays(newYear, -3), addDays(newYear, -1), `📅  نهاية العام الهجري ${y} هـ`,
        "بقيت أيام على نهاية العام الهجري.\nإن كان لديك مال بلغ النصاب وحال عليه الحول، " +
        "فهذا وقت مناسب لحساب زكاتك وإخراجها، ولا تنسَ الصدقة."]);
  }
  const gy = +today.slice(0, 4);
  for (const y of [gy - 1, gy])
    out.push([`greg_end_${y}`, `${y}-12-28`, `${y}-12-31`, `📅  نهاية العام الميلادي ${y}`,
      "تنتهي السنة الميلادية بعد أيام.\nوقت مناسب لمراجعة أموالك، وحساب زكاتك إن كنت تعتمد " +
      "السنة الميلادية في حسابها، وتخصيص نصيب للصدقة."]);
  return out;
}
const ZAKAT_SHORT = { ramadan_start: "بداية رمضان", laylat27: "ليلة 27 رمضان", dhulhijjah5: "5 ذي الحجة",
  hijri_end: "نهاية السنة الهجرية", greg_end: "نهاية السنة الميلادية" };
const byStart = (a, b) => (a[1] < b[1] ? -1 : a[1] > b[1] ? 1 : 0);
function nextZakatDates(today) {
  const seen = new Set(), res = [];
  for (const [key, start, end, title] of [...zakatEvents(today), ...zakatEvents(addDays(today, 370))].sort(byStart)) {
    const kind = key.slice(0, key.lastIndexOf("_"));
    if (end >= today && !seen.has(kind)) { seen.add(kind); res.push([ZAKAT_SHORT[kind] || title, start]); }
  }
  return res;
}

/* ================================================================ منطق البيانات (منقول من برنامج الكمبيوتر) */
function expFilters({ start, end, cid, nec, exc, project } = {}) {
  let sql = ""; const args = [];
  if (exc != null) { sql += " AND e.exceptional = ?"; args.push(exc); }
  if (project) { sql += " AND e.project_id = ?"; args.push(project); }
  if (start) { sql += " AND e.date >= ?"; args.push(start); }
  if (end) { sql += " AND e.date <= ?"; args.push(end); }
  if (cid) { sql += " AND e.category_id = ?"; args.push(cid); }
  if (nec != null) { sql += " AND e.necessary = ?"; args.push(nec); }
  return [sql, args];
}
// 0 id، 1 التاريخ، 2 المبلغ، 3 التصنيف، 4 الصنف، 5 ضروري، 6 ملاحظة، 7 cid، 8 sid، 9 المتكررة، 10 استثنائي، 11 المشروع، 12 اسمه
function expenseRows(f = {}) {
  const [w, args] = expFilters(f);
  return q(`SELECT e.id, e.date, e.amount, c.name, COALESCE(s.name, ''), e.necessary, e.note, e.category_id, e.sub_id,
    e.recurring_id, e.exceptional, e.project_id, COALESCE(p.name, '') FROM expenses e JOIN categories c ON c.id = e.category_id
    LEFT JOIN subcategories s ON s.id = e.sub_id LEFT JOIN projects p ON p.id = e.project_id
    WHERE 1=1 ${w} ORDER BY e.date DESC, e.id DESC`, args);
}
function sumExpenses(f = {}) {
  const [w, args] = expFilters(f);
  return val(`SELECT COALESCE(SUM(e.amount),0) FROM expenses e WHERE 1=1 ${w}`, args);
}
function sumIncome(s, e) {
  let sql = "SELECT COALESCE(SUM(amount),0) FROM income WHERE 1=1"; const a = [];
  if (s) { sql += " AND date >= ?"; a.push(s); }
  if (e) { sql += " AND date <= ?"; a.push(e); }
  return val(sql, a);
}
function reportByPeriod(period, start, end, cid, nec, exc) {
  const [w, args] = expFilters({ start, end, cid, nec, exc });
  return q(`SELECT ${PERIOD_EXPR[period]} AS p, COUNT(*), SUM(e.amount),
    SUM(CASE WHEN e.necessary=1 THEN e.amount ELSE 0 END), SUM(CASE WHEN e.necessary=0 THEN e.amount ELSE 0 END), MAX(e.amount)
    FROM expenses e WHERE 1=1 ${w} GROUP BY p ORDER BY p`, args);
}
// [{name, n, total, subs: [[الصنف، العدد، المجموع]]}] مرتبة تنازلياً
function reportByCategory(f = {}) {
  const [w, args] = expFilters(f);
  const agg = new Map();
  for (const [cat, sub, n, total] of q(`SELECT c.name, COALESCE(s.name, ''), COUNT(*), SUM(e.amount) FROM expenses e
      JOIN categories c ON c.id = e.category_id LEFT JOIN subcategories s ON s.id = e.sub_id
      WHERE 1=1 ${w} GROUP BY c.name, s.name`, args)) {
    if (!agg.has(cat)) agg.set(cat, { name: cat, n: 0, total: 0, subs: [] });
    const a = agg.get(cat); a.n += n; a.total += total; a.subs.push([sub, n, total]);
  }
  const out = [...agg.values()];
  out.forEach(a => a.subs.sort((x, y) => y[2] - x[2]));
  return out.sort((x, y) => y.total - x.total);
}
function dateBounds() { return q1("SELECT MIN(date), MAX(date) FROM (SELECT date FROM expenses UNION ALL SELECT date FROM income)"); }
function years() {
  const ys = q("SELECT DISTINCT substr(date,1,4) FROM (SELECT date FROM expenses UNION SELECT date FROM income) ORDER BY 1 DESC").map(r => r[0]);
  const cur = todayISO().slice(0, 4);
  if (!ys.includes(cur)) ys.unshift(cur);
  return ys;
}
// الصف: الشهر، الدخل، المصروفات، منها استثنائي، الصافي، المحوَّل للاستثمار، ضروري، غير ضروري، ثم التصنيفات
function monthlyData(year) {
  const cat = new Map(), nec = new Map();
  for (const [m, c, s] of q(`SELECT CAST(substr(e.date,6,2) AS INTEGER), c.name, SUM(e.amount) FROM expenses e
      JOIN categories c ON c.id = e.category_id WHERE substr(e.date,1,4)=? GROUP BY 1, 2`, [year])) cat.set(`${m}|${c}`, s);
  for (const [m, n, s] of q("SELECT CAST(substr(date,6,2) AS INTEGER), necessary, SUM(amount) FROM expenses WHERE substr(date,1,4)=? GROUP BY 1, 2", [year]))
    nec.set(`${m}|${n}`, s);
  const asMap = rows => new Map(rows.map(([m, s]) => [m, s]));
  const inc = asMap(q("SELECT CAST(substr(date,6,2) AS INTEGER), SUM(amount) FROM income WHERE substr(date,1,4)=? GROUP BY 1", [year]));
  const exc = asMap(q("SELECT CAST(substr(date,6,2) AS INTEGER), SUM(amount) FROM expenses WHERE substr(date,1,4)=? AND exceptional=1 GROUP BY 1", [year]));
  const inv = asMap(q("SELECT CAST(substr(date,6,2) AS INTEGER), SUM(CASE WHEN type='buy' THEN amount ELSE -amount END) FROM asset_tx WHERE substr(date,1,4)=? GROUP BY 1", [year]));
  const cats = [...new Set([...cat.keys()].map(k => k.slice(k.indexOf("|") + 1)))].sort();
  const rows = [];
  for (let m = 1; m <= 12; m++) {
    const exp = cats.reduce((t, c) => t + (cat.get(`${m}|${c}`) || 0), 0), i = inc.get(m) || 0;
    rows.push([MONTHS[m - 1], i, exp, exc.get(m) || 0, i - exp, inv.get(m) || 0, nec.get(`${m}|1`) || 0, nec.get(`${m}|0`) || 0,
      ...cats.map(c => cat.get(`${m}|${c}`) || 0)]);
  }
  const total = ["الإجمالي", ...rows[0].slice(1).map((_, j) => rows.reduce((t, r) => t + r[j + 1], 0))];
  return { cats, rows, total, header: ["الشهر", "الدخل", "المصروفات", "منها استثنائي", "الصافي", "المحوَّل للاستثمار",
    "ضروري", "غير ضروري", ...cats] };
}
// المشاريع: 0 id، 1 الاسم، 2 الميزانية، 3 البداية، 4 مكتمل، 5 ملاحظة، 6 المصروف، 7 عدد الدفعات، 8 آخر دفعة، 9 تاريخ الاكتمال
const projects = () => q(`SELECT p.id, p.name, p.budget, p.start_date, p.closed, p.note, COALESCE(SUM(e.amount),0), COUNT(e.id),
  MAX(e.date), p.completed_date FROM projects p LEFT JOIN expenses e ON e.project_id = p.id
  GROUP BY p.id ORDER BY p.closed, p.start_date DESC, p.id DESC`);
const projectMonths = pid => q("SELECT substr(date,1,7), SUM(amount) FROM expenses WHERE project_id=? GROUP BY 1 ORDER BY 1", [pid]);
// العمليات المتكررة: 0 id، 1 النوع، 2 المبلغ، 3 cid، 4 sid، 5 ضروري، 6 المصدر، 7 ملاحظة، 8 اليوم، 9 البداية، 10 آخر شهر،
// 11 فعّالة، 12 التصنيف، 13 الصنف، 14 عدد الأقساط، 15 المسجَّل، 16 الحساب
const recurringRows = () => q(`SELECT r.id, r.kind, r.amount, r.category_id, r.sub_id, r.necessary, r.source, r.note,
  r.day, r.start_month, r.last_month, r.active, COALESCE(c.name,''), COALESCE(s.name,''), r.total_count, r.done_count, r.account_id
  FROM recurring r LEFT JOIN categories c ON c.id = r.category_id LEFT JOIN subcategories s ON s.id = r.sub_id
  ORDER BY r.active DESC, r.day`);
function setRecurringActive(rid, active) {
  if (active) {   // لا تُسجَّل الأشهر التي كانت فيها العملية موقوفة
    const prev = ymAdd(todayISO().slice(0, 7), -1);
    const [start, last] = q1("SELECT start_month, last_month FROM recurring WHERE id=?", [rid]);
    if ((last || "") < prev && start <= prev) run("UPDATE recurring SET last_month=? WHERE id=?", [prev, rid]);
  }
  run("UPDATE recurring SET active=? WHERE id=?", [active ? 1 : 0, rid]);
}
const incomeSources = () => q(`SELECT source FROM (SELECT source FROM income UNION ALL SELECT source FROM recurring
  WHERE kind='income') WHERE source <> '' GROUP BY source ORDER BY COUNT(*) DESC`).map(r => r[0]);
function accountUsage(aid) {
  return ["SELECT COUNT(*) FROM expenses WHERE account_id=?", "SELECT COUNT(*) FROM income WHERE account_id=?",
    "SELECT COUNT(*) FROM recurring WHERE account_id=?", "SELECT COUNT(*) FROM transfers WHERE from_id=? OR to_id=?",
    "SELECT COUNT(*) FROM asset_tx WHERE account_id=?", "SELECT COUNT(*) FROM loans WHERE account_id=?",
    "SELECT COUNT(*) FROM loan_payments WHERE account_id=?"]
    .reduce((t, sql) => t + val(sql, Array(sql.split("?").length - 1).fill(aid)), 0);
}
// كل حركات الحساب من تاريخ رصيده الافتتاحي: [التاريخ، النوع، البيان، المبلغ ±، المفتاح]
function movements(aid) {
  const acc = q1("SELECT opening_date FROM accounts WHERE id=?", [aid]);
  if (!acc) return [];
  const od = acc[0], out = [], n = note => note ? ` — ${note}` : "";
  for (const [i, d, amt, src, note] of q("SELECT id, date, amount, source, note FROM income WHERE account_id=? AND date>=?", [aid, od]))
    out.push([d, "دخل", src + n(note), amt, `i${i}`]);
  for (const [i, d, amt, cat, sub, note] of q(`SELECT e.id, e.date, e.amount, c.name, COALESCE(s.name,''), e.note FROM expenses e
      JOIN categories c ON c.id=e.category_id LEFT JOIN subcategories s ON s.id=e.sub_id WHERE e.account_id=? AND e.date>=?`, [aid, od]))
    out.push([d, "مصروف", cat + (sub ? ` › ${sub}` : "") + n(note), -amt, `e${i}`]);
  for (const [i, d, amt, fid, tid, fn, tn, note] of q(`SELECT t.id, t.date, t.amount, t.from_id, t.to_id, f.name, g.name, t.note
      FROM transfers t JOIN accounts f ON f.id=t.from_id JOIN accounts g ON g.id=t.to_id
      WHERE (t.from_id=? OR t.to_id=?) AND t.date>=?`, [aid, aid, od])) {
    if (tid === aid) out.push([d, "تحويل", `من ${fn}${n(note)}`, amt, `t${i}`]);
    if (fid === aid) out.push([d, "تحويل", `إلى ${tn}${n(note)}`, -amt, `t${i}`]);
  }
  for (const [i, d, typ, qty, amt, name, unit] of q(`SELECT x.id, x.date, x.type, x.qty, x.amount, a.name, a.unit FROM asset_tx x
      JOIN assets a ON a.id=x.asset_id WHERE x.account_id=? AND x.date>=?`, [aid, od])) {
    const buy = typ === "buy";
    out.push([d, "استثمار", `${buy ? "شراء" : "بيع"} ${name} (${g6(qty)} ${unit})`, buy ? -amt : amt, `x${i}`]);
  }
  const fx = (amt, cur, rate) => cur ? ` (${fmt(amt)} ${cur} × ${g6(rate)})` : "";
  for (const [i, d, amt, dir, person, cur, rate] of q("SELECT id, date, amount, direction, person, currency, rate FROM loans WHERE account_id=? AND date>=?", [aid, od])) {
    const lent = dir === "lent";
    out.push([d, "دين", (lent ? `إقراض لـ ${person}` : `اقتراض من ${person}`) + fx(amt, cur, rate), lent ? -amt * rate : amt * rate, `l${i}`]);
  }
  for (const [i, d, amt, dir, person, cur, rate] of q(`SELECT p.id, p.date, p.amount, l.direction, l.person, l.currency, p.rate
      FROM loan_payments p JOIN loans l ON l.id=p.loan_id WHERE p.account_id=? AND p.date>=?`, [aid, od])) {
    const lent = dir === "lent";
    out.push([d, "دين", (lent ? `استرداد من ${person}` : `سداد لـ ${person}`) + fx(amt, cur, rate), lent ? amt * rate : -amt * rate, `p${i}`]);
  }
  return out.sort((a, b) => (a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : a[4] < b[4] ? -1 : a[4] > b[4] ? 1 : 0));
}
// الأصل: الكمية والتكلفة (بمتوسط التكلفة) والربح المحقق وغير المحقق
function holding(aid) {
  let qty = 0, cost = 0, realized = 0;
  const flows = q("SELECT date, id, type, qty, amount FROM asset_tx WHERE asset_id=?", [aid]).map(([d, id, t, qq, a]) => [d, 1, id, t, qq, a]);
  assetLoanFlows(aid).forEach(([d, qq, rate], n) => flows.push([d, qq > 0 ? 0 : 2, n, qq > 0 ? "in" : "out", Math.abs(qq), Math.abs(qq) * rate]));
  flows.sort((a, b) => (a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : a[1] - b[1] || a[2] - b[2]));
  for (const [, , , typ, qq, amt] of flows) {
    if (typ === "buy" || typ === "in") { qty += qq; cost += amt; }
    else {
      const avg = qty > 1e-12 ? cost / qty : 0;
      cost -= avg * qq;
      if (typ === "sell") realized += amt - avg * qq;
      qty -= qq;
    }
  }
  if (Math.abs(qty) < 1e-9) { qty = 0; cost = 0; }
  const pr = q1("SELECT price, date FROM asset_prices WHERE asset_id=? ORDER BY date DESC, id DESC LIMIT 1", [aid]);
  const price = pr ? pr[0] : null, value = price != null ? qty * price : cost;
  return { qty, cost, avg: qty ? cost / qty : 0, realized, price, priceDate: pr ? pr[1] : null, value, unrealized: value - cost };
}
const assetsList = () => q("SELECT id, name, kind, unit, note FROM assets ORDER BY name");
const assetLoanUsage = aid => val("SELECT COUNT(*) FROM loans WHERE asset_id=?", [aid]) + val("SELECT COUNT(*) FROM loan_payments WHERE asset_id=?", [aid]);
// عمليات الأصل وتحديثات سعره: [مفتاح، التاريخ، العملية، الكمية، المبلغ، سعر الوحدة، الحساب، ملاحظة]
function assetOps(aid) {
  const ops = q(`SELECT x.id, x.date, x.type, x.qty, x.amount, a.name, x.note FROM asset_tx x LEFT JOIN accounts a ON a.id=x.account_id
    WHERE x.asset_id=?`, [aid]).map(([i, d, t, qq, amt, acc, note]) => [`x${i}`, d, t === "buy" ? "شراء" : "بيع", qq, amt, amt / qq, acc || "", note || ""]);
  for (const [i, d, amt, rate, dir, person] of q("SELECT id, date, amount, rate, direction, person FROM loans WHERE asset_id=?", [aid]))
    ops.push([`L${i}`, d, dir === "lent" ? `إقراض لـ ${person}` : `اقتراض من ${person}`, amt, amt * rate, rate, "", "من صفحة الديون"]);
  for (const [i, d, amt, rate, dir, person] of q(`SELECT p.id, p.date, p.amount, p.rate, l.direction, l.person FROM loan_payments p
      JOIN loans l ON l.id=p.loan_id WHERE p.asset_id=?`, [aid]))
    ops.push([`P${i}`, d, dir === "lent" ? `استرداد من ${person}` : `سداد لـ ${person}`, amt, amt * rate, rate, "", "من صفحة الديون"]);
  const txPrices = new Set(ops.map(o => `${o[1]}|${o[5].toFixed(6)}`));
  for (const [i, d, price] of q("SELECT id, date, price FROM asset_prices WHERE asset_id=?", [aid]))
    if (!txPrices.has(`${d}|${price.toFixed(6)}`)) ops.push([`p${i}`, d, "تحديث السعر", null, null, price, "", ""]);
  return ops.sort((a, b) => (a[1] < b[1] ? 1 : a[1] > b[1] ? -1 : a[0] < b[0] ? 1 : a[0] > b[0] ? -1 : 0));
}
// الديون: 0 id، 1 الاتجاه، 2 الشخص، 3 التاريخ، 4 المبلغ، 5 الاستحقاق، 6 account_id، 7 ملاحظة، 8 المسدد، 9 آخر دفعة،
// 10 اسم الحساب، 11 العملة، 12 سعر الصرف، 13 asset_id، 14 اسم الأصل
const loansList = () => q(`SELECT l.id, l.direction, l.person, l.date, l.amount, l.due_date, l.account_id, l.note,
  COALESCE((SELECT SUM(amount) FROM loan_payments p WHERE p.loan_id=l.id),0), (SELECT MAX(date) FROM loan_payments p WHERE p.loan_id=l.id),
  COALESCE(a.name,''), COALESCE(l.currency,''), COALESCE(l.rate,1), l.asset_id, COALESCE(s.name,'')
  FROM loans l LEFT JOIN accounts a ON a.id=l.account_id LEFT JOIN assets s ON s.id=l.asset_id ORDER BY l.date DESC, l.id DESC`);
const currencyAssets = cur => q("SELECT id, name FROM assets WHERE kind='عملات أجنبية' AND unit=? ORDER BY name", [cur]);
const currencyRate = cur => val(`SELECT p.price FROM asset_prices p JOIN assets a ON a.id=p.asset_id
  WHERE a.kind='عملات أجنبية' AND a.unit=? ORDER BY p.date DESC, p.id DESC LIMIT 1`, [cur]);
function loanFx(l) {   // فرق سعر الصرف بعملتك المحلية (موجب = ربح لك)
  if (!l[11]) return { realized: 0, unrealized: 0, rateNow: 1 };
  const sign = l[1] === "lent" ? 1 : -1;
  const realized = sign * q("SELECT amount, rate FROM loan_payments WHERE loan_id=?", [l[0]]).reduce((t, [a, r]) => t + a * (r - l[12]), 0);
  const now = loanRateNow(l[0], l[11], l[12]), left = Math.max(0, l[4] - l[8]);
  return { realized, unrealized: sign * left * (now - l[12]), rateNow: now };
}
// 0 id، 1 التاريخ، 2 المبلغ، 3 الحساب أو المدخرات، 4 ملاحظة، 5 سعر الصرف
const loanPayments = lid => q(`SELECT p.id, p.date, p.amount, COALESCE(a.name, s.name, ''), p.note, COALESCE(p.rate,1) FROM loan_payments p
  LEFT JOIN accounts a ON a.id=p.account_id LEFT JOIN assets s ON s.id=p.asset_id WHERE p.loan_id=? ORDER BY p.date DESC, p.id DESC`, [lid]);
const people = () => q("SELECT person FROM loans GROUP BY person ORDER BY COUNT(*) DESC").map(r => r[0]);
function loanStatus(l) {
  if (l[4] - l[8] <= 0.005) return ["مسدَّد ✓", "success"];
  if (l[5] && l[5] < todayISO()) return ["متأخر", "danger"];
  return ["جارٍ", ""];
}
// مصادر الدين: الحسابات، ثم مدخراتك من عملة الدين إن كانت أجنبية
function loanSources(cur) {
  const m = accounts().map(a => ({ key: `a${a.id}`, label: a.name, kind: "acc", id: a.id }));
  if (cur) for (const [id, name] of currencyAssets(cur)) m.push({ key: `s${id}`, label: `مدخراتي: ${name}`, kind: "asset", id });
  return m;
}

/* ================================================================ التصدير: Excel (xlsx) وتقرير للطباعة / PDF */
const CRC_TABLE = (() => { const t = []; for (let n = 0; n < 256; n++) { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xEDB88320 ^ (c >>> 1) : c >>> 1; t.push(c >>> 0); } return t; })();
function crc32(b) { let c = ~0; for (let i = 0; i < b.length; i++) c = CRC_TABLE[(c ^ b[i]) & 255] ^ (c >>> 8); return ~c >>> 0; }
function zipStore(files) {   // ملف ZIP بسيط بلا ضغط
  const enc = new TextEncoder(), parts = [], central = [];
  let off = 0;
  for (const [name, data] of files) {
    const nb = enc.encode(name), crc = crc32(data);
    const h = new DataView(new ArrayBuffer(30));
    [[0, 0x04034b50, 4], [4, 20, 2], [6, 0x800, 2], [8, 0, 2], [10, 0, 2], [12, 33, 2], [14, crc, 4], [18, data.length, 4], [22, data.length, 4], [26, nb.length, 2], [28, 0, 2]]
      .forEach(([o, v, s]) => s === 4 ? h.setUint32(o, v, true) : h.setUint16(o, v, true));
    const c = new DataView(new ArrayBuffer(46));
    [[0, 0x02014b50, 4], [4, 20, 2], [6, 20, 2], [8, 0x800, 2], [10, 0, 2], [12, 0, 2], [14, 33, 2], [16, crc, 4], [20, data.length, 4], [24, data.length, 4],
      [28, nb.length, 2], [30, 0, 2], [32, 0, 2], [34, 0, 2], [36, 0, 2], [38, 0, 4], [42, off, 4]]
      .forEach(([o, v, s]) => s === 4 ? c.setUint32(o, v, true) : c.setUint16(o, v, true));
    parts.push(new Uint8Array(h.buffer), nb, data);
    central.push(new Uint8Array(c.buffer), nb);
    off += 30 + nb.length + data.length;
  }
  const csize = central.reduce((t, p) => t + p.length, 0);
  const e = new DataView(new ArrayBuffer(22));
  [[0, 0x06054b50, 4], [4, 0, 2], [6, 0, 2], [8, files.length, 2], [10, files.length, 2], [12, csize, 4], [16, off, 4], [20, 0, 2]]
    .forEach(([o, v, s]) => s === 4 ? e.setUint32(o, v, true) : e.setUint16(o, v, true));
  const all = [...parts, ...central, new Uint8Array(e.buffer)];
  const out = new Uint8Array(all.reduce((t, p) => t + p.length, 0));
  let p = 0; for (const a of all) { out.set(a, p); p += a.length; }
  return out;
}
const xmlEsc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const COUNT_HEADERS = new Set(["العدد", "الدفعات", "عدد الدفعات"]);
function buildXlsx(sheets) {   // sheets: [[اسم الورقة، العناوين، الصفوف]] — الأوراق من اليمين لليسار
  const colLetter = n => { let s = ""; n += 1; while (n) { const r = (n - 1) % 26; s = String.fromCharCode(65 + r) + s; n = Math.floor((n - 1) / 26); } return s; };
  const used = new Set(), names = sheets.map(([name]) => {
    let n = String(name).replace(/[[\]:*?/\\]/g, "").slice(0, 28) || "ورقة", base = n, i = 2;
    while (used.has(n)) n = `${base} ${i++}`;
    used.add(n); return n;
  });
  const ns = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"';
  const rel = 'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"';
  const X = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>';
  const files = [
    ["[Content_Types].xml", X + '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">' +
      '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>' +
      '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>' +
      '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>' +
      sheets.map((_, i) => `<Override PartName="/xl/worksheets/sheet${i + 1}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>`).join("") + "</Types>"],
    ["_rels/.rels", X + '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>'],
    ["xl/workbook.xml", X + `<workbook ${ns} ${rel}><sheets>` + names.map((n, i) => `<sheet name="${xmlEsc(n)}" sheetId="${i + 1}" r:id="rId${i + 1}"/>`).join("") + "</sheets></workbook>"],
    ["xl/_rels/workbook.xml.rels", X + '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">' +
      sheets.map((_, i) => `<Relationship Id="rId${i + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet${i + 1}.xml"/>`).join("") +
      `<Relationship Id="rId${sheets.length + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>`],
    ["xl/styles.xml", X + `<styleSheet ${ns}><numFmts count="1"><numFmt numFmtId="164" formatCode="#,##0.00"/></numFmts>` +
      '<fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font></fonts>' +
      '<fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill>' +
      '<fill><patternFill patternType="solid"><fgColor rgb="FF2563EB"/><bgColor indexed="64"/></patternFill></fill></fills>' +
      '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>' +
      '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>' +
      '<cellXfs count="3"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>' +
      '<xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1"/>' +
      '<xf numFmtId="164" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/></cellXfs>' +
      '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>'],
  ];
  sheets.forEach(([, header, rows], si) => {
    const all = [header, ...rows], ncols = Math.max(1, ...all.map(r => r.length));
    const widths = Array(ncols).fill(10);
    all.forEach(r => r.forEach((v, j) => { const s = typeof v === "number" ? fmt(v) : String(v ?? ""); widths[j] = Math.min(50, Math.max(widths[j], s.length * 1.2 + 3)); }));
    const cell = (ref, v, head, j) => {
      if (v == null || v === "") return "";
      if (typeof v === "number" && !head) {
        const isCount = COUNT_HEADERS.has(header[j]) && Number.isInteger(v);
        return `<c r="${ref}" s="${isCount ? 0 : 2}"><v>${isCount ? v : Math.round(v * 100) / 100}</v></c>`;
      }
      return `<c r="${ref}" s="${head ? 1 : 0}" t="inlineStr"><is><t xml:space="preserve">${xmlEsc(v)}</t></is></c>`;
    };
    const xmlRows = all.map((r, ri) => `<row r="${ri + 1}">${r.map((v, j) => cell(`${colLetter(j)}${ri + 1}`, v, ri === 0, j)).join("")}</row>`).join("");
    files.push([`xl/worksheets/sheet${si + 1}.xml`, X + `<worksheet ${ns}><sheetViews><sheetView workbookViewId="0" rightToLeft="1"/></sheetViews>` +
      `<cols>${widths.map((w, j) => `<col min="${j + 1}" max="${j + 1}" width="${w.toFixed(1)}" customWidth="1"/>`).join("")}</cols><sheetData>${xmlRows}</sheetData></worksheet>`]);
  });
  const enc = new TextEncoder();
  return zipStore(files.map(([n, s]) => [n, enc.encode(s)]));
}
function colorFor(label, i) {
  return val("SELECT 1 FROM categories WHERE name=?", [label]) ? catColor(label) : CAT_PALETTE[i % CAT_PALETTE.length];
}
function buildHtml(data, autoPrint = true) {
  const v = x => typeof x === "number" ? fmt(x) : esc(x);
  const parts = [];
  const cards = (data.cards || []).map(([n, x]) => `<div class="card"><div class="n">${esc(n)}</div><div class="v">${esc(x)}</div></div>`).join("");
  if (cards) parts.push(`<div class="cards">${cards}</div>`);
  const visuals = [], items = (data.donut || []).filter(([, x]) => x > 0);
  if (items.length) {
    const total = items.reduce((t, [, x]) => t + x, 0);
    let acc = 0;
    const stops = [], legend = [];
    items.forEach(([l, x], i) => {
      const col = colorFor(l, i), a0 = acc / total * 100;
      acc += x;
      stops.push(`${col} ${a0.toFixed(3)}% ${(acc / total * 100).toFixed(3)}%`);
      legend.push(`<li><span style="background:${col}"></span>${esc(l)}<b>${(x / total * 100).toFixed(1)}%</b></li>`);
    });
    visuals.push(`<div class="box"><h3>${esc(data.donutTitle || "حسب التصنيف")}</h3><div class="donutwrap"><div class="donut" style="background:conic-gradient(${stops.join(",")})">` +
      `<div class="hole">${fmt(total)}</div></div><ul class="legend">${legend.join("")}</ul></div></div>`);
  }
  if (data.bars && data.bars[1].length) {
    const [title, bars] = data.bars, vmax = Math.max(0, ...bars.map(b => b[1])) || 1;
    visuals.push(`<div class="box"><h3>${esc(title)}</h3>` + bars.map(([l, x]) => `<div class="bar"><span class="bl">${esc(l)}</span><span class="bt">` +
      `<i style="width:${(x / vmax * 100).toFixed(1)}%"></i></span><span class="bv">${fmt(x)}</span></div>`).join("") + "</div>");
  }
  if (visuals.length) parts.push(`<div class="visuals">${visuals.join("")}</div>`);
  for (const t of data.tables || []) {
    parts.push(`<h2>${esc(t.title)}</h2><table><thead><tr>${t.header.map(h => `<th>${esc(h)}</th>`).join("")}</tr></thead><tbody>` +
      t.rows.map((r, i) => `<tr${t.totalLast && i === t.rows.length - 1 ? ' class="total"' : ""}>${r.map(x => `<td>${v(x ?? "")}</td>`).join("")}</tr>`).join("") + "</tbody></table>");
  }
  const now = new Date();
  return `<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>${esc(data.title || APP_NAME)}</title><style>
* { box-sizing: border-box; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
body { font-family: "Segoe UI", Tahoma, Arial, sans-serif; color: #1f2937; margin: 28px; background: #fff; }
header { border-bottom: 3px solid #2563eb; padding-bottom: 10px; margin-bottom: 18px; } header h1 { margin: 0; font-size: 22px; }
header p { margin: 4px 0 0; color: #6b7280; font-size: 13px; }
.cards { display: flex; gap: 10px; flex-wrap: wrap; margin-bottom: 18px; }
.card { flex: 1 1 140px; border: 1px solid #e3e7ee; border-radius: 10px; padding: 10px 14px; }
.card .n { color: #6b7280; font-size: 12px; } .card .v { font-size: 19px; font-weight: 700; margin-top: 2px; }
.visuals { display: flex; gap: 14px; flex-wrap: wrap; margin-bottom: 8px; }
.box { flex: 1 1 320px; border: 1px solid #e3e7ee; border-radius: 10px; padding: 12px 16px; break-inside: avoid; } .box h3 { margin: 0 0 10px; font-size: 14px; }
.donutwrap { display: flex; align-items: center; gap: 18px; } .donut { width: 150px; height: 150px; border-radius: 50%; position: relative; flex: none; }
.hole { position: absolute; inset: 32px; background: #fff; border-radius: 50%; display: flex; align-items: center; justify-content: center; font-weight: 700; font-size: 14px; }
.legend { list-style: none; padding: 0; margin: 0; font-size: 13px; flex: 1; } .legend li { display: flex; align-items: center; gap: 6px; margin: 4px 0; }
.legend span { width: 10px; height: 10px; border-radius: 3px; display: inline-block; } .legend b { margin-inline-start: auto; }
.bar { display: flex; align-items: center; gap: 8px; font-size: 12px; margin: 3px 0; } .bl { width: 110px; color: #6b7280; } .bv { width: 90px; text-align: left; }
.bt { flex: 1; background: #eef1f6; border-radius: 4px; height: 12px; overflow: hidden; } .bt i { display: block; height: 100%; background: #3b82f6; border-radius: 4px; }
h2 { font-size: 15px; margin: 22px 0 8px; } table { width: 100%; border-collapse: collapse; font-size: 13px; }
th { background: #f1f4f9; color: #4b5563; text-align: right; padding: 7px 9px; } td { padding: 6px 9px; border-bottom: 1px solid #eef1f6; }
tr.total td { font-weight: 700; background: #e8effd; color: #1d4ed8; } thead { display: table-header-group; } tr { break-inside: avoid; }
footer { margin-top: 24px; color: #9ca3af; font-size: 11px; }
/* هامش الصفحة صفر حتى لا يطبع المتصفح الرابط والتاريخ في الهوامش؛ والمسافات بفواصل تتكرر في كل صفحة */
@page { size: A4; margin: 0; }
.pg { width: 100%; border-collapse: collapse; } .pg > * > tr > td { padding: 0; border: 0; background: none; }
.pg > tbody > tr { break-inside: auto; } .pg .sp { height: 0; }
@media print { body { margin: 0 14mm; } .pg .sp { height: 12mm; } }
</style></head><body><table class="pg"><thead><tr><td><div class="sp"></div></td></tr></thead>
<tfoot><tr><td><div class="sp"></div></td></tr></tfoot><tbody><tr><td>
<header><h1>${esc(data.title || "")}</h1><p>${esc(data.subtitle || "")}</p></header>
${parts.join("")}<footer>${esc(APP_NAME)} — أُنشئ في ${todayISO()} ${pad(now.getHours())}:${pad(now.getMinutes())}</footer>
</td></tr></tbody></table>
${autoPrint ? '<script>window.addEventListener("load", function () { setTimeout(function () { window.print(); }, 400); });</script>' : ""}</body></html>`;
}
let exportPending = null;
function openExport(getter) {
  exportPending = getter;
  sheet(`${sheetHead("تصدير")}
    <p class="muted" style="margin-top:0">Excel: جداول تفتحها في Excel أو Google Sheets.<br>PDF: تقرير منسّق بالرسوم للطباعة أو الحفظ كملف PDF.</p>
    <button class="btn primary" data-act="exp-xlsx">📊 ملف Excel</button>
    <button class="btn" data-act="exp-pdf">🖨️ تقرير PDF / طباعة</button>`);
}
async function deliverFile(name, bytes, mime) {
  if (ANDROID) { window.androidFileKind = "report"; return ANDROID.saveFile(name, bytesToB64(bytes)); }
  const file = new File([bytes], name, { type: mime });
  if (navigator.canShare && navigator.canShare({ files: [file] })) {
    try { await navigator.share({ files: [file], title: name }); return; } catch (e) { if (e.name === "AbortError") return; }
  }
  const a = document.createElement("a");
  a.href = URL.createObjectURL(file); a.download = name;
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 10000);
  toast("تم تنزيل الملف ✓");
}
async function runExport(kind) {
  const data = exportPending && exportPending();
  closeSheet();
  if (!data) return;
  const stamp = todayISO();
  if (kind === "xlsx") {
    const sheets = [];
    if (data.cards && data.cards.length) sheets.push(["الملخص", ["البند", "القيمة"], data.cards]);
    for (const t of data.tables) sheets.push([t.title, t.header, t.rows]);
    return deliverFile(`${data.name}_${stamp}.xlsx`, buildXlsx(sheets), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet");
  }
  if (ANDROID && ANDROID.printHtml) return ANDROID.printHtml(data.title, buildHtml(data, false));
  const html = buildHtml(data, true);
  const w = window.open(URL.createObjectURL(new Blob([html], { type: "text/html" })), "_blank");
  if (!w) deliverFile(`${data.name}_${stamp}.html`, new TextEncoder().encode(html), "text/html");
}

/* ================================================================ صفحات «المزيد» */
Object.assign(state, { wseg: "acc", rep: null, year: "" });
const SUB_PAGES = {
  reports: { title: "التقارير", icon: "📊", render: () => renderReports(), desc: "المصروفات حسب الفترة والتصنيف والضرورة" },
  monthly: { title: "الملخص الشهري", icon: "📅", render: () => renderMonthly(), desc: "الدخل والمصروفات لكل شهر في السنة" },
  cats: { title: "التصنيفات والميزانيات", icon: "🏷️", render: () => renderCats(), desc: "التصنيفات وأصنافها وميزانية كل تصنيف" },
  rec: { title: "العمليات المتكررة", icon: "🔁", render: () => renderRec(), desc: "الراتب والإيجار والأقساط — تُسجَّل تلقائياً كل شهر" },
  proj: { title: "المشاريع", icon: "🏗️", render: () => renderProj(), desc: "بناء، تجهيز، سفر... بميزانية مستقلة" },
  zakat: { title: "الزكاة والصدقة", icon: "🤲", render: () => renderZakat(), desc: "حاسبة الزكاة على المذهب المالكي، والسجل والتذكير" },
  settings: { title: "الإعدادات", icon: "⚙️", render: () => renderSettings(), desc: "العملة والميزانية والنسخ الاحتياطي والأمان" },
};
function renderMore() {
  return `<p class="muted" style="margin:0 2px 10px">${todayLabel()}</p>
    <div class="list">${Object.entries(SUB_PAGES).map(([k, p]) => `<button class="tx" data-act="tab" data-tab="${k}">
      <div class="ic">${p.icon}</div><div class="body"><div class="t">${p.title}</div><div class="s">${p.desc}</div></div>
      <div class="a muted">‹</div></button>`).join("")}</div>`;
}
const exportBtn = what => `<button class="btn" data-act="export-data" data-what="${what}">⬆️ تصدير (Excel / PDF)</button>`;
const statGrid = items => `<div class="stats">${items.map(([n, v, cls]) => `<div class="st"><div class="n">${n}</div><div class="v ${cls || ""}">${v}</div></div>`).join("")}</div>`;
function barsHtml(items, color) {   // رسم أعمدة أفقية بسيط
  const vmax = Math.max(0, ...items.map(i => i[1])) || 1;
  return items.map(([l, v]) => `<div class="hbar"><span class="bl">${esc(l)}</span><span class="bt"><i style="width:${v / vmax * 100}%;${color ? `background:${color}` : ""}"></i></span>
    <span class="bv">${N(v)}</span></div>`).join("");
}

/* ---------- التصنيفات والميزانيات */
function renderCats() {
  const [s, e] = monthRange(todayISO().slice(0, 7));
  const spent = new Map(q("SELECT category_id, SUM(amount) FROM expenses WHERE date BETWEEN ? AND ? AND exceptional = 0 GROUP BY category_id", [s, e]));
  const counts = new Map(q("SELECT category_id, COUNT(*) FROM expenses GROUP BY category_id"));
  const cats = categories();
  return `<p class="muted" style="margin:0 2px 10px">ميزانية التصنيف شهرية، وتُقارن بمصروفاته العادية (دون الاستثنائية). المعروض: ${ymLabel(todayISO().slice(0, 7))}.</p>
    <div class="card"><h3>التصنيفات (${cats.length}) <a href="#" data-act="cat-new">+ تصنيف</a></h3>
    ${cats.map(c => {
      const sp = spent.get(c.id) || 0, over = c.budget > 0 && sp > c.budget;
      return `<button class="catrow" data-act="cat" data-id="${c.id}" style="width:100%;text-align:right">
        <div class="ic" style="box-shadow:inset 0 -3px 0 ${catColor(c.name)}">${catIcon(c.name)}</div>
        <div class="nm">${esc(c.name)} <span class="muted" style="font-weight:400">${c.subs.length ? `• ${c.subs.length} أصناف` : ""} • ${counts.get(c.id) || 0} عملية</span></div>
        <div class="am">${c.budget > 0 ? `<span class="${over ? "danger" : ""}">${N(sp)}</span> <span class="muted">/ ${N(c.budget)}</span>` : `<span class="muted" style="font-weight:400">${sp ? N(sp) : "بدون ميزانية"}</span>`}</div>
        ${c.budget > 0 ? `<div class="bar"><i class="${over ? "over" : ""}" style="width:${Math.min(sp / c.budget * 100, 100)}%"></i></div>` : ""}</button>`;
    }).join("")}</div>`;
}
function openCat(id) {
  const c = id ? categories().find(x => x.id === id) : { name: "", budget: 0, subs: [] };
  if (!c) return;
  const uses = id ? new Map(q("SELECT sub_id, COUNT(*) FROM expenses WHERE sub_id IS NOT NULL GROUP BY sub_id")) : new Map();
  sheet(`${sheetHead(id ? "تعديل التصنيف" : "تصنيف جديد")}
    <div class="lbl">الاسم</div><input id="c-name" value="${esc(c.name)}" placeholder="مثال: طعام وشراب" style="width:100%">
    <div class="lbl">الميزانية الشهرية للتصنيف</div><input id="c-bud" inputmode="decimal" value="${c.budget || ""}" placeholder="0 = بدون" style="width:100%">
    <button class="btn primary" data-act="cat-save" data-id="${id || ""}">${id ? "حفظ" : "إضافة"}</button>
    ${id ? `<div class="lbl" style="margin-top:18px">الأصناف</div>
      <div class="list" style="box-shadow:none;border:1px solid var(--border)">${c.subs.map(s => `<div class="tx"><div class="body"><div class="t">${esc(s.name)}</div>
        <div class="s">${uses.get(s.id) || 0} عملية</div></div>
        <button class="chip sm" data-act="sub-ren" data-id="${s.id}" data-cat="${id}">تعديل</button>
        <button class="chip sm danger" data-act="sub-del" data-id="${s.id}" data-cat="${id}">حذف</button></div>`).join("") || `<div class="muted" style="padding:10px 14px">لا توجد أصناف.</div>`}</div>
      <div style="display:flex;gap:8px;margin-top:8px"><input id="c-sub" placeholder="صنف جديد (مثال: بقالة)" style="flex:1;min-width:0">
        <button class="chip" data-act="sub-add" data-cat="${id}">+ إضافة</button></div>
      <button class="btn danger" data-act="cat-del" data-id="${id}">حذف التصنيف</button>` : ""}`);
}
async function saveCat(id) {
  const name = $("#c-name").value.trim(), budget = parseNum($("#c-bud").value);
  if (!name) return toast("اكتب اسم التصنيف", true);
  if (budget == null) return toast("أدخل رقماً صحيحاً للميزانية (0 = بدون)", true);
  try {
    if (id) run("UPDATE categories SET name=?, budget=? WHERE id=?", [name, budget, id]);
    else run("INSERT INTO categories(name, budget, necessary) VALUES (?,?,1)", [name, budget]);
  } catch (e) { return toast(id ? "هذا الاسم مستخدم لتصنيف آخر" : "هذا التصنيف موجود مسبقاً", true); }
  await persist();
  const nid = id || val("SELECT id FROM categories WHERE name=?", [name]);
  render(); openCat(nid); toast("تم حفظ التصنيف ✓");
}
async function deleteCat(id) {
  const used = val("SELECT COUNT(*) FROM expenses WHERE category_id=?", [id]) + val("SELECT COUNT(*) FROM recurring WHERE category_id=?", [id]);
  if (used) return toast("لا يمكن حذف تصنيف مرتبط بمصروفات أو عمليات متكررة.<br>عدّل تصنيف تلك العمليات أولاً، أو أعد تسمية هذا التصنيف.", true, 6000);
  const name = val("SELECT name FROM categories WHERE id=?", [id]);
  if (!confirm(`حذف تصنيف «${name}» وكل أصنافه؟`)) return;
  run("DELETE FROM subcategories WHERE category_id=?", [id]);
  run("DELETE FROM categories WHERE id=?", [id]);
  await persist(); closeSheet(); render(); toast("تم حذف التصنيف");
}
async function subAction(act, sid, cid) {
  try {
    if (act === "sub-add") {
      const name = $("#c-sub").value.trim();
      if (!name) return;
      run("INSERT INTO subcategories(category_id, name) VALUES (?,?)", [cid, name]);
    } else if (act === "sub-ren") {
      const old = val("SELECT name FROM subcategories WHERE id=?", [sid]);
      const name = (prompt("الاسم الجديد للصنف:", old) || "").trim();
      if (!name || name === old) return;
      run("UPDATE subcategories SET name=? WHERE id=?", [name, sid]);
    } else {
      const n = val("SELECT COUNT(*) FROM expenses WHERE sub_id=?", [sid]);
      if (!confirm("حذف هذا الصنف؟" + (n ? `\nسيُزال من ${n} عملية (تبقى العمليات ضمن التصنيف نفسه).` : ""))) return;
      run("UPDATE expenses SET sub_id=NULL WHERE sub_id=?", [sid]);
      run("UPDATE recurring SET sub_id=NULL WHERE sub_id=?", [sid]);
      run("DELETE FROM subcategories WHERE id=?", [sid]);
    }
  } catch (e) { return toast(act === "sub-add" ? "هذا الصنف موجود مسبقاً في هذا التصنيف" : "هذا الاسم مستخدم لصنف آخر في التصنيف نفسه", true); }
  await persist(); render(); openCat(cid);
}

/* ---------- العمليات المتكررة */
function recTitle(r) { return r[1] === "income" ? (r[6] || "دخل") : r[12] + (r[13] ? ` › ${r[13]}` : ""); }
function renderRec() {
  const rows = recurringRows();
  return `<p class="muted" style="margin:0 2px 10px">تُسجَّل العملية تلقائياً في يومها من كل شهر عند فتح التطبيق، ومعها الأقساط حتى يكتمل عددها.</p>
    <div class="card"><h3>العمليات المتكررة (${rows.length}) <a href="#" data-act="rec-new">+ عملية</a></h3>
    ${rows.length ? `<div class="list" style="box-shadow:none;margin:0 -4px">${rows.map(r => {
      const inc = r[1] === "income", done = r[14] && r[15] >= r[14];
      const status = done ? "✓ اكتملت الأقساط" : r[11] ? "فعّالة" : "⏸ موقوفة";
      return `<button class="tx" data-act="rec" data-id="${r[0]}" style="${r[11] && !done ? "" : "opacity:.6"}">
        <div class="ic ${inc ? "inc" : ""}">${inc ? "💰" : catIcon(r[12])}</div>
        <div class="body"><div class="t">${esc(recTitle(r))}${r[14] ? `<span class="tag">قسط ${r[15]} من ${r[14]}</span>` : ""}</div>
        <div class="s">يوم ${r[8]} من كل شهر • ${status}${r[10] ? ` • آخر تسجيل: ${ymLabel(r[10])}` : ` • يبدأ ${ymLabel(r[9])}`}</div></div>
        <div class="a ${inc ? "inc" : ""}">${inc ? S(r[2], true) : N(r[2])}</div></button>`;
    }).join("")}</div>` : `<div class="empty"><div class="e">🔁</div>لا توجد عمليات متكررة.<br>أضف الراتب أو الإيجار أو قسطاً شهرياً.</div>`}</div>`;
}
const rform = {};
function openRec(id) {
  const r = id ? recurringRows().find(x => x[0] === id) : null;
  const cats = categories();
  Object.assign(rform, r ? { id, kind: r[1], amount: g6(r[2]), cat: r[3], sub: r[4], nec: r[5], source: r[6], note: r[7] || "", day: String(r[8]),
      start: r[9], count: r[14] ? String(r[14]) : "", acc: r[16] || defaultAccount(), active: r[11] }
    : { id: null, kind: "expense", amount: "", cat: (cats.find(c => c.name !== "أخرى") || cats[0] || {}).id, sub: null, nec: 1, source: "",
      note: "", day: String(+todayISO().slice(8)), start: todayISO().slice(0, 7), count: "", acc: defaultAccount(), active: 1 });
  drawRec();
}
function readRec() {
  const g = id => document.getElementById(id);
  for (const [k, el] of [["amount", "r-amount"], ["source", "r-source"], ["note", "r-note"], ["day", "r-day"], ["start", "r-start"], ["count", "r-count"]])
    if (g(el)) rform[k] = g(el).value;
  if (g("r-acc")) rform.acc = +g("r-acc").value;
}
function drawRec() {
  const cats = categories(), cat = cats.find(c => c.id === rform.cat), exp = rform.kind === "expense";
  sheet(`${sheetHead(rform.id ? "تعديل عملية متكررة" : "عملية متكررة جديدة")}
    <div class="seg"><button class="${exp ? "on" : ""}" data-act="r-kind" data-v="expense">مصروف</button>
      <button class="${exp ? "" : "on"}" data-act="r-kind" data-v="income">دخل</button></div>
    <input id="r-amount" class="amount" inputmode="decimal" placeholder="0.00" value="${esc(rform.amount)}" autocomplete="off">
    ${exp ? `<div class="lbl">التصنيف</div><div class="chips">${cats.map(c =>
        `<button class="chip ${c.id === rform.cat ? "on" : ""}" data-act="r-cat" data-id="${c.id}">${catIcon(c.name)} ${esc(c.name)}</button>`).join("")}</div>
      ${cat && cat.subs.length ? `<div class="lbl">الصنف</div><div class="chips"><button class="chip sm ${!rform.sub ? "on" : ""}" data-act="r-sub" data-id="">بدون</button>${cat.subs.map(s =>
        `<button class="chip sm ${s.id === rform.sub ? "on" : ""}" data-act="r-sub" data-id="${s.id}">${esc(s.name)}</button>`).join("")}</div>` : ""}
      <div class="lbl">النوع</div><div class="seg" style="margin:0"><button class="${rform.nec === 1 ? "on" : ""}" data-act="r-nec" data-v="1">ضروري</button>
        <button class="${rform.nec === 0 ? "on" : ""}" data-act="r-nec" data-v="0">غير ضروري</button></div>`
    : `<div class="lbl">المصدر</div><input id="r-source" list="r-src-list" value="${esc(rform.source)}" placeholder="مثال: راتب" style="width:100%">
       <datalist id="r-src-list">${incomeSources().map(s => `<option value="${esc(s)}">`).join("")}</datalist>`}
    <div class="two" style="margin-top:4px"><div><div class="lbl">يوم الشهر (1–31)</div><input id="r-day" inputmode="numeric" value="${esc(rform.day)}"></div>
      <div><div class="lbl">يبدأ من شهر</div><input id="r-start" type="month" value="${esc(rform.start)}"></div></div>
    <div class="two"><div><div class="lbl">عدد الأقساط (اختياري)</div><input id="r-count" inputmode="numeric" value="${esc(rform.count)}" placeholder="بلا نهاية"></div>
      <div><div class="lbl">الحساب</div><select id="r-acc">${accounts().map(a => `<option value="${a.id}" ${a.id === rform.acc ? "selected" : ""}>${esc(a.name)}</option>`).join("")}</select></div></div>
    <div class="lbl">ملاحظة</div><input id="r-note" value="${esc(rform.note)}" placeholder="اختياري" style="width:100%">
    <button class="btn primary" data-act="rec-save">${rform.id ? "حفظ التعديل" : "إضافة"}</button>
    ${rform.id ? `<div class="btn-row"><button class="btn" data-act="rec-toggle">${rform.active ? "⏸ إيقاف مؤقت" : "▶️ استئناف"}</button>
      <button class="btn danger" data-act="rec-del">حذف</button></div>` : ""}`);
}
async function saveRec() {
  readRec();
  const amount = parseAmount(rform.amount);
  if (!amount) return toast("أدخل مبلغاً صحيحاً أكبر من صفر", true);
  const day = Number(rform.day);
  if (!Number.isInteger(day) || day < 1 || day > 31) return toast("يوم الشهر يجب أن يكون بين 1 و 31", true);
  const start = (rform.start || "").trim();
  if (!validYm(start)) return toast("اختر شهر البداية", true);
  let count = String(rform.count || "").trim();
  count = count ? Number(count) : null;
  if (count !== null && (!Number.isInteger(count) || count < 1)) return toast("عدد الأقساط يجب أن يكون رقماً صحيحاً (1 أو أكثر)، أو اتركه فارغاً", true);
  const rec = { kind: rform.kind, amount, category_id: null, sub_id: null, necessary: 1, source: "", note: rform.note.trim(), day,
    start_month: start, total_count: count, account_id: rform.acc || defaultAccount() };
  if (rform.kind === "expense") {
    if (!rform.cat) return toast("اختر تصنيفاً", true);
    Object.assign(rec, { category_id: rform.cat, sub_id: rform.sub || null, necessary: rform.nec });
  } else {
    rec.source = rform.source.trim();
    if (!rec.source) return toast("اكتب مصدر الدخل (مثال: راتب)", true);
  }
  const F = ["kind", "amount", "category_id", "sub_id", "necessary", "source", "note", "day", "start_month", "total_count", "account_id"];
  if (rform.id) run(`UPDATE recurring SET ${F.map(k => k + "=?").join(", ")} WHERE id=?`, [...F.map(k => rec[k]), rform.id]);
  else run(`INSERT INTO recurring(${F.join(", ")}) VALUES (${F.map(() => "?").join(", ")})`, F.map(k => rec[k]));
  const n = applyRecurring();
  await persist(); closeSheet(); render();
  toast(n ? `تم الحفظ، وسُجّلت ${n} عملية مستحقة حتى اليوم ✓` : "تم حفظ العملية المتكررة ✓", false, 4500);
}

/* ---------- المشاريع */
function renderProj() {
  const rows = projects();
  const item = p => {
    const [id, name, budget, start, closed, , spent, n] = p, over = budget > 0 && spent > budget;
    return `<button class="catrow" data-act="proj" data-id="${id}" style="width:100%;text-align:right">
      <div class="ic">${closed ? "✅" : "🏗️"}</div>
      <div class="nm">${esc(name)} <span class="muted" style="font-weight:400">• ${n} دفعة • بدأ ${start}</span></div>
      <div class="am">${N(spent)}${budget > 0 ? ` <span class="muted">/ ${N(budget)}</span>` : ""}</div>
      ${budget > 0 ? `<div class="bar"><i class="${over ? "over" : ""}" style="width:${Math.min(spent / budget * 100, 100)}%"></i></div>` : ""}</button>`;
  };
  const open = rows.filter(p => !p[4]), done = rows.filter(p => p[4]);
  return `<p class="muted" style="margin:0 2px 10px">للمصروفات الكبيرة ذات الهدف الواحد. اختر المشروع في خانة «المشروع» عند إضافة مصروف، فيُحسب استثنائياً ولا يؤثر على ميزانيتك الشهرية.</p>
    <div class="card"><h3>المشاريع الجارية <a href="#" data-act="proj-new">+ مشروع</a></h3>
      ${open.map(item).join("") || `<div class="empty" style="padding:20px"><div class="e">🏗️</div>لا توجد مشاريع جارية.</div>`}</div>
    ${done.length ? `<div class="card"><h3>المشاريع المكتملة</h3>${done.map(item).join("")}</div>` : ""}`;
}
function openProjForm(id) {
  const p = id ? projects().find(x => x[0] === id) : [null, "", 0, todayISO(), 0, ""];
  sheet(`${sheetHead(id ? "تعديل المشروع" : "مشروع جديد")}
    <div class="lbl">اسم المشروع</div><input id="p-name" value="${esc(p[1])}" placeholder="مثال: بناء البيت" style="width:100%">
    <div class="two"><div><div class="lbl">الميزانية</div><input id="p-bud" inputmode="decimal" value="${p[2] || ""}" placeholder="0 = بدون حد"></div>
      <div><div class="lbl">تاريخ البداية</div><input id="p-start" type="date" value="${p[3]}"></div></div>
    <div class="lbl">ملاحظة</div><input id="p-note" value="${esc(p[5] || "")}" placeholder="اختياري" style="width:100%">
    <button class="btn primary" data-act="proj-save" data-id="${id || ""}">${id ? "حفظ التعديل" : "إنشاء المشروع"}</button>`);
}
async function saveProj(id) {
  const name = $("#p-name").value.trim(), budget = parseNum($("#p-bud").value), start = $("#p-start").value, note = $("#p-note").value.trim();
  if (!name) return toast("اكتب اسم المشروع", true);
  if (budget == null) return toast("أدخل رقماً صحيحاً للميزانية (0 = بدون حد)", true);
  if (!validDate(start)) return toast("اختر تاريخ البداية", true);
  try {
    if (id) run("UPDATE projects SET name=?, budget=?, start_date=?, note=? WHERE id=?", [name, budget, start, note, id]);
    else run("INSERT INTO projects(name, budget, start_date, note) VALUES (?,?,?,?)", [name, budget, start, note]);
  } catch (e) { return toast(id ? "يوجد مشروع آخر بهذا الاسم" : "يوجد مشروع بهذا الاسم", true); }
  await persist(); render();
  openProj(id || val("SELECT id FROM projects WHERE name=?", [name]));
  toast(id ? "تم حفظ المشروع ✓" : "تم إنشاء المشروع — اختره من خانة «المشروع» عند إضافة دفعاته", false, 4500);
}
function openProj(id) {
  const p = projects().find(x => x[0] === id);
  if (!p) return closeSheet();
  const [, name, budget, start, closed, note, spent, n, last, doneDate] = p;
  let dates = `بدأ في ${start}` + (closed && doneDate ? ` • اكتمل في ${doneDate} (${daysBetween(start, doneDate) + 1} يوم)` : "");
  let stats, pctLine = "";
  if (budget > 0) {
    const pct = spent / budget * 100, over = spent > budget, diff = budget - spent;
    stats = [["الميزانية", N(budget)], [closed ? "التكلفة النهائية" : "المصروف حتى الآن", N(spent)],
      closed ? [over ? "تجاوز الميزانية" : "الوفر من الميزانية", N(Math.abs(diff)), over ? "danger" : "success"] : ["المتبقي", S(diff), over ? "danger" : "success"]];
    pctLine = `<div class="bar"><i class="${over ? "over" : ""}" style="width:${Math.min(pct, 100)}%"></i></div>
      <div class="muted ${over ? "danger" : ""}" style="margin-top:4px">${closed ? (over ? `اكتمل بتجاوز ${Math.round(pct - 100)}% عن الميزانية` : `اكتمل بـ ${Math.round(pct)}% من الميزانية`) : `${Math.round(pct)}% من الميزانية`}</div>`;
  } else stats = [["الميزانية", "بدون حد"], [closed ? "التكلفة النهائية" : "المصروف حتى الآن", N(spent)], ["المتبقي", "—"]];
  const cats = reportByCategory({ project: id });
  const pays = expenseRows({ project: id });
  sheet(`${sheetHead(`${closed ? "✅" : "🏗️"} ${esc(name)}`)}
    <p class="muted" style="margin-top:0">${dates} • عدد الدفعات: ${n} • آخر دفعة: ${last || "—"}${note ? `<br>${esc(note)}` : ""}</p>
    ${statGrid(stats)}${pctLine}
    ${cats.length ? `<div class="lbl">البنود</div>${cats.map(c => `<div class="acc"><div class="n">${catIcon(c.name)} ${esc(c.name)} <span class="muted">(${c.n})</span></div>
      <div class="b">${N(c.total)} <span class="muted">${spent ? Math.round(c.total / spent * 100) : 0}%</span></div></div>
      ${c.subs.some(x => x[0]) ? c.subs.map(([sn, k, st]) => `<div class="acc" style="padding:4px 14px 4px 0"><div class="k">↳ ${esc(sn || "بدون صنف")} (${k})</div><div class="k">${N(st)}</div></div>`).join("") : ""}`).join("")}` : ""}
    <div class="lbl">الدفعات</div>
    ${pays.length ? `<div class="list" style="box-shadow:none;border:1px solid var(--border)">${pays.map(r => `<button class="tx" data-act="edit" data-kind="exp" data-id="${r[0]}">
      <div class="body"><div class="t">${esc(r[3] + (r[4] ? ` › ${r[4]}` : ""))}</div><div class="s">${r[1]}${r[6] ? ` — ${esc(r[6])}` : ""}</div></div>
      <div class="a">${N(r[2])}</div></button>`).join("")}</div>`
      : `<p class="muted">لا توجد دفعات بعد. أضف مصروفاً واختر هذا المشروع في خانة «المشروع».</p>`}
    <div class="btn-row"><button class="btn" data-act="proj-edit" data-id="${id}">تعديل</button>
      <button class="btn" data-act="${closed ? "proj-reopen" : "proj-done"}" data-id="${id}">${closed ? "↺ إعادة فتح" : "✓ تحديد كمكتمل"}</button></div>
    <button class="btn" data-act="export-data" data-what="proj" data-id="${id}">⬆️ تصدير تقرير المشروع</button>
    <button class="btn danger" data-act="proj-del" data-id="${id}">حذف المشروع</button>`);
}
function openProjDone(id) {
  const p = projects().find(x => x[0] === id);
  sheet(`${sheetHead("تحديد المشروع كمكتمل")}
    <p class="muted" style="margin-top:0">التكلفة النهائية لمشروع «${esc(p[1])}»: ${money(p[6])}${p[2] ? `<br>من ميزانية ${money(p[2])}` : ""}<br>
      لن يظهر المشروع بعد ذلك في قائمة الاختيار عند إدخال المصروفات، ويمكنك إعادة فتحه في أي وقت.</p>
    <div class="lbl">تاريخ الاكتمال</div><input id="p-done" type="date" value="${p[8] || todayISO()}" style="width:100%">
    <button class="btn primary" data-act="proj-done-save" data-id="${id}">تأكيد</button>`);
}

/* ---------- التقارير */
function reportPreset(name) {
  const t = todayISO(), [y, m, d] = t.split("-").map(Number), first = t.slice(0, 8) + "01";
  let s, e, p;
  if (name === "اليوم") [s, e, p] = [t, t, "يومي"];
  else if (name === "هذا الأسبوع") { s = addDays(t, -((new Date(y, m - 1, d).getDay() + 1) % 7)); e = addDays(s, 6); p = "يومي"; }   // الأسبوع يبدأ السبت
  else if (name === "هذا الشهر") [s, e, p] = [...monthRange(t.slice(0, 7)), "يومي"];
  else if (name === "الشهر الماضي") [s, e, p] = [...monthRange(ymAdd(t.slice(0, 7), -1)), "يومي"];
  else if (name === "آخر 3 أشهر" || name === "آخر 6 أشهر") { s = ymAdd(t.slice(0, 7), -((name.includes("3") ? 3 : 6) - 1)) + "-01"; e = t; p = "شهري"; }
  else if (name === "هذه السنة") [s, e, p] = [`${y}-01-01`, `${y}-12-31`, "شهري"];
  else if (name === "السنة الماضية") [s, e, p] = [`${y - 1}-01-01`, `${y - 1}-12-31`, "شهري"];
  else { const [lo, hi] = dateBounds() || []; s = lo || t; e = hi || t; p = daysBetween(s, e) > 730 ? "سنوي" : "شهري"; }
  Object.assign(state.rep, { from: s, to: e, period: p, preset: name });
  void first;
}
const REPORT_PRESETS = ["اليوم", "هذا الأسبوع", "هذا الشهر", "الشهر الماضي", "آخر 3 أشهر", "آخر 6 أشهر", "هذه السنة", "السنة الماضية", "كل الفترات"];
function reportCompute() {
  const r = state.rep;
  let s = r.from, e = r.to;
  if (s > e) [s, e] = [e, s];
  const days = daysBetween(s, e) + 1, cid = r.cat || null, nec = r.nec === "" ? null : +r.nec, exc = r.incl ? null : 0;
  const per = reportByPeriod(r.period, s, e, cid, nec, exc), cats = reportByCategory({ start: s, end: e, cid, nec, exc });
  const excRows = expenseRows({ start: s, end: e, cid, nec, exc: 1 }), excSum = excRows.reduce((t, x) => t + x[2], 0);
  const total = cats.reduce((t, c) => t + c.total, 0), count = cats.reduce((t, c) => t + c.n, 0);
  const nsum = per.reduce((t, p) => t + p[3], 0), usum = per.reduce((t, p) => t + p[4], 0);
  const net = sumIncome(s, e) - sumExpenses({ start: s, end: e });
  const filt = [r.cat ? val("SELECT name FROM categories WHERE id=?", [r.cat]) : null, r.nec === "" ? null : NEC_LABELS[r.nec]].filter(Boolean);
  return { s, e, days, cid, nec, exc, per, cats, excRows, excSum, total, count, nsum, usum, net, filt, period: r.period };
}
function renderReports() {
  if (!state.rep) { state.rep = { cat: 0, nec: "", incl: false }; reportPreset("هذا الشهر"); }
  const r = state.rep, d = reportCompute(), pct = v => d.total ? ` <span class="muted">(${Math.round(v / d.total * 100)}%)</span>` : "";
  const cats = categories();
  const labels = d.per.map(([k]) => r.period === "يومي" || r.period === "أسبوعي" ? k.slice(5) : r.period === "شهري" ? `${MONTHS[+k.slice(5, 7) - 1]} ${k.slice(2, 4)}` : k);
  return `<div class="chips" style="margin-bottom:10px">${REPORT_PRESETS.map(p => `<button class="chip sm ${r.preset === p ? "on" : ""}" data-act="rp-preset" data-v="${p}">${p}</button>`).join("")}</div>
    <div class="card">
      <div class="two"><div><div class="lbl" style="margin-top:0">من</div><input id="rp-from" type="date" value="${r.from}"></div>
        <div><div class="lbl" style="margin-top:0">إلى</div><input id="rp-to" type="date" value="${r.to}"></div></div>
      <div class="two"><div><div class="lbl">التجميع</div><select id="rp-period">${Object.keys(PERIOD_EXPR).map(p => `<option ${p === r.period ? "selected" : ""}>${p}</option>`).join("")}</select></div>
        <div><div class="lbl">الضرورة</div><select id="rp-nec"><option value="">الكل</option><option value="1" ${r.nec === "1" ? "selected" : ""}>ضروري</option>
          <option value="0" ${r.nec === "0" ? "selected" : ""}>غير ضروري</option></select></div></div>
      <div class="lbl">التصنيف</div><select id="rp-cat" style="width:100%"><option value="0">كل التصنيفات</option>${cats.map(c => `<option value="${c.id}" ${c.id === r.cat ? "selected" : ""}>${catIcon(c.name)} ${esc(c.name)}</option>`).join("")}</select>
      <label class="switch">تضمين المصروفات الاستثنائية في الأرقام<input type="checkbox" id="rp-incl" ${r.incl ? "checked" : ""}></label>
      <p class="muted" style="margin:0">من ${d.s} إلى ${d.e} (${d.days} يوم) • ${d.count} عملية${d.filt.length ? ` • تصفية: ${esc(d.filt.join(" / "))}` : ""}${d.exc === 0 && d.excSum ? " • الاستثنائية مستبعدة" : ""}</p></div>
    ${statGrid([["إجمالي المصروفات", money(d.total)], ["المتوسط اليومي", money(d.total / d.days)], ["ضروري", N(d.nsum) + pct(d.nsum)],
      ["غير ضروري", N(d.usum) + pct(d.usum), d.usum ? "warn" : ""], ["الاستثنائية", money(d.excSum), d.excSum ? "exc" : ""],
      ["الصافي (الدخل − كل المصروفات)", money(d.net), d.net < 0 ? "danger" : "success"]])}
    <div class="card"><h3>حسب التصنيف</h3>${d.cats.length ? d.cats.map(c => `<div class="catrow"><div class="ic" style="box-shadow:inset 0 -3px 0 ${catColor(c.name)}">${catIcon(c.name)}</div>
      <div class="nm">${esc(c.name)} <span class="muted" style="font-weight:400">(${c.n}) • ${(c.total / d.total * 100).toFixed(1)}%</span></div><div class="am">${N(c.total)}</div>
      <div class="bar"><i style="width:${c.total / d.cats[0].total * 100}%;background:${catColor(c.name)}"></i></div></div>
      ${c.subs.some(x => x[0]) ? c.subs.map(([sn, k, st]) => `<div class="acc" style="padding:3px 44px 3px 0"><div class="k">↳ ${esc(sn || "بدون صنف")} (${k})</div><div class="k">${N(st)} • ${Math.round(st / c.total * 100)}%</div></div>`).join("") : ""}`).join("")
      : `<div class="empty" style="padding:20px">لا توجد مصروفات في هذه الفترة.</div>`}</div>
    ${d.per.length ? `<div class="card"><h3>المصروفات (${d.period})</h3>${barsHtml(d.per.map((p, i) => [labels[i], p[2]]))}</div>
    <div class="card"><h3>حسب الفترة</h3><div class="tbl"><table><thead><tr><th>الفترة</th><th>العدد</th><th>الإجمالي</th><th>ضروري</th><th>غير ضروري</th><th>أعلى مصروف</th></tr></thead>
      <tbody>${d.per.map(([k, n, a, ns, us, mx]) => `<tr><td>${esc(periodLabel(d.period, k))}</td><td>${n}</td><td>${N(a)}</td><td>${N(ns)}</td><td>${N(us)}</td><td>${N(mx)}</td></tr>`).join("")}</tbody></table></div></div>` : ""}
    ${d.excRows.length ? `<div class="card"><h3>المصروفات الاستثنائية</h3>${d.excRows.map(x => `<div class="acc"><div><div class="n">${esc(x[3] + (x[4] ? ` › ${x[4]}` : ""))}</div>
      <div class="k">${x[1]}${x[12] ? ` • مشروع ${esc(x[12])}` : ""}${x[6] ? ` — ${esc(x[6])}` : ""}</div></div><div class="b">${N(x[2])}</div></div>`).join("")}</div>` : ""}
    ${exportBtn("rep")}`;
}
function reportData() {
  const d = reportCompute(), catRows = [];
  for (const c of d.cats) {
    catRows.push([c.name, "", c.n, c.total, d.total ? Math.round(c.total / d.total * 1000) / 10 : 0]);
    if (c.subs.some(x => x[0])) for (const [sn, k, st] of c.subs) catRows.push([c.name, sn || "بدون صنف", k, st, Math.round(st / c.total * 1000) / 10]);
  }
  const tables = [
    { title: "حسب الفترة", header: ["الفترة", "العدد", "الإجمالي", "ضروري", "غير ضروري", "أعلى مصروف"], rows: d.per.map(([k, ...x]) => [periodLabel(d.period, k), ...x]) },
    { title: "حسب التصنيف والصنف", header: ["التصنيف", "الصنف", "العدد", "المبلغ", "النسبة %"], rows: catRows },
    { title: "حسب الضرورة", header: ["النوع", "المبلغ", "النسبة %"], rows: [["ضروري", d.nsum, d.total ? Math.round(d.nsum / d.total * 1000) / 10 : 0],
      ["غير ضروري", d.usum, d.total ? Math.round(d.usum / d.total * 1000) / 10 : 0]] },
    { title: "المصروفات الاستثنائية", header: ["التاريخ", "المبلغ", "التصنيف", "الصنف", "المشروع", "ملاحظة"], rows: d.excRows.map(r => [r[1], r[2], r[3], r[4], r[12], r[6]]) },
    { title: "تفاصيل العمليات", header: ["التاريخ", "المبلغ", "التصنيف", "الصنف", "الضرورة", "ملاحظة"],
      rows: expenseRows({ start: d.s, end: d.e, cid: d.cid, nec: d.nec, exc: d.exc }).map(r => [r[1], r[2], r[3], r[4], NEC_LABELS[r[5]], r[6]]) },
  ];
  if (!d.excRows.length) tables.splice(3, 1);
  return { name: "report", title: "تقرير المصروفات",
    subtitle: `من ${d.s} إلى ${d.e} (${d.days} يوم) — التجميع: ${d.period}` + (d.filt.length ? ` — تصفية: ${d.filt.join(" / ")}` : "") +
      (d.exc === 0 && d.excSum ? " — المصروفات الاستثنائية مستبعدة من الأرقام" : ""),
    cards: [["إجمالي المصروفات", moneyTxt(d.total)], ["المتوسط اليومي", moneyTxt(d.total / d.days)], ["ضروري", moneyTxt(d.nsum)], ["غير ضروري", moneyTxt(d.usum)],
      ["المصروفات الاستثنائية" + (d.exc == null ? "" : " (مستبعدة)"), moneyTxt(d.excSum)], ["الصافي (الدخل − كل المصروفات)", moneyTxt(d.net)]],
    donut: d.cats.map(c => [c.name, c.total]), donutTitle: "توزيع المصروفات على التصنيفات",
    bars: [`المصروفات (${d.period})`, d.per.map(p => [periodLabel(d.period, p[0]), p[2]])], tables };
}

/* ---------- الملخص الشهري */
function renderMonthly() {
  const ys = years();
  if (!ys.includes(state.year)) state.year = todayISO().slice(0, 4);
  const d = monthlyData(state.year), t = d.total;
  return `<div class="card" style="display:flex;align-items:center;justify-content:space-between"><b>السنة</b>
      <select id="mo-year" style="width:50%">${ys.map(y => `<option ${y === state.year ? "selected" : ""}>${y}</option>`).join("")}</select></div>
    ${statGrid([["دخل السنة", money(t[1]), "success"], ["مصروفات السنة", money(t[2])], ["منها استثنائية", money(t[3]), t[3] ? "exc" : ""],
      ["الصافي", money(t[4]), t[4] < 0 ? "danger" : ""], ["المحوَّل للاستثمار", money(t[5])], ["غير الضروري", t[2] ? `${Math.round(t[7] / t[2] * 100)}% من المصروفات` : "—"]])}
    <div class="card"><h3>المصروفات الشهرية</h3>${barsHtml(d.rows.map(r => [r[0], r[2]]))}</div>
    <div class="card"><h3>الدخل الشهري</h3>${barsHtml(d.rows.map(r => [r[0], r[1]]), "var(--success)")}</div>
    <div class="card"><h3>الجدول</h3><div class="tbl"><table><thead><tr>${d.header.map(h => `<th>${esc(h)}</th>`).join("")}</tr></thead>
      <tbody>${d.rows.map(r => `<tr class="${r[4] < 0 ? "neg" : ""}"><td>${r[0]}</td>${r.slice(1).map(v => `<td>${v ? N(v) : "-"}</td>`).join("")}</tr>`).join("")}
      <tr class="total"><td>${t[0]}</td>${t.slice(1).map(v => `<td>${N(v)}</td>`).join("")}</tr></tbody></table></div></div>
    ${exportBtn("monthly")}`;
}
function monthlyExport() {
  const d = monthlyData(state.year), t = d.total;
  return { name: `monthly_${state.year}`, title: `الملخص الشهري لسنة ${state.year}`, subtitle: "الدخل والمصروفات موزعة على الأشهر والتصنيفات",
    cards: [["دخل السنة", moneyTxt(t[1])], ["مصروفات السنة", moneyTxt(t[2])], ["منها استثنائية", moneyTxt(t[3])], ["الصافي", moneyTxt(t[4])],
      ["المحوَّل للاستثمار", moneyTxt(t[5])], ["ضروري", moneyTxt(t[6])], ["غير ضروري", moneyTxt(t[7])]],
    donut: d.cats.map((c, i) => [c, t[8 + i]]), donutTitle: "توزيع المصروفات على التصنيفات",
    bars: ["المصروفات الشهرية", d.rows.map(r => [r[0], r[2]])],
    tables: [{ title: "الملخص الشهري", header: d.header, rows: [...d.rows, t], totalLast: true }] };
}
function projectExport(id) {
  const [, name, budget, start, closed, note, spent, n, , doneDate] = projects().find(x => x[0] === id);
  const cats = reportByCategory({ project: id }), items = [];
  for (const c of cats) {
    items.push([c.name, "", c.n, c.total]);
    if (c.subs.some(x => x[0])) for (const [sn, k, st] of c.subs) items.push([c.name, sn || "بدون صنف", k, st]);
  }
  return { name: "project", title: `تقرير مشروع: ${name}`,
    subtitle: `بدأ في ${start} — ` + (closed ? `مكتمل في ${doneDate}` : "جارٍ") + (note ? ` — ${note}` : ""),
    cards: [["الميزانية", budget ? moneyTxt(budget) : "بدون حد"], [closed ? "التكلفة النهائية" : "المصروف حتى الآن", moneyTxt(spent)],
      [closed ? (budget >= spent ? "الوفر من الميزانية" : "تجاوز الميزانية") : "المتبقي", budget ? moneyTxt(closed ? Math.abs(budget - spent) : budget - spent) : "—"],
      ["عدد الدفعات", String(n)]],
    donut: cats.map(c => [c.name, c.total]), donutTitle: "توزيع المصروف على البنود",
    bars: ["المصروف حسب الشهر", projectMonths(id).map(([m, v]) => [ymLabel(m), v])],
    tables: [{ title: "البنود", header: ["التصنيف", "الصنف", "الدفعات", "المبلغ"], rows: items },
      { title: "الدفعات", header: ["التاريخ", "المبلغ", "التصنيف", "الصنف", "ملاحظة"], rows: expenseRows({ project: id }).map(r => [r[1], r[2], r[3], r[4], r[6]]) }] };
}

/* ---------- الزكاة والصدقة */
/* ================================================================ حاسبة الزكاة: من بيانات التطبيق إلى zakat.js */
const ZK_PRICE_DAYS = 7, ZK_CATEGORY = "زكاة وصدقات";
const ZK_DISCLAIMER = "حساب استرشادي على المذهب المالكي، واسأل مفتيًا في حالتك.";
const ZK_LOAN_KINDS = [["qard", "قرض حسن"], ["trade", "دين تجارة"]];
const ZK_HOPE = [["good", "مرجوّ السداد"], ["bad", "متعثر"]];
const GOLD_KARATS = [24, 22, 21, 18], SILVER_PURITY = [999, 925, 900, 800];
const zkLabel = (list, k) => (list.find(x => x[0] === k) || [, ""])[1];
const bothDates = d => `${hijriLabel(d)} (${d})`;
// آخر سعر مكتوب مع تاريخه، وإلا من آخر سجل زكاة (الإعدادات لا تنتقل بالدمج)
function zakatPrices() {
  let gold = +getSetting("zakat_gold_price", 0), goldDate = getSetting("zakat_gold_date", "");
  let silver = +getSetting("zakat_silver_price", 0), silverDate = getSetting("zakat_silver_date", "");
  const r = q1("SELECT gold_price, silver_price, date FROM zakat_records ORDER BY date DESC, id DESC LIMIT 1");
  if (r && r[0] && (!gold || r[2] > goldDate)) { gold = r[0]; goldDate = r[2]; }
  if (r && r[1] && (!silver || r[2] > silverDate)) { silver = r[1]; silverDate = r[2]; }
  return { gold, goldDate, silver, silverDate };
}
const priceFresh = d => !!d && d <= todayISO() && daysBetween(d, todayISO()) <= ZK_PRICE_DAYS;
const zkJson = (k, def) => { try { return JSON.parse(getSetting(k, "")) || def; } catch (e) { return def; } };

function zakatInput(D = todayISO(), anyPrice = false) {
  const pr = zakatPrices(), accs = accounts(), odOf = new Map(accs.map(a => [a.id, a.od]));
  const inAcc = (aid, d) => aid != null && odOf.has(aid) && d >= odOf.get(aid);
  const ev = [];
  for (const [d, amt, zk, src, aid] of q("SELECT date, amount, zakat_kind, source, account_id FROM income"))
    if (inAcc(aid, d)) ev.push({ date: d, t: "cash+", amt, profit: zk === "profit", src: src || "دخل" });
  for (const [d, amt, aid] of q("SELECT date, amount, account_id FROM expenses")) if (inAcc(aid, d)) ev.push({ date: d, t: "cash-", amt });
  for (const [d, amt, f, t] of q("SELECT date, amount, from_id, to_id FROM transfers")) {   // التحويل بين حساباتك لا يغيّر الحول
    const net = (inAcc(t, d) ? amt : 0) - (inAcc(f, d) ? amt : 0);
    if (net > 0) ev.push({ date: d, t: "cash+", amt: net, src: "تحويل" }); else if (net < 0) ev.push({ date: d, t: "cash-", amt: -net });
  }
  for (const [d, typ, qty, amt, aid, asid] of q("SELECT date, type, qty, amount, account_id, asset_id FROM asset_tx"))
    ev.push({ date: d, t: typ === "buy" ? "abuy" : "asell", a: asid, qty, amt, cash: inAcc(aid, d) });
  const zl = new Map(q("SELECT id, zakat_kind, zakat_hope, zakat_value FROM loans").map(r => [r[0], r]));
  const loans = [], debts = [];
  for (const l of loansList()) {
    const [id, dir, person, date, amount, due, aid, , paid, , , cur, rate, asid] = l, rateNow = loanRateNow(id, cur, rate);
    const remaining = Math.max(0, amount - paid), z = zl.get(id) || [];
    if (dir === "lent") {
      ev.push({ date, t: "lend", l: id, amt: amount * rate, src: inAcc(aid, date) ? "cash" : asid ? "asset" : "none", a: asid, qty: amount });
      loans.push({ id, dir, person, date, due, remaining, rateNow, zakatKind: z[1] || null, hope: z[2] || null, zakatValue: z[3] ?? null });
    } else {
      if (inAcc(aid, date)) ev.push({ date, t: "cash+", amt: amount * rate, src: `قرض من ${person}` });
      else if (asid) ev.push({ date, t: "abuy", a: asid, qty: amount, amt: amount * rate, cash: false });
      if (remaining > 0.005) debts.push({ label: `دين عليك لـ ${person}`, value: remaining * rateNow });
    }
    for (const [pd, pamt, pacc, prate, pasid] of q("SELECT date, amount, account_id, rate, asset_id FROM loan_payments WHERE loan_id=?", [id])) {
      if (dir === "lent") ev.push({ date: pd, t: "repaid", l: id, amt: pamt * prate, part: amount ? pamt / amount : 1,
        dest: inAcc(pacc, pd) ? "cash" : pasid ? "asset" : "none", a: pasid, qty: pamt });
      else if (inAcc(pacc, pd)) ev.push({ date: pd, t: "cash-", amt: pamt * prate });
      else if (pasid) ev.push({ date: pd, t: "aout", a: pasid, qty: pamt });
    }
  }
  const assets = q("SELECT id, name, kind, unit, zakat_purpose, purity, acquired FROM assets").map(([id, name, kind, unit, purpose, purity, acquired]) =>
    ({ id, name, kind, unit, purpose, purity, acquired,
      price: val("SELECT price FROM asset_prices WHERE asset_id=? ORDER BY date DESC, id DESC LIMIT 1", [id]) }));
  const extra = zkJson("zakat_extra", {}), other = zkJson("zakat_other", {});
  return {
    date: D, goldPrice: anyPrice || priceFresh(pr.goldDate) ? pr.gold : 0, silverPrice: anyPrice || priceFresh(pr.silverDate) ? pr.silver : 0,
    coveredUntil: val("SELECT MAX(date) FROM zakat_records WHERE date < ?", [D]),
    accounts: accs.map(a => ({ id: a.id, name: a.name, opening: a.opening, openingDate: a.od, heldSince: a.held || null })),
    assets, loans, debts, events: ev,
    extras: extra.amount > 0 ? [{ amount: extra.amount, date: extra.date || D }] : [],
    otherProperty: other.value > 0 ? { value: other.value, aged: !!other.aged } : null,
  };
}
const zakatNow = () => Zakat.compute(zakatInput());
const zkRecordToday = () => q1("SELECT id, due FROM zakat_records WHERE date=? ORDER BY id DESC LIMIT 1", [todayISO()]);
const zkPaid = rid => val("SELECT COALESCE(SUM(amount),0) FROM expenses WHERE zakat_id=?", [rid]) || 0;

// الحكم بجملة واضحة: [العنوان، المبلغ أو التاريخ، السبب]
function zakatVerdict(r) {
  const v = r.verdict;
  if (v.type === "missing") return ["أكمل المعلومات أولاً", `${r.missing.length} ${r.missing.length > 2 && r.missing.length < 11 ? "أسئلة" : "سؤال"}`, "نحتاج بعض المعلومات لنحسب زكاتك بدقة."];
  if (v.type === "due") return ["زكاتك الآن", money(v.amount), r.items.length && r.poolZakat > 0
    ? `2.5% من وعاء ${fmt(r.base)}، ومعها زكاة ما قبضته بعد سنين` : r.items.length ? "زكاة ما قبضته بعد سنة أو أكثر، عن سنة واحدة" : `2.5% من وعاء ${fmt(r.base)} حال عليه الحول`];
  if (v.type === "below") return ["لا زكاة عليك الآن", "", `مالك الزكوي ${fmt(v.value)} دون النصاب ${fmt(r.nisab)}`];
  if (v.type === "debt") return ["لا زكاة عليك الآن", "", `تُخصم ديونك التي لا يقابلها شيء ${fmt(r.uncovered)}، فيبقى ${fmt(v.value)} وهو دون النصاب ${fmt(r.nisab)}`];
  if (v.type === "wait") return ["يكتمل الحول يوم", hijriLabel(v.date), `${v.date} م${r.notCompleted ? ` — على ${fmt(r.upcoming[0].value)}` : ""}`];
  const C = val("SELECT MAX(date) FROM zakat_records");
  return ["لا زكاة عليك الآن", "", C ? `أخرجت زكاة الحول الماضي في ${C}` : "لا يوجد مال زكوي مسجل"];
}

function renderZakat() {
  const on = getSetting("zakat_reminder", "1") === "1", r = zakatNow(), [title, big, why] = zakatVerdict(r), pr = zakatPrices();
  const rec = zkRecordToday(), due = r.verdict.type === "due";
  let hero = `<div class="card hero" style="background:linear-gradient(135deg,#047857,#0d9488)"><div class="label">${todayLabel()}</div>
      <div class="label" style="margin-top:6px;font-size:14px;opacity:1">${title}</div>
      ${big ? `<div class="big" style="font-size:${r.verdict.type === "wait" ? 22 : 26}px">${big}</div>` : ""}<div class="label">${esc(why)}</div>`;
  if (rec) { const paid = zkPaid(rec[0]); hero += `<div class="label" style="margin-top:6px">سُجّلت اليوم: المدفوع ${fmt(paid)} من ${fmt(rec[1])}${paid >= rec[1] - 0.005 ? " ✓" : ""}</div>`; }
  hero += "</div>";
  const priceLine = pr.gold ? `غرام الذهب ${fmt(pr.gold)} بتاريخ ${pr.goldDate}${priceFresh(pr.goldDate) ? "" : " — <b class='danger'>قديم، حدّثه</b>"}` : "لم تكتب سعر الذهب بعد";
  const missingCard = r.missing.length ? `<div class="note-box"><b>ينقصنا ${r.missing.length} من المعلومات</b>
      ${r.missing.slice(0, 3).map(m => esc(m.text)).join("<br>")}${r.missing.length > 3 ? "<br>…" : ""}
      <button class="btn primary" data-act="zk-missing" style="margin-top:8px">أكمل المعلومات</button></div>` : "";
  const rows = r.rows.length ? `<div class="card"><h3>تفاصيل الحساب</h3>${zkRowsHtml(r)}</div>` : "";
  const parts = r.nisab ? `<div class="card"><h3>النصاب</h3>
      <div class="acc"><div class="n">النصاب: 85 غ ذهب × ${fmt(r.goldPrice)}</div><div class="b">${N(r.nisab)}</div></div>
      <div class="acc"><div class="n">ما حال حوله</div><div class="b">${N(r.completed)}</div></div>
      ${r.notCompleted ? `<div class="acc"><div class="n">لم يكتمل حوله</div><div class="b">${N(r.notCompleted)}</div></div>` : ""}
      ${r.debt ? zkDebtHtml(r) : ""}
      <div class="acc"><div class="n">الوعاء بعد الديون</div><div class="b">${N(r.base)}</div></div>
      <div class="acc"><div class="k">مجموع الأجزاء (ذهب ÷ 85 + فضة ÷ 595 + نقود ÷ النصاب)</div><div class="b ${r.reached ? "success" : ""}">${r.parts.toFixed(3)}${r.reached ? " ✓" : ""}</div></div></div>` : "";
  const upcoming = r.upcoming.length ? `<div class="card"><h3>لم يكتمل حوله بعد</h3>${r.upcoming.slice(0, 8).map(u => `<div class="acc"><div><div class="n">${esc(u.label)}</div>
      <div class="k">يكتمل ${bothDates(u.date)}</div></div><div class="b">${N(u.value)}</div></div>`).join("")}</div>` : "";
  const notes = r.notes.length ? `<div class="note-box"><b>اسأل مفتيًا</b>${r.notes.map(esc).join("<br>")}</div>` : "";
  const recs = q("SELECT id, date, due FROM zakat_records ORDER BY date DESC, id DESC LIMIT 5");
  const hist = `<div class="card"><h3>سجل الزكاة <span><a href="#" data-act="zk-history">الكل ‹</a></span></h3>${recs.length ? recs.map(zkRecRow).join("")
      : `<p class="muted" style="margin:0">لم تسجّل إخراج زكاة بعد.</p>`}</div>`;
  return hero + missingCard + `<p class="muted" style="margin:0 2px 10px">${priceLine}</p>
    <div class="btn-row"><button class="btn primary" data-act="zk-calc">🧮 احسب / حدّث الأسعار</button>
      ${due || rec ? `<button class="btn primary" data-act="zk-record">🤲 سجّل إخراج الزكاة</button>` : ""}</div>
    ${notes}${rows}${parts}${upcoming}${hist}
    ${exportBtn("zakat")}
    <div class="card"><label class="switch" style="padding-top:0">تفعيل تنبيه الزكاة والصدقة<input type="checkbox" id="zk-on" ${on ? "checked" : ""}></label>
      <p class="muted" style="margin:0">يظهر التنبيه مرة واحدة في كل مناسبة: يوم اكتمال الحول، وبداية رمضان، وليلة 27، والعشر من ذي الحجة، ونهاية السنة الهجرية والميلادية.</p></div>
    <div class="card"><h3>المواعيد القادمة</h3>${zkNextDates(r).map(([n, d]) => `<div class="acc"><div class="n">${n}</div>
      <div class="k">${d} • ${hijriLabel(d)}</div></div>`).join("")}</div>
    <button class="btn" data-act="zk-test">عرض تنبيه تجريبي</button>
    <p class="muted" style="margin:12px 2px 0;text-align:center"><b>${ZK_DISCLAIMER}</b></p>`;
}
function zkNextDates(r) {
  const out = nextZakatDates(todayISO());
  const next = r.upcoming[0];
  if (next) out.unshift(["اكتمال حول مالك", next.date]);
  return out.sort((a, b) => (a[1] < b[1] ? -1 : 1));
}
function zkRowsHtml(r) {
  return `<div class="zk-rows">${r.rows.map(x => `<div class="zk-row ${x.inc ? "in" : "out"}"><span class="m">${x.inc ? "✓" : "✗"}</span>
      <div class="body"><div class="t">${esc(x.label)}${x.grams != null ? ` <span class="muted">(${g6(x.grams)} غ خالص)</span>` : ""}</div>
      <div class="s">${esc(x.reason)}${x.date ? ` ${x.standalone ? "" : ""}${bothDates(x.date)}` : ""}${x.mufti ? " • اسأل مفتيًا" : ""}</div></div>
      <div class="a">${N(x.value)}</div></div>`).join("")}</div>`;
}
function zkDebtHtml(r) {
  return `<div class="acc"><div class="n">ديون عليك</div><div class="b danger">${N(r.debt)}</div></div>
    ${r.steps.filter(s => s.used > 0.005).map(s => `<div class="acc"><div class="k">يقابلها: ${esc(s.label)}</div><div class="b">${N(s.used)}</div></div>`).join("")}
    <div class="acc"><div class="k">الباقي بلا مقابل يُخصم من الوعاء</div><div class="b ${r.uncovered > 0.005 ? "danger" : ""}">${N(r.uncovered)}</div></div>`;
}
function zkRecRow([id, d, due]) {
  const paid = zkPaid(id), done = paid >= due - 0.005;
  return `<button class="tx" data-act="zk-rec" data-id="${id}"><div class="ic">🤲</div><div class="body"><div class="t">${hijriLabel(d)}</div>
    <div class="s">${d} • المدفوع ${fmt(paid)}${done ? " ✓" : ` • الباقي ${fmt(due - paid)}`}</div></div><div class="a">${N(due)}</div></button>`;
}

/* ---------- الحاسبة: الأسعار، ومال غير مسجل، وممتلكات تقابل الدين */
function openZakatCalc() {
  const pr = zakatPrices(), extra = zkJson("zakat_extra", {}), other = zkJson("zakat_other", {});
  const hasSilver = val("SELECT 1 FROM assets WHERE kind='فضة' LIMIT 1");
  sheet(`${sheetHead("حاسبة الزكاة")}
    <p class="muted" style="margin-top:0">نستخدم ما سجّلته في التطبيق (الحسابات، والدخل، والأصول، والديون). اكتب هنا ما ينقص فقط.</p>
    <div class="two"><div><div class="lbl" style="margin-top:0">سعر غرام الذهب عيار 24 اليوم</div><input id="zc-gold" inputmode="decimal" value="${pr.gold ? g6(pr.gold) : ""}" placeholder="مثال: 1359"></div>
      <div><div class="lbl" style="margin-top:0">سعر غرام الفضة الخالصة${hasSilver ? "" : " (اختياري)"}</div><input id="zc-silver" inputmode="decimal" value="${pr.silver ? g6(pr.silver) : ""}" placeholder="0"></div></div>
    <p class="muted" style="font-size:12px">${pr.gold ? `آخر سعر للذهب كتبته: ${fmt(pr.gold)} بتاريخ ${pr.goldDate}. ` : ""}السعر يُقبل إذا كان عمره ${ZK_PRICE_DAYS} أيام أو أقل.</p>
    <div class="lbl">مال غير مسجل في التطبيق (اختياري)</div>
    <div class="two"><input id="zc-extra" inputmode="decimal" value="${extra.amount ? g6(extra.amount) : ""}" placeholder="المبلغ">
      <input id="zc-extra-date" type="date" value="${extra.date || ""}" title="تاريخ تملكه"></div>
    <p class="muted" style="font-size:12px">مثل نقد في البيت لم تسجله. التاريخ: منذ متى تملكه.</p>
    <div class="lbl">ممتلكات أخرى تقابل الدين (اختياري)</div><input id="zc-other" inputmode="decimal" value="${other.value ? g6(other.value) : ""}" placeholder="قيمتها" style="width:100%">
    <label class="switch">مرّت عليها سنة، وتُباع لسداد الدين<input type="checkbox" id="zc-aged" ${other.aged ? "checked" : ""}></label>
    <p class="muted" style="font-size:12px">مثل سيارة زائدة عن الحاجة. لا تكتب بيت السكن ولا حلي اللبس.</p>
    <button class="btn primary" data-act="zk-calc-save">احسب</button>`);
}
async function saveZakatCalc() {
  const today = todayISO(), gold = parseAmount($("#zc-gold").value), silver = parseAmount($("#zc-silver").value);
  if (!gold) return toast("اكتب سعر غرام الذهب عيار 24 اليوم", true);
  const pr = zakatPrices();
  if (Math.abs(gold - pr.gold) > 1e-9 || !priceFresh(pr.goldDate) || getSetting("zakat_gold_date") !== today) { setSetting("zakat_gold_price", gold); setSetting("zakat_gold_date", today); }
  if (silver) { setSetting("zakat_silver_price", silver); setSetting("zakat_silver_date", today); }
  const ea = parseAmount($("#zc-extra").value), ed = $("#zc-extra-date").value;
  if (ea && ed && !validDate(ed)) return toast("صيغة التاريخ غير صحيحة", true);
  if (ea && ed > today) return toast("تاريخ التملك لا يكون بعد اليوم", true);
  setSetting("zakat_extra", ea ? JSON.stringify({ amount: ea, date: ed || today }) : "");
  const ov = parseAmount($("#zc-other").value);
  setSetting("zakat_other", ov ? JSON.stringify({ value: ov, aged: $("#zc-aged").checked }) : "");
  await persist(); closeSheet(); render();
  const r = zakatNow();
  if (r.missing.length) openZakatMissing(); else toast("تم الحساب ✓");
}

/* ---------- الأسئلة الناقصة فقط */
function openZakatMissing() {
  const r = zakatNow();
  if (!r.missing.length) { closeSheet(); render(); return toast("اكتملت المعلومات ✓"); }
  const chips = (m, opts) => `<div class="chips">${opts.map(([k, l]) => `<button class="chip sm" data-act="zm-set" data-type="${m.type}" data-id="${m.id}" data-f="${m.field}" data-v="${k}">${esc(l)}</button>`).join("")}</div>`;
  const item = m => {
    let body = "";
    if (m.type === "price") body = `<button class="chip sm" data-act="zk-calc">أدخل الأسعار ‹</button>`;
    else if (m.type === "account") body = `<input type="date" id="zm-account-${m.id}" style="width:100%"><div class="muted" style="font-size:12px">الرصيد الافتتاحي ${fmt(m.amount)} — اكتب تاريخاً تقريبياً.</div>`;
    else if (m.field === "purpose" || m.field === "acquired") body = chips(m, m.options);
    else if (m.field === "purity") {
      const kind = val("SELECT kind FROM assets WHERE id=?", [m.id]);
      body = chips(m, (kind === "فضة" ? SILVER_PURITY : GOLD_KARATS).map(k => [k, kind === "فضة" ? `${k}‰` : `عيار ${k}`]));
    } else if (m.field === "kind") body = chips(m, ZK_LOAN_KINDS);
    else if (m.field === "hope") body = chips(m, ZK_HOPE);
    else if (m.field === "value") body = `<input inputmode="decimal" id="zm-loan-${m.id}" placeholder="القيمة لو بيع اليوم" style="width:100%">`;
    return `<div class="zk-q"><div class="t">${esc(m.text)}</div>${body}</div>`;
  };
  const hasInputs = r.missing.some(m => m.type === "account" || m.field === "value");
  sheet(`${sheetHead("أكمل المعلومات")}
    <p class="muted" style="margin-top:0">نسأل عن الناقص فقط، ولا نفترض شيئاً عن أموالك. اختر الإجابة وتُحفظ فوراً.</p>
    ${r.missing.map(item).join("")}
    ${hasInputs ? `<button class="btn primary" data-act="zm-save">حفظ التواريخ والقيم</button>` : ""}`);
}
function zmSaveInputs() {
  let n = 0;
  for (const el of document.querySelectorAll("[id^='zm-account-']")) {
    const d = el.value, id = +el.id.split("-").pop();
    if (!validDate(d)) continue;
    const od = val("SELECT opening_date FROM accounts WHERE id=?", [id]);
    run("UPDATE accounts SET held_since=? WHERE id=?", [d < od ? d : od, id]); n++;
  }
  for (const el of document.querySelectorAll("[id^='zm-loan-']")) {
    const v = parseAmount(el.value);
    if (v) { run("UPDATE loans SET zakat_value=? WHERE id=?", [v, +el.id.split("-").pop()]); n++; }
  }
  return n;
}
async function zakatAnswer(b) {
  zmSaveInputs();
  const { type, f } = b.dataset, id = +b.dataset.id, v = b.dataset.v;
  if (type === "asset") run(`UPDATE assets SET ${{ purpose: "zakat_purpose", purity: "purity", acquired: "acquired" }[f]}=? WHERE id=?`, [f === "purity" ? +v : v, id]);
  else if (type === "loan") run(`UPDATE loans SET ${{ kind: "zakat_kind", hope: "zakat_hope" }[f]}=? WHERE id=?`, [v, id]);
  await persist(); render(); openZakatMissing();
}

/* ---------- تسجيل الإخراج (على أجزاء) والسجل */
function zakatCategory() {
  let id = val("SELECT id FROM categories WHERE name=?", [ZK_CATEGORY]);
  if (!id) { run("INSERT INTO categories(name, necessary) VALUES (?,1)", [ZK_CATEGORY]); id = val("SELECT id FROM categories WHERE name=?", [ZK_CATEGORY]); }
  return id;
}
async function recordZakat() {
  const r = zakatNow(), today = todayISO(), rec = zkRecordToday();
  if (r.verdict.type !== "due" && !rec) return toast("لا زكاة واجبة الآن لتسجيلها", true);
  if (r.verdict.type === "due") {
    const details = JSON.stringify({ rows: r.rows.map(x => [x.label, Math.round(x.value * 100) / 100, x.inc ? 1 : 0, x.reason]),
      completed: r.completed, notCompleted: r.notCompleted, debt: r.debt, uncovered: r.uncovered, parts: r.parts, items: r.items });
    const args = [r.goldPrice, r.silverPrice || null, r.nisab, r.base, Math.round(r.zakat * 100) / 100, details];
    if (rec) run("UPDATE zakat_records SET gold_price=?, silver_price=?, nisab=?, base=?, due=?, details=? WHERE id=?", [...args, rec[0]]);
    else run("INSERT INTO zakat_records(date, gold_price, silver_price, nisab, base, due, details, note) VALUES (?,?,?,?,?,?,?,'')", [today, ...args]);
    await persist();
  }
  openZakatRecord((rec || zkRecordToday())[0]);
}
function openZakatRecord(id) {
  const rec = q1("SELECT id, date, gold_price, silver_price, nisab, base, due, details FROM zakat_records WHERE id=?", [id]);
  if (!rec) return closeSheet();
  const [, d, gp, sp, nisab, base, due, details] = rec, paid = zkPaid(id), left = Math.max(0, due - paid);
  const pays = q(`SELECT e.id, e.date, e.amount, COALESCE(a.name,'') FROM expenses e LEFT JOIN accounts a ON a.id=e.account_id WHERE e.zakat_id=? ORDER BY e.date, e.id`, [id]);
  let rows = [];
  try { rows = JSON.parse(details || "{}").rows || []; } catch (e) { }
  sheet(`${sheetHead(`زكاة ${hijriLabel(d)}`)}
    ${statGrid([["الواجب", N(due)], ["المدفوع", N(paid), paid >= due - 0.005 ? "success" : ""], ["الباقي", N(left), left > 0.005 ? "danger" : "success"],
      ["الوعاء", N(base)], ["غرام الذهب", fmt(gp)], ["النصاب", N(nisab)]])}
    <p class="muted">${d} م${sp ? ` • غرام الفضة ${fmt(sp)}` : ""}</p>
    ${left > 0.005 ? `<div class="lbl">سجّل دفعة (يمكن الدفع على أجزاء)</div>
      <div class="two"><div style="display:flex;gap:6px"><input id="zp-amount" inputmode="decimal" value="${g6(Math.round(left * 100) / 100)}" style="flex:1;min-width:0">
        <button class="chip sm" data-act="zp-rest" data-v="${g6(Math.round(left * 100) / 100)}">الباقي</button></div><input id="zp-date" type="date" value="${todayISO()}"></div>
      <div class="lbl">من حساب</div><select id="zp-acc" style="width:100%">${accounts().map(a => `<option value="${a.id}">${esc(a.name)}</option>`).join("")}</select>
      <p class="muted" style="font-size:12px">تُسجَّل مصروفاً في تصنيف «${ZK_CATEGORY}».</p>
      <button class="btn primary" data-act="zp-save" data-id="${id}">سجّل الدفعة</button>` : `<div class="note-box"><b>✓ أُخرجت الزكاة كاملة</b>تقبّل الله منك.</div>`}
    <div class="lbl" style="margin-top:14px">الدفعات</div>
    ${pays.length ? `<div class="list" style="box-shadow:none;border:1px solid var(--border)">${pays.map(p => `<button class="tx" data-act="edit" data-kind="exp" data-id="${p[0]}">
      <div class="body"><div class="t">${N(p[2])}</div><div class="s">${p[1]} • ${esc(p[3])}</div></div></button>`).join("")}</div>` : `<p class="muted">لا توجد دفعات بعد.</p>`}
    ${rows.length ? `<div class="lbl" style="margin-top:14px">تفاصيل الحساب يومها</div><div class="zk-rows">${rows.map(([l, v, inc, why]) => `<div class="zk-row ${inc ? "in" : "out"}">
      <span class="m">${inc ? "✓" : "✗"}</span><div class="body"><div class="t">${esc(l)}</div><div class="s">${esc(why)}</div></div><div class="a">${N(v)}</div></div>`).join("")}</div>` : ""}
    <button class="btn danger" data-act="zk-rec-del" data-id="${id}" style="margin-top:12px">حذف هذا السجل</button>`);
}
async function saveZakatPayment(id) {
  const due = val("SELECT due FROM zakat_records WHERE id=?", [id]), amount = parseAmount($("#zp-amount").value), d = $("#zp-date").value;
  if (!amount) return toast("أدخل مبلغاً صحيحاً أكبر من صفر", true);
  if (amount > due - zkPaid(id) + 0.005) return toast(`المبلغ أكبر من الباقي (${fmt(due - zkPaid(id))})`, true);
  if (!validDate(d)) return toast("اختر التاريخ", true);
  const date = val("SELECT date FROM zakat_records WHERE id=?", [id]);
  run("INSERT INTO expenses(date, amount, category_id, sub_id, necessary, note, exceptional, project_id, account_id, zakat_id) VALUES (?,?,?,NULL,1,?,0,NULL,?,?)",
    [d, amount, zakatCategory(), `زكاة ${hijriLabel(date)}`, +$("#zp-acc").value, id]);
  await persist(); render(); openZakatRecord(id);
  toast(zkPaid(id) >= due - 0.005 ? "✓ أُخرجت الزكاة كاملة، تقبّل الله منك" : "تم تسجيل الدفعة ✓");
}
async function deleteZakatRecord(id) {
  if (!confirm("حذف سجل الزكاة؟\nتبقى دفعاته مصروفات عادية في تصنيف «زكاة وصدقات».")) return;
  run("UPDATE expenses SET zakat_id=NULL WHERE zakat_id=?", [id]);
  run("DELETE FROM zakat_records WHERE id=?", [id]);
  await persist(); closeSheet(); render(); toast("تم حذف السجل");
}
function openZakatHistory() {
  const recs = q("SELECT id, date, due FROM zakat_records ORDER BY date DESC, id DESC");
  sheet(`${sheetHead("سجل الزكاة")}${recs.length ? `<div class="list" style="box-shadow:none;border:1px solid var(--border)">${recs.map(zkRecRow).join("")}</div>`
    : `<p class="muted">لم تسجّل إخراج زكاة بعد.</p>`}`);
}
function zakatExport() {
  const r = zakatNow(), [title, big, why] = zakatVerdict(r), pr = zakatPrices();
  const recs = q("SELECT id, date, gold_price, base, due FROM zakat_records ORDER BY date");
  return {
    name: "الزكاة", title: "حساب الزكاة", subtitle: `${todayLabel()} — ${ZK_DISCLAIMER}`,
    cards: [["الحكم", `${title} ${big ? big.replace(/<[^>]+>/g, "") : ""}`.trim()], ["السبب", why], ["غرام الذهب", pr.gold ? `${fmt(pr.gold)} (${pr.goldDate})` : "—"],
      ["النصاب", r.nisab ? fmt(r.nisab) : "—"], ["ما حال حوله", fmt(r.completed)], ["لم يكتمل حوله", fmt(r.notCompleted)],
      ["ديون بلا مقابل", fmt(r.uncovered)], ["الوعاء", fmt(r.base)], ["الزكاة", fmt(r.zakat)]],
    tables: [
      { title: "البنود", header: ["البند", "المبلغ", "دخل في الحساب", "السبب", "التاريخ"],
        rows: r.rows.map(x => [x.label, x.value, x.inc ? "نعم" : "لا", x.reason, x.date ? bothDates(x.date) : ""]) },
      { title: "سجل الزكاة", header: ["التاريخ", "الهجري", "سعر الذهب", "الوعاء", "الواجب", "المدفوع"],
        rows: recs.map(([id, d, gp, base, due]) => [d, hijriLabel(d), gp || 0, base || 0, due, zkPaid(id)]) },
    ],
  };
}

/* ---------- حقول الزكاة في الأصول والديون */
function zkAssetFields(kind, cur, act, id = "") {
  const P = Zakat.PURPOSES[kind], out = [];
  const chip = (f, k, l, on) => `<button class="chip sm ${on ? "on" : ""}" data-act="${act}" data-f="${f}" data-v="${k}" data-id="${id}">${esc(l)}</button>`;
  if (P) out.push(`<div class="lbl">الغرض (للزكاة)</div><div class="chips">${P.map(([k, l]) => chip("purpose", k, l, cur.purpose === k)).join("")}</div>`);
  if (Zakat.needsPurity(kind)) {
    const list = kind === "ذهب" ? GOLD_KARATS : SILVER_PURITY;
    out.push(`<div class="lbl">${kind === "ذهب" ? "العيار" : "درجة النقاء (بالألف)"}</div><div class="chips">${list.map(k =>
      chip("purity", k, kind === "ذهب" ? `عيار ${k}` : `${k}‰`, +cur.purity === k)).join("")}</div>`);
  }
  if (Zakat.needsAcquired(kind)) out.push(`<div class="lbl">طريقة التملك</div><div class="chips">${Zakat.ACQUIRED.map(([k, l]) => chip("acquired", k, l, cur.acquired === k)).join("")}</div>`);
  return out.join("");
}

/* ---------- التنبيهات: تستخدم الحساب الجديد */
function zakatAlertBox(test) {
  try {
    const r = Zakat.compute(zakatInput(todayISO(), true)), [t, big, why] = zakatVerdict(r);
    return `<div class="note-box"><b>${t}${big ? `: ${big}` : ""}</b>${esc(why)}
      ${r.verdict.type === "due" && !priceFresh(zakatPrices().goldDate) ? "<br>بآخر سعر ذهب كتبته؛ حدّث السعر قبل الإخراج." : ""}
      <button class="btn" data-act="zk-open" style="margin-top:8px">افتح حاسبة الزكاة</button></div>`;
  } catch (e) { console.error(e); return ""; }
}
function showZakat(ev, test = false) {
  const [, , , title, msg] = ev;
  sheet(`<div class="grab"></div><div class="zk-head"><h2>${title}</h2><div>تنبيه الزكاة والصدقة • ${hijriLabel(todayISO())}${test ? " (تجربة)" : ""}</div></div>
    <p style="line-height:1.9">${esc(msg).replace(/\n/g, "<br>")}</p>
    ${zakatAlertBox(test)}
    <p class="muted" style="font-size:12px;text-align:center">${ZK_DISCLAIMER}</p>
    <button class="btn primary" data-act="close">جزاك الله خيراً</button>
    <button class="btn" data-act="zk-stop" style="font-size:13px">إيقاف هذه التنبيهات</button>`);
}
// تنبيه اكتمال الحول: مرة واحدة لكل حول (يتجدد بعد كل سجل زكاة)
function zakatHawlEvent(today) {
  const r = Zakat.compute(zakatInput(today, true));
  if (r.verdict.type !== "due") return null;
  const C = val("SELECT MAX(date) FROM zakat_records WHERE date < ?", [today]) || "0";
  return [`hawl_${C}`, today, today, "🤲  حال الحول على مالك",
    "اكتمل الحول على مالك الذي بلغ النصاب، فحان وقت إخراج زكاته.\nافتح «الزكاة والصدقة» لترى التفاصيل وتسجّل إخراجها."];
}
// يُعرض التنبيه مرة واحدة لكل مناسبة
function checkZakat() {
  if (getSetting("zakat_reminder", "1") !== "1" || $(".sheet-wrap") || $(".lock")) return;
  const today = todayISO(), shown = new Set(getSetting("zakat_shown", "").split(",").filter(Boolean));
  let hawl = null;
  try { hawl = zakatHawlEvent(today); } catch (e) { console.error(e); }
  for (const ev of [...(hawl ? [hawl] : []), ...zakatEvents(today).sort(byStart)]) {
    if (ev[1] <= today && today <= ev[2] && !shown.has(ev[0])) {
      shown.add(ev[0]);
      setSetting("zakat_shown", [...shown].sort().slice(-40).join(","));
      persist(); showZakat(ev);
      return;
    }
  }
}

/* ================================================================ أموالي: الحسابات والاستثمار والديون */
function renderWealth() {
  const w = netWorth(), seg = state.wseg;
  const segs = [["acc", "الحسابات"], ["inv", "الاستثمار"], ["loan", "الديون"]]
    .map(([k, l]) => `<button class="${seg === k ? "on" : ""}" data-act="wseg" data-v="${k}">${l}</button>`).join("");
  const hero = `<div class="card hero"><div class="label">صافي الثروة</div><div class="big">${money(w.net)}</div>
    <div class="row"><div class="mini"><div class="label">الحسابات</div><div class="v">${S(w.cash)}</div></div>
    <div class="mini"><div class="label">الاستثمارات</div><div class="v">${N(w.invest)}</div></div>
    <div class="mini"><div class="label">صافي الديون</div><div class="v">${S(w.recv - w.pay)}</div></div></div></div>`;
  return hero + `<div class="seg">${segs}</div>` + (seg === "inv" ? wealthInvest() : seg === "loan" ? wealthLoans(w) : wealthAccounts(w));
}
function wealthAccounts(w) {
  const gain = w.invest - w.investCost;
  return `<div class="card"><h3>الحسابات <span><a href="#" data-act="tr-new">⇄ تحويل</a> &nbsp; <a href="#" data-act="acc-new">+ حساب</a></span></h3>
      ${w.accs.map(a => `<button class="acc" data-act="acc-st" data-id="${a.id}"><div><div class="n">${esc(a.name)}</div>
        <div class="k">${ACCOUNT_KINDS[a.kind] || esc(a.kind)} • افتتاحي ${N(a.opening)} ‹</div></div>
        <div class="b ${a.balance < 0 ? "danger" : ""}">${S(a.balance)}</div></button>`).join("")}
      ${w.accs.some(a => a.balance < 0) ? `<div class="note-box" style="margin:8px 0 0"><b>رصيد سالب؟</b>افتح الحساب وعدّل رصيده الافتتاحي.</div>` : ""}</div>
    <div class="card"><h3>ملخص</h3>
      <div class="acc"><div class="n">أرصدة الحسابات</div><div class="b">${S(w.cash)}</div></div>
      <div class="acc"><div class="n">الاستثمارات (القيمة الحالية)</div><div class="b">${N(w.invest)}</div></div>
      ${w.investCost ? `<div class="acc"><div class="k">الربح / الخسارة غير المحققة</div><div class="b ${gain >= 0 ? "success" : "danger"}">${S(gain, true)}</div></div>` : ""}
      <div class="acc"><div class="n">لي عند الآخرين</div><div class="b">${N(w.recv)}</div></div>
      <div class="acc"><div class="n">عليّ للآخرين</div><div class="b ${w.pay ? "danger" : ""}">${N(w.pay)}</div></div></div>
    ${exportBtn("wealth")}`;
}
function wealthInvest() {
  const list = assetsList().map(a => ({ a, h: holding(a[0]) }));
  return `<div class="card"><h3>الادخار والاستثمار <a href="#" data-act="as-new">+ أصل</a></h3>
    ${list.length ? list.map(({ a, h }) => `<button class="acc" data-act="asset" data-id="${a[0]}"><div><div class="n">${esc(a[1])}</div>
      <div class="k">${esc(a[2])} • ${g6(h.qty)} ${esc(a[3])}${h.price != null ? ` • ${assetPriceLabel(a[2], a[3])}: ${g6(h.price)}` : ""}</div></div>
      <div style="text-align:left"><div class="b">${N(h.value)}</div>${h.qty ? `<div class="k ${h.unrealized >= 0 ? "success" : "danger"}">${S(h.unrealized, true)}</div>` : ""}</div></button>`).join("")
      : `<div class="empty"><div class="e">💰</div>لا توجد أصول.<br>أضف الذهب أو العملات أو العقار أو الأسهم، ثم سجّل الشراء والبيع وتحديث السعر.</div>`}</div>`;
}
function wealthLoans(w) {
  const loans = loansList().sort((a, b) => (a[4] - a[8] <= 0.005) - (b[4] - b[8] <= 0.005));
  return `<div class="card"><div class="row" style="display:flex;gap:10px">
      <div style="flex:1"><div class="muted">لي عند الآخرين</div><div class="b" style="font-weight:800;font-size:18px">${N(w.recv)}</div></div>
      <div style="flex:1"><div class="muted">عليّ للآخرين</div><div class="b ${w.pay ? "danger" : ""}" style="font-weight:800;font-size:18px">${N(w.pay)}</div></div></div></div>
    <div class="card"><h3>الديون والقروض <a href="#" data-act="loan-new">+ دين</a></h3>
    ${loans.length ? loans.map(l => {
      const [st, cls] = loanStatus(l), lent = l[1] === "lent";
      return `<button class="acc" data-act="loan" data-id="${l[0]}"><div><div class="n">${lent ? "↗️" : "↙️"} ${LOAN_DIRS[l[1]]} ${lent ? "" : "من "}${esc(l[2])}</div>
        <div class="k">${l[3]} • ${loanAmountText(l[4], l[11])}${l[5] ? ` • الاستحقاق ${l[5]}` : ""} • <span class="${cls}">${st}</span></div></div>
        <div class="b">${loanAmountText(Math.max(0, l[4] - l[8]), l[11])}</div></button>`;
    }).join("") : `<div class="empty"><div class="e">🤝</div>لا توجد ديون.<br>سجّل ما أقرضته لغيرك أو ما اقترضته، ثم دفعات السداد.</div>`}</div>`;
}
function wealthExport() {
  const w = netWorth();
  return { name: "wealth", title: "تقرير الثروة والحسابات", subtitle: `بتاريخ ${todayISO()}`,
    cards: [["صافي الثروة", moneyTxt(w.net)], ["أرصدة الحسابات", moneyTxt(w.cash)], ["الاستثمارات", moneyTxt(w.invest)],
      ["لي عند الآخرين", moneyTxt(w.recv)], ["عليّ للآخرين", moneyTxt(w.pay)]],
    donut: [["الحسابات", Math.max(0, w.cash)], ["الاستثمارات", w.invest], ["لي عند الآخرين", w.recv]], donutTitle: "توزيع الأصول",
    tables: [
      { title: "الحسابات", header: ["الحساب", "النوع", "الرصيد الافتتاحي", "بتاريخ", "الرصيد الحالي"], rows: w.accs.map(a => [a.name, ACCOUNT_KINDS[a.kind] || a.kind, a.opening, a.od, a.balance]) },
      { title: "الادخار والاستثمار", header: ["الأصل", "النوع", "الكمية", "التكلفة", "القيمة الحالية", "ربح غير محقق", "ربح محقق"],
        rows: assetsList().map(([id, name, kind, unit]) => { const h = holding(id); return [name, kind, `${g6(h.qty)} ${unit}`, h.cost, h.value, h.unrealized, h.realized]; }) },
      { title: "الديون والقروض", header: ["النوع", "الشخص", "التاريخ", "العملة", "المبلغ", "المسدد", "المتبقي", "المتبقي بالمحلية", "الاستحقاق", "الحالة"],
        rows: loansList().map(l => [LOAN_DIRS[l[1]], l[2], l[3], l[11] || "محلية", l[4], l[8], Math.max(0, l[4] - l[8]),
          Math.max(0, l[4] - l[8]) * loanRateNow(l[0], l[11], l[12]), l[5] || "", loanStatus(l)[0]]) }] };
}

/* ---------- كشف الحساب والتحويلات */
const MV_ICON = { "دخل": "💰", "مصروف": "🧾", "تحويل": "⇄", "استثمار": "📈", "دين": "🤝" };
function openStatement(id) {
  const a = balances().find(x => x.id === id);
  if (!a) return closeSheet();
  let run = a.opening;
  const mv = movements(id).map(m => { run += m[3]; return [...m, run]; }).reverse();
  sheet(`${sheetHead(esc(a.name))}
    <div class="card hero" style="margin-bottom:10px"><div class="label">${ACCOUNT_KINDS[a.kind] || esc(a.kind)} • الرصيد الحالي</div><div class="big" style="margin-bottom:4px">${money(a.balance)}</div>
      <div class="label">رصيد افتتاحي ${fmt(a.opening)} بتاريخ ${a.od} • ${mv.length} حركة</div></div>
    <div class="btn-row" style="margin-bottom:8px"><button class="btn" data-act="tr-new" data-from="${id}">⇄ تحويل</button>
      <button class="btn" data-act="acc-edit" data-id="${id}">تعديل</button><button class="btn danger" data-act="acc-del" data-id="${id}">حذف</button></div>
    ${mv.length ? `<div class="list" style="box-shadow:none;border:1px solid var(--border)">${mv.map(([d, type, desc, amt, key, bal]) => `<button class="tx" data-act="mv" data-key="${key}">
      <div class="ic ${amt > 0 ? "inc" : ""}">${MV_ICON[type] || "•"}</div>
      <div class="body"><div class="t">${esc(desc)}</div><div class="s">${type} • ${d}</div></div>
      <div style="text-align:left"><div class="a ${amt > 0 ? "inc" : ""}">${S(amt, true)}</div><div class="muted" style="font-size:11.5px">الرصيد ${fmt(bal)}</div></div></button>`).join("")}</div>`
      : `<div class="empty">لا توجد حركات على هذا الحساب منذ ${a.od}.</div>`}`);
}
async function mvAction(key) {
  const k = key[0], id = +key.slice(1);
  if (k === "e") return openEdit("exp", id);
  if (k === "i") return openEdit("inc", id);
  if (k === "x") return openAsset(val("SELECT asset_id FROM asset_tx WHERE id=?", [id]));
  if (k === "l") return openLoan(id);
  if (k === "p") return openLoan(val("SELECT loan_id FROM loan_payments WHERE id=?", [id]));
  if (k === "t" && confirm("حذف هذا التحويل؟ (يُحذف من الحسابين)")) {
    run("DELETE FROM transfers WHERE id=?", [id]);
    await persist(); closeSheet(); render(); toast("تم حذف التحويل");
  }
}
function openTransfer(from) {
  const accs = accounts();
  if (accs.length < 2) return toast("أضف حساباً ثانياً أولاً (مثال: البنك) لتتمكن من التحويل", true);
  from = from || accs[0].id;
  const to = (accs.find(a => a.id !== from) || {}).id;
  const opts = sel => accs.map(a => `<option value="${a.id}" ${a.id === sel ? "selected" : ""}>${esc(a.name)}</option>`).join("");
  sheet(`${sheetHead("تحويل بين الحسابات")}
    <input id="t-amount" class="amount" inputmode="decimal" placeholder="0.00" autocomplete="off">
    <div class="two"><div><div class="lbl">من</div><select id="t-from">${opts(from)}</select></div><div><div class="lbl">إلى</div><select id="t-to">${opts(to)}</select></div></div>
    <div class="two"><div><div class="lbl">التاريخ</div><input id="t-date" type="date" value="${todayISO()}"></div>
      <div><div class="lbl">ملاحظة</div><input id="t-note" placeholder="اختياري"></div></div>
    <p class="muted">مثال: سحب من البنك إلى النقد، أو إيداع النقد في البنك. لا يُحسب دخلاً ولا مصروفاً.</p>
    <button class="btn primary" data-act="tr-save">تحويل</button>`);
  setTimeout(() => $("#t-amount") && $("#t-amount").focus(), 250);
}
async function saveTransfer() {
  const f = +$("#t-from").value, t = +$("#t-to").value, amount = parseAmount($("#t-amount").value), d = $("#t-date").value;
  if (f === t) return toast("اختر حسابين مختلفين للتحويل", true);
  if (!amount) return toast("أدخل مبلغاً صحيحاً أكبر من صفر", true);
  if (!validDate(d)) return toast("اختر التاريخ", true);
  run("INSERT INTO transfers(date, from_id, to_id, amount, note) VALUES (?,?,?,?,?)", [d, f, t, amount, $("#t-note").value.trim()]);
  await persist(); closeSheet(); render(); toast("تم التحويل ✓");
}
async function deleteAccount(id) {
  if (accounts().length <= 1) return toast("يجب أن يبقى حساب واحد على الأقل", true);
  const n = accountUsage(id);
  if (n) return toast(`لا يمكن حذف حساب مرتبط بـ ${n} عملية.<br>انقل عملياته إلى حساب آخر أولاً.`, true, 6000);
  if (!confirm(`حذف حساب «${val("SELECT name FROM accounts WHERE id=?", [id])}»؟`)) return;
  run("DELETE FROM accounts WHERE id=?", [id]);
  await persist(); closeSheet(); render(); toast("تم حذف الحساب");
}

/* ---------- الادخار والاستثمار */
const aform = { kind: ASSET_KINDS[0], unit: ASSET_KIND_INFO[ASSET_KINDS[0]][0][0], purpose: null, purity: null, acquired: null };
function openAssetNew() {
  const units = ASSET_KIND_INFO[aform.kind][0];
  sheet(`${sheetHead("أصل جديد")}
    <div class="lbl">النوع</div><div class="chips">${ASSET_KINDS.map(k => `<button class="chip ${k === aform.kind ? "on" : ""}" data-act="as-kind" data-v="${esc(k)}">${esc(k)}</button>`).join("")}</div>
    <div class="lbl">الوحدة</div><div class="chips">${units.map(u => `<button class="chip sm ${u === aform.unit ? "on" : ""}" data-act="as-unit" data-v="${esc(u)}">${esc(u)}</button>`).join("")}</div>
    <input id="as-unit" value="${esc(aform.unit)}" placeholder="أو اكتب وحدة أخرى" style="width:100%;margin-top:8px">
    ${zkAssetFields(aform.kind, aform, "asz")}
    <p class="muted">بعد الإضافة سجّل عملية الشراء، ثم حدّث السعر متى تغيّر لترى قيمة مدخراتك وربحك.</p>
    <button class="btn primary" data-act="as-save">إضافة</button>`);
}
async function saveAssetNew() {
  const unit = $("#as-unit").value.trim(), kind = aform.kind;
  if (!unit) return toast("اختر وحدة الأصل", true);
  const P = (Zakat.PURPOSES[kind] || []).find(p => p[0] === aform.purpose);
  const purity = Zakat.needsPurity(kind) && aform.purity ? (kind === "ذهب" ? ` عيار ${aform.purity}` : ` ${aform.purity}‰`) : "";
  const name = assetDisplayName(kind, unit) + purity + (P ? ` — ${P[1]}` : "");
  const old = val("SELECT id FROM assets WHERE name=?", [name]);
  assetOp = "buy";
  if (old) { openAsset(old); return toast(`«${esc(name)}» موجود بالفعل في أصولك — سجّل عليه عملية الشراء الجديدة`, false, 5000); }
  run("INSERT INTO assets(name, kind, unit, note, zakat_purpose, purity, acquired) VALUES (?,?,?,'',?,?,?)",
    [name, kind, unit, P ? aform.purpose : null, Zakat.needsPurity(kind) ? aform.purity || null : null, Zakat.needsAcquired(kind) ? aform.acquired || null : null]);
  Object.assign(aform, { purpose: null, purity: null, acquired: null });
  await persist(); render();
  openAsset(val("SELECT id FROM assets WHERE name=?", [name]));
  toast(`تمت إضافة «${esc(name)}» — سجّل الآن عملية الشراء`);
}
let assetOp = "buy";
function openAsset(id) {
  const a = q1("SELECT id, name, kind, unit, zakat_purpose, purity, acquired FROM assets WHERE id=?", [id]);
  if (!a) return closeSheet();
  const [, name, kind, unit, purpose, purity, acquired] = a, h = holding(id), ops = assetOps(id), price = assetOp === "price";
  const zcls = Zakat.classify({ kind, purpose, acquired });
  sheet(`${sheetHead(esc(name))}
    ${statGrid([[assetQtyLabel(kind, unit), g6(h.qty)], ["القيمة الحالية", N(h.value)], ["التكلفة", N(h.cost)],
      ["متوسط التكلفة", h.qty ? g6(h.avg) : "—"], [assetPriceLabel(kind, unit), h.price != null ? `${g6(h.price)} <span class="muted">${h.priceDate}</span>` : "—"],
      ["ربح غير محقق", S(h.unrealized, true), h.unrealized >= 0 ? "success" : "danger"], ["ربح محقق (من البيع)", S(h.realized, true), h.realized >= 0 ? "success" : "danger"]])}
    <div class="seg" style="margin-top:10px">${[["buy", "شراء"], ["sell", "بيع"], ["price", "تحديث السعر"]].map(([k, l]) =>
      `<button class="${assetOp === k ? "on" : ""}" data-act="as-op" data-v="${k}" data-id="${id}">${l}</button>`).join("")}</div>
    <div class="two">${price ? "" : `<div><div class="lbl" style="margin-top:0">${assetQtyLabel(kind, unit)}</div><input id="ao-qty" inputmode="decimal" placeholder="0"></div>`}
      <div><div class="lbl" style="margin-top:0">${assetPriceLabel(kind, unit)}</div><input id="ao-price" inputmode="decimal" placeholder="0" value="${price && h.price != null ? g6(h.price) : ""}"></div>
      ${price ? `<div><div class="lbl" style="margin-top:0">التاريخ</div><input id="ao-date" type="date" value="${todayISO()}"></div>` : ""}</div>
    ${price ? "" : `<div class="two"><div><div class="lbl">${assetOp === "buy" ? "الدفع من حساب" : "الإيداع في حساب"}</div><select id="ao-acc">${accounts().map(x => `<option value="${x.id}">${esc(x.name)}</option>`).join("")}</select></div>
      <div><div class="lbl">التاريخ</div><input id="ao-date" type="date" value="${todayISO()}"></div></div>
      <div class="muted" id="ao-total" style="margin-top:6px"></div>`}
    <button class="btn primary" data-act="ao-save" data-id="${id}">${assetOp === "buy" ? "تسجيل الشراء" : assetOp === "sell" ? "تسجيل البيع" : "تحديث السعر"}</button>
    <div class="lbl" style="margin-top:16px">العمليات وتحديثات السعر</div>
    ${ops.length ? `<div class="list" style="box-shadow:none;border:1px solid var(--border)">${ops.map(o => `<button class="tx" data-act="ao-del" data-key="${o[0]}" data-id="${id}">
      <div class="body"><div class="t">${esc(o[2])}${o[3] != null ? ` ${g6(o[3])} ${esc(unit)}` : ""}</div>
      <div class="s">${o[1]} • ${o[3] != null ? `بسعر ${g6(o[5])}` : `السعر ${g6(o[5])}`}${o[6] ? ` • ${esc(o[6])}` : ""}${o[7] ? ` • ${esc(o[7])}` : ""}</div></div>
      <div class="a">${o[4] != null ? N(o[4]) : ""}</div></button>`).join("")}</div>
      <p class="muted">اضغط على عملية لحذفها.</p>` : `<p class="muted">لا توجد عمليات بعد.</p>`}
    <div class="lbl" style="margin-top:16px">🤲 الزكاة</div>
    <p class="muted" style="margin:0">${esc(zcls.unknown ? "اختر الغرض ليُحسب في الزكاة بدقة." : zcls.reason)}</p>
    ${zkAssetFields(kind, { purpose, purity, acquired }, "asz-set", id)}
    <button class="btn danger" data-act="as-del" data-id="${id}">حذف الأصل</button>`);
}
async function saveAssetOp(id) {
  const a = q1("SELECT id, name, kind, unit FROM assets WHERE id=?", [id]), d = $("#ao-date").value, price = parseAmount($("#ao-price").value);
  if (!validDate(d)) return toast("اختر التاريخ", true);
  if (!price) return toast(`أدخل ${assetPriceLabel(a[2], a[3])} بشكل صحيح`, true);
  if (assetOp === "price") {
    run("INSERT INTO asset_prices(asset_id, date, price) VALUES (?,?,?)", [id, d, price]);
    await persist(); render(); openAsset(id); return toast(`تم تحديث سعر ${esc(a[1])} ✓`);
  }
  const qty = parseAmount($("#ao-qty").value);
  if (!qty) return toast(`أدخل ${assetQtyLabel(a[2], a[3])} بشكل صحيح`, true);
  if (assetOp === "sell" && qty > holding(id).qty + 1e-9) return toast("الكمية المباعة أكبر من الكمية التي تملكها", true);
  run("INSERT INTO asset_tx(asset_id, date, type, qty, amount, account_id, note) VALUES (?,?,?,?,?,?,'')", [id, d, assetOp, qty, qty * price, +$("#ao-acc").value]);
  run("INSERT INTO asset_prices(asset_id, date, price) VALUES (?,?,?)", [id, d, price]);
  await persist(); render(); openAsset(id);
  toast(`تم تسجيل ${assetOp === "buy" ? "الشراء" : "البيع"}: ${g6(qty)} ${esc(a[3])} — ${money(qty * price)}`);
}
async function deleteAssetOp(id, key) {
  if ("LP".includes(key[0])) return toast("هذه الحركة مرتبطة بدين؛ عدّلها أو احذفها من صفحة الديون", true);
  if (!confirm("حذف العملية المحددة؟")) return;
  run(`DELETE FROM ${key[0] === "x" ? "asset_tx" : "asset_prices"} WHERE id=?`, [+key.slice(1)]);
  await persist(); render(); openAsset(id); toast("تم الحذف");
}
async function deleteAsset(id) {
  const name = val("SELECT name FROM assets WHERE id=?", [id]);
  if (assetLoanUsage(id)) return toast(`«${esc(name)}» مرتبط بديون في صفحة الديون.<br>عدّل تلك الديون أو احذفها أولاً.`, true, 6000);
  if (!confirm(`حذف «${name}» وكل عملياته؟\nستتغير أرصدة الحسابات المرتبطة بعمليات الشراء والبيع تبعاً لذلك.`)) return;
  run("DELETE FROM asset_tx WHERE asset_id=?", [id]); run("DELETE FROM asset_prices WHERE asset_id=?", [id]); run("DELETE FROM assets WHERE id=?", [id]);
  await persist(); closeSheet(); render(); toast("تم حذف الأصل");
}

/* ---------- الديون والقروض (بالعملة المحلية أو الأجنبية) */
const lform = {};
const loanById = id => loansList().find(l => l[0] === id);
function openLoanForm(id) {
  const l = id ? loanById(id) : null;
  Object.assign(lform, l ? { id, dir: l[1], person: l[2], date: l[3], amount: g6(l[4]), due: l[5] || "", cur: l[11], rate: l[11] ? g6(l[12]) : "",
      src: l[13] ? `s${l[13]}` : `a${l[6] || defaultAccount()}`, note: l[7] || "" }
    : { id: null, dir: "lent", person: "", date: todayISO(), amount: "", due: "", cur: "", rate: "", src: `a${defaultAccount()}`, note: "" });
  const z = id ? q1("SELECT zakat_kind, zakat_hope, zakat_value FROM loans WHERE id=?", [id]) : null;
  Object.assign(lform, { zk: z ? z[0] || "" : "", hope: z ? z[1] || "" : "", zval: z && z[2] != null ? g6(z[2]) : "" });
  drawLoanForm();
}
function readLoanForm() {
  const g = id => document.getElementById(id);
  for (const [k, el] of [["person", "l-person"], ["amount", "l-amount"], ["date", "l-date"], ["due", "l-due"], ["rate", "l-rate"], ["note", "l-note"], ["src", "l-src"], ["zval", "l-zval"]])
    if (g(el)) lform[k] = g(el).value;
}
function loanEquiv() {
  const a = parseAmount(lform.amount), r = parseAmount(lform.rate);
  return lform.cur && a && r ? `= ${money(a * r)}` : "";
}
function drawLoanForm() {
  const srcs = loanSources(lform.cur);
  if (!srcs.some(s => s.key === lform.src)) lform.src = srcs[0].key;
  const lent = lform.dir === "lent";
  sheet(`${sheetHead(lform.id ? "تعديل الدين" : "دين جديد")}
    <div class="seg"><button class="${lent ? "on" : ""}" data-act="l-dir" data-v="lent">أقرضتُ (لي عند غيري)</button>
      <button class="${lent ? "" : "on"}" data-act="l-dir" data-v="borrowed">اقترضتُ (عليّ لغيري)</button></div>
    <div class="lbl">الشخص أو الجهة</div><input id="l-person" list="l-people" value="${esc(lform.person)}" placeholder="مثال: أحمد" style="width:100%">
    <datalist id="l-people">${people().map(p => `<option value="${esc(p)}">`).join("")}</datalist>
    <div class="two"><div><div class="lbl">المبلغ</div><input id="l-amount" inputmode="decimal" value="${esc(lform.amount)}" placeholder="0.00"></div>
      <div><div class="lbl">العملة</div><select id="l-cur"><option value="">${LOCAL_CURRENCY}</option>${FOREIGN_CURRENCIES.map(c => `<option ${c === lform.cur ? "selected" : ""}>${c}</option>`).join("")}</select></div></div>
    ${lform.cur ? `<div class="two"><div><div class="lbl">سعر صرف ${esc(lform.cur)} يوم الدين</div><input id="l-rate" inputmode="decimal" value="${esc(lform.rate)}" placeholder="مثال: 4.85"></div>
      <div><div class="lbl">بعملتك المحلية</div><div id="l-equiv" style="padding:10px 2px;font-weight:700">${loanEquiv()}</div></div></div>` : ""}
    <div class="lbl">${lent ? "خرج المبلغ من" : "دخل المبلغ إلى"} (حساب أو مدخرات)</div>
    <select id="l-src" style="width:100%">${srcs.map(s => `<option value="${s.key}" ${s.key === lform.src ? "selected" : ""}>${esc(s.label)}</option>`).join("")}</select>
    <div class="two"><div><div class="lbl">التاريخ</div><input id="l-date" type="date" value="${lform.date}"></div>
      <div><div class="lbl">الاستحقاق (اختياري)</div><input id="l-due" type="date" value="${lform.due}"></div></div>
    <div class="lbl">ملاحظة</div><input id="l-note" value="${esc(lform.note)}" placeholder="اختياري" style="width:100%">
    ${lent ? `<div class="lbl">🤲 للزكاة: نوع الدين</div><div class="chips">${ZK_LOAN_KINDS.map(([k, l]) => `<button class="chip sm ${lform.zk === k ? "on" : ""}" data-act="lz" data-f="zk" data-v="${k}">${l}</button>`).join("")}
        ${ZK_HOPE.map(([k, l]) => `<button class="chip sm ${lform.hope === k ? "on" : ""}" data-act="lz" data-f="hope" data-v="${k}">${l}</button>`).join("")}</div>
      <p class="muted" style="font-size:12px;margin:4px 2px 0">${lform.zk === "trade" ? (lform.hope === "bad" ? "دين متعثر: لا يُحسب، ويُزكّى بعد قبضه عن سنة واحدة." : "دين تجارة مرجوّ: يُزكّى كل سنة بقيمته.")
        : lform.zk === "qard" ? "قرض حسن: لا زكاة فيه حتى يُقبض، ثم عن سنة واحدة." : "اختر النوع ليُحسب في الزكاة بدقة."}</p>
      ${lform.zk === "trade" && lform.hope !== "bad" ? `<div class="lbl">قيمته الحالية لو بيع اليوم (للدين المؤجل فقط)</div><input id="l-zval" inputmode="decimal" value="${esc(lform.zval)}" placeholder="اختياري" style="width:100%">` : ""}` : ""}
    <button class="btn primary" data-act="loan-save">${lform.id ? "حفظ التعديل" : "تسجيل الدين"}</button>`);
}
async function saveLoan() {
  readLoanForm();
  const person = lform.person.trim(), amount = parseAmount(lform.amount);
  if (!person) return toast("اكتب اسم الشخص أو الجهة", true);
  if (!amount) return toast("أدخل مبلغاً صحيحاً أكبر من صفر", true);
  if (!validDate(lform.date) || (lform.due && !validDate(lform.due))) return toast("صيغة التاريخ غير صحيحة", true);
  let rate = 1;
  if (lform.cur) { rate = parseAmount(lform.rate); if (!rate) return toast(`أدخل سعر صرف ${esc(lform.cur)} بعملتك المحلية (مثلاً 3.75)`, true); }
  const src = loanSources(lform.cur).find(s => s.key === lform.src) || { kind: "acc", id: defaultAccount() };
  if (src.kind === "asset" && lform.dir === "lent") {
    let have = holding(src.id).qty;
    const old = lform.id ? loanById(lform.id) : null;
    if (old && old[13] === src.id && old[1] === "lent") have += old[4];   // عند التعديل: المبلغ القديم عاد إلى المدخرات
    if (amount > have + 1e-9) return toast(`المبلغ أكبر مما في مدخراتك (${g6(have)} ${esc(lform.cur)})`, true);
  }
  const args = [lform.dir, person, lform.date, amount, lform.due || null, src.kind === "acc" ? src.id : null, lform.note.trim(),
    lform.cur || "", lform.cur ? rate : 1, src.kind === "asset" ? src.id : null];
  const lentZ = lform.dir === "lent", zval = lentZ && lform.zk === "trade" ? parseAmount(lform.zval) || null : null;
  args.push(lentZ ? lform.zk || null : null, lentZ ? lform.hope || null : null, zval);
  let id = lform.id;
  if (id) run("UPDATE loans SET direction=?, person=?, date=?, amount=?, due_date=?, account_id=?, note=?, currency=?, rate=?, asset_id=?, zakat_kind=?, zakat_hope=?, zakat_value=? WHERE id=?", [...args, id]);
  else { run("INSERT INTO loans(direction, person, date, amount, due_date, account_id, note, currency, rate, asset_id, zakat_kind, zakat_hope, zakat_value) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", args); id = val("SELECT last_insert_rowid()"); }
  await persist(); render(); openLoan(id); toast(lform.id ? "تم حفظ الدين ✓" : "تم تسجيل الدين ✓");
}
function openLoan(id) {
  const l = loanById(id);
  if (!l) return closeSheet();
  const lent = l[1] === "lent", [st, cls] = loanStatus(l), left = Math.max(0, l[4] - l[8]), cur = l[11];
  const srcName = l[14] ? `مدخراتي: ${l[14]}` : l[10] || "—";
  let info = `بتاريخ ${l[3]} • ${lent ? "من" : "إلى"}: ${esc(srcName)} • الاستحقاق: ${l[5] || "غير محدد"}`, fx = null;
  if (cur) {
    fx = loanFx(l);
    info += `<br>سعر الصرف يوم الدين ${g6(l[12])} = ${money(l[4] * l[12])}<br>السعر الحالي ${g6(fx.rateNow)} • المتبقي يعادل ${money(left * fx.rateNow)}`;
    const diff = fx.realized + fx.unrealized;
    if (Math.abs(diff) > 0.005) info += `<br>فرق سعر الصرف: <span class="${diff > 0 ? "success" : "danger"}">${diff > 0 ? "ربح" : "خسارة"} ${money(Math.abs(diff))}</span>` +
      (Math.abs(fx.realized) > 0.005 ? ` (منه ${money(fx.realized)} محقق من الدفعات)` : "");
  }
  if (lent) {
    const [zk, hope] = q1("SELECT zakat_kind, zakat_hope FROM loans WHERE id=?", [id]);
    info += `<br>🤲 للزكاة: ${zk || hope ? [zkLabel(ZK_LOAN_KINDS, zk), zkLabel(ZK_HOPE, hope)].filter(Boolean).join(" • ") : "لم يُحدَّد نوعه (عدّل الدين)"}`;
  }
  const pct = l[4] ? l[8] / l[4] * 100 : 0, pays = loanPayments(id), srcs = loanSources(cur);
  const def = l[13] ? `s${l[13]}` : `a${l[6]}`;
  sheet(`${sheetHead(`${lent ? `أقرضتُ ${esc(l[2])}` : `اقترضتُ من ${esc(l[2])}`}`)}
    <p class="muted" style="margin-top:0"><span class="${cls}" style="font-weight:700">${st}</span> • ${info}${l[7] ? `<br>${esc(l[7])}` : ""}</p>
    ${statGrid([["المبلغ", loanAmountText(l[4], cur)], [lent ? "المُسترد" : "المسدَّد", loanAmountText(l[8], cur)], ["المتبقي", loanAmountText(left, cur), left <= 0.005 ? "success" : ""]])}
    <div class="bar" style="margin-top:8px"><i style="width:${Math.min(pct, 100)}%;background:var(--success)"></i></div>
    <div class="muted" style="margin-top:4px">${Math.round(pct)}% ${lent ? "مُسترد" : "مُسدَّد"}</div>
    ${left > 0.005 ? `<div class="lbl" style="margin-top:14px">${lent ? "تسجيل استرداد" : "تسجيل سداد"}</div>
      <div class="two"><div style="display:flex;gap:6px"><input id="lp-amount" inputmode="decimal" placeholder="المبلغ${cur ? ` (${esc(cur)})` : ""}" style="flex:1;min-width:0">
        <button class="chip sm" data-act="lp-rest" data-v="${g6(left)}">الباقي</button></div>
        <input id="lp-date" type="date" value="${todayISO()}"></div>
      <div class="two" style="margin-top:8px">${cur ? `<input id="lp-rate" inputmode="decimal" value="${g6(fx.rateNow)}" placeholder="سعر الصرف يوم الدفعة">` : ""}
        <select id="lp-src" ${cur ? "" : 'style="grid-column:1/3"'}>${srcs.map(s => `<option value="${s.key}" ${s.key === def ? "selected" : ""}>${esc(s.label)}</option>`).join("")}</select></div>
      <input id="lp-note" placeholder="ملاحظة (اختياري)" style="width:100%;margin-top:8px">
      <button class="btn primary" data-act="lp-save" data-id="${id}">${lent ? "تسجيل استرداد" : "تسجيل سداد"}</button>` : ""}
    <div class="lbl" style="margin-top:16px">الدفعات</div>
    ${pays.length ? `<div class="list" style="box-shadow:none;border:1px solid var(--border)">${pays.map(p => `<button class="tx" data-act="lp-del" data-id="${p[0]}" data-loan="${id}">
      <div class="body"><div class="t">${loanAmountText(p[2], cur)}${cur ? ` × ${g6(p[5])}` : ""}</div><div class="s">${p[1]} • ${esc(p[3] || "—")}${p[4] ? ` — ${esc(p[4])}` : ""}</div></div>
      ${cur ? `<div class="a">${N(p[2] * p[5])}</div>` : ""}</button>`).join("")}</div><p class="muted">اضغط على دفعة لحذفها.</p>` : `<p class="muted">لا توجد دفعات بعد.</p>`}
    <div class="btn-row"><button class="btn" data-act="loan-edit" data-id="${id}">تعديل</button><button class="btn danger" data-act="loan-del" data-id="${id}">حذف</button></div>`);
}
async function saveLoanPayment(id) {
  const l = loanById(id), amount = parseAmount($("#lp-amount").value), d = $("#lp-date").value;
  if (!amount) return toast("أدخل مبلغاً صحيحاً أكبر من صفر", true);
  if (amount > l[4] - l[8] + 0.005) return toast(`المبلغ أكبر من المتبقي (${loanAmountText(l[4] - l[8], l[11])})`, true);
  if (!validDate(d)) return toast("اختر التاريخ", true);
  let rate = 1;
  if (l[11]) { rate = parseAmount($("#lp-rate").value); if (!rate) return toast(`أدخل سعر صرف ${esc(l[11])} يوم الدفعة`, true); }
  const src = loanSources(l[11]).find(s => s.key === $("#lp-src").value) || { kind: "acc", id: defaultAccount() };
  if (src.kind === "asset" && l[1] === "borrowed" && amount > holding(src.id).qty + 1e-9)
    return toast(`المبلغ أكبر مما في مدخراتك (${g6(holding(src.id).qty)} ${esc(l[11])})`, true);
  run("INSERT INTO loan_payments(loan_id, date, amount, account_id, note, rate, asset_id) VALUES (?,?,?,?,?,?,?)",
    [id, d, amount, src.kind === "acc" ? src.id : null, $("#lp-note").value.trim(), rate, src.kind === "asset" ? src.id : null]);
  await persist(); render(); openLoan(id);
  const nl = loanById(id);
  toast(nl[4] - nl[8] <= 0.005 ? `✓ تم سداد الدين بالكامل (${esc(nl[2])})` : "تم تسجيل الدفعة ✓");
}

/* ================================================================ الأحداث */
const EXPORTS = { rep: () => reportData(), monthly: () => monthlyExport(), wealth: () => wealthExport(), zakat: () => zakatExport() };
document.addEventListener("click", async e => {
  const b = e.target.closest("[data-act]");
  if (!b) return;
  const act = b.dataset.act, id = b.dataset.id ? +b.dataset.id : null;
  switch (act) {
    case "wseg": state.wseg = b.dataset.v; render(); break;
    case "export-data": openExport(b.dataset.what === "proj" ? () => projectExport(id) : EXPORTS[b.dataset.what]); break;
    case "exp-xlsx": await runExport("xlsx"); break;
    case "exp-pdf": await runExport("pdf"); break;
    // التصنيفات
    case "cat-new": openCat(null); break;
    case "cat": openCat(id); break;
    case "cat-save": await saveCat(id); break;
    case "cat-del": await deleteCat(id); break;
    case "sub-add": case "sub-ren": case "sub-del": await subAction(act, id, +b.dataset.cat); break;
    // المتكررة
    case "rec-new": openRec(null); break;
    case "rec": openRec(id); break;
    case "r-kind": readRec(); rform.kind = b.dataset.v; drawRec(); break;
    case "r-cat": readRec(); rform.cat = id; rform.sub = null; drawRec(); break;
    case "r-sub": readRec(); rform.sub = id; drawRec(); break;
    case "r-nec": readRec(); rform.nec = +b.dataset.v; drawRec(); break;
    case "rec-save": await saveRec(); break;
    case "rec-toggle": {
      setRecurringActive(rform.id, !rform.active);
      const n = applyRecurring();
      await persist(); closeSheet(); render();
      toast(rform.active ? "تم إيقاف العملية مؤقتاً" : `تم استئناف العملية${n ? ` وتسجيل ${n} عملية مستحقة` : ""} ✓`); break;
    }
    case "rec-del":
      if (confirm("حذف هذه العملية المتكررة؟\n(العمليات التي سُجّلت سابقاً لن تُحذف)")) {
        run("DELETE FROM recurring WHERE id=?", [rform.id]); await persist(); closeSheet(); render(); toast("تم الحذف");
      }
      break;
    // المشاريع
    case "proj-new": openProjForm(null); break;
    case "proj": openProj(id); break;
    case "proj-edit": openProjForm(id); break;
    case "proj-save": await saveProj(id); break;
    case "proj-done": openProjDone(id); break;
    case "proj-done-save": {
      const d = $("#p-done").value;
      if (!validDate(d)) return toast("اختر تاريخ الاكتمال", true);
      run("UPDATE projects SET closed=1, completed_date=? WHERE id=?", [d, id]);
      await persist(); render(); openProj(id);
      const p = projects().find(x => x[0] === id), diff = p[2] - p[6];
      toast(p[2] ? `اكتمل المشروع — ${diff >= 0 ? `وفّرت ${money(diff)} من الميزانية` : `تجاوزت الميزانية بـ ${money(-diff)}`}` : "اكتمل المشروع ✓", false, 5000); break;
    }
    case "proj-reopen":
      if (confirm("إعادة فتح المشروع؟\nسيعود للظهور في قائمة المشاريع عند إدخال مصروف.")) {
        run("UPDATE projects SET closed=0, completed_date=NULL WHERE id=?", [id]); await persist(); render(); openProj(id);
      }
      break;
    case "proj-del": {
      const [name, n] = q1("SELECT p.name, (SELECT COUNT(*) FROM expenses WHERE project_id=p.id) FROM projects p WHERE p.id=?", [id]);
      if (confirm(`حذف مشروع «${name}»؟` + (n ? `\n\nدفعاته (${n}) لن تُحذف، بل تبقى مسجلة كمصروفات استثنائية بدون مشروع.` : ""))) {
        run("UPDATE expenses SET project_id=NULL WHERE project_id=?", [id]); run("DELETE FROM projects WHERE id=?", [id]);
        await persist(); closeSheet(); render(); toast("تم حذف المشروع");
      }
      break;
    }
    // التقارير والزكاة
    case "rp-preset": reportPreset(b.dataset.v); render(); break;
    case "zk-test": showZakat(nextEventForTest(), true); break;
    case "zk-open": closeSheet(); state.tab = "zakat"; render(); scrollTo(0, 0); break;
    case "zk-calc": openZakatCalc(); break;
    case "zk-calc-save": await saveZakatCalc(); break;
    case "zk-missing": openZakatMissing(); break;
    case "zm-set": await zakatAnswer(b); break;
    case "zm-save": { const n = zmSaveInputs(); if (!n) return toast("اكتب التاريخ أو القيمة أولاً", true); await persist(); render(); openZakatMissing(); toast("تم الحفظ ✓"); break; }
    case "zk-record": await recordZakat(); break;
    case "zk-rec": openZakatRecord(id); break;
    case "zk-history": openZakatHistory(); break;
    case "zp-rest": $("#zp-amount").value = b.dataset.v; break;
    case "zp-save": await saveZakatPayment(id); break;
    case "zk-rec-del": await deleteZakatRecord(id); break;
    case "asz": aform.unit = $("#as-unit").value.trim() || aform.unit; aform[b.dataset.f] = b.dataset.f === "purity" ? +b.dataset.v : b.dataset.v; openAssetNew(); break;
    case "asz-set": {
      const col = { purpose: "zakat_purpose", purity: "purity", acquired: "acquired" }[b.dataset.f];
      run(`UPDATE assets SET ${col}=? WHERE id=?`, [b.dataset.f === "purity" ? +b.dataset.v : b.dataset.v, id]);
      await persist(); render(); openAsset(id); toast("تم الحفظ ✓"); break;
    }
    case "lz": readLoanForm(); lform[b.dataset.f] = b.dataset.v; drawLoanForm(); break;
    case "zk-stop": setSetting("zakat_reminder", "0"); await persist(); closeSheet(); render(); toast("تم إيقاف تنبيه الزكاة والصدقة — يمكنك تفعيله من «الزكاة والصدقة»", false, 4500); break;
    // الحسابات
    case "acc-st": openStatement(id); break;
    case "acc-edit": openAccount(id); break;
    case "acc-del": await deleteAccount(id); break;
    case "mv": await mvAction(b.dataset.key); break;
    case "tr-new": openTransfer(b.dataset.from ? +b.dataset.from : null); break;
    case "tr-save": await saveTransfer(); break;
    // الاستثمار
    case "as-new": openAssetNew(); break;
    case "as-kind": Object.assign(aform, { kind: b.dataset.v, unit: ASSET_KIND_INFO[b.dataset.v][0][0], purpose: null, purity: null, acquired: null }); openAssetNew(); break;
    case "as-unit": aform.unit = b.dataset.v; $("#as-unit").value = b.dataset.v;
      document.querySelectorAll("[data-act='as-unit']").forEach(x => x.classList.toggle("on", x === b)); break;
    case "as-save": await saveAssetNew(); break;
    case "asset": assetOp = "buy"; openAsset(id); break;
    case "as-op": assetOp = b.dataset.v; openAsset(id); break;
    case "ao-save": await saveAssetOp(id); break;
    case "ao-del": await deleteAssetOp(id, b.dataset.key); break;
    case "as-del": await deleteAsset(id); break;
    // الديون
    case "loan-new": openLoanForm(null); break;
    case "loan": openLoan(id); break;
    case "loan-edit": openLoanForm(id); break;
    case "l-dir": readLoanForm(); lform.dir = b.dataset.v; drawLoanForm(); break;
    case "loan-save": await saveLoan(); break;
    case "loan-del":
      if (confirm("حذف هذا الدين وكل دفعات سداده؟")) {
        run("DELETE FROM loan_payments WHERE loan_id=?", [id]); run("DELETE FROM loans WHERE id=?", [id]);
        await persist(); closeSheet(); render(); toast("تم حذف الدين");
      }
      break;
    case "lp-rest": $("#lp-amount").value = b.dataset.v; break;
    case "lp-save": await saveLoanPayment(id); break;
    case "lp-del":
      if (confirm("حذف الدفعة المحددة؟")) {
        run("DELETE FROM loan_payments WHERE id=?", [id]); await persist(); render(); openLoan(+b.dataset.loan); toast("تم حذف الدفعة");
      }
      break;
  }
});
function nextEventForTest() {
  const t = todayISO(), evs = zakatEvents(t).sort(byStart);
  return evs.find(e => e[2] >= t) || evs[0];
}
document.addEventListener("change", async e => {
  const id = e.target.id;
  if (id.startsWith("rp-") && state.rep) {
    const v = e.target.value;
    if (id === "rp-from") state.rep.from = v;
    if (id === "rp-to") state.rep.to = v;
    if (id === "rp-period") state.rep.period = v;
    if (id === "rp-cat") state.rep.cat = +v;
    if (id === "rp-nec") state.rep.nec = v;
    if (id === "rp-incl") state.rep.incl = e.target.checked;
    if (id === "rp-from" || id === "rp-to") state.rep.preset = "";
    if (validDate(state.rep.from) && validDate(state.rep.to)) { const y = scrollY; render(); scrollTo(0, y); }
  }
  if (id === "mo-year") { state.year = e.target.value; render(); }
  if (id === "zk-on") { setSetting("zakat_reminder", e.target.checked ? "1" : "0"); await persist(); toast(e.target.checked ? "تم تفعيل تنبيه الزكاة والصدقة" : "تم إيقاف تنبيه الزكاة والصدقة"); }
  if (id === "l-cur") {
    readLoanForm(); lform.cur = e.target.value;
    if (lform.cur) { const r = currencyRate(lform.cur); lform.rate = r ? g6(r) : ""; } else lform.rate = "";
    drawLoanForm();
  }
  if (id === "l-src" && lform.cur && !String($("#l-rate").value).trim() && e.target.value[0] === "s") {
    const r = currencyRate(lform.cur); if (r) $("#l-rate").value = g6(r);
  }
  if (id === "f-proj" && $("#f-exc")) { if (+e.target.value) $("#f-exc").checked = true; }
});
document.addEventListener("input", e => {
  const id = e.target.id;
  if ((id === "l-amount" || id === "l-rate") && $("#l-equiv")) { readLoanForm(); $("#l-equiv").innerHTML = loanEquiv(); }
  if ((id === "ao-qty" || id === "ao-price") && $("#ao-total")) {
    const qq = parseAmount($("#ao-qty").value), p = parseAmount($("#ao-price").value);
    $("#ao-total").innerHTML = qq && p ? `الإجمالي: ${money(qq * p)}` : "";
  }
});
