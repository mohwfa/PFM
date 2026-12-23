/* المدير المالي الشخصي — نسخة الهاتف (مختصرة)
 * تعمل دون إنترنت، وتحفظ البيانات في الهاتف بصيغة قاعدة بيانات برنامج الكمبيوتر نفسها،
 * فتنتقل البيانات بين الجهازين بملف النسخة الاحتياطية (.db). */
"use strict";

const APP_NAME = "المدير المالي الشخصي";
const VERSION = "2.0";
const BACKUP_DAYS = 14;   // التذكير بالنسخ الاحتياطي بعد هذه المدة
const SNOOZE_DAYS = 3;    // «ذكّرني لاحقاً»
const MONTHS = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"];
const WEEKDAYS = ["الأحد", "الإثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت"];
// داخل تطبيق أندرويد: جسر إلى الكود الأصلي (حفظ الملفات ومشاركتها ورقم الإصدار)
const ANDROID = window.AndroidApp || null;
const androidApkUrl = n => `https://github.com/mohwfa/PFM/releases/download/android-${n}/PFM-Android.apk`;
const DEFAULT_CURRENCY = "د.ل";   // الدينار الليبي
const AUTHOR = { name: "محمد وفاء", whatsapp: "+218918622763", url: "https://wa.me/218918622763" };
const ACCOUNT_KINDS = { cash: "نقد", bank: "حساب مصرفي", wallet: "محفظة إلكترونية", other: "أخرى" };
// أيقونة ولون ثابت لكل تصنيف — نفس القواعد في برنامج الكمبيوتر (pfm_core.py)
const CAT_ICON_RULES = [
  [["طعام", "أكل", "مطعم", "مطاعم", "بقال", "غذاء", "شراب"], "🍴"],
  [["قهوة", "مقهى"], "☕"],
  [["مواصلات", "سيار", "وقود", "بنزين", "نقل", "تاكسي"], "🚗"],
  [["سكن", "إيجار", "ايجار", "منزل", "بيت", "فواتير", "كهرباء"], "🏠"],
  [["صحة", "طب", "دواء", "أدوية", "علاج", "مستشفى"], "💊"],
  [["تسوق", "ملابس", "مشتريات"], "🛒"],
  [["تعليم", "دراس", "مدرس", "جامع", "كتب", "دورات"], "🎓"],
  [["ترفيه", "نزه", "سفر", "سياحة", "رحل"], "🎉"],
  [["اتصال", "جوال", "هاتف", "إنترنت", "انترنت"], "📱"],
  [["هدايا", "هدية", "مناسبات"], "🎁"],
  [["صدق", "زكا", "تبرع", "خير"], "🤲"],
  [["أطفال", "اطفال", "أولاد", "الأبناء"], "🧸"],
  [["رياض", "نادي"], "⚽"],
  [["عناية", "تجميل", "حلاق"], "💈"],
  [["حيوان", "قطط"], "🐾"],
  [["اشتراك"], "🔔"],
  [["ادخار", "استثمار"], "💰"],
  [["أخرى", "اخرى", "متفرق"], "📦"],
];
const CAT_PALETTE = ["#3b82f6", "#f59e0b", "#10b981", "#ef4444", "#8b5cf6", "#06b6d4",
  "#ec4899", "#84cc16", "#f97316", "#14b8a6", "#a855f7", "#eab308"];
const OTHER_COLOR = "#94a3b8";
const DEFAULT_CATEGORIES = [
  ["طعام وشراب", 1, ["بقالة", "مطاعم", "قهوة ومشروبات"]],
  ["مواصلات", 1, ["وقود", "سيارة أجرة", "صيانة السيارة"]],
  ["سكن وفواتير", 1, ["إيجار", "كهرباء", "ماء", "إنترنت"]],
  ["صحة", 1, ["أدوية", "طبيب", "تحاليل"]],
  ["تسوق", 0, ["ملابس", "أجهزة", "مستلزمات منزلية"]],
  ["تعليم", 1, ["رسوم دراسية", "كتب", "دورات"]],
  ["ترفيه", 0, ["خروج ونزهات", "سفر", "اشتراكات"]],
  ["اتصالات", 1, ["رصيد الجوال", "باقات"]],
  ["أخرى", 0, []],
];

// نفس بنية قاعدة بيانات برنامج الكمبيوتر
const SCHEMA = `
CREATE TABLE IF NOT EXISTS categories (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL UNIQUE,
  budget REAL NOT NULL DEFAULT 0, necessary INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS subcategories (id INTEGER PRIMARY KEY AUTOINCREMENT,
  category_id INTEGER NOT NULL REFERENCES categories(id) ON DELETE CASCADE, name TEXT NOT NULL, UNIQUE (category_id, name));
CREATE TABLE IF NOT EXISTS expenses (id INTEGER PRIMARY KEY AUTOINCREMENT, date TEXT NOT NULL, amount REAL NOT NULL,
  category_id INTEGER NOT NULL REFERENCES categories(id), sub_id INTEGER, necessary INTEGER NOT NULL DEFAULT 1,
  note TEXT DEFAULT '', recurring_id INTEGER, exceptional INTEGER NOT NULL DEFAULT 0, project_id INTEGER, account_id INTEGER);
CREATE TABLE IF NOT EXISTS income (id INTEGER PRIMARY KEY AUTOINCREMENT, date TEXT NOT NULL, amount REAL NOT NULL,
  source TEXT NOT NULL DEFAULT '', note TEXT DEFAULT '', recurring_id INTEGER, account_id INTEGER);
CREATE TABLE IF NOT EXISTS recurring (id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL, amount REAL NOT NULL,
  category_id INTEGER, sub_id INTEGER, necessary INTEGER NOT NULL DEFAULT 1, source TEXT DEFAULT '', note TEXT DEFAULT '',
  day INTEGER NOT NULL, start_month TEXT NOT NULL, last_month TEXT, active INTEGER NOT NULL DEFAULT 1,
  total_count INTEGER, done_count INTEGER NOT NULL DEFAULT 0, account_id INTEGER);
CREATE TABLE IF NOT EXISTS projects (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL UNIQUE,
  budget REAL NOT NULL DEFAULT 0, start_date TEXT NOT NULL, closed INTEGER NOT NULL DEFAULT 0, note TEXT DEFAULT '',
  completed_date TEXT);
CREATE TABLE IF NOT EXISTS accounts (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL UNIQUE,
  kind TEXT NOT NULL DEFAULT 'cash', opening REAL NOT NULL DEFAULT 0, opening_date TEXT NOT NULL, note TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS transfers (id INTEGER PRIMARY KEY AUTOINCREMENT, date TEXT NOT NULL, from_id INTEGER NOT NULL,
  to_id INTEGER NOT NULL, amount REAL NOT NULL, note TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS assets (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL UNIQUE,
  kind TEXT NOT NULL DEFAULT '', unit TEXT NOT NULL DEFAULT '', note TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS asset_tx (id INTEGER PRIMARY KEY AUTOINCREMENT, asset_id INTEGER NOT NULL, date TEXT NOT NULL,
  type TEXT NOT NULL, qty REAL NOT NULL, amount REAL NOT NULL, account_id INTEGER, note TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS asset_prices (id INTEGER PRIMARY KEY AUTOINCREMENT, asset_id INTEGER NOT NULL,
  date TEXT NOT NULL, price REAL NOT NULL);
CREATE TABLE IF NOT EXISTS loans (id INTEGER PRIMARY KEY AUTOINCREMENT, direction TEXT NOT NULL, person TEXT NOT NULL,
  date TEXT NOT NULL, amount REAL NOT NULL, due_date TEXT, account_id INTEGER, note TEXT DEFAULT '',
  currency TEXT NOT NULL DEFAULT '', rate REAL NOT NULL DEFAULT 1, asset_id INTEGER);
CREATE TABLE IF NOT EXISTS loan_payments (id INTEGER PRIMARY KEY AUTOINCREMENT, loan_id INTEGER NOT NULL,
  date TEXT NOT NULL, amount REAL NOT NULL, account_id INTEGER, note TEXT DEFAULT '',
  rate REAL NOT NULL DEFAULT 1, asset_id INTEGER);
CREATE TABLE IF NOT EXISTS zakat_records (id INTEGER PRIMARY KEY AUTOINCREMENT, date TEXT NOT NULL, gold_price REAL,
  silver_price REAL, nisab REAL, base REAL, due REAL NOT NULL DEFAULT 0, details TEXT DEFAULT '', note TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT);
CREATE INDEX IF NOT EXISTS idx_exp_date ON expenses(date);
CREATE INDEX IF NOT EXISTS idx_inc_date ON income(date);`;

// أعمدة أُضيفت في إصدارات لاحقة من برنامج الكمبيوتر (لدعم النسخ الاحتياطية القديمة)
const LATER_COLUMNS = [
  ["categories", "budget", "REAL NOT NULL DEFAULT 0"], ["categories", "necessary", "INTEGER NOT NULL DEFAULT 1"],
  ["expenses", "sub_id", "INTEGER"], ["expenses", "necessary", "INTEGER NOT NULL DEFAULT 1"],
  ["expenses", "recurring_id", "INTEGER"], ["expenses", "exceptional", "INTEGER NOT NULL DEFAULT 0"],
  ["expenses", "project_id", "INTEGER"], ["expenses", "account_id", "INTEGER"], ["income", "account_id", "INTEGER"],
  ["recurring", "total_count", "INTEGER"], ["recurring", "done_count", "INTEGER NOT NULL DEFAULT 0"],
  ["recurring", "account_id", "INTEGER"], ["projects", "completed_date", "TEXT"],
  // الديون بعملة أجنبية: العملة وسعر الصرف، ومدخرات العملة إن خرج المبلغ منها أو دخل إليها
  ["loans", "currency", "TEXT NOT NULL DEFAULT ''"], ["loans", "rate", "REAL NOT NULL DEFAULT 1"], ["loans", "asset_id", "INTEGER"],
  ["loan_payments", "rate", "REAL NOT NULL DEFAULT 1"], ["loan_payments", "asset_id", "INTEGER"],
  // حاسبة الزكاة: تاريخ تملك الرصيد الافتتاحي، وغرض الأصل وعياره وطريقة تملكه، ونوع الدين لي ورجاؤه، ونوع الدخل
  ["accounts", "held_since", "TEXT"], ["assets", "zakat_purpose", "TEXT"], ["assets", "purity", "REAL"], ["assets", "acquired", "TEXT"],
  ["loans", "zakat_kind", "TEXT"], ["loans", "zakat_hope", "TEXT"], ["loans", "zakat_value", "REAL"],
  ["income", "zakat_kind", "TEXT NOT NULL DEFAULT 'new'"], ["expenses", "zakat_id", "INTEGER"],
];

/* ---------- المزامنة (الدمج الذكي) — مطابقة لبرنامج الكمبيوتر */
const SYNC_TABLES = {
  accounts: "name", categories: "name", subcategories: "category_id || '|' || name", projects: "name", assets: "name",
  recurring: "kind || '|' || amount || '|' || day || '|' || start_month", zakat_records: "date || '|' || due",
  expenses: "date || '|' || amount || '|' || category_id", income: "date || '|' || amount || '|' || source",
  transfers: "date || '|' || amount || '|' || from_id || '|' || to_id",
  asset_tx: "asset_id || '|' || date || '|' || type || '|' || qty || '|' || amount",
  asset_prices: "asset_id || '|' || date || '|' || price",
  loans: "direction || '|' || person || '|' || date || '|' || amount", loan_payments: "loan_id || '|' || date || '|' || amount",
};
const SYNC_FKS = {
  subcategories: { category_id: "categories" },
  recurring: { category_id: "categories", sub_id: "subcategories", account_id: "accounts" },
  expenses: { category_id: "categories", sub_id: "subcategories", project_id: "projects", account_id: "accounts", recurring_id: "recurring",
    zakat_id: "zakat_records" },
  income: { account_id: "accounts", recurring_id: "recurring" },
  transfers: { from_id: "accounts", to_id: "accounts" },
  asset_tx: { asset_id: "assets", account_id: "accounts" }, asset_prices: { asset_id: "assets" },
  loans: { account_id: "accounts", asset_id: "assets" }, loan_payments: { loan_id: "loans", account_id: "accounts", asset_id: "assets" },
};
const SYNC_REQUIRED = new Set(["subcategories.category_id", "expenses.category_id", "transfers.from_id", "transfers.to_id",
  "asset_tx.asset_id", "asset_prices.asset_id", "loan_payments.loan_id"]);
const SYNC_NATURAL = { accounts: ["name"], categories: ["name"], subcategories: ["category_id", "name"], projects: ["name"], assets: ["name"] };
const SQL_NOW = "strftime('%Y-%m-%dT%H:%M:%fZ','now')";
const LEGACY_TIME = "2000-01-01T00:00:00.000Z";
const utcNow = () => new Date().toISOString();

let SQL, db;
const state = { tab: "home", month: "", txFilter: "all", txQuery: "", txCat: 0, lockedAt: 0 };

