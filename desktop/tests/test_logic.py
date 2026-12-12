# -*- coding: utf-8 -*-
"""اختبارات آلية لمنطق البرنامج (بدون واجهة رسومية). تُشغَّل تلقائياً قبل كل بناء:
    python -m unittest discover -s tests -v
"""
import os
import shutil
import sys
import tempfile
import unittest
import zipfile
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pfm_core as P  # noqa: E402


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.db = self.new_db("a.db")
        self.cats = {name: cid for cid, name, *_ in self.db.categories()}

    def tearDown(self):
        for attr in ("db", "db2"):
            if hasattr(self, attr):
                getattr(self, attr).conn.close()
        shutil.rmtree(self.dir, ignore_errors=True)

    def new_db(self, name):
        return P.Database(os.path.join(self.dir, name))


class TestHelpers(unittest.TestCase):
    def test_parse_amount_arabic_digits(self):
        self.assertEqual(P.parse_amount("١٢٣٫٥"), 123.5)
        self.assertEqual(P.parse_amount("1,250"), 1250)
        with self.assertRaises(ValueError):
            P.parse_amount("-5")

    def test_months(self):
        self.assertEqual(P.ym_add("2026-01", -1), "2025-12")
        self.assertEqual(P.ym_add("2026-12", 1), "2027-01")
        self.assertEqual(P.month_range("2028-02"), ("2028-02-01", "2028-02-29"))
        self.assertTrue(P.valid_ym("2026-07"))
        self.assertFalse(P.valid_ym("2026-13"))

    def test_hijri_umm_al_qura(self):
        self.assertEqual(P.hijri_from_date(date(2025, 3, 1)), (1446, 9, 1))   # 1 رمضان 1446
        self.assertEqual(P.hijri_from_date(date(2018, 9, 11)), (1440, 1, 1))
        for g in (date(2020, 5, 24), date(2026, 12, 11), date(2030, 1, 5)):
            self.assertEqual(P.hijri_to_date(*P.hijri_from_date(g)), g)

    def test_zakat_events_in_ramadan(self):
        names = {e[0].rsplit("_", 1)[0] for e in P.zakat_events(date(2027, 2, 8))}
        self.assertIn("ramadan_start", names)

    def test_category_icons_and_colors(self):
        self.assertEqual(P.cat_icon("طعام وشراب"), "🍴")
        self.assertEqual(P.cat_icon("مواصلات"), "🚗")
        self.assertEqual(P.cat_icon("أخرى"), "📦")
        self.assertEqual(P.cat_icon("شيء غير معروف"), "🔖")
        P.set_cat_colors(["طعام وشراب", "أخرى", "مواصلات"])
        self.assertEqual(P.color_for("أخرى", 0), P.OTHER_COLOR)
        self.assertNotEqual(P.color_for("طعام وشراب", 5), P.color_for("مواصلات", 5))
        self.assertEqual(P.color_for("طعام وشراب", 0), P.color_for("طعام وشراب", 7))  # ثابت

    def test_versions_and_theme(self):
        self.assertEqual(P.build_from_tag("desktop-12"), 12)
        self.assertIsNone(P.build_from_tag("latest"))
        self.assertTrue(P.theme_is_dark("dark"))
        self.assertFalse(P.theme_is_dark("light"))

    def test_month_compare(self):
        data = {("2026-12-01", "2026-12-10"): 900, ("2026-11-01", "2026-11-10"): 1000}
        cur, old, pct = P.month_compare(lambda a, b: data.get((a, b), 0), date(2026, 12, 10))
        self.assertEqual((cur, old), (900, 1000))
        self.assertAlmostEqual(pct, -10)
        self.assertIn("أقل", P.compare_text(pct))
        # 31 مارس يقارَن بآخر يوم في فبراير
        seen = []
        P.month_compare(lambda a, b: seen.append((a, b)) or 0, date(2027, 3, 31))
        self.assertEqual(seen[1], ("2027-02-01", "2027-02-28"))
        self.assertIsNone(P.month_compare(lambda a, b: 0, date(2027, 3, 31))[2])


