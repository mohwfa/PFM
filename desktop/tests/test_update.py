# -*- coding: utf-8 -*-
"""اختبارات التحديث التلقائي: قراءة الإصدار، والتنزيل والتحقق من البصمة (التثبيت نفسه يُختبر على ويندوز في البناء)."""
import hashlib
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pfm_core as P  # noqa: E402


class Update(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.setup = os.path.join(self.dir, "PFM-Setup.exe")
        with open(self.setup, "wb") as f:
            f.write(b"MZ" + os.urandom(300000))
        self.sha = hashlib.sha256(open(self.setup, "rb").read()).hexdigest()
        self.release = {"tag_name": "desktop-25", "assets": [
            {"name": "PFM-Quick-Start-Guide-AR.pdf", "browser_download_url": "x", "digest": "sha256:00"},
            {"name": "PFM-Setup.exe", "browser_download_url": Path(self.setup).as_uri(), "digest": f"sha256:{self.sha}"}]}

    def tearDown(self):
        os.environ.pop("PFM_UPDATE_FEED", None)
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_parse_release(self):
        info = P.parse_release(self.release)
        self.assertEqual((info["build"], info["sha256"]), (25, self.sha))
        self.assertIsNone(P.parse_release({**self.release, "tag_name": "android-22"}))   # ليس إصدار الكمبيوتر
        no_digest = json.loads(json.dumps(self.release))
        no_digest["assets"][1].pop("digest")
        self.assertIsNone(P.parse_release(no_digest))   # بلا بصمة لا تحديث

    def test_feed_download_and_verify(self):
        feed = os.path.join(self.dir, "feed.json")
        with open(feed, "w", encoding="utf-8") as f:
            json.dump(self.release, f)
        os.environ["PFM_UPDATE_FEED"] = Path(feed).as_uri()
        info = P.fetch_latest_release()
        self.assertEqual(P.fetch_latest_release()["build"], 25)
        folder = os.path.join(self.dir, "updates")
        os.makedirs(folder)
        open(os.path.join(folder, "PFM-Setup-20.exe"), "wb").close()   # تحديث قديم يُحذف
        path = P.download_update(info, folder)
        self.assertEqual(P.file_sha256(path), self.sha)
        self.assertEqual(sorted(os.listdir(folder)), ["PFM-Setup-25.exe"])
        self.assertEqual(P.download_update(info, folder), path)   # موجود وسليم: لا يُنزَّل مرة أخرى

    def test_tampered_file_is_rejected(self):
        info = P.parse_release(self.release)
        info["sha256"] = "0" * 64
        folder = os.path.join(self.dir, "updates")
        with self.assertRaises(ValueError):
            P.download_update(info, folder)
        self.assertEqual(os.listdir(folder), [])   # لا يبقى ملف مشكوك فيه

    def test_command_and_not_installed_from_source(self):
        cmd = P.update_command("C:/x/PFM-Setup-25.exe", relaunch=True)
        self.assertIn("/VERYSILENT", cmd)
        self.assertEqual(cmd[-1], "/RELAUNCH=1")
        self.assertEqual(P.update_command("s.exe", relaunch=False)[-1], "/RELAUNCH=0")
        self.assertIsNone(P.installed_dir())


if __name__ == "__main__":
    unittest.main()