/* ================================================================ أدوات */
const pad = n => String(n).padStart(2, "0");
const isoOf = d => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
const todayISO = () => isoOf(new Date());
function ymAdd(ym, k) {
  let [y, m] = ym.split("-").map(Number);
  m += k; y += Math.floor((m - 1) / 12); m = ((m - 1) % 12 + 12) % 12 + 1;
  return `${y}-${pad(m)}`;
}
function monthRange(ym) {
  const [y, m] = ym.split("-").map(Number);
  return [`${ym}-01`, `${ym}-${pad(new Date(y, m, 0).getDate())}`];
}
const ymLabel = ym => { const [y, m] = ym.split("-"); return `${MONTHS[+m - 1]} ${y}`; };
function dayLabel(iso) {
  const [y, m, d] = iso.split("-").map(Number);
  const dt = new Date(y, m - 1, d), t = todayISO();
  const yest = isoOf(new Date(Date.now() - 864e5));
  if (iso === t) return "اليوم";
  if (iso === yest) return "أمس";
  return `${WEEKDAYS[dt.getDay()]} ${d} ${MONTHS[m - 1]}`;
}
const fmt = n => (Math.round(n * 100) / 100).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const N = n => `<span class="num">${fmt(n)}</span>`;
// رقم بإشارة داخل العنصر نفسه حتى لا تنقلب الإشارة في النص العربي
const S = (n, plus = false) => `<span class="num">${n < 0 ? "−" : plus && n > 0 ? "+" : ""}${fmt(Math.abs(n))}</span>`;
function money(n) {
  const c = getSetting("currency", "");
  return `${S(n)}${c ? " " + esc(c) : ""}`;
}
function parseAmount(s) {
  s = String(s || "").trim().replace(/[٠-٩]/g, d => "٠١٢٣٤٥٦٧٨٩".indexOf(d)).replace(/[,،\s]/g, "").replace("٫", ".");
  const v = parseFloat(s);
  return isFinite(v) && v > 0 ? v : null;
}
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const $ = (s, el = document) => el.querySelector(s);
function catIcon(name) {
  const n = name || "";
  for (const [words, icon] of CAT_ICON_RULES) if (words.some(w => n.includes(w))) return icon;
  return "🔖";
}
// لون التصنيف حسب ترتيبه الأبجدي بين التصنيفات (مثل برنامج الكمبيوتر)
function catColor(name) {
  if (catIcon(name) === "📦") return OTHER_COLOR;
  let i = 0;
  for (const [n] of q("SELECT name FROM categories ORDER BY name")) {
    if (n === name) return CAT_PALETTE[i % CAT_PALETTE.length];
    if (catIcon(n) !== "📦") i++;
  }
  return CAT_PALETTE[0];
}
// مصروفات الشهر حتى اليوم مقارنة بالفترة نفسها من الشهر الماضي (أو الشهر كاملاً لشهر سابق)
function monthCompare(ym) {
  const today = todayISO(), cur = today.slice(0, 7);
  const sum = (a, b) => val("SELECT COALESCE(SUM(amount),0) FROM expenses WHERE date BETWEEN ? AND ? AND exceptional=0", [a, b]);
  const prev = ymAdd(ym, -1), [ps, pe] = monthRange(prev), [s, e] = monthRange(ym);
  if (ym > cur) return null;
  let curSum, oldSum, partial = false;
  if (ym === cur) {
    const day = Math.min(+today.slice(8), +pe.slice(8));
    curSum = sum(s, today); oldSum = sum(ps, `${prev}-${pad(day)}`); partial = true;
  } else { curSum = sum(s, e); oldSum = sum(ps, pe); }
  return { cur: curSum, old: oldSum, pct: oldSum ? (curSum - oldSum) / oldSum * 100 : null, partial };
}

/* ================================================================ التخزين في الهاتف (IndexedDB) */
function idb() {
  return new Promise((ok, fail) => {
    const r = indexedDB.open("personal-finance", 1);
    r.onupgradeneeded = () => r.result.createObjectStore("files");
    r.onsuccess = () => ok(r.result);
    r.onerror = () => fail(r.error);
  });
}
async function idbGet(key) {
  const d = await idb();
  return new Promise((ok, fail) => {
    const r = d.transaction("files").objectStore("files").get(key);
    r.onsuccess = () => ok(r.result); r.onerror = () => fail(r.error);
  });
}
async function idbPut(key, val) {
  const d = await idb();
  return new Promise((ok, fail) => {
    const tx = d.transaction("files", "readwrite");
    tx.objectStore("files").put(val, key);
    tx.oncomplete = () => ok(); tx.onerror = () => fail(tx.error);
  });
}
const persist = () => idbPut("db", db.export());

/* ================================================================ قاعدة البيانات */
function q(sql, params = []) {
  const st = db.prepare(sql); st.bind(params);
  const rows = [];
  while (st.step()) rows.push(st.get());
  st.free();
  return rows;
}
const q1 = (sql, p) => q(sql, p)[0] || null;
const val = (sql, p) => { const r = q1(sql, p); return r ? r[0] : null; };
const run = (sql, p = []) => db.run(sql, p);
const getSetting = (k, d = "") => { const v = val("SELECT value FROM settings WHERE key=?", [k]); return v == null ? d : v; };
const setSetting = (k, v) => run("INSERT OR REPLACE INTO settings(key, value) VALUES (?,?)", [k, String(v)]);
const getBudget = () => Math.max(0, parseFloat(getSetting("budget", "0")) || 0);
const defaultAccount = () => val("SELECT id FROM accounts ORDER BY id LIMIT 1");

function migrate() {
  db.exec(SCHEMA);
  for (const [t, c, def] of LATER_COLUMNS) {
    const cols = q(`PRAGMA table_info(${t})`).map(r => r[1]);
    if (!cols.includes(c)) run(`ALTER TABLE ${t} ADD COLUMN ${c} ${def}`);
  }
  if (!val("SELECT 1 FROM categories LIMIT 1")) {
    for (const [name, nec, subs] of DEFAULT_CATEGORIES) {
      run("INSERT INTO categories(name, necessary) VALUES (?,?)", [name, nec]);
      const id = val("SELECT last_insert_rowid()");
      for (const s of subs) run("INSERT INTO subcategories(category_id, name) VALUES (?,?)", [id, s]);
    }
  }
  if (!val("SELECT 1 FROM accounts LIMIT 1")) {
    const first = val("SELECT MIN(d) FROM (SELECT MIN(date) d FROM expenses UNION ALL SELECT MIN(date) FROM income)") || todayISO();
    run("INSERT INTO accounts(name, kind, opening, opening_date) VALUES (?,?,?,?)", ["النقد", "cash", 0, first]);
  }
  const aid = defaultAccount();
  for (const t of ["expenses", "income", "recurring"]) run(`UPDATE ${t} SET account_id=? WHERE account_id IS NULL`, [aid]);
  if (!getSetting("mobile_first_use")) setSetting("mobile_first_use", todayISO());
  setupSync();
}

/* معرّف فريد ووقت تعديل لكل سجل وسجل للمحذوفات، عبر محفّزات داخل القاعدة (مطابقة لبرنامج الكمبيوتر) */
function setupSync() {
  db.exec(`CREATE TABLE IF NOT EXISTS deleted (uid TEXT PRIMARY KEY, tbl TEXT NOT NULL, deleted_at TEXT NOT NULL);
           CREATE TABLE IF NOT EXISTS sync_flag (v INTEGER NOT NULL);`);
  if (!val("SELECT 1 FROM sync_flag")) run("INSERT INTO sync_flag(v) VALUES (0)");
  run("UPDATE sync_flag SET v=1");
  for (const [t, sig] of Object.entries(SYNC_TABLES)) {
    const cols = q(`PRAGMA table_info(${t})`).map(r => r[1]);
    if (!cols.includes("uid")) run(`ALTER TABLE ${t} ADD COLUMN uid TEXT`);
    if (!cols.includes("updated_at")) run(`ALTER TABLE ${t} ADD COLUMN updated_at TEXT`);
    run(`UPDATE ${t} SET uid = 'L:${t}:' || id || ':' || hex(ifnull(${sig}, '')) WHERE uid IS NULL`);
    run(`UPDATE ${t} SET updated_at = ? WHERE updated_at IS NULL`, [LEGACY_TIME]);
    db.exec(`
      CREATE UNIQUE INDEX IF NOT EXISTS idx_${t}_uid ON ${t}(uid);
      CREATE TRIGGER IF NOT EXISTS sync_${t}_ins AFTER INSERT ON ${t} WHEN NEW.uid IS NULL BEGIN
        UPDATE ${t} SET uid = lower(hex(randomblob(16))), updated_at = ${SQL_NOW} WHERE rowid = NEW.rowid;
      END;
      CREATE TRIGGER IF NOT EXISTS sync_${t}_upd AFTER UPDATE ON ${t}
        WHEN (SELECT v FROM sync_flag) = 0 AND NEW.updated_at IS OLD.updated_at BEGIN
        UPDATE ${t} SET updated_at = ${SQL_NOW} WHERE rowid = NEW.rowid;
      END;
      CREATE TRIGGER IF NOT EXISTS sync_${t}_del AFTER DELETE ON ${t}
        WHEN (SELECT v FROM sync_flag) = 0 AND OLD.uid IS NOT NULL BEGIN
        INSERT OR REPLACE INTO deleted(uid, tbl, deleted_at) VALUES (OLD.uid, '${t}', ${SQL_NOW});
      END;`);
  }
  run("UPDATE sync_flag SET v=0");
}

/* دمج قاعدة أخرى (R) في القاعدة الحالية: يضيف الجديد، ويعتمد الأحدث تعديلاً، ويطبّق المحذوفات */
function mergeFrom(R) {
  const rq = (sql, p = []) => { const st = R.prepare(sql); st.bind(p); const out = []; while (st.step()) out.push(st.get()); st.free(); return out; };
  const colsOf = (fn, t) => fn(`PRAGMA table_info(${t})`).map(r => r[1]);
  const stats = {};
  run("UPDATE sync_flag SET v=1");
  try {
    const dels = new Map(q("SELECT uid, tbl, deleted_at FROM deleted").map(([u, t, a]) => [u, [t, a]]));
    for (const [uid, tbl, at] of rq("SELECT uid, tbl, deleted_at FROM deleted"))
      if (SYNC_TABLES[tbl] && (!dels.has(uid) || at > dels.get(uid)[1])) {
        dels.set(uid, [tbl, at]);
        run("INSERT OR REPLACE INTO deleted(uid, tbl, deleted_at) VALUES (?,?,?)", [uid, tbl, at]);
      }
    const idmap = {};
    for (const t of Object.keys(SYNC_TABLES)) {
      stats[t] = [0, 0, 0];
      const lcols = colsOf(q, t);
      const common = colsOf(rq, t).filter(c => lcols.includes(c) && c !== "id");
      idmap[t] = new Map();
      for (const row of rq(`SELECT id, ${common.join(", ")} FROM ${t}`)) {
        const rid = row[0], v = {};
        common.forEach((c, i) => v[c] = row[i + 1]);
        const uid = v.uid, upd = v.updated_at || "";
        if (dels.has(uid) && dels.get(uid)[1] >= upd) continue;
        let skip = false;
        for (const [col, parent] of Object.entries(SYNC_FKS[t] || {})) {
          if (v[col] == null) continue;
          const mapped = idmap[parent].get(v[col]);
          if (mapped == null && SYNC_REQUIRED.has(`${t}.${col}`)) { skip = true; break; }
          v[col] = mapped ?? null;
        }
        if (skip) continue;
        let loc = q1(`SELECT id, updated_at FROM ${t} WHERE uid=?`, [uid]);
        if (!loc && SYNC_NATURAL[t])
          loc = q1(`SELECT id, updated_at FROM ${t} WHERE ` + SYNC_NATURAL[t].map(k => `${k} IS ?`).join(" AND "), SYNC_NATURAL[t].map(k => v[k]));
        if (loc) {
          idmap[t].set(rid, loc[0]);
          if (upd > (loc[1] || "")) {
            const sets = common.filter(c => c !== "uid");
            try { run(`UPDATE ${t} SET ${sets.map(c => c + "=?").join(", ")} WHERE id=?`, [...sets.map(c => v[c]), loc[0]]); stats[t][1]++; }
            catch (e) { /* تعارض في اسم فريد: نُبقي النسخة المحلية */ }
          }
          if (t === "recurring") {   // لا تُسجَّل الأشهر نفسها مرتين
            run("UPDATE recurring SET last_month = max(ifnull(last_month,''), ?), done_count = max(done_count, ?) WHERE id=?",
                [v.last_month || "", v.done_count || 0, loc[0]]);
            run("UPDATE recurring SET last_month = NULL WHERE id=? AND last_month = ''", [loc[0]]);
          }
        } else {
          try {
            run(`INSERT INTO ${t}(${common.join(", ")}) VALUES (${common.map(() => "?").join(", ")})`, common.map(c => v[c]));
            idmap[t].set(rid, val("SELECT last_insert_rowid()")); stats[t][0]++;
          } catch (e) { /* سجل مكرر بطريقة أخرى: نتجاهله */ }
        }
      }
    }
    for (const [uid, [tbl, at]] of dels) {
      const row = q1(`SELECT id, updated_at FROM ${tbl} WHERE uid=?`, [uid]);
      if (row && (row[1] || "") <= at) {
        try { run(`DELETE FROM ${tbl} WHERE id=?`, [row[0]]); stats[tbl][2]++; } catch (e) { }
      }
    }
    for (const key of ["currency", "budget"]) {
      if (!getSetting(key)) { const r = rq("SELECT value FROM settings WHERE key=?", [key])[0]; if (r && r[0]) setSetting(key, r[0]); }
    }
  } finally {
    run("UPDATE sync_flag SET v=0");
  }
  return stats;
}
function mergeSummary(stats) {
  const names = { expenses: "مصروفات", income: "دخل", transfers: "تحويلات", asset_tx: "عمليات استثمار", loans: "ديون",
    loan_payments: "دفعات سداد", recurring: "عمليات متكررة", projects: "مشاريع", categories: "تصنيفات", subcategories: "أصناف",
    accounts: "حسابات", assets: "أصول", asset_prices: "تحديثات أسعار", zakat_records: "سجلات زكاة" };
  const added = Object.entries(stats).filter(([, s]) => s[0]).map(([t, s]) => `${names[t]}: ${s[0]}`);
  const upd = Object.values(stats).reduce((a, s) => a + s[1], 0), del = Object.values(stats).reduce((a, s) => a + s[2], 0);
  return [added.length ? "أُضيف — " + added.join("، ") : "لا توجد سجلات جديدة.",
          upd ? `عدد السجلات المحدَّثة: ${upd}` : "", del ? `عدد السجلات المحذوفة: ${del}` : ""].filter(Boolean).join("<br>");
}

