# -*- coding: utf-8 -*-
"""اختبارات حاسبة الزكاة في نسخة الكمبيوتر.
zakat_cases.json تولّده اختبارات نسخة الهاتف (ZK_DUMP=1 node tests/zakat.test.js): المدخلات ونتيجة zakat.js لكل حالة،
فنتحقق أن zakat_compute في pfm_core.py تعطي النتيجة نفسها تماماً. ثم أمثلة الدليل مكتوبة صراحة."""
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import pfm_core as P  # noqa: E402

GP = 1359


def same(a, b, path="", tol=1e-6):
    """مقارنة عميقة مع سماحية للأرقام العشرية. تعيد مكان أول اختلاف أو None."""
    if isinstance(a, bool) or isinstance(b, bool):
        return None if a == b else path
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return None if abs(a - b) <= tol * max(1, abs(a), abs(b)) else f"{path}: {a} ≠ {b}"
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        if len(a) != len(b):
            return f"{path}: الطول {len(a)} ≠ {len(b)}"
        for i, (x, y) in enumerate(zip(a, b)):
            r = same(x, y, f"{path}[{i}]", tol)
            if r:
                return r
        return None
    if isinstance(a, dict) and isinstance(b, dict):
        for k in set(a) | set(b):
            r = same(a.get(k), b.get(k), f"{path}.{k}", tol)
            if r:
                return r
        return None
    return None if a == b else f"{path}: {a!r} ≠ {b!r}"


class MatchesPhone(unittest.TestCase):
    def test_same_results_as_zakat_js(self):
        with open(os.path.join(HERE, "zakat_cases.json"), encoding="utf-8") as f:
            cases = json.load(f)
        self.assertGreater(len(cases), 10)
        for i, c in enumerate(cases):
            with self.subTest(case=i):
                self.assertIsNone(same(P.zakat_compute(c["inp"]), c["out"]), f"الحالة {i}")


def base(**extra):
    inp = {
        "date": "2026-12-23", "goldPrice": GP, "silverPrice": 17.5, "debts": [],
        "accounts": [{"id": 1, "name": "النقد", "opening": 20000, "openingDate": "2026-11-01", "heldSince": "2024-01-01"},
                     {"id": 2, "name": "المصرف", "opening": 100000, "openingDate": "2026-11-01", "heldSince": "2024-01-01"}],
        "assets": [{"id": 1, "name": "سبيكة", "kind": "ذهب", "unit": "غرام", "purpose": "save", "purity": 24},
                   {"id": 2, "name": "بيت السكن", "kind": "أرض / عقار", "unit": "متر مربع", "purpose": "home", "acquired": "buy", "price": 2000},
                   {"id": 3, "name": "حلي", "kind": "ذهب", "unit": "غرام", "purpose": "wear_f", "purity": 21}],
        "loans": [{"id": 1, "dir": "lent", "person": "معسر", "date": "2025-03-01", "remaining": 8000, "rateNow": 1,
                   "zakatKind": "qard", "hope": "bad"}],
        "events": [{"date": "2024-01-01", "t": "abuy", "a": 1, "qty": 20, "amt": 20000},
                   {"date": "2019-05-01", "t": "abuy", "a": 2, "qty": 200, "amt": 300000},
                   {"date": "2022-05-01", "t": "abuy", "a": 3, "qty": 60, "amt": 9000},
                   {"date": "2025-03-01", "t": "lend", "l": 1, "amt": 8000, "src": "none"}],
    }
    for k, v in extra.items():
        inp[k] = inp[k] + v if isinstance(inp.get(k), list) else v
    return inp


class GuideExamples(unittest.TestCase):
    def test_1_no_debts(self):
        r = P.zakat_compute(base())
        self.assertAlmostEqual(r["base"], 147180, places=2)
        self.assertAlmostEqual(r["zakat"], 3679.5, places=2)

    def test_3_debt_with_land(self):
        land = {"id": 9, "name": "أرض", "kind": "أرض / عقار", "unit": "متر مربع", "purpose": "use", "acquired": "buy", "price": 300}
        r = P.zakat_compute(base(assets=[land], events=[{"date": "2023-01-01", "t": "abuy", "a": 9, "qty": 100, "amt": 30000}],
                                 debts=[{"label": "دين", "value": 50000}]))
        self.assertAlmostEqual(r["base"], 127180, places=2)
        self.assertAlmostEqual(r["zakat"], 3179.5, places=2)

    def test_4_debt_without_cover(self):
        r = P.zakat_compute(base(debts=[{"label": "دين", "value": 50000}]))
        self.assertAlmostEqual(r["base"], 97180, places=2)
        self.assertEqual(r["verdict"]["type"], "debt")

    def test_5_salary_not_yet_due(self):
        r = P.zakat_compute(base(events=[{"date": "2026-10-23", "t": "cash+", "amt": 10000, "src": "راتب"}]))
        self.assertAlmostEqual(r["zakat"], 3679.5, places=2)
        self.assertAlmostEqual(r["notCompleted"], 10000, places=2)

    def test_7_karat_18(self):
        self.assertAlmostEqual(P.zakat_pure_grams({"kind": "ذهب", "unit": "غرام", "purity": 18}, 100), 75)

    def test_hijri_year(self):
        self.assertEqual(P.add_hijri_years("2026-12-23", 1), "2027-12-12")



