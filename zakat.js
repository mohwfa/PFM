/* المدير المالي الشخصي — حاسبة الزكاة الشخصية على المذهب المالكي.
 * دوال نقية لا تلمس الواجهة ولا قاعدة البيانات: تأخذ البيانات جاهزة وتعيد النتيجة،
 * حتى يسهل اختبارها ونقلها إلى pfm_core.py. وفيها أيضاً التقويم الهجري (أم القرى) الذي تستخدمه بقية الصفحات.
 * حساب استرشادي، وليس فتوى. */
"use strict";

/* ================================================================ التقويم الهجري (أم القرى) — مطابق لبرنامج الكمبيوتر */
const HIJRI_MONTHS = ["محرم", "صفر", "ربيع الأول", "ربيع الآخر", "جمادى الأولى", "جمادى الآخرة",
  "رجب", "شعبان", "رمضان", "شوال", "ذو القعدة", "ذو الحجة"];
const UQ_FIRST_YEAR = 1440;
// أطوال الأشهر من محرم 1440 إلى ذي الحجة 1500 (1 = 30 يوماً، 0 = 29 يوماً)
const UQ_BITS =
  "010111010100101011011010010101011010101010101011010110010101011101001001011101100100101110101010" +
  "010110110101001010110110101001010110110100101010111010010101011100101010011101010101001101011010" +
  "100101011101010010011011101001001101110100100110110101010011010110101010101010101101010010110110" +
  "101001010111010100100111101010010101101101001010101101010101001101101100100110101110010010110110" +
  "101010010110101101001010110110100101010111010010010111011001001011011100100101101101010010101101" +
  "011001010101011011010010101101101001001101110100100110110110010011010111001010101011010101001011" +
  "011010100101011101010010101101101001010101101011001010101101100101001101110010010101110101001010" +
  "111010100101011011001010101011010101010101010110110010010111";
const ordOf = iso => { const [y, m, d] = iso.split("-").map(Number); return Date.UTC(y, m - 1, d) / 864e5 + 719163; };
const isoOfOrd = o => new Date((o - 719163) * 864e5).toISOString().slice(0, 10);
const UQ_STARTS = [];
for (let i = 0; i < UQ_BITS.length; i++)
  UQ_STARTS.push(i ? UQ_STARTS[i - 1] + (UQ_BITS[i - 1] === "1" ? 30 : 29) : ordOf("2018-09-11"));
const UQ_END = UQ_STARTS[UQ_STARTS.length - 1] + (UQ_BITS[UQ_BITS.length - 1] === "1" ? 30 : 29);
const tabularJd = (y, m, d) => d + Math.ceil(29.5 * (m - 1)) + (y - 1) * 354 + Math.floor((3 + 11 * y) / 30) + 1948439;
function hijriFrom(iso) {
  const o = ordOf(iso);
  if (UQ_STARTS[0] <= o && o < UQ_END) {
    let lo = 0, hi = UQ_STARTS.length;
    while (lo < hi) { const mid = (lo + hi) >> 1; if (UQ_STARTS[mid] <= o) lo = mid + 1; else hi = mid; }
    const i = lo - 1;
    return [UQ_FIRST_YEAR + Math.floor(i / 12), i % 12 + 1, o - UQ_STARTS[i] + 1];
  }
  const jd = o + 1721425;
  const y = Math.floor((30 * (jd - 1948440) + 10646) / 10631);
  const m = Math.min(12, Math.ceil((jd - (29 + tabularJd(y, 1, 1))) / 29.5) + 1);
  return [y, m, jd - tabularJd(y, m, 1) + 1];
}
function hijriTo(y, m, d) {
  const i = (y - UQ_FIRST_YEAR) * 12 + (m - 1);
  if (i >= 0 && i < UQ_STARTS.length) return isoOfOrd(UQ_STARTS[i] + d - 1);
  return isoOfOrd(tabularJd(y, m, d) - 1721425);
}
const hijriLabel = iso => { const [y, m, d] = hijriFrom(iso); return `${d} ${HIJRI_MONTHS[m - 1]} ${y} هـ`; };
// إضافة سنوات هجرية (أو طرحها): 30 من شهر ناقص في السنة الهدف يصبح 29
function addHijriYears(iso, k) {
  const [y, m, d] = hijriFrom(iso);
  let r = hijriTo(y + k, m, d);
  if (d === 30 && hijriFrom(r)[1] !== m) r = hijriTo(y + k, m, 29);
  return r;
}