/* ---------- التذكير بالنسخ الاحتياطي */
function daysSince(iso) {
  if (!iso) return null;
  const [y, m, d] = iso.split("-").map(Number);
  const [ty, tm, td] = todayISO().split("-").map(Number);
  return Math.round((Date.UTC(ty, tm - 1, td) - Date.UTC(y, m - 1, d)) / 864e5);
}
function backupStatus() {
  const last = getSetting("mobile_last_backup");
  const since = daysSince(last || getSetting("mobile_first_use") || todayISO());
  const hasData = val("SELECT (SELECT COUNT(*) FROM expenses) + (SELECT COUNT(*) FROM income)") > 0;
  const snooze = getSetting("mobile_backup_snooze");
  return { last, since, due: hasData && since >= BACKUP_DAYS && !(snooze && snooze > todayISO()) };
}
async function markBackedUp() {
  setSetting("mobile_last_backup", todayISO());
  setSetting("mobile_backup_snooze", "");
  await persist();
}

function categories() {
  const subs = {};
  for (const [id, cid, name] of q("SELECT id, category_id, name FROM subcategories ORDER BY name")) (subs[cid] ||= []).push({ id, name });
  return q("SELECT id, name, budget, necessary FROM categories ORDER BY name")
    .map(([id, name, budget, nec]) => ({ id, name, budget, nec, subs: subs[id] || [] }));
}
const accounts = () => q("SELECT id, name, kind, opening, opening_date, held_since FROM accounts ORDER BY id")
  .map(([id, name, kind, opening, od, held]) => ({ id, name, kind, opening, od, held: held || "" }));

/* ---------- العمليات المتكررة (منقولة من برنامج الكمبيوتر) */
function applyRecurring() {
  const today = todayISO(), cur = today.slice(0, 7);
  let added = 0;
  for (const r of q("SELECT id, kind, amount, category_id, sub_id, necessary, source, note, day, start_month, last_month, " +
                    "active, total_count, done_count, account_id FROM recurring")) {
    const [id, kind, amount, cid, sid, nec, source, note, day, start, last, active, total, done] = r;
    const acc = r[14] || defaultAccount();
    if (!active || (total && done >= total)) continue;
    const ruid = val("SELECT uid FROM recurring WHERE id=?", [id]);
    let ym = last ? ymAdd(last, 1) : start, newLast = last, n = done;
    while (ym <= cur && !(total && n >= total)) {
      const [y, m] = ym.split("-").map(Number);
      const d = `${ym}-${pad(Math.min(day, new Date(y, m, 0).getDate()))}`;
      if (d > today) break;
      const txt = total ? `${note || ""} (قسط ${n + 1} من ${total})`.trim() : note;
      const uid = `R:${ruid}:${ym}`;   // معرّف ثابت: إذا سجّلها الكمبيوتر أيضاً لا تتكرر عند الدمج
      if (kind === "income")
        run("INSERT OR IGNORE INTO income(date, amount, source, note, recurring_id, account_id, uid, updated_at) VALUES (?,?,?,?,?,?,?,?)",
            [d, amount, source, txt, id, acc, uid, utcNow()]);
      else
        run("INSERT OR IGNORE INTO expenses(date, amount, category_id, sub_id, necessary, note, recurring_id, account_id, uid, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
            [d, amount, cid, sid, nec, txt, id, acc, uid, utcNow()]);
      added++; n++; newLast = ym; ym = ymAdd(ym, 1);
    }
    if (newLast !== last) run("UPDATE recurring SET last_month=?, done_count=? WHERE id=?", [newLast, n, id]);
  }
  return added;
}

/* ---------- الأرصدة وصافي الثروة (منقولة من برنامج الكمبيوتر) */
function balances() {
  const s = (sql, p) => val(sql, p) || 0;
  return accounts().map(a => {
    const P = [a.id, a.od];
    let b = a.opening;
    b += s("SELECT SUM(amount) FROM income WHERE account_id=? AND date>=?", P);
    b -= s("SELECT SUM(amount) FROM expenses WHERE account_id=? AND date>=?", P);
    b += s("SELECT SUM(amount) FROM transfers WHERE to_id=? AND date>=?", P);
    b -= s("SELECT SUM(amount) FROM transfers WHERE from_id=? AND date>=?", P);
    b -= s("SELECT SUM(amount) FROM asset_tx WHERE account_id=? AND type='buy' AND date>=?", P);
    b += s("SELECT SUM(amount) FROM asset_tx WHERE account_id=? AND type='sell' AND date>=?", P);
    // الديون: المبلغ بعملة الدين × سعر الصرف (1 للعملة المحلية)
    b -= s("SELECT SUM(amount * rate) FROM loans WHERE account_id=? AND direction='lent' AND date>=?", P);
    b += s("SELECT SUM(amount * rate) FROM loans WHERE account_id=? AND direction='borrowed' AND date>=?", P);
    b += s("SELECT SUM(p.amount * p.rate) FROM loan_payments p JOIN loans l ON l.id=p.loan_id WHERE p.account_id=? AND l.direction='lent' AND p.date>=?", P);
    b -= s("SELECT SUM(p.amount * p.rate) FROM loan_payments p JOIN loans l ON l.id=p.loan_id WHERE p.account_id=? AND l.direction='borrowed' AND p.date>=?", P);
    return { ...a, balance: b };
  });
}
// حركات مدخرات العملة بسبب الديون (مطابقة لبرنامج الكمبيوتر): [التاريخ، الكمية ±، السعر]
function assetLoanFlows(aid) {
  const out = [];
  for (const [d, amt, rate, dir] of q("SELECT date, amount, rate, direction FROM loans WHERE asset_id=?", [aid]))
    out.push([d, dir === "lent" ? -amt : amt, rate]);
  for (const [d, amt, rate, dir] of q("SELECT p.date, p.amount, p.rate, l.direction FROM loan_payments p JOIN loans l ON l.id=p.loan_id WHERE p.asset_id=?", [aid]))
    out.push([d, dir === "lent" ? amt : -amt, rate]);
  return out;
}
function holdingValue(aid) {
  let qty = 0, cost = 0;
  // في اليوم نفسه: ما دخل من الديون أولاً، ثم الشراء والبيع بترتيبها، ثم ما خرج إلى الديون
  const flows = q("SELECT date, id, type, qty, amount FROM asset_tx WHERE asset_id=?", [aid])
    .map(([d, id, type, qq, amt]) => [d, 1, id, type, qq, amt]);
  assetLoanFlows(aid).forEach(([d, qq, rate], n) =>
    flows.push([d, qq > 0 ? 0 : 2, n, qq > 0 ? "in" : "out", Math.abs(qq), Math.abs(qq) * rate]));
  flows.sort((a, b) => (a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : a[1] - b[1] || a[2] - b[2]));
  for (const [, , , type, qq, amt] of flows) {
    if (type === "buy" || type === "in") { qty += qq; cost += amt; }
    else { const avg = qty > 1e-12 ? cost / qty : 0; cost -= avg * qq; qty -= qq; }
  }
  if (Math.abs(qty) < 1e-9) { qty = 0; cost = 0; }
  const price = val("SELECT price FROM asset_prices WHERE asset_id=? ORDER BY date DESC, id DESC LIMIT 1", [aid]);
  return { value: price != null ? qty * price : cost, cost };
}
// سعر الصرف الحالي للدين: من مدخرات العملة إن وُجد سعرها، وإلا آخر سعر استُخدم في دفعاته، وإلا سعر يوم الدين
function loanRateNow(id, cur, rate) {
  if (!cur) return 1;
  const r = val("SELECT p.price FROM asset_prices p JOIN assets a ON a.id=p.asset_id WHERE a.kind='عملات أجنبية' AND a.unit=? ORDER BY p.date DESC, p.id DESC LIMIT 1", [cur]);
  if (r) return r;
  const last = val("SELECT rate FROM loan_payments WHERE loan_id=? ORDER BY date DESC, id DESC LIMIT 1", [id]);
  return last != null ? last : rate;
}
function netWorth() {
  const accs = balances();
  const cash = accs.reduce((s, a) => s + a.balance, 0);
  let invest = 0, investCost = 0;
  for (const [id] of q("SELECT id FROM assets")) { const h = holdingValue(id); invest += h.value; investCost += h.cost; }
  let recv = 0, pay = 0;
  for (const [id, dir, amt, paid, cur, rate] of q("SELECT id, direction, amount, COALESCE((SELECT SUM(amount) FROM loan_payments p WHERE p.loan_id=l.id),0), COALESCE(currency,''), rate FROM loans l")) {
    const left = Math.max(0, amt - paid) * loanRateNow(id, cur, rate);   // بعملتك المحلية بسعر الصرف الحالي
    if (dir === "lent") recv += left; else pay += left;
  }
  return { accs, cash, invest, investCost, recv, pay, net: cash + invest + recv - pay };
}

/* ================================================================ كلمة المرور (متوافقة مع برنامج الكمبيوتر) */
const hexToBytes = h => new Uint8Array(h.match(/../g).map(x => parseInt(x, 16)));
const bytesToHex = b => [...b].map(x => x.toString(16).padStart(2, "0")).join("");
async function pbkdf2Hex(pw, saltHex) {
  const key = await crypto.subtle.importKey("raw", new TextEncoder().encode(pw), "PBKDF2", false, ["deriveBits"]);
  const bits = await crypto.subtle.deriveBits({ name: "PBKDF2", hash: "SHA-256", salt: hexToBytes(saltHex), iterations: 200000 }, key, 256);
  return bytesToHex(new Uint8Array(bits));
}
async function checkPassword(pw) {
  const salt = getSetting("pw_salt"), h = getSetting("pw_hash");
  return !!h && (await pbkdf2Hex(pw, salt)) === h;
}
async function setPassword(pw, hint) {
  const salt = bytesToHex(crypto.getRandomValues(new Uint8Array(16)));
  setSetting("pw_salt", salt); setSetting("pw_hash", await pbkdf2Hex(pw, salt)); setSetting("pw_hint", hint || "");
}

/* ================================================================ الواجهة العامة */
function applyTheme() {
  const t = getSetting("mobile_theme", "auto");
  const sysDark = ANDROID && ANDROID.systemDark ? ANDROID.systemDark() : matchMedia("(prefers-color-scheme: dark)").matches;
  const dark = t === "dark" || (t === "auto" && sysDark);
  document.documentElement.dataset.theme = dark ? "dark" : "light";
  if (ANDROID && applyTheme.last !== dark) { applyTheme.last = dark; try { ANDROID.setDark(dark); } catch (e) { } }
}
let toastTimer;
function toast(msg, warn = false, ms = 3200) {
  document.querySelectorAll(".toast").forEach(t => t.remove());
  const t = document.createElement("div");
  t.className = "toast" + (warn ? " warn" : "");
  t.innerHTML = msg;
  document.body.appendChild(t);
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => t.remove(), ms);
}
function sheet(html) {
  closeSheet();
  const w = document.createElement("div");
  w.className = "sheet-wrap";
  w.innerHTML = `<div class="sheet" role="dialog">${html}</div>`;
  w.addEventListener("click", e => { if (e.target === w) closeSheet(); });
  document.body.appendChild(w);
  return w.firstElementChild;
}
const closeSheet = () => document.querySelectorAll(".sheet-wrap").forEach(w => w.remove());
const sheetHead = title => `<div class="grab"></div><div class="head"><h2>${title}</h2><button class="x" data-act="close">✕</button></div>`;