class DatabaseZakat(unittest.TestCase):
    """الحساب من قاعدة البيانات، والأسئلة الناقصة، والسجل والدفعات على أجزاء."""
    def setUp(self):
        import tempfile
        self.dir = tempfile.mkdtemp()
        self.db = P.Database(os.path.join(self.dir, "z.db"))
        c = self.db.conn
        c.execute("DELETE FROM accounts")
        c.execute("INSERT INTO accounts(name, kind, opening, opening_date, held_since) VALUES ('النقد','cash',20000,'2026-11-01','2024-01-01')")
        self.bank = c.execute("INSERT INTO accounts(name, kind, opening, opening_date) VALUES ('المصرف','bank',100000,'2026-11-01')").lastrowid
        g = c.execute("INSERT INTO assets(name, kind, unit) VALUES ('ذهب','ذهب','غرام')").lastrowid
        c.execute("INSERT INTO asset_tx(asset_id, date, type, qty, amount) VALUES (?,'2024-01-01','buy',20,20000)", (g,))
        self.loan = self.db.add_loan("lent", "خالد", "2025-06-01", 5000, None, None)
        c.commit()
        self.db.set_setting("zakat_gold_price", GP)
        self.db.set_setting("zakat_gold_date", "2026-12-20")
        self.gold = g

    def tearDown(self):
        import shutil
        self.db.conn.close()
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_asks_only_missing_then_computes(self):
        r = self.db.zakat_now("2026-12-23")
        self.assertEqual(sorted(m["type"] + "." + str(m.get("field")) for m in r["missing"]),
                         ["account.None", "asset.purity", "asset.purpose", "loan.hope", "loan.kind"])
        self.db.zakat_answer("account", self.bank, None, "2030-01-01")   # بعد تاريخ الرصيد: يُقصر عليه
        self.assertEqual(self.db.zakat_fields("accounts", self.bank)[0], "2026-11-01")
        self.db.zakat_answer("account", self.bank, None, "2024-01-01")
        self.db.zakat_answer("asset", self.gold, "purpose", "save")
        self.db.zakat_answer("asset", self.gold, "purity", 24)
        self.db.zakat_answer("loan", self.loan, "kind", "qard")
        self.db.zakat_answer("loan", self.loan, "hope", "good")
        r = self.db.zakat_now("2026-12-23")
        self.assertEqual(r["missing"], [])
        self.assertAlmostEqual(r["zakat"], (120000 + 20 * GP) * 0.025, places=2)

    def test_old_price_is_not_used(self):
        self.db.set_setting("zakat_gold_date", "2026-12-01")
        self.assertTrue(any(m["type"] == "price" for m in self.db.zakat_now("2026-12-23")["missing"]))
        self.assertEqual(self.db.zakat_input("2026-12-23", any_price=True)["goldPrice"], GP)

    def test_record_and_partial_payments(self):
        for t, i, f, v in (("account", self.bank, None, "2024-01-01"), ("asset", self.gold, "purpose", "save"),
                           ("asset", self.gold, "purity", 24), ("loan", self.loan, "kind", "qard"),
                           ("loan", self.loan, "hope", "good")):
            self.db.zakat_answer(t, i, f, v)
        r = self.db.zakat_now("2026-12-23")
        rid = self.db.save_zakat_record(r, "2026-12-23")
        self.assertEqual(self.db.save_zakat_record(r, "2026-12-23"), rid)   # سجل واحد لليوم
        self.db.add_zakat_payment(rid, "2026-12-23", 1000, self.bank)
        self.db.add_zakat_payment(rid, "2026-12-24", round(r["zakat"], 2) - 1000, self.bank)
        self.assertAlmostEqual(self.db.zakat_paid(rid), round(r["zakat"], 2))
        cat = self.db.conn.execute("SELECT DISTINCT c.name, c.necessary FROM expenses e JOIN categories c "
                                   "ON c.id=e.category_id WHERE e.zakat_id=?", (rid,)).fetchall()
        self.assertEqual(cat, [(P.ZAKAT_CATEGORY, 1)])
        # بعد السجل: الحول القادم بعد سنة، فلا زكاة في اليوم التالي
        self.assertEqual(self.db.zakat_now("2026-12-25")["verdict"]["type"], "wait")
        self.db.delete_zakat_record(rid)
        self.assertEqual(self.db.conn.execute("SELECT COUNT(*) FROM expenses WHERE zakat_id IS NOT NULL").fetchone()[0], 0)
        self.assertEqual(self.db.conn.execute("SELECT COUNT(*) FROM expenses").fetchone()[0], 2)   # تبقى مصروفات

if __name__ == "__main__":
    unittest.main()
