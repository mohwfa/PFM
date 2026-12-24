"""النسخ الاحتياطي التلقائي اليومي عند إغلاق البرنامج."""
import os
import shutil
import sqlite3
import sys
import tempfile
import unittest
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pfm_core as P  # noqa: E402


class DailyBackupTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.db = P.Database(os.path.join(self.dir, "data.db"))
        self.default = os.path.join(self.dir, "expenses_backups")

    def tearDown(self):
        self.db.conn.close()
        shutil.rmtree(self.dir, ignore_errors=True)

    def daily_files(self, folder):
        return sorted(f for f in os.listdir(folder) if f.startswith("daily_")) if os.path.isdir(folder) else []

    def test_once_a_day_and_valid(self):
        d = date(2026, 12, 1)
        path, err = self.db.daily_backup(d)
        self.assertEqual(err, "")
        self.assertEqual(os.path.basename(path), "daily_2026-12-01.db")
        self.assertIsNone(self.db.daily_backup(d), "مرة واحدة في اليوم")
        con = sqlite3.connect(path)
        self.assertTrue(con.execute("SELECT COUNT(*) FROM categories").fetchone()[0] > 0)
        con.close()
        self.assertEqual(self.db.get_setting("last_backup"), "2026-12-01", "يُخفي تذكير النسخ الشهري")

    def test_keeps_last_7_only_and_leaves_other_backups(self):
        manual = self.db.auto_backup()   # نسخة ما قبل العمليات الخطرة لا تُحذف
        start = date(2026, 12, 1)
        for i in range(10):
            self.db.daily_backup(start + timedelta(days=i))
        files = self.daily_files(self.default)
        self.assertEqual(len(files), 7)
        self.assertEqual(files[0], "daily_2026-12-04.db")
        self.assertEqual(files[-1], "daily_2026-12-10.db")
        self.assertTrue(os.path.exists(manual))
        self.assertFalse([f for f in os.listdir(self.default) if f.endswith(".part")])

    def test_chosen_folder_and_fallback(self):
        chosen = os.path.join(self.dir, "OneDrive", "PFM")
        self.db.set_setting("backup_folder", chosen)
        path, err = self.db.daily_backup(date(2026, 12, 1))
        self.assertEqual(os.path.dirname(path), chosen)
        self.assertEqual(self.daily_files(self.default), [])
        # المجلد المختار لم يعد صالحاً (فلاشة مفصولة): يُحفظ في الافتراضي مع تنبيه
        blocker = os.path.join(self.dir, "flash")
        open(blocker, "w").close()   # ملف عادي بدل المجلد فيتعذر الحفظ
        self.db.set_setting("backup_folder", os.path.join(blocker, "PFM"))
        path, err = self.db.daily_backup(date(2026, 12, 2))
        self.assertEqual(os.path.dirname(path), self.default)
        self.assertTrue(err)
        self.assertTrue(self.db.get_setting("auto_backup_error"))
        # عاد المجلد: يزول التنبيه
        self.db.set_setting("backup_folder", chosen)
        self.db.daily_backup(date(2026, 12, 3))
        self.assertEqual(self.db.get_setting("auto_backup_error"), "")

    def test_disabled(self):
        self.db.set_setting("auto_backup", "0")
        self.assertIsNone(self.db.daily_backup(date(2026, 12, 1)))
        self.assertEqual(self.daily_files(self.default), [])


if __name__ == "__main__":
    unittest.main()