function render() {
  applyTheme();
  const sub = SUB_PAGES[state.tab];   // صفحات «المزيد» (التقارير، التصنيفات، الإعدادات...)
  const titles = { home: "الرئيسية", tx: "الحركات", wealth: "أموالي", more: "المزيد" };
  const withMonth = state.tab === "home" || state.tab === "tx";
  const body = sub ? sub.render() : { home: renderHome, tx: renderTx, wealth: renderWealth, more: renderMore }[state.tab]();
  $("#app").innerHTML = `
    <header class="top">${sub ? `<h1><button class="back" data-act="tab" data-tab="more" aria-label="رجوع">→</button>${sub.title}</h1>` : `<h1>${titles[state.tab]}</h1>`}
      ${withMonth ? `<div class="monthnav"><button data-act="month" data-k="-1" aria-label="الشهر السابق">›</button>
        <span>${ymLabel(state.month)}</span><button data-act="month" data-k="1" aria-label="الشهر التالي">‹</button></div>` : ""}
    </header>
    <main>${body}</main>
    <nav class="bottom">
      ${navBtn("home", "🏠", "الرئيسية")}${navBtn("tx", "🧾", "الحركات")}
      <button class="fab" data-act="add" aria-label="إضافة">+</button>
      ${navBtn("wealth", "💼", "أموالي")}${navBtn("more", "☰", "المزيد", !!sub)}
    </nav>`;
}
const navBtn = (tab, icon, label, on = false) =>
  `<button class="${state.tab === tab || on ? "on" : ""}" data-act="tab" data-tab="${tab}"><span class="i">${icon}</span>${label}</button>`;

/* ---------- الرئيسية */
function renderHome() {
  const [s, e] = monthRange(state.month);
  const exp = val("SELECT COALESCE(SUM(amount),0) FROM expenses WHERE date BETWEEN ? AND ?", [s, e]);
  const inc = val("SELECT COALESCE(SUM(amount),0) FROM income WHERE date BETWEEN ? AND ?", [s, e]);
  const regular = val("SELECT COALESCE(SUM(amount),0) FROM expenses WHERE date BETWEEN ? AND ? AND exceptional=0", [s, e]);
  const nec = val("SELECT COALESCE(SUM(amount),0) FROM expenses WHERE date BETWEEN ? AND ? AND necessary=1", [s, e]);
  const net = inc - exp, budget = getBudget();
  const bk = backupStatus();
  let html = bk.due ? `<div class="note-box" style="background:#fff7ed;color:#7c2d12">
      <b>💾 حان وقت النسخة الاحتياطية</b>
      ${bk.last ? `مضى ${bk.since} يوماً على آخر نسخة احتياطية.` : "لم تحفظ نسخة احتياطية من بياناتك بعد."}
      احفظها في «الملفات» أو iCloud أو أرسلها لنفسك، حتى لا تضيع بياناتك إذا حذفت التطبيق أو غيّرت هاتفك.
      <div class="btn-row" style="margin-top:6px"><button class="btn primary" data-act="export" style="margin-top:4px">تصدير الآن</button>
      <button class="btn" data-act="snooze-backup" style="margin-top:4px">ذكّرني لاحقاً</button></div></div>` : "";
  if (state.webUpdateReady && !androidUpdateAvailable())
    html += `<div class="note-box"><b>🆕 تحديث جاهز للتطبيق</b>
      نُزّلت نسخة جديدة، وتُطبَّق تلقائياً عند فتح التطبيق مرة أخرى. بياناتك تبقى كما هي.
      <div class="btn-row" style="margin-top:6px"><button class="btn primary" data-act="and-apply" style="margin-top:4px">تطبيق الآن</button></div></div>`;
  if (androidUpdateAvailable())
    html += `<div class="note-box"><b>🆕 تتوفر نسخة جديدة من التطبيق</b>
      نزّلها وثبّتها فوق النسخة الحالية، وتبقى بياناتك كما هي.
      <div class="btn-row" style="margin-top:6px"><a class="btn primary" href="${androidApkUrl(localStorage.getItem("android_latest"))}" style="margin-top:4px;text-align:center;text-decoration:none">تنزيل التحديث</a></div></div>`;
  if (getSetting("onboarded") && !accounts().some(a => a.opening))
    html += `<div class="note-box"><b>💰 سجّل الرصيد الافتتاحي لحساباتك</b>
      المبلغ الذي كان معك عند بدء الاستخدام يُسجَّل «رصيداً افتتاحياً» من «أموالي»، لا دخلاً، حتى لا يتضخم دخلك في التقارير.
      <div class="btn-row" style="margin-top:6px"><button class="btn primary" data-act="tab" data-tab="wealth" style="margin-top:4px">أموالي</button></div></div>`;
  html += `<div class="card hero"><div class="label">مصروفات ${ymLabel(state.month)}</div>
    <div class="big">${money(exp)}</div>
    ${(() => { const c = monthCompare(state.month); if (!c || (!c.cur && !c.old)) return "";
      if (c.pct === null) return `<div class="cmp">لا توجد مصروفات في الشهر السابق للمقارنة</div>`;
      const less = c.pct < 0, same = Math.abs(c.pct) < 0.5;
      return `<div class="cmp ${same ? "" : less ? "good" : "bad"}">${same ? "≈ مثل" : `${less ? "▼" : "▲"} أنفقت ${Math.round(Math.abs(c.pct))}% ${less ? "أقل من" : "أكثر من"}`}
        ${c.partial ? "الفترة نفسها في الشهر الماضي" : "الشهر الذي قبله"}</div>`; })()}
    <div class="row"><div class="mini"><div class="label">الدخل</div><div class="v">${N(inc)}</div></div>
    <div class="mini"><div class="label">الصافي</div><div class="v">${S(net)}</div></div></div></div>`;
  if (budget > 0) {
    const pct = regular / budget * 100, over = regular > budget;
    html += `<div class="card"><h3>الميزانية الشهرية<span class="muted">${N(budget)}</span></h3>
      <div class="bar"><i class="${over ? "over" : ""}" style="width:${Math.min(pct, 100)}%"></i></div>
      <div class="split-legend"><span class="${over ? "danger" : ""}">${over ? `تجاوزت بـ ${money(regular - budget)}` : `المتبقي ${money(budget - regular)}`}</span>
      <span class="muted">${Math.round(pct)}%</span></div>
      ${exp > regular ? `<div class="muted" style="margin-top:4px">دون المصروفات الاستثنائية (${N(exp - regular)})</div>` : ""}</div>`;
  }
  if (exp > 0) {
    const np = nec / exp * 100;
    html += `<div class="card"><h3>ضروري أم غير ضروري؟</h3>
      <div class="bar"><i class="nec" style="width:${np}%"></i><i class="unnec" style="width:${100 - np}%"></i></div>
      <div class="split-legend"><span><span class="dot" style="background:var(--accent)"></span>ضروري ${N(nec)}</span>
      <span><span class="dot" style="background:var(--warn)"></span>غير ضروري ${N(exp - nec)} (${Math.round(100 - np)}%)</span></div></div>`;
    const cats = q(`SELECT c.name, SUM(e.amount) t, c.budget, c.id FROM expenses e JOIN categories c ON c.id=e.category_id
                    WHERE e.date BETWEEN ? AND ? GROUP BY c.id ORDER BY t DESC`, [s, e]);
    html += `<div class="card"><h3>حسب التصنيف</h3>` + cats.map(([name, t, cb, cid]) => {
      const catReg = cb > 0 ? val("SELECT COALESCE(SUM(amount),0) FROM expenses WHERE category_id=? AND date BETWEEN ? AND ? AND exceptional=0", [cid, s, e]) : 0;
      const over = cb > 0 && catReg > cb;
      return `<div class="catrow"><div class="ic" style="box-shadow:inset 0 -3px 0 ${catColor(name)}">${catIcon(name)}</div><div class="nm">${esc(name)}
        ${cb > 0 ? `<span class="tag ${over ? "danger" : ""}">${Math.round(catReg / cb * 100)}% من ميزانيته</span>` : ""}</div>
        <div class="am">${N(t)}</div><div class="bar"><i class="${over ? "over" : ""}" style="width:${t / cats[0][1] * 100}%;${over ? "" : `background:${catColor(name)}`}"></i></div></div>`;
    }).join("") + `</div>`;
  }
  const recent = txRows(s, e, "all").slice(0, 5);
  html += `<div class="card"><h3>آخر الحركات ${recent.length ? `<a href="#" data-act="tab" data-tab="tx">عرض الكل</a>` : ""}</h3>
    ${recent.length ? `<div class="list" style="box-shadow:none;margin:0 -4px">${recent.map(txItem).join("")}</div>`
      : `<div class="empty"><div class="e">📝</div>لا توجد حركات في هذا الشهر.<br>اضغط <b>+</b> لإضافة أول مصروف.</div>`}</div>`;
  return html;
}

/* ---------- الحركات */
function txRows(s, e, filter, query = "", cat = 0) {
  const rows = [], like = `%${query}%`;
  if (filter !== "inc")
    for (const [id, d, amt, cname, sub, note, rid, exc, nec] of q(
      `SELECT e.id, e.date, e.amount, c.name, COALESCE(s.name,''), e.note, e.recurring_id, e.exceptional, e.necessary
       FROM expenses e JOIN categories c ON c.id=e.category_id LEFT JOIN subcategories s ON s.id=e.sub_id
       WHERE e.date BETWEEN ? AND ? ${cat ? "AND e.category_id=?" : ""}
       ${query ? "AND (e.note LIKE ? OR c.name LIKE ? OR s.name LIKE ? OR CAST(e.amount AS TEXT) LIKE ?)" : ""}`,
      [s, e, ...(cat ? [cat] : []), ...(query ? [like, like, like, like] : [])]))
      rows.push({ kind: "exp", id, d, amt, title: cname + (sub ? ` › ${sub}` : ""), cat: cname, note, rid, exc, nec });
  if (filter !== "exp" && !cat)
    for (const [id, d, amt, src, note, rid] of q(`SELECT id, date, amount, source, note, recurring_id FROM income WHERE date BETWEEN ? AND ?
        ${query ? "AND (note LIKE ? OR source LIKE ? OR CAST(amount AS TEXT) LIKE ?)" : ""}`, [s, e, ...(query ? [like, like, like] : [])]))
      rows.push({ kind: "inc", id, d, amt, title: src || "دخل", note, rid });
  return rows.sort((a, b) => b.d.localeCompare(a.d) || b.id - a.id);
}
function txItem(r) {
  const inc = r.kind === "inc";
  const tags = (r.rid ? `<span class="tag">🔁</span>` : "") + (r.exc ? `<span class="tag exc">★ استثنائي</span>` : "") +
    (!inc && r.nec === 0 ? `<span class="tag">غير ضروري</span>` : "");
  return `<button class="tx" data-act="edit" data-kind="${r.kind}" data-id="${r.id}">
    <div class="ic ${inc ? "inc" : ""}">${inc ? "💰" : catIcon(r.cat)}</div>
    <div class="body"><div class="t">${esc(r.title)}${tags}</div><div class="s">${esc(r.note || dayLabel(r.d))}</div></div>
    <div class="a ${inc ? "inc" : ""}">${inc ? S(r.amt, true) : N(r.amt)}</div></button>`;
}
function renderTx() {
  const seg = [["all", "الكل"], ["exp", "المصروفات"], ["inc", "الدخل"]]
    .map(([k, l]) => `<button class="${state.txFilter === k ? "on" : ""}" data-act="filter" data-f="${k}">${l}</button>`).join("");
  const cats = state.txFilter === "inc" ? [] : categories();
  return `<div class="seg">${seg}</div>
    <div class="searchbar"><input id="tx-q" type="search" placeholder="🔎 ابحث في الملاحظات والتصنيفات والمبالغ" value="${esc(state.txQuery)}" autocomplete="off">
      ${cats.length ? `<select id="tx-cat" aria-label="التصنيف"><option value="0">كل التصنيفات</option>${cats.map(c =>
        `<option value="${c.id}" ${c.id === state.txCat ? "selected" : ""}>${catIcon(c.name)} ${esc(c.name)}</option>`).join("")}</select>` : ""}</div>
    <div id="tx-list">${txListHtml()}</div>`;
}
function txListHtml() {
  const query = state.txQuery.trim(), all = !!query;
  // عند البحث نبحث في كل الأشهر
  const [s, e] = all ? ["0000-01-01", "9999-12-31"] : monthRange(state.month);
  const cat = state.txFilter === "inc" ? 0 : state.txCat;
  const rows = txRows(s, e, state.txFilter, query, cat);
  if (!rows.length) return `<div class="empty"><div class="e">${all || cat ? "🔎" : "🗂️"}</div>${all ? `لا توجد نتائج لـ «${esc(query)}».`
    : cat ? `لا توجد مصروفات في هذا التصنيف في ${ymLabel(state.month)}.` : `لا توجد حركات في ${ymLabel(state.month)}.`}</div>`;
  const outTotal = rows.filter(r => r.kind === "exp").reduce((t, r) => t + r.amt, 0);
  const inTotal = rows.filter(r => r.kind === "inc").reduce((t, r) => t + r.amt, 0);
  const head = all || cat ? `<div class="result-sum">${all ? `${rows.length} نتيجة في كل الأشهر` : `${rows.length} عملية`}
    ${outTotal ? ` • مصروفات ${N(outTotal)}` : ""}${inTotal ? ` • دخل ${N(inTotal)}` : ""}</div>` : "";
  const groups = {};
  for (const r of rows) (groups[r.d] ||= []).push(r);
  return head + Object.entries(groups).slice(0, 200).map(([d, items]) => {
    const out = items.filter(r => r.kind === "exp").reduce((t, r) => t + r.amt, 0);
    return `<div class="day"><span>${all && d.slice(0, 4) !== todayISO().slice(0, 4) ? d : dayLabel(d)}</span><span>${out ? S(-out) : ""}</span></div>
      <div class="list">${items.map(txItem).join("")}</div>`;
  }).join("");
}