class TestDatabase(Base):
    def test_expenses_income_and_sums(self):
        food = self.cats["طعام وشراب"]
        self.db.add_expense("2026-11-03", 100, food, None, 1, "غداء")
        self.db.add_expense("2026-11-20", 50.5, food, None, 0, "")
        self.db.add_expense("2026-12-01", 7000, self.cats["مواصلات"], None, 1, "سيارة", exc=1)
        self.db.add_income("2026-11-25", 9000, "راتب", "")
        self.assertAlmostEqual(self.db.sum_expenses("2026-11-01", "2026-11-30"), 150.5)
        self.assertAlmostEqual(self.db.sum_expenses(exc=0), 150.5)
        self.assertEqual(self.db.sum_income(), 9000)
        self.assertEqual(len(self.db.expenses(text="طعام")), 2)  # البحث يشمل اسم التصنيف
        rows = self.db.report_by_category("2026-11-01", "2026-12-31")
        self.assertEqual(rows[0][0], "مواصلات")

    def test_recurring_applied_once(self):
        self.db.add_recurring(kind="expense", amount=2500, category_id=self.cats["سكن وفواتير"], sub_id=None,
                              necessary=1, source="", note="إيجار", day=1, start_month="2026-01")
        n1 = self.db.apply_recurring(today=date(2026, 3, 5))
        n2 = self.db.apply_recurring(today=date(2026, 3, 5))
        self.assertEqual((n1, n2), (3, 0))

    def test_accounts_assets_net_worth(self):
        cash = self.db.default_account()
        self.db.update_account(cash, "النقد", "cash", 10000, "2026-01-01")
        aid = self.db.add_asset("ذهب", "ذهب", "غرام")
        self.db.add_asset_tx(aid, "2026-02-01", "buy", 10, 3000, cash)
        self.db.add_asset_price(aid, "2026-03-01", 350)
        h = self.db.holding(aid)
        self.assertEqual((h["qty"], h["value"]), (10, 3500))
        nw = self.db.net_worth()
        self.assertAlmostEqual(nw["cash"], 7000)
        self.assertAlmostEqual(nw["net"], 10500)

    def test_backup_restore(self):
        self.db.add_income("2026-01-01", 5, "x", "")
        path = os.path.join(self.dir, "bk.db")
        self.db.backup_to(path)
        self.db.clear_transactions()
        self.assertEqual(self.db.counts()["income"], 0)
        self.db.restore_from(path)
        self.assertEqual(self.db.counts()["income"], 1)

    def test_password(self):
        self.db.set_password("1234", "تلميح")
        self.assertTrue(self.db.check_password("1234"))
        self.assertFalse(self.db.check_password("0000"))


class TestMerge(Base):
    def test_two_way_merge_is_idempotent(self):
        food = self.cats["طعام وشراب"]
        shutil.copy(self.db.path, os.path.join(self.dir, "b.db"))
        self.db2 = P.Database(os.path.join(self.dir, "b.db"))
        self.db.add_expense("2026-11-01", 10, food, None, 1, "من الكمبيوتر")
        self.db2.add_category("هدايا")
        cat2 = self.db2.conn.execute("SELECT id FROM categories WHERE name='هدايا'").fetchone()[0]
        self.db2.add_expense("2026-11-02", 20, cat2, None, 0, "من الهاتف")
        self.db2.add_income("2026-11-03", 300, "عمل حر", "")
        stats = self.db.merge_from(self.db2.path)
        self.assertEqual(stats["expenses"][0], 1)
        self.assertEqual(stats["income"][0], 1)
        self.db2.merge_from(self.db.path)
        self.assertAlmostEqual(self.db.sum_expenses(), self.db2.sum_expenses())
        self.assertAlmostEqual(self.db.sum_expenses(), 30)
        again = self.db.merge_from(self.db2.path)
        self.assertEqual(sum(a for a, _, _ in again.values()), 0)

    def test_delete_propagates(self):
        food = self.cats["طعام وشراب"]
        self.db.add_expense("2026-11-01", 10, food, None, 1, "x")
        eid = self.db.expenses()[0][0]
        shutil.copy(self.db.path, os.path.join(self.dir, "b.db"))
        self.db2 = P.Database(os.path.join(self.dir, "b.db"))
        self.db2.delete_expense(eid)
        self.db.merge_from(self.db2.path)
        self.assertEqual(self.db.counts()["expenses"], 0)