/* ================================================================ حاسبة الزكاة */
const Zakat = (() => {
  const RATE = 0.025, GOLD_NISAB_G = 85, SILVER_NISAB_G = 595, EPS = 1e-9, TINY = 1e-6;
  const UNIT_GRAMS = { "غرام": 1, "أونصة": 31.1035, "مثقال": 4.25 };

  // أغراض الأصول بحسب النوع: [المفتاح، النص، الحكم]
  // الحكم: pool يدخل في المال الزكوي، exempt لا زكاة فيه، muhtakir أرض تربص، mufti يدخل مع «اسأل مفتيًا»
  const PURPOSES = {
    "ذهب": [["save", "ادخار", "pool"], ["trade", "تجارة", "pool"], ["wear_f", "حلي امرأة للبس", "exempt"],
      ["wear_m", "يلبسه رجل، أو أوانٍ", "pool"]],
    "فضة": [["save", "ادخار", "pool"], ["trade", "تجارة", "pool"], ["wear_f", "حلي امرأة للبس", "exempt"],
      ["wear_m", "يلبسه رجل، أو أوانٍ", "pool"]],
    "أرض / عقار": [["home", "سكن", "exempt"], ["use", "بناء أو انتفاع", "exempt"], ["rent", "للإيجار", "exempt"],
      ["wait", "بانتظار ارتفاع السعر", "muhtakir"], ["trade", "تجارة دائرة (بيع وشراء)", "pool"]],
    "أسهم": [["trade", "للمتاجرة", "pool"], ["yield", "للعائد", "mufti"], ["outside", "حصة في شركة تُزكّى خارج التطبيق", "exempt"]],
    "أخرى": [["trade", "للتجارة", "pool"], ["use", "للاستعمال", "exempt"]],
  };
  const ACQUIRED = [["buy", "شراء"], ["inherit", "ميراث"], ["gift", "هبة"]];
  const needsPurpose = kind => !!PURPOSES[kind];
  const needsPurity = kind => kind === "ذهب" || kind === "فضة";
  const needsAcquired = kind => kind === "أرض / عقار" || kind === "أخرى";
  const purposeOf = a => (PURPOSES[a.kind] || []).find(p => p[0] === a.purpose);

  // تصنيف الأصل: pool (زكوي)، exempt (لا زكاة)، muhtakir (أرض تربص)؛ و mufti لعرض «اسأل مفتيًا»
  function classify(a) {
    if (a.kind === "عملات أجنبية") return { mode: "pool", reason: "عملة أجنبية تُزكّى كالنقود بسعر الصرف الحالي" };
    if (a.kind === "عملات رقمية") return { mode: "pool", mufti: true, reason: "عملات رقمية: أُدخلت احتياطاً — اسأل مفتيًا" };
    const p = purposeOf(a);
    if (!p) return { mode: "pool", unknown: true, reason: "لم يُحدَّد الغرض بعد" };
    const inherited = a.acquired === "inherit" || a.acquired === "gift";
    if (a.kind === "أرض / عقار" && inherited)
      return { mode: "exempt", resale: true, reason: `${a.acquired === "inherit" ? "موروثة" : "موهوبة"}: لا زكاة فيها، وإذا بيعت بدأ حول جديد للثمن` };
    if (p[2] === "pool") {
      if (a.kind === "أخرى" && inherited) return { mode: "exempt", resale: true, reason: "موروث أو موهوب: لا زكاة فيه حتى يُباع" };
      return { mode: "pool", reason: { save: "ذهب أو فضة للادخار يُزكّى", trade: "للتجارة: يُقوَّم كل سنة", wear_m: "ما يحرم استعماله يُزكّى" }[p[0]] };
    }
    if (p[2] === "mufti") return { mode: "pool", mufti: true, reason: "أسهم للعائد: أُدخلت احتياطاً — اسأل مفتيًا" };
    if (p[2] === "muhtakir") return { mode: "muhtakir", reason: "أرض تربص: لا تُزكّى كل سنة، بل يُزكّى ثمنها عند البيع عن سنة واحدة" };
    const why = { wear_f: "حلي امرأة للبس لا زكاة فيه", home: "بيت السكن لا زكاة فيه", use: "للانتفاع: لا زكاة في قيمته",
      rent: "للإيجار: لا زكاة في قيمته، والأجرة المقبوضة مال جديد", outside: "تُزكّى خارج التطبيق" }[p[0]];
    return { mode: "exempt", reason: why || "لا زكاة فيه" };
  }
  // هل يصلح الأصل غير الزكوي مقابلاً للدين؟ (يُباع على المفلس: لا بيت السكن ولا حلي اللبس)
  const offsetable = a => !(a.purpose === "home" || a.purpose === "wear_f");

  /* قيمة وحدة الأصل اليوم: الذهب والفضة بالوزن الخالص وسعر اليوم، وغيرهما بآخر سعر مسجل */
  function pureGrams(a, qty) {
    const g = qty * (UNIT_GRAMS[a.unit] || 1);
    if (a.kind === "ذهب") return g * (a.purity || 24) / 24;
    if (a.kind === "فضة") return g * (a.purity || 1000) / 1000;
    return 0;
  }

  /* ---------- الدفعات: كل مال له تاريخ بدء حول (s)، و imm = يُزكّى يوم دخوله */
  const sumV = lots => lots.reduce((t, l) => t + l.v, 0);
  const clean = lots => lots.filter(l => l.v > TINY);
  function takeFraction(lots, f) {   // يقتطع نسبة f من كل دفعة ويعيدها
    f = Math.max(0, Math.min(1, f));
    const out = [];
    for (const l of lots) { const v = l.v * f; if (v > TINY) out.push({ ...l, v }); l.v -= v; }
    return out;
  }
  const scale = (lots, total) => { const s = sumV(lots); return s > TINY ? lots.map(l => ({ ...l, v: l.v * total / s })) : (total > TINY ? [{ s: null, v: total }] : []); };

  /* ================================================================ الحساب */
  function compute(inp) {
    const D = inp.date, gp = +inp.goldPrice || 0, sp = +inp.silverPrice || 0;
    const C = inp.coveredUntil || null;
    const nisabValue = GOLD_NISAB_G * gp;
    const assets = new Map((inp.assets || []).map(a => [a.id, { ...a, cls: classify(a), qty: 0, lots: [], basis: [], first: null }]));
    const loans = new Map((inp.loans || []).map(l => [l.id, { ...l, lots: [], part: 0 }]));
    const missing = [], standalone = [];
    let cash = [], deficit = 0;

    // ---- المعلومات الناقصة
    if (!gp) missing.push({ type: "price", metal: "gold", text: "سعر غرام الذهب عيار 24 اليوم" });
    for (const a of inp.accounts || [])
      if (a.opening > 0 && !a.heldSince) missing.push({ type: "account", id: a.id, text: `منذ متى تملك رصيد «${a.name}» الافتتاحي؟`, amount: a.opening });

    // ---- الأحداث: الأرصدة الافتتاحية أولاً بتاريخ تملكها، ثم الحركات
    const events = [];
    for (const a of inp.accounts || []) {
      if (a.opening > 0) events.push({ date: a.heldSince && a.heldSince < a.openingDate ? a.heldSince : a.openingDate, t: "cash+", amt: a.opening, src: `رصيد «${a.name}» الافتتاحي` });
      else if (a.opening < 0) events.push({ date: a.openingDate, t: "cash-", amt: -a.opening });
    }
    for (const e of inp.extras || []) if (e.amount > 0) events.push({ date: e.date || D, t: "cash+", amt: e.amount, src: "مال غير مسجل في التطبيق" });
    events.push(...(inp.events || []));
    const ORDER = { "cash+": 0, "repaid": 1, "abuy": 2, "lend": 3, "asell": 2, "aout": 3, "cash-": 4 };
    const evs = events.filter(e => e.date <= D).sort((x, y) => (x.date < y.date ? -1 : x.date > y.date ? 1 : ORDER[x.t] - ORDER[y.t]));

    const popCash = amt => {   // الإنفاق من أحدث مال أولاً
      const out = [];
      cash.sort((x, y) => (x.s < y.s ? -1 : x.s > y.s ? 1 : 0));
      while (amt > TINY && cash.length) {
        const l = cash[cash.length - 1], v = Math.min(l.v, amt);
        out.push({ ...l, v }); l.v -= v; amt -= v;
        if (l.v <= TINY) cash.pop();
      }
      if (amt > TINY) deficit += amt;
      return out;
    };
    const pushCash = lots => {
      for (const l of lots) {
        let v = l.v;
        if (deficit > TINY) { const c = Math.min(deficit, v); deficit -= c; v -= c; }
        if (v > TINY) cash.push({ ...l, v });
      }
    };
    const assetLots = id => assets.get(id);
    const unitValue = a => {   // قيمة الوحدة اليوم
      if (a.kind === "ذهب") return pureGrams(a, 1) * gp;
      if (a.kind === "فضة") return pureGrams(a, 1) * sp;
      if (a.price != null) return a.price;
      return a.qty > TINY ? (sumV(a.lots) + sumV(a.basis)) / a.qty : 0;
    };
    // المال الذي رجع بعد سنة أو أكثر (قرض حسن، دين متعثر، ثمن أرض تربص): يُزكّى وحده إن بلغ نصاباً، وإلا ضُمّ إلى بقية المال
    function oldMoneyBack(date, value, label) {
      if (value <= TINY) return [];
      if (nisabValue > 0 && value >= nisabValue - EPS) {
        standalone.push({ date, value, label });
        return [{ s: date, v: value, src: label }];
      }
      return [{ s: date, v: value, imm: true, src: label }];
    }

    // ---- القيمة الزكوية الكلية الآن لفحص النصاب عبر الزمن (بالكميات التاريخية وسعر اليوم)
    function poolParts(lotsSel) {
      let gold = 0, silver = 0, other = Math.max(0, sumV(cash) - deficit);
      for (const a of assets.values()) {
        if (a.cls.mode !== "pool" || a.qty <= TINY) continue;
        if (a.kind === "ذهب") gold += pureGrams(a, a.qty);
        else if (a.kind === "فضة") silver += pureGrams(a, a.qty);
        else other += a.qty * unitValue(a);
      }
      // الدين المرجوّ الذي لي ما زال ملكي، فلا ينقطع به النصاب
      for (const l of loans.values()) if (l.dir === "lent" && l.hope !== "bad" && l.part > TINY) other += sumV(l.lots);
      return { gold, silver, other };
    }
    const partsOf = p => (gp ? p.gold / GOLD_NISAB_G + p.other / nisabValue : 0) + p.silver / SILVER_NISAB_G;
    for (const l of loans.values()) l.tradeGood = l.dir === "lent" && l.zakatKind === "trade" && l.hope !== "bad";

    let broken = true;
    const allPoolLots = () => {
      const out = [cash];
      for (const a of assets.values()) if (a.cls.mode === "pool") out.push(a.lots);
      for (const l of loans.values()) if (l.dir === "lent" && l.hope !== "bad") out.push(l.lots);
      return out;
    };
    const endOfDay = date => {
      const parts = partsOf(poolParts());
      if (parts < 1 - EPS) broken = true;
      else if (broken) {   // اكتمل النصاب بعد نقص: يبدأ حول الجميع من هذا اليوم
        for (const lots of allPoolLots()) for (const l of lots) { l.s = date; l.imm = false; }
        broken = false;
      }
    };

    for (let i = 0; i < evs.length; i++) {
      const e = evs[i];
      switch (e.t) {
        case "cash+":
          if (e.profit && cash.length) {   // ربح التجارة يتبع حول أصله (أقدم مال)
            let v = e.amt;
            if (deficit > TINY) { const c = Math.min(deficit, v); deficit -= c; v -= c; }
            cash.sort((x, y) => (x.s < y.s ? -1 : x.s > y.s ? 1 : 0));
            cash[0].v += v;
          } else pushCash([{ s: e.start || e.date, v: e.amt, src: e.src || "دخل" }]);
          break;
        case "cash-": popCash(e.amt); break;
        case "abuy": {
          const a = assetLots(e.a); if (!a) break;
          const lots = e.cash ? popCash(e.amt) : [{ s: e.date, v: e.amt, src: a.name }];
          a.qty += e.qty; a.first = a.first || e.date;
          if (a.cls.mode === "pool") a.lots.push(...scale(lots, e.amt).map(l => ({ ...l, s: l.s || e.date })));
          else a.basis.push(...scale(lots, e.amt).map(l => ({ ...l, s: l.s || e.date, bought: e.date })));
          break;
        }
        case "asell": case "aout": {
          const a = assetLots(e.a); if (!a || a.qty <= TINY) break;
          const f = Math.min(1, e.qty / a.qty);
          a.qty = Math.max(0, a.qty - e.qty);
          const amt = e.amt || 0;
          if (e.t === "aout") takeFraction(a.cls.mode === "pool" ? a.lots : a.basis, f);   // خرج إلى سداد دين
          else if (a.cls.mode === "pool") {
            const back = scale(takeFraction(a.lots, f), amt);   // الربح يتبع حول أصله
            if (e.cash) pushCash(back);
          } else {
            const basis = takeFraction(a.basis, f);
            if (!e.cash) { /* الثمن لم يدخل حساباً مسجلاً */ }
            else if (a.cls.mode === "muhtakir") {
              const bought = basis.reduce((m, l) => (!m || l.bought < m ? l.bought : m), null) || a.first || e.date;
              if (e.date >= addHijriYears(bought, 1)) pushCash(oldMoneyBack(e.date, amt, `ثمن ${a.name}`));
              else pushCash(scale(basis, amt));   // قبل مرور سنة: يُكمل حول المال الذي اشتُريت به
            } else pushCash([{ s: e.date, v: amt, src: `ثمن ${a.name}` }]);   // ثمن شيء للاستعمال أو موروث: مال جديد
          }
          a.lots = clean(a.lots); a.basis = clean(a.basis);
          break;
        }
        case "lend": {
          const l = loans.get(e.l); if (!l) break;
          let lots;
          if (e.src === "cash") lots = popCash(e.amt);
          else if (e.src === "asset") {
            const a = assetLots(e.a);
            if (a && a.qty > TINY) { const f = Math.min(1, e.qty / a.qty); a.qty -= e.qty; lots = takeFraction(a.lots, f); a.lots = clean(a.lots); }
            else lots = [];
          } else lots = [{ s: e.date, v: e.amt }];
          l.lots.push(...scale(lots, e.amt).map(x => ({ ...x, s: x.s || e.date, src: `دين لي على ${l.person}` })));
          l.part += 1;
          break;
        }
        case "repaid": {
          const l = loans.get(e.l); if (!l || l.part <= TINY) break;
          const f = Math.min(1, e.part / l.part);
          l.part = Math.max(0, l.part - e.part);
          const taken = takeFraction(l.lots, f);
          l.lots = clean(l.lots);
          let back;
          if (l.tradeGood) back = scale(taken, e.amt);   // دين تجارة مرجوّ: كان داخلاً في المال، فيُكمل حوله
          else {   // قرض حسن أو دين متعثر: لا زكاة حتى يُقبض، ثم عن سنة واحدة، أو يُكمل حول أصله
            const total = sumV(taken) || e.amt, k = e.amt / total;
            const young = taken.filter(x => e.date < addHijriYears(x.s, 1)).map(x => ({ ...x, v: x.v * k }));
            const oldV = e.amt - sumV(young);
            back = [...young, ...oldMoneyBack(e.date, oldV, `ما قبضته من ${l.person}`)];
          }
          if (e.dest === "cash") pushCash(back);
          else if (e.dest === "asset") { const a = assetLots(e.a); if (a) { a.qty += e.qty; a.lots.push(...back); } }
          break;
        }
      }
      if (i === evs.length - 1 || evs[i + 1].date !== e.date) endOfDay(e.date);
    }
    cash = clean(cash);

    // ---- التقويم يوم الحساب: نسبة كل دفعة من قيمة أصلها اليوم
    const firstAnniv = l => {   // أول تمام حول بعد آخر سجل
      let k = l.imm ? 0 : 1, a = addHijriYears(l.s, k);
      while (C && a <= C) { k++; a = addHijriYears(l.s, k); }
      return a;
    };
    const rows = [], notes = new Set();
    const groups = [];   // {label, lots (بقيمة اليوم), kind: cash|gold|silver|other, unitGrams}
    groups.push({ key: "cash", label: "النقود في الحسابات", lots: cash, comp: "other" });
    for (const a of assets.values()) {
      if (a.qty <= TINY && !a.lots.length) continue;
      const value = a.qty * unitValue(a);
      if (a.cls.mode === "pool") {
        groups.push({ key: `a${a.id}`, label: a.name, asset: a, lots: scale(a.lots, value).map(l => ({ ...l, s: l.s || a.first || D })),
          comp: a.kind === "ذهب" ? "gold" : a.kind === "فضة" ? "silver" : "other", grams: pureGrams(a, a.qty), value });
        if (a.cls.mufti) notes.add(a.cls.reason);
      }
    }
    for (const l of loans.values()) {
      if (l.dir !== "lent" || l.remaining <= TINY) continue;
      if (!l.zakatKind) missing.push({ type: "loan", id: l.id, field: "kind", text: `الدين الذي لك على ${l.person}: قرض حسن أم دين تجارة؟` });
      if (!l.hope) missing.push({ type: "loan", id: l.id, field: "hope", text: `الدين الذي لك على ${l.person}: مرجوّ السداد أم متعثر؟` });
      if (l.tradeGood) {
        const deferred = l.due && l.due > D;
        if (deferred && l.zakatValue == null) missing.push({ type: "loan", id: l.id, field: "value", text: `قيمة الدين المؤجل على ${l.person} لو بيع اليوم` });
        const value = deferred ? (l.zakatValue ?? l.remaining * l.rateNow) : l.remaining * l.rateNow;
        groups.push({ key: `l${l.id}`, label: `دين تجارة لي على ${l.person}${deferred ? " (مؤجل، بقيمته الحالية)" : ""}`, lots: scale(l.lots, value).map(x => ({ ...x, s: x.s || l.date })), comp: "other" });
      }
    }
    for (const a of assets.values()) {
      if (a.qty <= TINY) continue;
      if (needsPurpose(a.kind) && !a.purpose) missing.push({ type: "asset", id: a.id, field: "purpose", text: `ما الغرض من «${a.name}»؟`, options: PURPOSES[a.kind] });
      if (needsPurity(a.kind) && !a.purity && a.purpose !== "wear_f")
        missing.push({ type: "asset", id: a.id, field: "purity", text: a.kind === "ذهب" ? `عيار «${a.name}»؟` : `درجة نقاء «${a.name}» (بالألف، مثل 925)؟` });
      if (needsAcquired(a.kind) && !a.acquired) missing.push({ type: "asset", id: a.id, field: "acquired", text: `كيف تملكت «${a.name}»؟`, options: ACQUIRED });
      if (a.kind === "فضة" && a.cls.mode === "pool" && !sp && !missing.some(m => m.metal === "silver"))
        missing.push({ type: "price", metal: "silver", text: "سعر غرام الفضة الخالصة اليوم" });
    }

    // ---- ما حال حوله وما لم يحل
    let P = { gold: 0, silver: 0, other: 0 }, Pv = 0, U = 0, allParts = { gold: 0, silver: 0, other: 0 };
    const upcoming = [];
    for (const g of groups) {
      const total = sumV(g.lots);
      const byStatus = new Map();
      for (const l of g.lots) {
        const a = firstAnniv(l), due = a <= D;
        const covered = !due && C && l.s <= C;
        const key = due ? "due" : `wait|${a}|${covered ? 1 : 0}`;
        if (!byStatus.has(key)) byStatus.set(key, { due, anniv: a, covered, v: 0, srcs: new Set() });
        const b = byStatus.get(key); b.v += l.v; if (l.src) b.srcs.add(l.src);
      }
      for (const b of byStatus.values()) {
        const share = total > TINY ? b.v / total : 0;
        const comp = g.comp === "other" ? b.v : g.grams * share;
        allParts[g.comp] += comp;
        if (b.due) { P[g.comp] += comp; Pv += b.v; }
        else { U += b.v; upcoming.push({ date: b.anniv, value: b.v, label: g.label }); }
        const reason = b.due ? (g.asset ? `${g.asset.cls.reason}، وحال عليه الحول` : g.key === "cash" ? "نقود حال عليها الحول" : "دين تجارة مرجوّ يُزكّى كل سنة")
          : b.covered ? "زُكّي في سجل سابق، وحوله القادم" : (g.key === "cash" && b.srcs.size ? `${[...b.srcs].slice(0, 2).join("، ")}: لم يكتمل حوله، ويكتمل` : "لم يكتمل حوله، ويكتمل");
        rows.push({ label: g.label + (g.comp !== "other" && share < 1 - EPS ? ` (${Math.round(share * 100)}%)` : ""), value: b.v, inc: b.due, reason, date: b.due ? null : b.anniv,
          grams: g.comp !== "other" ? g.grams * share : null, mufti: g.asset ? !!g.asset.cls.mufti : false });
      }
    }
    // الأصول غير الزكوية وأرض التربص
    const aged = addHijriYears(D, -1);
    let propOffset = 0;
    const propRows = [];
    for (const a of assets.values()) {
      if (a.cls.mode === "pool" || a.qty <= TINY) continue;
      const value = a.qty * unitValue(a);
      rows.push({ label: a.name, value, inc: false, reason: a.cls.reason });
      if (offsetable(a) && a.first && a.first <= aged && value > TINY) { propOffset += value; propRows.push([a.name, value]); }
    }
    if (inp.otherProperty && inp.otherProperty.value > 0 && inp.otherProperty.aged) {
      propOffset += inp.otherProperty.value; propRows.push(["ممتلكات أخرى كتبتها", inp.otherProperty.value]);
    }
    // ديون لي خارج المال الزكوي
    let recvOffset = 0;
    for (const l of loans.values()) {
      if (l.dir !== "lent" || l.remaining <= TINY || l.tradeGood) continue;
      const value = l.remaining * l.rateNow, bad = l.hope === "bad";
      rows.push({ label: `${l.zakatKind === "trade" ? "دين تجارة" : "قرض حسن"} لي على ${l.person}`, value, inc: false,
        reason: bad ? "دين متعثر: لا يُحسب، ويُزكّى بعد قبضه عن سنة واحدة" : "قرض حسن: لا زكاة فيه حتى يُقبض، ثم عن سنة واحدة" });
      if (!bad && l.zakatKind) recvOffset += value;
    }
    // ما يُزكّى وحده يوم قبضه
    const items = standalone.filter(x => x.date <= D && (!C || x.date > C));
    for (const x of items) rows.push({ label: x.label, value: x.value, inc: true, reason: "قُبض بعد سنة أو أكثر: يُزكّى عن سنة واحدة يوم قبضه", date: x.date, standalone: true });

    // ---- الديون التي عليّ: تُقابل بما لم يحل حوله، ثم بالممتلكات غير الزكوية، ثم بالديون المرجوّة لي
    const debt = (inp.debts || []).reduce((t, d) => t + d.value, 0);
    const steps = [];
    let left = debt;
    for (const [label, avail] of [["مال لم يحل حوله", U], ["ممتلكات غير زكوية مرّت عليها سنة", propOffset], ["ديون مرجوّة لك خارج الوعاء", recvOffset]]) {
      const used = Math.min(left, avail);
      if (debt > TINY) steps.push({ label, avail, used });
      left -= used;
    }
    const uncovered = Math.max(0, left);
    // يُخصم الجزء الذي لا يقابله شيء: من النقود أولاً ثم الفضة ثم الذهب
    const base = Math.max(0, Pv - uncovered);
    let cut = Math.min(uncovered, Pv);
    const B = { ...P };
    const takeComp = (k, perUnit) => { if (cut <= TINY || !perUnit) return; const v = Math.min(cut, B[k] * perUnit); B[k] -= v / perUnit; cut -= v; };
    takeComp("other", 1); takeComp("silver", sp); takeComp("gold", gp);
    const parts = partsOf(B), reached = parts >= 1 - EPS && base > TINY;
    const poolZakat = reached ? base * RATE : 0;
    const itemsZakat = items.reduce((t, x) => t + x.value * RATE, 0);
    const zakat = poolZakat + itemsZakat;
    const allValue = Pv + U;

    // ---- الحكم
    upcoming.sort((x, y) => (x.date < y.date ? -1 : 1));
    let verdict;
    if (missing.length) verdict = { type: "missing" };
    else if (zakat > TINY) verdict = { type: "due", amount: zakat };
    else if (partsOf(allParts) < 1 - EPS) verdict = { type: "below", value: allValue };
    else if (Pv > TINY && uncovered > TINY) verdict = { type: "debt", value: base };
    else if (upcoming.length) verdict = { type: "wait", date: upcoming[0].date };
    else verdict = { type: "none" };

    return {
      date: D, goldPrice: gp, silverPrice: sp, nisab: nisabValue, rate: RATE,
      verdict, zakat, poolZakat, itemsZakat, base, completed: Pv, notCompleted: U, parts, reached,
      debt, uncovered, steps, propRows, rows, upcoming, items, missing, notes: [...notes],
    };
  }

  return { compute, classify, PURPOSES, ACQUIRED, UNIT_GRAMS, RATE, GOLD_NISAB_G, SILVER_NISAB_G,
    needsPurpose, needsPurity, needsAcquired, pureGrams, offsetable };
})();

if (typeof module !== "undefined") module.exports = { Zakat, hijriFrom, hijriTo, hijriLabel, addHijriYears };