/* ---------- الإعدادات */
function renderSettings() {
  const standalone = ANDROID || matchMedia("(display-mode: standalone)").matches || navigator.standalone;
  const t = getSetting("mobile_theme", "auto");
  const counts = [val("SELECT COUNT(*) FROM expenses"), val("SELECT COUNT(*) FROM income")];
  return `${standalone ? "" : `<div class="note-box"><b>📲 ثبّت التطبيق على الشاشة الرئيسية</b>
      في الآيفون: اضغط زر <b>المشاركة</b> في Safari ثم <b>«إضافة إلى الشاشة الرئيسية»</b>. وفي أندرويد: قائمة Chrome ← «تثبيت التطبيق».</div>`}
    <div class="card"><h3>عام</h3>
      <div class="field"><label>رمز العملة</label><input id="s-cur" value="${esc(getSetting("currency", ""))}" placeholder="مثال: د.ل"></div>
      <div class="field"><label>الميزانية الشهرية</label><input id="s-bud" inputmode="decimal" value="${getBudget() || ""}" placeholder="0 = بدون"></div>
      <div class="field"><label>المظهر</label><select id="s-theme">
        <option value="auto" ${t === "auto" ? "selected" : ""}>تلقائي (حسب الهاتف)</option>
        <option value="light" ${t === "light" ? "selected" : ""}>فاتح</option>
        <option value="dark" ${t === "dark" ? "selected" : ""}>داكن</option></select></div>
      <button class="btn primary" data-act="save-settings">حفظ</button></div>
    <div class="card"><h3>النقل مع برنامج الكمبيوتر</h3>
      <p class="muted" style="margin-top:0"><b>المزامنة:</b> صدّر من الهاتف وادمج في الكمبيوتر، ثم أنشئ نسخة احتياطية من الكمبيوتر وادمجها هنا. هكذا يحتوي الجهازان كل شيء، ويمكنك التسجيل على أيهما.</p>
      <p class="muted">${(() => { const b = backupStatus(); return b.last
        ? `آخر نسخة احتياطية: ${b.since === 0 ? "اليوم" : b.since === 1 ? "أمس" : `منذ ${b.since} يوماً`} (${b.last})`
        : "لم تُصدَّر نسخة احتياطية من الهاتف بعد."; })()}<br>يذكّرك التطبيق تلقائياً إذا مضى ${BACKUP_DAYS} يوماً دون نسخة احتياطية.</p>
      <button class="btn primary" data-act="export">⬆️ تصدير نسخة احتياطية من الهاتف</button>
      <button class="btn primary" data-act="merge">🔄 دمج نسخة من الكمبيوتر</button>
      <input type="file" id="merge-file" accept=".db,application/octet-stream,application/x-sqlite3" hidden>
      <button class="btn" data-act="import" style="font-size:13px">⬇️ استيراد مع الاستبدال الكامل</button>
      <input type="file" id="import-file" accept=".db,application/octet-stream,application/x-sqlite3" hidden>
      <button class="btn" data-act="undo-import" style="font-size:13px">↩️ استرجاع بيانات الهاتف قبل آخر دمج أو استيراد</button></div>
    <div class="card"><h3>الأمان</h3>
      ${getSetting("pw_hash") ? `<p class="muted" style="margin-top:0">✅ التطبيق محمي بكلمة مرور.</p>
        <div class="btn-row"><button class="btn" data-act="lock-now">🔒 قفل الآن</button><button class="btn danger" data-act="pw-remove">إزالة كلمة المرور</button></div>`
        : `<p class="muted" style="margin-top:0">غير محمي بكلمة مرور.</p><button class="btn" data-act="pw-set">تعيين كلمة مرور</button>`}</div>
    <div class="card"><h3>معلومات</h3>
      <p class="muted" style="margin:0">المصروفات: ${counts[0]} • الدخل: ${counts[1]}<br>البيانات محفوظة في هذا الهاتف فقط، ولا تُرسل إلى أي مكان.<br>${APP_NAME} — ${ANDROID ? `تطبيق أندرويد ${esc(ANDROID.versionName())}${webUpdates() && ANDROID.webVersion() > ANDROID.versionCode() ? ` (الواجهة ${ANDROID.webVersion()})` : ""}` : `نسخة الهاتف ${VERSION}`}</p>
      ${ANDROID ? `<button class="btn" data-act="and-update" style="font-size:13px">التحقق من وجود تحديث</button>` : ""}
      <button class="btn" data-act="wizard" style="font-size:13px">إعادة تشغيل معالج البدء</button>
      <button class="btn danger" data-act="wipe">مسح بيانات الهاتف</button></div>
    <div class="card"><h3>حول البرنامج</h3>
      <p class="muted" style="margin:0">${APP_NAME}<br>إعداد: <b>${AUTHOR.name}</b><br>للتواصل والاقتراحات عبر واتساب:
        <a href="${AUTHOR.url}" target="_blank" rel="noopener" dir="ltr" style="unicode-bidi:isolate">${AUTHOR.whatsapp}</a></p>
      <a class="btn primary" href="${AUTHOR.url}" target="_blank" rel="noopener" style="display:block;text-align:center;text-decoration:none">💬 مراسلة عبر واتساب</a></div>`;
}

/* ================================================================ نافذة الإضافة والتعديل */
const form = {};
function openAdd(kind = "exp", row = null) {
  const cats = categories();
  Object.assign(form, { kind, id: row ? row.id : null, amount: "", cat: null, sub: null, nec: null, acc: defaultAccount(),
    date: todayISO(), note: "", exc: 0, source: "", proj: null, zk: "new" });
  if (row) Object.assign(form, row);
  else if (cats.length) {
    const last = +getSetting("mobile_last_cat", 0);
    const c = cats.find(x => x.id === last) || cats.find(x => x.name !== "أخرى") || cats[0];
    form.cat = c.id;
    form.acc = +getSetting("mobile_last_acc", 0) && accounts().some(a => a.id === +getSetting("mobile_last_acc")) ? +getSetting("mobile_last_acc") : form.acc;
  }
  drawForm();
}
function drawForm() {
  const cats = categories(), accs = accounts(), edit = !!form.id;
  const cat = cats.find(c => c.id === form.cat);
  const sources = q("SELECT source FROM income WHERE source<>'' GROUP BY source ORDER BY COUNT(*) DESC LIMIT 8").map(r => r[0]);
  const body = form.kind === "exp" ? `
      <div class="lbl">التصنيف</div><div class="chips">${cats.map(c =>
        `<button class="chip ${c.id === form.cat ? "on" : ""}" data-act="f-cat" data-id="${c.id}">${catIcon(c.name)} ${esc(c.name)}</button>`).join("")}</div>
      ${cat && cat.subs.length ? `<div class="lbl">الصنف</div><div class="chips"><button class="chip sm ${!form.sub ? "on" : ""}" data-act="f-sub" data-id="">بدون</button>${cat.subs.map(s =>
        `<button class="chip sm ${s.id === form.sub ? "on" : ""}" data-act="f-sub" data-id="${s.id}">${esc(s.name)}</button>`).join("")}</div>` : ""}
      <div class="lbl">النوع</div><div class="seg" style="margin:0"><button class="${form.nec === 1 ? "on" : ""}" data-act="f-nec" data-v="1">ضروري</button>
        <button class="${form.nec === 0 ? "on" : ""}" data-act="f-nec" data-v="0">غير ضروري</button></div>`
    : `<div class="lbl">المصدر</div><input id="f-source" list="src-list" value="${esc(form.source)}" placeholder="مثال: راتب" style="width:100%">
       <datalist id="src-list">${sources.map(s => `<option value="${esc(s)}">`).join("")}</datalist>
       ${sources.length ? `<div class="chips" style="margin-top:8px">${sources.map(s => `<button class="chip sm" data-act="f-src" data-v="${esc(s)}">${esc(s)}</button>`).join("")}</div>` : ""}
       <div class="lbl">للزكاة</div><div class="seg" style="margin:0"><button class="${form.zk !== "profit" ? "on" : ""}" data-act="f-zk" data-v="new">مال جديد (راتب، هبة...)</button>
         <button class="${form.zk === "profit" ? "on" : ""}" data-act="f-zk" data-v="profit">ربح تجارة</button></div>
       <p class="muted" style="margin:4px 2px 0;font-size:12px">${form.zk === "profit" ? "ربح التجارة يتبع حول رأس ماله، فلا يبدأ له حول جديد." : "المال الجديد يبدأ حوله من يوم قبضه."}</p>`;
  const el = sheet(`${sheetHead(edit ? "تعديل" : "إضافة")}
    ${edit ? "" : `<div class="seg"><button class="${form.kind === "exp" ? "on" : ""}" data-act="f-kind" data-v="exp">مصروف</button>
      <button class="${form.kind === "inc" ? "on" : ""}" data-act="f-kind" data-v="inc">دخل</button></div>`}
    <input id="f-amount" class="amount" inputmode="decimal" placeholder="0.00" value="${esc(form.amount)}" autocomplete="off">
    ${!edit && form.kind === "exp" ? favoritesHtml() : ""}
    ${body}
    <div class="two" style="margin-top:12px"><div><div class="lbl" style="margin-top:0">الحساب</div><select id="f-acc">${accs.map(a =>
      `<option value="${a.id}" ${a.id === form.acc ? "selected" : ""}>${esc(a.name)}</option>`).join("")}</select></div>
      <div><div class="lbl" style="margin-top:0">التاريخ</div><input id="f-date" type="date" value="${form.date}"></div></div>
    <div class="lbl">ملاحظة</div><input id="f-note" value="${esc(form.note)}" placeholder="اختياري" style="width:100%">
    ${form.kind === "exp" ? projectFieldHtml() : ""}
    ${form.kind === "exp" ? `<label class="switch">مصروف استثنائي (كبير وغير متكرر)<input type="checkbox" id="f-exc" ${form.exc ? "checked" : ""}></label>` : ""}
    <button class="btn primary" data-act="f-save">${edit ? "حفظ التعديل" : "إضافة"}</button>
    ${edit ? `<button class="btn danger" data-act="f-delete">حذف</button>` : ""}`);
  const a = $("#f-amount", el);
  if (!edit && !form.amount) setTimeout(() => a.focus(), 250);
}
// خانة المشروع: المشاريع الجارية (ومشروع مكتمل إذا كانت الدفعة القديمة له)
function projectFieldHtml() {
  const ps = q("SELECT id, name, closed FROM projects ORDER BY closed, start_date DESC, id DESC").filter(p => !p[2] || p[0] === form.proj);
  if (!ps.length) return "";
  return `<div class="lbl">المشروع <span class="muted" style="font-weight:400">(دفعة لمشروع تُحسب استثنائية)</span></div>
    <select id="f-proj" style="width:100%"><option value="0">بدون</option>${ps.map(p => `<option value="${p[0]}" ${p[0] === form.proj ? "selected" : ""}>🏗️ ${esc(p[1])}</option>`).join("")}</select>`;
}
/* ---------- المصروفات المتكررة كثيراً: إضافة بلمسة واحدة */
function favorites() {
  const since = isoOf(new Date(Date.now() - 120 * 864e5));
  return q(`SELECT e.category_id, e.sub_id, e.amount, c.name, COALESCE(s.name,''), COUNT(*) n, MAX(e.necessary)
            FROM expenses e JOIN categories c ON c.id=e.category_id LEFT JOIN subcategories s ON s.id=e.sub_id
            WHERE e.date >= ? AND e.exceptional=0 AND e.project_id IS NULL AND e.recurring_id IS NULL
            GROUP BY e.category_id, e.sub_id, e.amount HAVING n >= 2 ORDER BY n DESC, MAX(e.date) DESC LIMIT 4`, [since])
    .map(([cid, sid, amt, cname, sname, n, nec]) => ({ cid, sid, amt, cname, sname, n, nec }));
}
function favoritesHtml() {
  const favs = favorites();
  if (!favs.length) return "";
  return `<div class="lbl">⭐ بلمسة واحدة <span class="muted" style="font-weight:400">(مصروفاتك المعتادة — تُسجَّل اليوم مباشرة)</span></div>
    <div class="chips">${favs.map((f, i) => `<button class="chip fav" data-act="fav" data-i="${i}">${catIcon(f.cname)} ${esc(f.sname || f.cname)} • <span class="num">${fmt(f.amt)}</span></button>`).join("")}</div>`;
}
async function addFavorite(i) {
  const f = favorites()[i];
  if (!f) return;
  readForm();
  const acc = form.acc || defaultAccount();
  run("INSERT INTO expenses(date, amount, category_id, sub_id, necessary, note, exceptional, account_id) VALUES (?,?,?,?,?,?,0,?)",
    [todayISO(), f.amt, f.cid, f.sid, f.nec, "", acc]);
  state.lastFav = val("SELECT last_insert_rowid()");
  setSetting("mobile_last_cat", f.cid);
  await persist();
  const warn = budgetWarning(todayISO(), f.cid, f.amt);
  closeSheet();
  state.month = todayISO().slice(0, 7);
  render();
  toast(`تمت إضافة ${esc(f.sname || f.cname)} (${fmt(f.amt)}) ✓ <button class="undo" data-act="undo-fav">تراجع</button>${warn ? "<br>" + warn : ""}`, !!warn, 6000);
}