class TestForeignLoans(Base):
    """الديون بعملة أجنبية: من حساب محلي بسعر الصرف، أو من مدخرات العملة نفسها."""
    def setUp(self):
        super().setUp()
        self.cash = self.db.default_account()
        self.db.update_account(self.cash, "النقد", "cash", 10000, "2026-01-01")
        self.usd = self.db.add_asset("دولاراتي", "عملات أجنبية", "دولار")
        self.db.add_asset_tx(self.usd, "2026-02-01", "buy", 1000, 3750, self.cash)

    def bal(self):
        return self.db.balances()[self.cash]

    def test_lend_from_account_converts_at_rate(self):
        lid = self.db.add_loan("lent", "سامي", "2026-03-01", 200, None, self.cash, currency="دولار", rate=3.8)
        self.assertAlmostEqual(self.bal(), 10000 - 3750 - 760)
        self.db.add_loan_payment(lid, "2026-04-01", 200, self.cash, rate=3.85)
        self.assertAlmostEqual(self.bal(), 10000 - 3750 + 10)
        l = next(x for x in self.db.loans() if x[0] == lid)
        self.assertAlmostEqual(self.db.loan_fx(l)["realized"], 10)
        self.assertEqual(self.db.holding(self.usd)["qty"], 1000)   # المدخرات لم تتأثر

    def test_lend_from_savings_moves_quantity_not_cash(self):
        lid = self.db.add_loan("lent", "خالد", "2026-03-01", 400, None, self.cash, currency="دولار",
                               rate=3.75, asset=self.usd)
        self.assertAlmostEqual(self.bal(), 10000 - 3750)            # لا أثر على الحساب
        l = next(x for x in self.db.loans() if x[0] == lid)
        self.assertIsNone(l[6])
        self.assertEqual(l[13], self.usd)
        h = self.db.holding(self.usd)
        self.assertEqual(h["qty"], 600)
        self.assertAlmostEqual(h["cost"], 2250)                    # خرجت بمتوسط التكلفة
        self.assertAlmostEqual(h["realized"], 0)
        # السعر يرتفع: المتبقي يُقيَّم بالسعر الحالي
        self.db.add_asset_price(self.usd, "2026-05-01", 3.9)
        nw = self.db.net_worth()
        self.assertAlmostEqual(nw["receivable"], 400 * 3.9)
        self.assertAlmostEqual(nw["invest"], 600 * 3.9)
        # استرداد إلى المدخرات
        self.db.add_loan_payment(lid, "2026-06-01", 100, None, rate=3.9, asset=self.usd)
        self.assertEqual(self.db.holding(self.usd)["qty"], 700)
        self.assertEqual(self.db.asset_loan_usage(self.usd), 2)
        keys = {o[0][0] for o in self.db.asset_ops(self.usd)}
        self.assertTrue({"L", "P"} <= keys)

    def test_borrow_into_savings_and_repay(self):
        lid = self.db.add_loan("borrowed", "البنك", "2026-03-01", 500, None, None, currency="دولار", rate=3.7,
                               asset=self.usd)
        self.assertEqual(self.db.holding(self.usd)["qty"], 1500)
        self.assertAlmostEqual(self.db.net_worth()["payable"], 500 * 3.75)   # لا سعر محدَّث: آخر سعر شراء
        self.db.add_loan_payment(lid, "2026-04-01", 500, self.cash, rate=3.8)
        self.assertAlmostEqual(self.bal(), 10000 - 3750 - 1900)
        self.assertAlmostEqual(self.db.net_worth()["payable"], 0)

    def test_local_loans_unchanged(self):
        lid = self.db.add_loan("lent", "أحمد", "2026-03-01", 1000, None, self.cash)
        l = next(x for x in self.db.loans() if x[0] == lid)
        self.assertEqual((l[11], l[12]), ("", 1.0))
        self.assertAlmostEqual(self.bal(), 10000 - 3750 - 1000)
        self.assertAlmostEqual(self.db.net_worth()["receivable"], 1000)

    def test_merge_keeps_currency_and_savings_link(self):
        lid = self.db.add_loan("lent", "خالد", "2026-03-01", 300, None, None, currency="دولار", rate=3.75,
                               asset=self.usd)
        self.db.add_loan_payment(lid, "2026-04-01", 100, None, rate=3.8, asset=self.usd)
        self.db2 = self.new_db("b.db")
        self.db2.merge_from(self.db.path)
        l2 = self.db2.loans()[0]
        self.assertEqual((l2[11], l2[12], l2[14]), ("دولار", 3.75, "دولاراتي"))
        h1, h2 = self.db.holding(self.usd), self.db2.holding(l2[13])
        self.assertEqual(h1["qty"], h2["qty"])
        self.assertAlmostEqual(self.db.net_worth()["net"], self.db2.net_worth()["net"])


class TestExport(Base):
    def test_xlsx_and_html(self):
        path = os.path.join(self.dir, "t.xlsx")
        P.write_xlsx(path, [("ورقة", ["أ", "ب"], [("x", 1.5), ("y", 2)])])
        with zipfile.ZipFile(path) as z:
            self.assertIn("xl/worksheets/sheet1.xml", z.namelist())
            self.assertIn("rightToLeft", z.read("xl/worksheets/sheet1.xml").decode())
        page = P.build_html(dict(name="r", title="تقرير تجريبي", subtitle="", cards=[("أ", "1")],
                                 donut=[("طعام وشراب", 10), ("أخرى", 5)], tables=[]))
        self.assertIn("تقرير تجريبي", page)
        self.assertIn(P.OTHER_COLOR, page)


if __name__ == "__main__":
    unittest.main(verbosity=2)