/* ---------- معالج البدء (أول تشغيل) */
function needsOnboarding() {
  return !getSetting("onboarded") && !val("SELECT COUNT(*) FROM expenses") && !val("SELECT COUNT(*) FROM income") && !getSetting("currency");
}
function openWizard(step = 0) {
  const dots = [0, 1, 2].map(i => `<span class="${i === step ? "on" : ""}"></span>`).join("");
  const cur = getSetting("currency", "") || DEFAULT_CURRENCY, curs = ["د.ل", "ر.س", "د.إ", "د.ك", "ر.ق", "ر.ع", "د.ب", "د.م", "ج.م", "د.أ", "د.ع", "$", "€"];
  const steps = [
    `<h2>مرحباً بك 👋</h2><p class="muted">خطوتان سريعتان لتجهيز التطبيق. ما عملتك؟</p>
     <div class="chips">${curs.map(c => `<button class="chip ${c === cur ? "on" : ""}" data-act="wz-cur" data-v="${esc(c)}">${esc(c)}</button>`).join("")}</div>
     <div class="lbl">أو اكتبها</div><input id="wz-cur" value="${esc(cur)}" placeholder="مثال: ر.س" style="width:100%">`,
    `<h2>أرصدتك الافتتاحية</h2><p class="muted">اكتب المبلغ الموجود الآن في كل حساب: النقد معك، ورصيد البنك، والمحفظة.
     هذا <b>رصيد افتتاحي</b> تبدأ منه حساباتك من اليوم، <b>ولا يُحسب دخلاً</b> ولا يظهر في التقارير.</p>
     ${wzAccRows().map((r, i) => `<div class="wz-acc">
       <input id="wz-an${i}" value="${esc(r.name)}" placeholder="اسم الحساب" autocomplete="off">
       <select id="wz-ak${i}">${Object.entries(ACCOUNT_KINDS).map(([k, l]) => `<option value="${k}" ${k === r.kind ? "selected" : ""}>${l}</option>`).join("")}</select>
       <input id="wz-bal${i}" inputmode="decimal" value="${esc(r.bal)}" placeholder="0.00" autocomplete="off"></div>`).join("")}
     ${wzAccRows().length < 6 ? `<button class="btn" data-act="wz-addacc" style="font-size:13px">+ حساب آخر (بنك، محفظة...)</button>` : ""}
     <div class="lbl">للزكاة: منذ متى تملك هذه المبالغ؟ (تاريخ تقريبي)</div><input id="wz-held" type="date" value="${esc(wzHeld)}" style="width:100%">
     <p class="muted" style="font-size:12px;margin:4px 2px 0">يبدأ منه حول هذه الأرصدة. ويمكنك تعديله لكل حساب لاحقاً.</p>`,
    `<h2>كل شيء جاهز ✓</h2><p class="muted">• اضغط <b>+</b> لإضافة مصروف أو دخل.<br>• المصروفات التي تكررها تظهر لاحقاً كأزرار ⭐ تُسجَّل بلمسة واحدة.<br>
     • الرئيسية تقارن مصروفاتك بالشهر الماضي.<br>• التقارير والمتكررة والمشاريع والزكاة في «المزيد».<br>• صدّر نسخة احتياطية وادمجها مع برنامج الكمبيوتر من «المزيد ← الإعدادات».</p>`,
  ];
  sheet(`<div class="grab"></div><div class="wizard"><div class="dots">${dots}</div>${steps[step]}
    <button class="btn primary" data-act="wz-next" data-step="${step}">${step === 2 ? "ابدأ الاستخدام" : "التالي"}</button>
    ${step < 2 ? `<button class="btn" data-act="wz-skip" style="font-size:13px">تخطي</button>` : ""}</div>`);
  const inp = $(`#wz-bal${wzAccRows().length - 1}`);
  if (inp && step === 1) setTimeout(() => inp.focus(), 250);
}
// صفوف الأرصدة الافتتاحية في المعالج: الأول هو الحساب الافتراضي (النقد)
let wzAccs = null, wzHeld = "";
function wzAccRows() {
  if (!wzAccs) {
    const a = accounts().find(x => x.id === defaultAccount()) || { name: "النقد", kind: "cash", opening: 0 };
    wzAccs = [{ name: a.name, kind: a.kind, bal: a.opening ? String(a.opening) : "" }];
  }
  return wzAccs;
}
function readWzAccs() {
  wzAccRows().forEach((r, i) => {
    if (!$(`#wz-an${i}`)) return;
    r.name = $(`#wz-an${i}`).value.trim(); r.kind = $(`#wz-ak${i}`).value; r.bal = $(`#wz-bal${i}`).value;
  });
  if ($("#wz-held")) wzHeld = $("#wz-held").value;
}
function saveWzAccs() {
  readWzAccs();
  const today = todayISO(), names = new Set(accounts().map(a => a.name));
  wzAccRows().forEach((r, i) => {
    const bal = parseAmount(r.bal) || 0, held = bal > 0 && wzHeld && wzHeld <= today ? wzHeld : null;
    if (i === 0) {
      const a = accounts().find(x => x.id === defaultAccount());
      const od = Math.abs(bal - a.opening) > 0.005 ? today : a.od;
      run("UPDATE accounts SET name=?, kind=?, opening=?, opening_date=?, held_since=? WHERE id=?",
        [r.name || a.name, r.kind, bal, od, held && held <= od ? held : a.held || null, a.id]);
    } else if (r.name && !names.has(r.name)) {
      run("INSERT INTO accounts(name, kind, opening, opening_date, held_since) VALUES (?,?,?,?,?)", [r.name, r.kind, bal, today, held]);
      names.add(r.name);
    }
  });
  wzAccs = null; wzHeld = "";
}
async function wizardNext(step) {
  if (step === 0) setSetting("currency", ($("#wz-cur").value || "").trim());
  if (step === 1) saveWzAccs();
  if (step === 2) { setSetting("onboarded", "1"); await persist(); closeSheet(); render(); return toast("جاهز! اضغط + لإضافة أول مصروف ✓"); }
  await persist();
  openWizard(step + 1);
}

function readForm() {
  const g = id => document.getElementById(id);
  if (g("f-amount")) form.amount = g("f-amount").value;
  if (g("f-acc")) form.acc = +g("f-acc").value;
  if (g("f-date")) form.date = g("f-date").value;
  if (g("f-note")) form.note = g("f-note").value;
  if (g("f-exc")) form.exc = g("f-exc").checked ? 1 : 0;
  if (g("f-source")) form.source = g("f-source").value;
  if (g("f-proj")) form.proj = +g("f-proj").value || null;
}
async function saveForm() {
  readForm();
  const amount = parseAmount(form.amount);
  if (!amount) return toast("أدخل مبلغاً صحيحاً أكبر من صفر", true);
  if (!/^\d{4}-\d{2}-\d{2}$/.test(form.date)) return toast("اختر التاريخ", true);
  const note = form.note.trim();
  if (form.kind === "exp") {
    if (!form.cat) return toast("اختر تصنيفاً", true);
    if (form.nec !== 0 && form.nec !== 1) return toast("حدّد: ضروري أم غير ضروري؟", true);
    if (form.proj) form.exc = 1;   // دفعات المشاريع استثنائية دائماً (مثل برنامج الكمبيوتر)
    if (form.id) run("UPDATE expenses SET date=?, amount=?, category_id=?, sub_id=?, necessary=?, note=?, exceptional=?, project_id=?, account_id=? WHERE id=?",
      [form.date, amount, form.cat, form.sub || null, form.nec, note, form.exc, form.proj || null, form.acc, form.id]);
    else run("INSERT INTO expenses(date, amount, category_id, sub_id, necessary, note, exceptional, project_id, account_id) VALUES (?,?,?,?,?,?,?,?,?)",
      [form.date, amount, form.cat, form.sub || null, form.nec, note, form.exc, form.proj || null, form.acc]);
    setSetting("mobile_last_cat", form.cat);
  } else {
    const src = form.source.trim();
    if (!src) return toast("اكتب مصدر الدخل (مثال: راتب)", true);
    const zk = form.zk === "profit" ? "profit" : "new";
    if (form.id) run("UPDATE income SET date=?, amount=?, source=?, note=?, account_id=?, zakat_kind=? WHERE id=?", [form.date, amount, src, note, form.acc, zk, form.id]);
    else run("INSERT INTO income(date, amount, source, note, account_id, zakat_kind) VALUES (?,?,?,?,?,?)", [form.date, amount, src, note, form.acc, zk]);
  }
  setSetting("mobile_last_acc", form.acc);
  await persist();
  const warn = form.id || form.kind !== "exp" ? "" : form.proj ? projectWarning(form.proj, amount) : !form.exc ? budgetWarning(form.date, form.cat, amount) : "";
  closeSheet();
  state.month = form.date.slice(0, 7);
  render();
  if (warn) toast(warn, true, 6000);
  else toast(form.id ? "تم حفظ التعديل ✓" : `تمت إضافة ${form.kind === "exp" ? "المصروف" : "الدخل"} ✓`);
}
function budgetWarning(d, cid, amount) {
  const [s, e] = monthRange(d.slice(0, 7));
  const [cname, cb] = q1("SELECT name, budget FROM categories WHERE id=?", [cid]);
  const checks = [[`ميزانية ${cname}`, cb, val("SELECT COALESCE(SUM(amount),0) FROM expenses WHERE category_id=? AND date BETWEEN ? AND ? AND exceptional=0", [cid, s, e])],
    ["الميزانية الشهرية", getBudget(), val("SELECT COALESCE(SUM(amount),0) FROM expenses WHERE date BETWEEN ? AND ? AND exceptional=0", [s, e])]];
  const msgs = [];
  for (const [name, budget, spent] of checks) {
    if (budget <= 0) continue;
    const before = spent - amount;
    if (before <= budget && budget < spent) msgs.push(`⛔ تجاوزت ${esc(name)}: ${N(spent)} من ${N(budget)}`);
    else if (before < budget * .8 && budget * .8 <= spent && spent <= budget) msgs.push(`⚠️ صرفت ${Math.round(spent / budget * 100)}% من ${esc(name)}`);
  }
  return msgs.join("<br>");
}
function projectWarning(pid, amount) {
  const [name, budget] = q1("SELECT name, budget FROM projects WHERE id=?", [pid]);
  const spent = val("SELECT COALESCE(SUM(amount),0) FROM expenses WHERE project_id=?", [pid]), before = spent - amount;
  if (budget <= 0) return "";
  if (before <= budget && budget < spent) return `⛔ تجاوزت ميزانية مشروع ${esc(name)}: ${N(spent)} من ${N(budget)}`;
  if (before < budget * .8 && budget * .8 <= spent && spent <= budget) return `⚠️ صرفت ${Math.round(spent / budget * 100)}% من ميزانية مشروع ${esc(name)}`;
  return "";
}
function openEdit(kind, id) {
  if (kind === "exp") {
    const [d, amt, cid, sid, nec, note, exc, acc, pid] = q1("SELECT date, amount, category_id, sub_id, necessary, note, exceptional, account_id, project_id FROM expenses WHERE id=?", [id]);
    openAdd("exp", { id, date: d, amount: String(amt), cat: cid, sub: sid, nec, note: note || "", exc, acc: acc || defaultAccount(), proj: pid || null });
  } else {
    const [d, amt, src, note, acc, zk] = q1("SELECT date, amount, source, note, account_id, zakat_kind FROM income WHERE id=?", [id]);
    openAdd("inc", { id, date: d, amount: String(amt), source: src, note: note || "", acc: acc || defaultAccount(), zk: zk || "new" });
  }
}

/* ---------- الحسابات */
function openAccount(id) {
  const a = id ? accounts().find(x => x.id === id) : { name: "", kind: "cash", opening: 0, od: todayISO(), held: "" };
  sheet(`${sheetHead(id ? "تعديل الحساب" : "حساب جديد")}
    <div class="lbl">الاسم</div><input id="a-name" value="${esc(a.name)}" placeholder="مثال: البنك" style="width:100%">
    <div class="lbl">النوع</div><select id="a-kind" style="width:100%">${Object.entries(ACCOUNT_KINDS).map(([k, l]) =>
      `<option value="${k}" ${k === a.kind ? "selected" : ""}>${l}</option>`).join("")}</select>
    <div class="two"><div><div class="lbl">الرصيد الافتتاحي</div><input id="a-open" inputmode="decimal" value="${a.opening || ""}" placeholder="0"></div>
      <div><div class="lbl">بتاريخ</div><input id="a-date" type="date" value="${a.od}"></div></div>
    <p class="muted">الرصيد الافتتاحي: المبلغ الذي كان في الحساب في ذلك التاريخ. تُحسب بعده كل العمليات المسجلة على الحساب.</p>
    <div class="lbl">للزكاة: منذ متى تملك هذا الرصيد؟ (تاريخ تقريبي)</div><input id="a-held" type="date" value="${a.held || ""}" style="width:100%">
    <p class="muted" style="font-size:12px">يبدأ منه حول الرصيد الافتتاحي. اتركه فارغاً إن لم يكن فيه رصيد.</p>
    <button class="btn primary" data-act="acc-save" data-id="${id || ""}">حفظ</button>`);
}
async function saveAccount(id) {
  const name = $("#a-name").value.trim();
  if (!name) return toast("اكتب اسم الحساب", true);
  let opening = String($("#a-open").value).trim();
  opening = opening ? parseFloat(opening.replace(/[٠-٩]/g, d => "٠١٢٣٤٥٦٧٨٩".indexOf(d)).replace(/[,،\s]/g, "").replace("٫", ".")) : 0;
  if (!isFinite(opening)) return toast("أدخل رقماً صحيحاً للرصيد", true);
  const od = $("#a-date").value || todayISO(), kind = $("#a-kind").value;
  let held = $("#a-held").value || null;
  if (held && held > od) return toast("تاريخ التملك يكون قبل تاريخ الرصيد الافتتاحي أو في يومه", true);
  try {
    if (id) run("UPDATE accounts SET name=?, kind=?, opening=?, opening_date=?, held_since=? WHERE id=?", [name, kind, opening, od, held, id]);
    else run("INSERT INTO accounts(name, kind, opening, opening_date, held_since) VALUES (?,?,?,?,?)", [name, kind, opening, od, held]);
  } catch (e) { return toast("يوجد حساب بهذا الاسم", true); }
  await persist(); closeSheet(); render(); toast("تم حفظ الحساب ✓");
}

/* ================================================================ النسخ الاحتياطي والنقل */
function bytesToB64(bytes) {
  let bin = "";
  for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
  return btoa(bin);
}
// يستدعيها تطبيق أندرويد بعد حفظ الملف أو مشاركته
window.onAndroidFileDone = async ok => {
  const kind = window.androidFileKind; window.androidFileKind = "";
  if (kind === "report") return toast(ok ? "تم حفظ الملف ✓" : "لم يُحفظ الملف", !ok);
  if (!ok) return toast("لم يُحفظ الملف", true);
  await markBackedUp(); render(); toast("تم حفظ النسخة الاحتياطية ✓");
};
function exportAndroid(name) {
  const b64 = bytesToB64(db.export());
  sheet(`${sheetHead("تصدير نسخة احتياطية")}
    <p class="muted">احفظ الملف في الهاتف (مثلاً مجلد التنزيلات أو Google Drive)، أو أرسله مباشرة عبر واتساب أو البريد لتنقله إلى الكمبيوتر.</p>
    <button class="btn primary" data-act="and-save">💾 حفظ في الهاتف</button>
    <button class="btn" data-act="and-share">📤 مشاركة (واتساب، Drive، البريد...)</button>`);
  exportAndroid.pending = { name, b64 };
}
async function exportDb() {
  const name = `expenses_backup_${todayISO()}.db`;
  if (ANDROID) return exportAndroid(name);
  const file = new File([db.export()], name, { type: "application/octet-stream" });
  if (navigator.canShare && navigator.canShare({ files: [file] })) {
    try { await navigator.share({ files: [file], title: name }); await markBackedUp(); render(); toast("تم حفظ النسخة الاحتياطية ✓"); return; }
    catch (e) { if (e.name === "AbortError") return; }
  }
  const a = document.createElement("a");
  a.href = URL.createObjectURL(file); a.download = name;
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 10000);
  await markBackedUp(); render();
  toast("تم تنزيل النسخة الاحتياطية ✓");
}
async function importDb(file) {
  let nd;
  try {
    nd = new SQL.Database(new Uint8Array(await file.arrayBuffer()));
    const tables = nd.exec("SELECT name FROM sqlite_master WHERE type='table'")[0]?.values.flat() || [];
    if (!tables.includes("expenses") || !tables.includes("categories")) throw new Error();
  } catch (e) { if (nd) nd.close(); return toast("هذا الملف ليس نسخة احتياطية صالحة", true); }
  if (!confirm("سيتم استبدال كل بيانات الهاتف بمحتوى هذه النسخة.\n(ستُحفظ بيانات الهاتف الحالية ويمكنك استرجاعها)\n\nمتابعة؟")) { nd.close(); return; }
  await idbPut("prev", db.export());
  db.close(); db = nd; migrate(); applyRecurring();
  await markBackedUp();   // البيانات المستوردة محفوظة أصلاً على الكمبيوتر
  if (getSetting("pw_hash")) return showLock();
  state.tab = "home"; render(); toast("تم الاستيراد بنجاح ✓");
}
async function mergeDb(file) {
  let other;
  try {
    other = new SQL.Database(new Uint8Array(await file.arrayBuffer()));
    const tables = other.exec("SELECT name FROM sqlite_master WHERE type='table'")[0]?.values.flat() || [];
    if (!tables.includes("expenses") || !tables.includes("categories")) throw new Error();
  } catch (e) { if (other) other.close(); return toast("هذا الملف ليس نسخة احتياطية صالحة", true); }
  if (!confirm("سيُضاف إلى بيانات الهاتف ما ينقصها من هذه النسخة، وتُحدَّث السجلات المعدّلة فيها، وتُحذف المحذوفة منها.\nلن يُحذف شيء آخر.\n(تُحفظ بيانات الهاتف الحالية ويمكنك استرجاعها)\n\nمتابعة؟")) { other.close(); return; }
  await idbPut("prev", db.export());
  const mine = db;
  db = other; migrate(); db = mine;    // نفس البنية والمعرّفات الثابتة للسجلات القديمة
  let stats;
  try { stats = mergeFrom(other); }
  catch (e) { other.close(); console.error(e); return toast("تعذر الدمج: " + esc(e.message || e), true, 6000); }
  other.close();
  applyRecurring();
  await persist();
  state.tab = "home"; render();
  toast("تم الدمج ✓<br>" + mergeSummary(stats), false, 7000);
}
async function undoImport() {
  const prev = await idbGet("prev");
  if (!prev) return toast("لا توجد بيانات سابقة للاسترجاع", true);
  if (!confirm("استرجاع بيانات الهاتف كما كانت قبل آخر استيراد؟")) return;
  const cur = db.export();
  db.close(); db = new SQL.Database(prev); migrate(); await persist(); await idbPut("prev", cur);
  render(); toast("تم الاسترجاع ✓");
}

/* ================================================================ القفل */
function showLock() {
  document.querySelectorAll(".lock, .toast, .sheet-wrap").forEach(l => l.remove());
  const hint = getSetting("pw_hint");
  const l = document.createElement("div");
  l.className = "lock";
  l.innerHTML = `<img src="icons/icon-192.png" alt=""><h2 style="margin:0">${APP_NAME}</h2>
    <div class="muted">أدخل كلمة المرور للمتابعة</div>
    <input type="password" id="lock-pw" autocomplete="current-password">
    <div class="muted danger" id="lock-err" style="min-height:20px"></div>
    ${hint ? `<div class="muted">تلميح: ${esc(hint)}</div>` : ""}
    <button class="btn primary" id="lock-go">دخول</button>`;
  document.body.appendChild(l);
  const go = async () => {
    $("#lock-go").textContent = "…";
    if (await checkPassword($("#lock-pw").value)) { l.remove(); start(); }
    else { $("#lock-err").textContent = "كلمة المرور غير صحيحة"; $("#lock-pw").value = ""; $("#lock-go").textContent = "دخول"; }
  };
  $("#lock-go").onclick = go;
  $("#lock-pw").onkeydown = e => { if (e.key === "Enter") go(); };
  setTimeout(() => $("#lock-pw").focus(), 200);
}
function openPasswordSheet() {
  sheet(`${sheetHead("تعيين كلمة مرور")}
    <div class="lbl">كلمة المرور</div><input type="password" id="pw1" style="width:100%" autocomplete="new-password">
    <div class="lbl">تأكيد كلمة المرور</div><input type="password" id="pw2" style="width:100%" autocomplete="new-password">
    <div class="lbl">تلميح (اختياري)</div><input id="pw-hint" style="width:100%">
    <p class="muted">تنبيه: لا يمكن استرجاع كلمة المرور إذا نسيتها، فاحتفظ بنسخة احتياطية.</p>
    <button class="btn primary" data-act="pw-save">حفظ</button>`);
}

/* ================================================================ الأحداث */
document.addEventListener("click", async e => {
  const b = e.target.closest("[data-act]");
  if (!b) return;
  const act = b.dataset.act;
  if (b.tagName === "A") e.preventDefault();
  switch (act) {
    case "tab": state.tab = b.dataset.tab; render(); scrollTo(0, 0); break;
    case "month": state.month = ymAdd(state.month, +b.dataset.k); render(); break;
    case "filter": state.txFilter = b.dataset.f; if (b.dataset.f === "inc") state.txCat = 0; render(); break;
    case "add": openAdd(state.txFilter === "inc" && state.tab === "tx" ? "inc" : "exp"); break;
    case "edit": openEdit(b.dataset.kind, +b.dataset.id); break;
    case "close": closeSheet(); break;
    case "f-kind": readForm(); form.kind = b.dataset.v; drawForm(); break;
    case "f-cat": {
      readForm();
      const c = categories().find(x => x.id === +b.dataset.id);
      form.cat = c.id; form.sub = null; drawForm(); break;
    }
    case "f-sub": readForm(); form.sub = b.dataset.id ? +b.dataset.id : null; drawForm(); break;
    case "f-nec": readForm(); form.nec = +b.dataset.v; drawForm(); break;
    case "f-src": $("#f-source").value = b.dataset.v; break;
    case "f-zk": readForm(); form.zk = b.dataset.v; drawForm(); break;
    case "fav": await addFavorite(+b.dataset.i); break;
    case "undo-fav":
      if (state.lastFav) {
        run("DELETE FROM expenses WHERE id=?", [state.lastFav]); state.lastFav = null;
        await persist(); render(); toast("تم التراجع");
      }
      break;
    case "wz-cur": $("#wz-cur").value = b.dataset.v;
      document.querySelectorAll("[data-act='wz-cur']").forEach(x => x.classList.toggle("on", x === b)); break;
    case "wz-next": await wizardNext(+b.dataset.step); break;
    case "wz-addacc": readWzAccs(); wzAccRows().push(wzAccRows().length === 1 ? { name: "البنك", kind: "bank", bal: "" } : { name: "", kind: "wallet", bal: "" }); openWizard(1); break;
    case "wz-skip": if (!getSetting("currency")) setSetting("currency", DEFAULT_CURRENCY); setSetting("onboarded", "1"); await persist(); closeSheet(); render(); break;
    case "wizard": openWizard(0); break;
    case "f-save": await saveForm(); break;
    case "f-delete":
      if (confirm("حذف هذه الحركة؟")) {
        run(`DELETE FROM ${form.kind === "exp" ? "expenses" : "income"} WHERE id=?`, [form.id]);
        await persist(); closeSheet(); render(); toast("تم الحذف");
      }
      break;
    case "acc": openAccount(+b.dataset.id); break;
    case "acc-new": openAccount(null); break;
    case "acc-save": await saveAccount(b.dataset.id ? +b.dataset.id : null); break;
    case "save-settings": {
      const bud = $("#s-bud").value.trim();
      const bv = bud ? parseFloat(bud.replace(/[٠-٩]/g, d => "٠١٢٣٤٥٦٧٨٩".indexOf(d)).replace(/[,،\s]/g, "")) : 0;
      if (!isFinite(bv) || bv < 0) return toast("أدخل رقماً صحيحاً للميزانية", true);
      setSetting("currency", $("#s-cur").value.trim()); setSetting("budget", bv); setSetting("mobile_theme", $("#s-theme").value);
      await persist(); render(); toast("تم حفظ الإعدادات ✓"); break;
    }
    case "export": await exportDb(); break;
    case "snooze-backup": {
      const d = new Date(Date.now() + SNOOZE_DAYS * 864e5);
      setSetting("mobile_backup_snooze", isoOf(d)); await persist(); render();
      toast(`سنذكّرك بعد ${SNOOZE_DAYS} أيام`); break;
    }
    case "import": $("#import-file").click(); break;
    case "and-update": checkAndroidUpdate(true); break;
    case "and-apply": ANDROID.applyUpdate(); break;
    case "and-save": case "and-share": {
      const p = exportAndroid.pending; closeSheet();
      if (p) { window.androidFileKind = "backup"; ANDROID[act === "and-save" ? "saveFile" : "shareFile"](p.name, p.b64); }
      break;
    }
    case "merge": $("#merge-file").click(); break;
    case "undo-import": await undoImport(); break;
    case "lock-now": showLock(); break;
    case "pw-set": openPasswordSheet(); break;
    case "pw-save": {
      const p1 = $("#pw1").value, p2 = $("#pw2").value;
      if (p1.length < 4) return toast("كلمة المرور 4 أحرف على الأقل", true);
      if (p1 !== p2) return toast("كلمتا المرور غير متطابقتين", true);
      await setPassword(p1, $("#pw-hint").value.trim()); await persist(); closeSheet(); render(); toast("تم تعيين كلمة المرور ✓"); break;
    }
    case "pw-remove": {
      const pw = prompt("أدخل كلمة المرور الحالية:");
      if (pw == null) break;
      if (!(await checkPassword(pw))) return toast("كلمة المرور غير صحيحة", true);
      run("DELETE FROM settings WHERE key IN ('pw_salt','pw_hash','pw_hint')"); await persist(); render(); toast("تمت إزالة كلمة المرور"); break;
    }
    case "wipe":
      if (prompt("سيتم حذف كل بيانات الهاتف. للتأكيد اكتب: تأكيد") === "تأكيد") {
        await idbPut("prev", db.export());
        db.close(); db = new SQL.Database(); migrate(); await persist(); state.tab = "home"; render(); toast("تم مسح البيانات");
      }
      break;
  }
});
document.addEventListener("input", e => {
  if (e.target.id === "tx-q") {
    state.txQuery = e.target.value;
    clearTimeout(state.qTimer);
    state.qTimer = setTimeout(() => { const l = $("#tx-list"); if (l) l.innerHTML = txListHtml(); }, 200);
  }
});
document.addEventListener("change", async e => {
  if (e.target.id === "tx-cat") { state.txCat = +e.target.value; const l = $("#tx-list"); if (l) l.innerHTML = txListHtml(); }
  if (e.target.id === "import-file" && e.target.files[0]) { importDb(e.target.files[0]); e.target.value = ""; }
  if (e.target.id === "merge-file" && e.target.files[0]) { mergeDb(e.target.files[0]); e.target.value = ""; }
  if (e.target.id === "s-theme") {   // تغيير المظهر فور اختياره
    setSetting("mobile_theme", e.target.value); await persist(); applyTheme();
    toast("تم تغيير المظهر ✓");
  }
});
document.addEventListener("keydown", e => {
  if (e.key === "Enter" && e.target.closest(".sheet") && e.target.tagName === "INPUT" && e.target.type !== "date") {
    const save = $(".sheet [data-act='f-save'], .sheet [data-act='acc-save'], .sheet [data-act='pw-save'], .sheet [data-act='tr-save'], .sheet [data-act='cat-save'], .sheet [data-act='proj-save'], .sheet [data-act='rec-save']");
    if (save) { e.preventDefault(); save.click(); }
  }
});
// القفل تلقائياً بعد دقيقتين في الخلفية
document.addEventListener("visibilitychange", () => {
  if (document.hidden) state.lockedAt = Date.now();
  else if (db && getSetting("pw_hash") && state.lockedAt && Date.now() - state.lockedAt > 120000 && !$(".lock")) showLock();
});
matchMedia("(prefers-color-scheme: dark)").addEventListener?.("change", () => db && applyTheme());

/* ================================================================ البدء */
function start() {
  state.month = todayISO().slice(0, 7);
  const n = applyRecurring();
  if (n) persist();
  render();
  if (n) toast(`تم تسجيل ${n} عملية متكررة مستحقة تلقائياً`);
  if (needsOnboarding()) setTimeout(() => openWizard(0), 300);
  else {
    if (!getSetting("onboarded")) { setSetting("onboarded", "1"); persist(); }
    setTimeout(checkZakat, 1500);
  }
}
async function init() {
  try {
    SQL = await initSqlJs({ locateFile: f => f });
    const saved = await idbGet("db");
    db = saved ? new SQL.Database(saved) : new SQL.Database();
    migrate();
    if (!saved) await persist();
    applyTheme();
    if (navigator.storage && navigator.storage.persist) navigator.storage.persist().catch(() => {});
    if (getSetting("pw_hash")) showLock(); else start();
    if (ANDROID && ANDROID.webReady) ANDROID.webReady();   // الواجهة اشتغلت (ولو كانت تحديثاً منزّلاً)
    announceWebUpdate();
  } catch (err) {
    if (ANDROID && ANDROID.webFailed) ANDROID.webFailed(String(err && err.message || err));   // يعود إلى النسخة المدمجة
    $("#app").innerHTML = `<div class="empty"><div class="e">⚠️</div>تعذر تشغيل التطبيق.<br><span class="muted">${esc(err.message || err)}</span></div>`;
    console.error(err);
  }
  if (ANDROID) checkAndroidUpdate();   // التطبيق يحمل ملفاته معه، فلا حاجة لعامل الخدمة
  else if ("serviceWorker" in navigator && location.protocol !== "file:") navigator.serviceWorker.register("sw.js").catch(() => {});
}
/* ================================================================ منتقي تاريخ عربي
 * منتقي التاريخ في الآيفون وأندرويد يظهر بلغة الهاتف، فنستبدله بمنتقٍ عربي (يوم، شهر، سنة، مع التاريخ الهجري).
 * قيمة الحقل تبقى بصيغة YYYY-MM-DD كما كانت، فلا يتغير شيء في بقية الكود. */
function arabicDateInputs(root = document) {
  for (const el of root.querySelectorAll('input[type="date"]')) {
    el.type = "text"; el.readOnly = true; el.dataset.date = "1"; el.inputMode = "none";
    el.classList.add("dateinp"); el.dir = "ltr";
    if (!el.placeholder) el.placeholder = "اختر التاريخ";
  }
}
let dpTarget = null;
function openDatePicker(el) {
  dpTarget = el;
  const v = /^\d{4}-\d{2}-\d{2}$/.test(el.value) ? el.value : todayISO(), [y, m, d] = v.split("-").map(Number);
  const ty = +todayISO().slice(0, 4), y0 = Math.min(1980, y), y1 = Math.max(ty + 10, y);
  const opts = (a, b, sel, lab = x => x) => { let h = ""; for (let i = a; i <= b; i++) h += `<option value="${i}" ${i === sel ? "selected" : ""}>${lab(i)}</option>`; return h; };
  const w = document.createElement("div");
  w.className = "dp-wrap";
  w.innerHTML = `<div class="dp" role="dialog" aria-label="اختر التاريخ"><div class="dp-h">اختر التاريخ</div>
    <div class="dp-sel"><select id="dp-d" aria-label="اليوم">${opts(1, 31, d)}</select>
      <select id="dp-m" aria-label="الشهر">${opts(1, 12, m, i => MONTHS[i - 1])}</select>
      <select id="dp-y" aria-label="السنة">${opts(y0, y1, y)}</select></div>
    <div class="dp-l" id="dp-l"></div>
    <div class="dp-b"><button data-dp="today">اليوم</button>${el.required ? "" : `<button data-dp="clear">مسح</button>`}
      <button data-dp="cancel">إلغاء</button><button data-dp="ok" class="ok">تم</button></div></div>`;
  document.body.appendChild(w);
  dpFix();
}
function dpValue() {
  const y = +$("#dp-y").value, m = +$("#dp-m").value, d = +$("#dp-d").value;
  return `${y}-${pad(m)}-${pad(d)}`;
}
function dpFix() {   // عدد أيام الشهر، ثم اسم اليوم والتاريخ الهجري
  const y = +$("#dp-y").value, m = +$("#dp-m").value, days = new Date(Date.UTC(y, m, 0)).getUTCDate(), sd = $("#dp-d");
  const keep = Math.min(+sd.value, days);
  sd.innerHTML = Array.from({ length: days }, (_, i) => `<option value="${i + 1}" ${i + 1 === keep ? "selected" : ""}>${i + 1}</option>`).join("");
  const v = dpValue();
  $("#dp-l").textContent = `${WEEKDAYS[new Date(y, m - 1, keep).getDay()]} • ${typeof hijriLabel === "function" ? hijriLabel(v) : v}`;
}
function closeDatePicker(val) {
  const el = dpTarget, w = $(".dp-wrap");
  if (w) w.remove();
  dpTarget = null;
  if (el && val !== undefined && val !== el.value) {
    el.value = val;
    el.dispatchEvent(new Event("input", { bubbles: true }));
    el.dispatchEvent(new Event("change", { bubbles: true }));
  }
}
new MutationObserver(muts => { for (const mu of muts) for (const n of mu.addedNodes) if (n.nodeType === 1) arabicDateInputs(n.parentNode || n); })
  .observe(document.documentElement, { childList: true, subtree: true });
document.addEventListener("click", e => {
  const inp = e.target.closest && e.target.closest("input[data-date]");
  if (inp) { e.preventDefault(); inp.blur(); return openDatePicker(inp); }
  const b = e.target.closest && e.target.closest("[data-dp]");
  if (b) {
    const k = b.dataset.dp;
    if (k === "today") { const [y, m, d] = todayISO().split("-").map(Number); $("#dp-y").value = y; $("#dp-m").value = m; dpFix(); $("#dp-d").value = d; dpFix(); }
    else closeDatePicker(k === "ok" ? dpValue() : k === "clear" ? "" : undefined);
  } else if (e.target.classList && e.target.classList.contains("dp-wrap")) closeDatePicker();
}, true);
document.addEventListener("change", e => { if (e.target.id && e.target.id.startsWith("dp-")) { e.stopPropagation(); dpFix(); } }, true);

// زر الرجوع في أندرويد: يغلق النافذة المفتوحة، ثم يعود إلى الرئيسية، ثم يخرج
window.androidBack = () => {
  if (document.querySelector(".dp-wrap")) { closeDatePicker(); return true; }
  if (document.querySelector(".sheet-wrap")) { closeSheet(); return true; }
  if (document.querySelector(".lock")) return false;
  if (SUB_PAGES[state.tab]) { state.tab = "more"; render(); scrollTo(0, 0); return true; }
  if (state.tab !== "home") { state.tab = "home"; render(); scrollTo(0, 0); return true; }
  return false;
};
// التحديثات في تطبيق أندرويد (مرة في اليوم على الأكثر): التطبيق ينزّل الواجهة الجديدة بنفسه من صفحة الإصدارات
// ويطبّقها عند التشغيل التالي، ولا يحتاج تثبيت ملف APK جديد إلا إذا تغيّر الجزء الأصلي من التطبيق.
const webUpdates = () => !!(ANDROID && ANDROID.checkUpdates);
async function checkAndroidUpdate(manual = false) {
  const today = todayISO();
  if (!manual && localStorage.getItem("android_update_checked") === today) return renderUpdateBanner();
  checkAndroidUpdate.manual = manual;
  if (webUpdates()) return ANDROID.checkUpdates();   // النتيجة تصل إلى onAndroidUpdate
  try {   // نسخ التطبيق القديمة: التحقق فقط من وجود ملف APK أحدث
    const r = await fetch("https://api.github.com/repos/mohwfa/PFM/releases?per_page=20", { cache: "no-store" });
    const rel = (await r.json()).map(x => /^android-(\d+)$/.exec(x.tag_name)).filter(Boolean).map(m => +m[1]);
    localStorage.setItem("android_update_checked", today);
    localStorage.setItem("android_latest", String(Math.max(0, ...rel)));
    renderUpdateBanner();
    if (manual) toast(androidUpdateAvailable() ? "تتوفر نسخة جديدة ✓" : "لديك أحدث نسخة");
  } catch (e) { if (manual) toast("تعذر الاتصال بالإنترنت", true); }
}
window.onAndroidUpdate = r => {
  window.__lastUpdate = r;
  const manual = checkAndroidUpdate.manual; checkAndroidUpdate.manual = false;
  if (r.state === "busy") return;
  if (r.state === "error") { if (manual) toast("تعذر الاتصال بالإنترنت", true); return; }
  localStorage.setItem("android_update_checked", todayISO());
  localStorage.setItem("android_latest", r.state === "apk" ? String(r.version) : "0");
  state.webUpdateReady = r.state === "ready" ? r.version : 0;
  if (r.state === "ready") toast(manual ? "نُزّل التحديث ✓ اضغط «تطبيق الآن» في الرئيسية" : "نُزّل تحديث للتطبيق، ويُطبَّق عند فتحه مرة أخرى");
  else if (manual) toast(r.state === "apk" ? "تتوفر نسخة جديدة ✓" : "لديك أحدث نسخة");
  renderUpdateBanner();
};
// بعد تطبيق تحديث منزّل: إشعار مرة واحدة
function announceWebUpdate() {
  if (!webUpdates()) return;
  const v = ANDROID.webVersion(), last = +(localStorage.getItem("android_web_version") || 0);
  localStorage.setItem("android_web_version", String(v));
  if (last && v > last && v > ANDROID.versionCode()) setTimeout(() => toast("تم تحديث التطبيق ✓"), 600);
}
const androidUpdateAvailable = () => ANDROID && +(localStorage.getItem("android_latest") || 0) > ANDROID.versionCode();
function renderUpdateBanner() { if ((androidUpdateAvailable() || state.webUpdateReady) && state.tab === "home" && db) render(); }
// البدء بعد تحميل كل الملفات (ومنها features.js)
if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init); else init();
