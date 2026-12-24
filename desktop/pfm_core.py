#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
المدير المالي الشخصي — النواة: الثوابت والحسابات والتقويم الهجري وقاعدة البيانات والمزامنة والتصدير.
لا تعتمد على الواجهة الرسومية، لذلك تُختبر آلياً (tests/test_logic.py).
"""

import bisect
import calendar
import hashlib
import html
import json
import math
import os
import re
import secrets
import sqlite3
import sys
import urllib.request
import zipfile
from datetime import date, datetime, timedelta, timezone
from xml.sax.saxutils import escape as xml_escape


APP_TITLE = "المدير المالي الشخصي"
DB_PATH = os.path.join(os.path.expanduser("~"), ".expenses_app.db")

ALL = "الكل"
NONE_SUB = "—"
NEC_LABELS = {1: "ضروري", 0: "غير ضروري"}
NEC_VALUES = {"ضروري": 1, "غير ضروري": 0}
KIND_LABELS = {"expense": "مصروف", "income": "دخل"}
KIND_VALUES = {"مصروف": "expense", "دخل": "income"}
EXC_VALUES = {"العادية": 0, "الاستثنائية": 1}
ACCOUNT_KINDS = {"cash": "نقد", "bank": "حساب مصرفي", "wallet": "محفظة إلكترونية", "other": "أخرى"}
# النوع: (الوحدات المقترحة — الأولى افتراضية، اسم خانة الكمية)
ASSET_KIND_INFO = {
    "ذهب": (["غرام", "أونصة", "مثقال"], "الوزن"),
    "فضة": (["غرام", "أونصة"], "الوزن"),
    "عملات أجنبية": (["دولار", "يورو", "جنيه إسترليني", "ريال سعودي", "درهم إماراتي", "ليرة تركية"], "المبلغ"),
    "أرض / عقار": (["متر مربع", "دونم"], "المساحة"),
    "عملات رقمية": (["BTC", "ETH", "USDT"], "الكمية"),
    "أسهم": (["سهم"], "عدد الأسهم"),
    "أخرى": (["قطعة", "وحدة"], "الكمية"),
}
ASSET_KINDS = list(ASSET_KIND_INFO)
UNIT_PRICE_LABEL = {"غرام": "سعر الغرام", "أونصة": "سعر الأونصة", "مثقال": "سعر المثقال",
                    "متر مربع": "سعر المتر", "دونم": "سعر الدونم", "سهم": "سعر السهم", "قطعة": "سعر القطعة"}


def asset_qty_label(kind, unit):
    return f"{ASSET_KIND_INFO.get(kind, ([], 'الكمية'))[1]} ({unit})"


def asset_price_label(kind, unit):
    if kind == "عملات أجنبية":
        return f"سعر صرف {unit}"
    return UNIT_PRICE_LABEL.get(unit, f"سعر {unit}")


def asset_display_name(kind, unit):
    """اسم الأصل يُشتق من نوعه ووحدته: الدولار باسمه، والذهب «ذهب»، وغير الوحدة الافتراضية بين قوسين."""
    units = ASSET_KIND_INFO.get(kind, ([""], ""))[0]
    if kind in ("عملات أجنبية", "عملات رقمية"):
        return unit
    return kind if unit == units[0] else f"{kind} ({unit})"
ASSET_OPS = {"شراء": "buy", "بيع": "sell", "تحديث السعر": "price"}
LOAN_DIRS = {"lent": "أقرضتُ", "borrowed": "اقترضتُ"}
LOAN_DIR_VALUES = {"أقرضتُ (مبلغ لي عند غيري)": "lent", "اقترضتُ (مبلغ عليّ لغيري)": "borrowed"}
LOCAL_CURRENCY = "العملة المحلية"
FOREIGN_CURRENCIES = ASSET_KIND_INFO["عملات أجنبية"][0]


def loan_amount_text(amount, currency):
    """مبلغ الدين مع عملته إن كانت أجنبية: «500.00 دولار»."""
    return f"{fmt(amount)} {currency}" if currency else fmt(amount)

# (التصنيف، ضروري افتراضياً، الأصناف)
DEFAULT_CATEGORIES = [
    ("طعام وشراب", 1, ["بقالة", "مطاعم", "قهوة ومشروبات"]),
    ("مواصلات", 1, ["وقود", "سيارة أجرة", "صيانة السيارة"]),
    ("سكن وفواتير", 1, ["إيجار", "كهرباء", "ماء", "إنترنت"]),
    ("صحة", 1, ["أدوية", "طبيب", "تحاليل"]),
    ("تسوق", 0, ["ملابس", "أجهزة", "مستلزمات منزلية"]),
    ("تعليم", 1, ["رسوم دراسية", "كتب", "دورات"]),
    ("ترفيه", 0, ["خروج ونزهات", "سفر", "اشتراكات"]),
    ("اتصالات", 1, ["رصيد الجوال", "باقات"]),
    ("أخرى", 0, []),
]

MONTHS_AR = [
    "يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو",
    "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر",
]
WEEKDAYS_SHORT = ["سبت", "أحد", "إثنين", "ثلاثاء", "أربعاء", "خميس", "جمعة"]

# ---------------------------------------------------------------- الألوان
LIGHT = dict(
    bg="#f3f5f9", card="#ffffff", border="#e3e7ee", text="#1f2937", muted="#6b7280",
    accent="#2563eb", accent_hover="#1d4ed8", accent_soft="#e8effd", on_accent="#ffffff",
    danger="#dc2626", danger_hover="#b91c1c", danger_soft="#fef2f2", danger_fill="#dc2626",
    success="#16a34a", warn="#d97706", exc="#7c3aed",
    stripe="#f8fafc", header="#1e293b", header_text="#ffffff", header_muted="#94a3b8",
    btn="#eef2f7", btn_border="#dfe4ec", btn_active="#e4e9f1", btn_pressed="#d9e0ea",
    heading="#f1f4f9", heading_active="#e6ebf3", tab_active="#e9edf4",
    scroll="#cbd5e1", scroll_active="#94a3b8", trough="#e5e9f0",
    grid="#eef1f6", bar="#93b4f5", axis="#cbd5e1",
)
DARK = dict(
    bg="#0f172a", card="#1e293b", border="#334155", text="#e2e8f0", muted="#94a3b8",
    accent="#3b82f6", accent_hover="#2563eb", accent_soft="#1e3a5f", on_accent="#ffffff",
    danger="#f87171", danger_hover="#b91c1c", danger_soft="#3b1d24", danger_fill="#c53030",
    success="#4ade80", warn="#fbbf24", exc="#a78bfa",
    stripe="#223047", header="#020617", header_text="#f8fafc", header_muted="#64748b",
    btn="#2b3a52", btn_border="#3b4a63", btn_active="#334561", btn_pressed="#3d5170",
    heading="#25344b", heading_active="#2d3e58", tab_active="#1a2539",
    scroll="#475569", scroll_active="#64748b", trough="#1a2539",
    grid="#2a3950", bar="#4f6fae", axis="#475569",
)
C = dict(LIGHT)
CHART_COLORS = ["#3b82f6", "#f59e0b", "#10b981", "#ef4444", "#8b5cf6",
                "#06b6d4", "#ec4899", "#84cc16", "#64748b"]
# لون ثابت لكل تصنيف في كل الرسوم (حسب الترتيب الأبجدي، فيتطابق على كل الأجهزة)
CAT_PALETTE = ["#3b82f6", "#f59e0b", "#10b981", "#ef4444", "#8b5cf6", "#06b6d4",
               "#ec4899", "#84cc16", "#f97316", "#14b8a6", "#a855f7", "#eab308"]
OTHER_COLOR = "#94a3b8"
CAT_COLOR = {}

# أيقونة لكل تصنيف حسب الكلمات في اسمه (نفس القاعدة في نسخة الهاتف)
CAT_ICON_RULES = [
    (("طعام", "أكل", "مطعم", "مطاعم", "بقال", "غذاء", "شراب"), "🍴"),
    (("قهوة", "مقهى"), "☕"),
    (("مواصلات", "سيار", "وقود", "بنزين", "نقل", "تاكسي"), "🚗"),
    (("سكن", "إيجار", "ايجار", "منزل", "بيت", "فواتير", "كهرباء"), "🏠"),
    (("صحة", "طب", "دواء", "أدوية", "علاج", "مستشفى"), "💊"),
    (("تسوق", "ملابس", "مشتريات"), "🛒"),
    (("تعليم", "دراس", "مدرس", "جامع", "كتب", "دورات"), "🎓"),
    (("ترفيه", "نزه", "سفر", "سياحة", "رحل"), "🎉"),
    (("اتصال", "جوال", "هاتف", "إنترنت", "انترنت"), "📱"),
    (("هدايا", "هدية", "مناسبات"), "🎁"),
    (("صدق", "زكا", "تبرع", "خير"), "🤲"),
    (("أطفال", "اطفال", "أولاد", "الأبناء"), "🧸"),
    (("رياض", "نادي"), "⚽"),
    (("عناية", "تجميل", "حلاق"), "💈"),
    (("حيوان", "قطط"), "🐾"),
    (("اشتراك",), "🔔"),
    (("ادخار", "استثمار"), "💰"),
    (("أخرى", "اخرى", "متفرق"), "📦"),
]


def cat_icon(name):
    n = name or ""
    for words, icon in CAT_ICON_RULES:
        if any(w in n for w in words):
            return icon
    return "🔖"


def with_icon(name):
    return f"{cat_icon(name)}  {name}" if name else name


def set_cat_colors(names):
    """يعطي كل تصنيف لوناً ثابتاً حسب ترتيبه الأبجدي، و«أخرى» رمادي دائماً."""
    CAT_COLOR.clear()
    i = 0
    for n in names:
        if cat_icon(n) == "📦":
            CAT_COLOR[n] = OTHER_COLOR
        else:
            CAT_COLOR[n] = CAT_PALETTE[i % len(CAT_PALETTE)]
            i += 1


def color_for(label, i):
    if label in CAT_COLOR:
        return CAT_COLOR[label]
    if label == "أخرى":
        return OTHER_COLOR
    return CHART_COLORS[i % len(CHART_COLORS)]


def system_dark():
    """هل وضع ويندوز الداكن مفعّل للتطبيقات؟"""
    if not sys.platform.startswith("win"):
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
            return winreg.QueryValueEx(k, "AppsUseLightTheme")[0] == 0
    except Exception:
        return False


def theme_is_dark(setting):
    """الإعداد: light / dark / auto (الافتراضي: تلقائي حسب ويندوز)."""
    if setting == "dark":
        return True
    if setting == "light":
        return False
    return system_dark()


THEME_LABELS = {"auto": "تلقائي (حسب ويندوز)", "light": "فاتح", "dark": "داكن"}
THEME_VALUES = {v: k for k, v in THEME_LABELS.items()}

# ---------------------------------------------------------------- رقم الإصدار والتحديثات
RELEASES_API = "https://api.github.com/repos/mohwfa/PFM/releases/latest"
RELEASES_PAGE = "https://github.com/mohwfa/PFM/releases/latest"


def app_build():
    """رقم البناء المضمَّن في ملف exe (يكتبه البناء التلقائي في version.txt)، أو None عند التشغيل من المصدر."""
    try:
        with open(resource_path("version.txt"), encoding="utf-8") as f:
            return int(f.read().strip())
    except (OSError, ValueError):
        return None


def build_from_tag(tag):
    m = re.search(r"(\d+)\s*$", tag or "")
    return int(m.group(1)) if m else None


# التحديث التلقائي: ينزّل البرنامج ملف التثبيت من آخر إصدار، ويتحقق من بصمته (SHA-256 التي ينشرها GitHub
# لكل ملف)، ثم يثبّته بصمت عند الإغلاق أو بزر «حدّث الآن». PFM_UPDATE_FEED لاختبار التحديث في البناء التلقائي.
UPDATE_ASSET = "PFM-Setup.exe"
APP_MUTEX = "PersonalFinanceAppMutex"   # يعرف به ملف التثبيت أن البرنامج ما زال مفتوحاً


def update_feed_url():
    return os.environ.get("PFM_UPDATE_FEED") or RELEASES_API


def parse_release(data):
    """من بيانات الإصدار: {build, url, sha256} لملف التثبيت، أو None إن لم يكن إصدار كمبيوتر صالحاً."""
    tag = data.get("tag_name") or ""
    if not tag.startswith("desktop-"):
        return None
    asset = next((a for a in data.get("assets") or [] if a.get("name") == UPDATE_ASSET), None)
    digest = (asset or {}).get("digest") or ""
    if not asset or not digest.startswith("sha256:") or not asset.get("browser_download_url"):
        return None
    return dict(build=build_from_tag(tag), url=asset["browser_download_url"], sha256=digest[7:].lower())


def fetch_latest_release(timeout=8):
    req = urllib.request.Request(update_feed_url(), headers={"Accept": "application/vnd.github+json",
                                                             "User-Agent": "PFM-desktop"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return parse_release(json.load(r))



def installed_dir():
    """مجلد البرنامج إن كان مثبّتاً بملف التثبيت (بجانبه أداة إلغاء التثبيت)، وإلا None."""
    if not getattr(sys, "frozen", False):
        return None
    folder = os.path.dirname(sys.executable)
    return folder if os.path.exists(os.path.join(folder, "unins000.exe")) else None


def updates_dir():
    base = os.environ.get("LOCALAPPDATA") or os.path.dirname(DB_PATH)
    return os.path.join(base, "PersonalFinance", "updates")


def file_sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def download_update(info, folder=None, timeout=60):
    """ينزّل ملف التثبيت ويتحقق من بصمته، ويعيد مساره. لا يُبقي إلا ملفاً سليماً واحداً."""
    folder = folder or updates_dir()
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, f"PFM-Setup-{info['build']}.exe")
    for name in os.listdir(folder):   # ملفات تحديثات أقدم أو تنزيل لم يكتمل
        old = os.path.join(folder, name)
        if old != path and os.path.isfile(old):
            try:
                os.remove(old)
            except OSError:
                pass
    if os.path.exists(path) and file_sha256(path) == info["sha256"]:
        return path
    part = path + ".part"
    req = urllib.request.Request(info["url"], headers={"User-Agent": "PFM-desktop"})
    with urllib.request.urlopen(req, timeout=timeout) as r, open(part, "wb") as f:
        while True:
            chunk = r.read(1 << 16)
            if not chunk:
                break
            f.write(chunk)
    if file_sha256(part) != info["sha256"]:
        os.remove(part)
        raise ValueError("ملف التحديث لا يطابق بصمته المنشورة، فلم يُستخدم.")
    os.replace(part, path)
    return path


def update_command(path, relaunch):
    """أمر التثبيت الصامت؛ RELAUNCH=1 يعيد فتح البرنامج بعده."""
    return [path, "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CURRENTUSER", f"/RELAUNCH={1 if relaunch else 0}"]


def month_compare(sum_fn, today):
    """مصروفات هذا الشهر حتى اليوم مقارنة بالفترة نفسها من الشهر الماضي.
    يعيد (الحالي، السابق، نسبة التغير أو None)."""
    ym = today.strftime("%Y-%m")
    prev = ym_add(ym, -1)
    py, pm = int(prev[:4]), int(prev[5:])
    pday = min(today.day, calendar.monthrange(py, pm)[1])
    cur = sum_fn(f"{ym}-01", today.isoformat())
    old = sum_fn(f"{prev}-01", f"{prev}-{pday:02d}")
    return cur, old, ((cur - old) / old * 100 if old else None)


def compare_text(pct):
    if pct is None:
        return "لا توجد بيانات للشهر الماضي للمقارنة"
    if abs(pct) < 0.5:
        return "مثل الفترة نفسها من الشهر الماضي تقريباً"
    return f"{'▼' if pct < 0 else '▲'} أنفقت {abs(pct):.0f}% {'أقل' if pct < 0 else 'أكثر'} من الفترة نفسها في الشهر الماضي"


def resource_path(name):
    """مسار ملف مرافق للتطبيق، سواء شُغّل كملف بايثون أو كملف exe."""
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, name)


# ---------------------------------------------------------------- أدوات عامة
def fmt(amount):
    return f"{amount:,.2f}"


def parse_date(s):
    try:
        return datetime.strptime(s.strip(), "%Y-%m-%d").date()
    except (ValueError, AttributeError):
        return None


def parse_amount(s):
    s = (s or "").strip().replace(",", "").replace("٫", ".")
    s = s.translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789"))
    v = float(s)
    if v <= 0:
        raise ValueError
    return v


def ym_add(ym, k):
    y, m = map(int, ym.split("-"))
    m += k
    y += (m - 1) // 12
    m = (m - 1) % 12 + 1
    return f"{y:04d}-{m:02d}"


def valid_ym(ym):
    try:
        y, m = map(int, ym.split("-"))
        return 1900 < y < 3000 and 1 <= m <= 12 and len(ym) == 7
    except (ValueError, AttributeError):
        return False


def month_range(ym):
    y, m = map(int, ym.split("-"))
    return date(y, m, 1).isoformat(), date(y, m, calendar.monthrange(y, m)[1]).isoformat()


def ym_label(ym):
    if not ym:
        return "—"
    y, m = ym.split("-")
    return f"{MONTHS_AR[int(m) - 1]} {y}"


def period_label(period, key):
    if period == "أسبوعي":
        d = parse_date(key)
        return f"{key}  ←  {(d + timedelta(days=6)).isoformat()}" if d else key
    if period == "شهري":
        return ym_label(key)
    return key


# ---------------------------------------------------------------- التقويم الهجري (أم القرى)

HIJRI_MONTHS = ["محرم", "صفر", "ربيع الأول", "ربيع الآخر", "جمادى الأولى", "جمادى الآخرة",
                "رجب", "شعبان", "رمضان", "شوال", "ذو القعدة", "ذو الحجة"]
# أطوال الأشهر حسب تقويم أم القرى من محرم 1440 إلى ذي الحجة 1500 (1 = 30 يوماً، 0 = 29 يوماً)
_UQ_FIRST_YEAR = 1440
_UQ_START = date(2018, 9, 11)  # 1 محرم 1440
_UQ_BITS = (
    "010111010100101011011010010101011010101010101011010110010101011101001001011101100100101110101010"
    "010110110101001010110110101001010110110100101010111010010101011100101010011101010101001101011010"
    "100101011101010010011011101001001101110100100110110101010011010110101010101010101101010010110110"
    "101001010111010100100111101010010101101101001010101101010101001101101100100110101110010010110110"
    "101010010110101101001010110110100101010111010010010111011001001011011100100101101101010010101101"
    "011001010101011011010010101101101001001101110100100110110110010011010111001010101011010101001011"
    "011010100101011101010010101101101001010101101011001010101101100101001101110010010101110101001010"
    "111010100101011011001010101011010101010101010110110010010111"
)
_UQ_STARTS = [_UQ_START.toordinal()]
for _bit in _UQ_BITS[:-1]:
    _UQ_STARTS.append(_UQ_STARTS[-1] + (30 if _bit == "1" else 29))
_UQ_END = _UQ_STARTS[-1] + (30 if _UQ_BITS[-1] == "1" else 29)


def _tabular_to_jd(y, m, d):
    return d + math.ceil(29.5 * (m - 1)) + (y - 1) * 354 + (3 + 11 * y) // 30 + 1948439


def hijri_from_date(g):
    """تحويل تاريخ ميلادي إلى هجري: (السنة، الشهر، اليوم). أم القرى، أو الحساب الجدولي خارج نطاقه."""
    o = g.toordinal()
    if _UQ_STARTS[0] <= o < _UQ_END:
        i = bisect.bisect_right(_UQ_STARTS, o) - 1
        return _UQ_FIRST_YEAR + i // 12, i % 12 + 1, o - _UQ_STARTS[i] + 1
    jd = o + 1721425
    y = (30 * (jd - 1948440) + 10646) // 10631
    m = min(12, math.ceil((jd - (29 + _tabular_to_jd(y, 1, 1))) / 29.5) + 1)
    return y, m, jd - _tabular_to_jd(y, m, 1) + 1


def hijri_to_date(y, m, d):
    i = (y - _UQ_FIRST_YEAR) * 12 + (m - 1)
    if 0 <= i < len(_UQ_STARTS):
        return date.fromordinal(_UQ_STARTS[i] + d - 1)
    return date.fromordinal(_tabular_to_jd(y, m, d) - 1721425)


WEEKDAYS_FULL = ["الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"]   # حسب date.weekday()
DEFAULT_CURRENCY = "د.ل"
CURRENCY_CHOICES = ["د.ل", "ر.س", "د.إ", "د.ك", "ر.ق", "ر.ع", "د.ب", "د.م", "ج.م", "د.أ", "د.ج", "د.ت", "د.ع",
                    "$", "€", "£"]
AUTHOR_NAME = "محمد وفاء"
AUTHOR_WHATSAPP = "+218918622763"
AUTHOR_WHATSAPP_URL = "https://wa.me/218918622763"


def today_label(g):
    """تاريخ اليوم للعرض: يبدأ باسم اليوم حتى يُعرض النص العربي من اليمين صحيحاً
    (النص الذي يبدأ برقم يُقلب ترتيبه في نوافذ ويندوز)."""
    return f"{WEEKDAYS_FULL[g.weekday()]} {g.day} {MONTHS_AR[g.month - 1]} {g.year} م   •   {hijri_label(g)}"


def hijri_label(g):
    y, m, d = hijri_from_date(g)
    return f"{d} {HIJRI_MONTHS[m - 1]} {y} هـ"


def zakat_events(today):
    """مواعيد تنبيه الزكاة والصدقة المحيطة بتاريخ معيّن: [(المفتاح، من، إلى، العنوان، الرسالة)]."""
    hy = hijri_from_date(today)[0]
    out = []
    for y in (hy - 1, hy, hy + 1):
        new_year = hijri_to_date(y + 1, 1, 1)
        out += [
            (f"ramadan_start_{y}", hijri_to_date(y, 9, 1), hijri_to_date(y, 9, 3), "🌙  رمضان مبارك",
             "أهلّ شهر رمضان المبارك، شهر الجود والإحسان.\nفرصة طيبة لإخراج زكاة مالك والإكثار من الصدقة، "
             "فقد قال ﷺ: «ما نقصت صدقةٌ من مال».", y),
            (f"laylat27_{y}", hijri_to_date(y, 9, 26), hijri_to_date(y, 9, 27), "✨  ليلة السابع والعشرين من رمضان",
             "ليلة السابع والعشرين من الليالي التي تُرجى فيها ليلة القدر، "
             "و«ليلة القدر خير من ألف شهر».\nلا تنسَ نصيبك من الصدقة فيها.", y),
            (f"dhulhijjah5_{y}", hijri_to_date(y, 12, 5), hijri_to_date(y, 12, 9), "🕋  العشر الأوائل من ذي الحجة",
             "نحن في أيام العشر من ذي الحجة، أفضل أيام الدنيا، وعيد الأضحى بعد أيام.\n"
             "تذكّر الصدقة والأضحية والإحسان إلى المحتاجين.", y),
            (f"hijri_end_{y}", new_year - timedelta(days=3), new_year - timedelta(days=1),
             f"📅  نهاية العام الهجري {y} هـ",
             "بقيت أيام على نهاية العام الهجري.\nإن كان لديك مال بلغ النصاب وحال عليه الحول، "
             "فهذا وقت مناسب لحساب زكاتك وإخراجها، ولا تنسَ الصدقة.", y),
        ]
    for gy in (today.year - 1, today.year):
        out.append((f"greg_end_{gy}", date(gy, 12, 28), date(gy, 12, 31), f"📅  نهاية العام الميلادي {gy}",
                    "تنتهي السنة الميلادية بعد أيام.\nوقت مناسب لمراجعة أموالك، وحساب زكاتك إن كنت تعتمد "
                    "السنة الميلادية في حسابها، وتخصيص نصيب للصدقة.", gy))
    return out


ZAKAT_SHORT = {"ramadan_start": "بداية رمضان", "laylat27": "ليلة 27 رمضان", "dhulhijjah5": "5 ذي الحجة",
               "hijri_end": "نهاية السنة الهجرية", "greg_end": "نهاية السنة الميلادية"}


def next_zakat_dates(today):
    """أقرب موعد قادم لكل تنبيه: [(الاسم المختصر، التاريخ)] مرتبة."""
    seen, res = set(), []
    for key, start, end, title, msg, _y in sorted(zakat_events(today) + zakat_events(today + timedelta(days=370)),
                                                   key=lambda e: e[1]):
        kind = key.rsplit("_", 1)[0]
        if end >= today and kind not in seen:
            seen.add(kind)
            res.append((ZAKAT_SHORT.get(kind, title), start))
    return res



# ---------------------------------------------------------------- حاسبة الزكاة الشخصية على المذهب المالكي
# منقولة من zakat.js في نسخة الهاتف سطراً بسطر، بالمفاتيح نفسها في المدخلات والنتيجة، حتى تتطابق الأرقام في الجهازين.
# دوال نقية لا تلمس الواجهة ولا قاعدة البيانات. حساب استرشادي، وليس فتوى.
def add_hijri_years(iso, k):
    """إضافة سنوات هجرية (أو طرحها) لتاريخ بصيغة YYYY-MM-DD؛ 30 من شهر ناقص في السنة الهدف يصبح 29."""
    y, m, d = hijri_from_date(date.fromisoformat(iso))
    r = hijri_to_date(y + k, m, d)
    if d == 30 and hijri_from_date(r)[1] != m:
        r = hijri_to_date(y + k, m, 29)
    return r.isoformat()


def hijri_label_iso(iso):
    return hijri_label(date.fromisoformat(iso))


ZAKAT_RATE, GOLD_NISAB_G, SILVER_NISAB_G = 0.025, 85, 595
_ZK_EPS, _ZK_TINY = 1e-9, 1e-6
ZAKAT_UNIT_GRAMS = {"غرام": 1, "أونصة": 31.1035, "مثقال": 4.25}
# أغراض الأصول بحسب النوع: (المفتاح، النص، الحكم) — pool زكوي، exempt لا زكاة، muhtakir أرض تربص، mufti «اسأل مفتيًا»
ZAKAT_PURPOSES = {
    "ذهب": [("save", "ادخار", "pool"), ("trade", "تجارة", "pool"), ("wear_f", "حلي امرأة للبس", "exempt"),
            ("wear_m", "يلبسه رجل، أو أوانٍ", "pool")],
    "فضة": [("save", "ادخار", "pool"), ("trade", "تجارة", "pool"), ("wear_f", "حلي امرأة للبس", "exempt"),
            ("wear_m", "يلبسه رجل، أو أوانٍ", "pool")],
    "أرض / عقار": [("home", "سكن", "exempt"), ("use", "بناء أو انتفاع", "exempt"), ("rent", "للإيجار", "exempt"),
                   ("wait", "بانتظار ارتفاع السعر", "muhtakir"), ("trade", "تجارة دائرة (بيع وشراء)", "pool")],
    "أسهم": [("trade", "للمتاجرة", "pool"), ("yield", "للعائد", "mufti"),
             ("outside", "حصة في شركة تُزكّى خارج التطبيق", "exempt")],
    "أخرى": [("trade", "للتجارة", "pool"), ("use", "للاستعمال", "exempt")],
}
ZAKAT_ACQUIRED = [("buy", "شراء"), ("inherit", "ميراث"), ("gift", "هبة")]
ZAKAT_LOAN_KINDS = [("qard", "قرض حسن"), ("trade", "دين تجارة")]
ZAKAT_HOPE = [("good", "مرجوّ السداد"), ("bad", "متعثر")]
INCOME_ZAKAT_KINDS = {"new": "مال جديد (يبدأ حوله من اليوم)", "profit": "ربح تجارة (يتبع حول رأس ماله)"}
GOLD_KARATS, SILVER_PURITY = [24, 22, 21, 18], [999, 925, 900, 800]
ZAKAT_PRICE_DAYS, ZAKAT_CATEGORY = 7, "زكاة وصدقات"
ZAKAT_DISCLAIMER = "حساب استرشادي على المذهب المالكي، واسأل مفتيًا في حالتك."


def zakat_needs_purpose(kind):
    return kind in ZAKAT_PURPOSES


def zakat_needs_purity(kind):
    return kind in ("ذهب", "فضة")


def zakat_needs_acquired(kind):
    return kind in ("أرض / عقار", "أخرى")


def zakat_classify(a):
    """تصنيف الأصل: mode = pool أو exempt أو muhtakir، مع السبب، و mufti لعرض «اسأل مفتيًا»."""
    kind = a.get("kind")
    if kind == "عملات أجنبية":
        return {"mode": "pool", "reason": "عملة أجنبية تُزكّى كالنقود بسعر الصرف الحالي"}
    if kind == "عملات رقمية":
        return {"mode": "pool", "mufti": True, "reason": "عملات رقمية: أُدخلت احتياطاً — اسأل مفتيًا"}
    p = next((x for x in ZAKAT_PURPOSES.get(kind, []) if x[0] == a.get("purpose")), None)
    if not p:
        return {"mode": "pool", "unknown": True, "reason": "لم يُحدَّد الغرض بعد"}
    inherited = a.get("acquired") in ("inherit", "gift")
    if kind == "أرض / عقار" and inherited:
        return {"mode": "exempt", "resale": True,
                "reason": f"{'موروثة' if a.get('acquired') == 'inherit' else 'موهوبة'}: لا زكاة فيها، وإذا بيعت بدأ حول جديد للثمن"}
    if p[2] == "pool":
        if kind == "أخرى" and inherited:
            return {"mode": "exempt", "resale": True, "reason": "موروث أو موهوب: لا زكاة فيه حتى يُباع"}
        return {"mode": "pool", "reason": {"save": "ذهب أو فضة للادخار يُزكّى", "trade": "للتجارة: يُقوَّم كل سنة",
                                           "wear_m": "ما يحرم استعماله يُزكّى"}.get(p[0])}
    if p[2] == "mufti":
        return {"mode": "pool", "mufti": True, "reason": "أسهم للعائد: أُدخلت احتياطاً — اسأل مفتيًا"}
    if p[2] == "muhtakir":
        return {"mode": "muhtakir", "reason": "أرض تربص: لا تُزكّى كل سنة، بل يُزكّى ثمنها عند البيع عن سنة واحدة"}
    why = {"wear_f": "حلي امرأة للبس لا زكاة فيه", "home": "بيت السكن لا زكاة فيه", "use": "للانتفاع: لا زكاة في قيمته",
           "rent": "للإيجار: لا زكاة في قيمته، والأجرة المقبوضة مال جديد", "outside": "تُزكّى خارج التطبيق"}.get(p[0])
    return {"mode": "exempt", "reason": why or "لا زكاة فيه"}


def zakat_offsetable(a):
    """هل يصلح الأصل غير الزكوي مقابلاً للدين؟ (لا بيت السكن ولا حلي اللبس)"""
    return a.get("purpose") not in ("home", "wear_f")


def zakat_pure_grams(a, qty):
    g = qty * ZAKAT_UNIT_GRAMS.get(a.get("unit"), 1)
    if a.get("kind") == "ذهب":
        return g * (a.get("purity") or 24) / 24
    if a.get("kind") == "فضة":
        return g * (a.get("purity") or 1000) / 1000
    return 0


def _zk_sum(lots):
    return sum(l["v"] for l in lots)


def _zk_clean(lots):
    return [l for l in lots if l["v"] > _ZK_TINY]


def _zk_take(lots, f):
    """يقتطع نسبة f من كل دفعة ويعيدها."""
    f = max(0.0, min(1.0, f))
    out = []
    for l in lots:
        v = l["v"] * f
        if v > _ZK_TINY:
            out.append({**l, "v": v})
        l["v"] -= v
    return out


def _zk_scale(lots, total):
    s = _zk_sum(lots)
    if s > _ZK_TINY:
        return [{**l, "v": l["v"] * total / s} for l in lots]
    return [{"s": None, "v": total}] if total > _ZK_TINY else []


def _js_round(x):
    return int(x + 0.5) if x >= 0 else -int(-x + 0.5)


def zakat_compute(inp):
    """الحساب الكامل. المدخلات والنتيجة بالمفاتيح نفسها في zakat.js."""
    D = inp["date"]
    gp, sp = float(inp.get("goldPrice") or 0), float(inp.get("silverPrice") or 0)
    C = inp.get("coveredUntil") or None
    nisab = GOLD_NISAB_G * gp
    assets = {a["id"]: {**a, "cls": zakat_classify(a), "qty": 0.0, "lots": [], "basis": [], "first": None}
              for a in inp.get("assets") or []}
    loans = {l["id"]: {**l, "lots": [], "part": 0.0} for l in inp.get("loans") or []}
    missing, standalone = [], []
    st = {"cash": [], "deficit": 0.0, "broken": True}

    if not gp:
        missing.append({"type": "price", "metal": "gold", "text": "سعر غرام الذهب عيار 24 اليوم"})
    for a in inp.get("accounts") or []:
        if a["opening"] > 0 and not a.get("heldSince"):
            missing.append({"type": "account", "id": a["id"], "text": f"منذ متى تملك رصيد «{a['name']}» الافتتاحي؟",
                            "amount": a["opening"]})

    events = []
    for a in inp.get("accounts") or []:
        if a["opening"] > 0:
            hs = a.get("heldSince")
            events.append({"date": hs if hs and hs < a["openingDate"] else a["openingDate"], "t": "cash+",
                           "amt": a["opening"], "src": f"رصيد «{a['name']}» الافتتاحي"})
        elif a["opening"] < 0:
            events.append({"date": a["openingDate"], "t": "cash-", "amt": -a["opening"]})
    for e in inp.get("extras") or []:
        if e["amount"] > 0:
            events.append({"date": e.get("date") or D, "t": "cash+", "amt": e["amount"], "src": "مال غير مسجل في التطبيق"})
    events += [dict(e) for e in inp.get("events") or []]
    order = {"cash+": 0, "repaid": 1, "abuy": 2, "lend": 3, "asell": 2, "aout": 3, "cash-": 4}
    evs = sorted((e for e in events if e["date"] <= D), key=lambda e: (e["date"], order[e["t"]]))

    def pop_cash(amt):   # الإنفاق من أحدث مال أولاً
        cash, out = st["cash"], []
        cash.sort(key=lambda l: l["s"] or "")
        while amt > _ZK_TINY and cash:
            l = cash[-1]
            v = min(l["v"], amt)
            out.append({**l, "v": v})
            l["v"] -= v
            amt -= v
            if l["v"] <= _ZK_TINY:
                cash.pop()
        if amt > _ZK_TINY:
            st["deficit"] += amt
        return out

    def push_cash(lots):
        for l in lots:
            v = l["v"]
            if st["deficit"] > _ZK_TINY:
                c = min(st["deficit"], v)
                st["deficit"] -= c
                v -= c
            if v > _ZK_TINY:
                st["cash"].append({**l, "v": v})

    def unit_value(a):   # قيمة الوحدة اليوم
        if a["kind"] == "ذهب":
            return zakat_pure_grams(a, 1) * gp
        if a["kind"] == "فضة":
            return zakat_pure_grams(a, 1) * sp
        if a.get("price") is not None:
            return a["price"]
        return (_zk_sum(a["lots"]) + _zk_sum(a["basis"])) / a["qty"] if a["qty"] > _ZK_TINY else 0

    def old_money_back(d, value, label):   # رجع بعد سنة أو أكثر: وحده إن بلغ نصاباً، وإلا مع بقية المال
        if value <= _ZK_TINY:
            return []
        if nisab > 0 and value >= nisab - _ZK_EPS:
            standalone.append({"date": d, "value": value, "label": label})
            return [{"s": d, "v": value, "src": label}]
        return [{"s": d, "v": value, "imm": True, "src": label}]

    def pool_parts():
        gold = silver = 0.0
        other = max(0.0, _zk_sum(st["cash"]) - st["deficit"])
        for a in assets.values():
            if a["cls"]["mode"] != "pool" or a["qty"] <= _ZK_TINY:
                continue
            if a["kind"] == "ذهب":
                gold += zakat_pure_grams(a, a["qty"])
            elif a["kind"] == "فضة":
                silver += zakat_pure_grams(a, a["qty"])
            else:
                other += a["qty"] * unit_value(a)
        for l in loans.values():   # الدين المرجوّ الذي لي ما زال ملكي
            if l["dir"] == "lent" and l.get("hope") != "bad" and l["part"] > _ZK_TINY:
                other += _zk_sum(l["lots"])
        return {"gold": gold, "silver": silver, "other": other}

    def parts_of(p):
        return ((p["gold"] / GOLD_NISAB_G + p["other"] / nisab) if gp else 0) + p["silver"] / SILVER_NISAB_G

    for l in loans.values():
        l["tradeGood"] = l["dir"] == "lent" and l.get("zakatKind") == "trade" and l.get("hope") != "bad"

    def end_of_day(d):
        if parts_of(pool_parts()) < 1 - _ZK_EPS:
            st["broken"] = True
        elif st["broken"]:   # اكتمل النصاب بعد نقص: يبدأ حول الجميع من هذا اليوم
            groups = [st["cash"]] + [a["lots"] for a in assets.values() if a["cls"]["mode"] == "pool"] + \
                     [l["lots"] for l in loans.values() if l["dir"] == "lent" and l.get("hope") != "bad"]
            for lots in groups:
                for l in lots:
                    l["s"], l["imm"] = d, False
            st["broken"] = False

    for i, e in enumerate(evs):
        t = e["t"]
        if t == "cash+":
            if e.get("profit") and st["cash"]:   # ربح التجارة يتبع حول أصله (أقدم مال)
                v = e["amt"]
                if st["deficit"] > _ZK_TINY:
                    c = min(st["deficit"], v)
                    st["deficit"] -= c
                    v -= c
                st["cash"].sort(key=lambda l: l["s"] or "")
                st["cash"][0]["v"] += v
            else:
                push_cash([{"s": e.get("start") or e["date"], "v": e["amt"], "src": e.get("src") or "دخل"}])
        elif t == "cash-":
            pop_cash(e["amt"])
        elif t == "abuy":
            a = assets.get(e["a"])
            if a:
                lots = pop_cash(e["amt"]) if e.get("cash") else [{"s": e["date"], "v": e["amt"], "src": a["name"]}]
                a["qty"] += e["qty"]
                a["first"] = a["first"] or e["date"]
                if a["cls"]["mode"] == "pool":
                    a["lots"] += [{**l, "s": l["s"] or e["date"]} for l in _zk_scale(lots, e["amt"])]
                else:
                    a["basis"] += [{**l, "s": l["s"] or e["date"], "bought": e["date"]} for l in _zk_scale(lots, e["amt"])]
        elif t in ("asell", "aout"):
            a = assets.get(e["a"])
            if a and a["qty"] > _ZK_TINY:
                f = min(1, e["qty"] / a["qty"])
                a["qty"] = max(0.0, a["qty"] - e["qty"])
                if t == "aout":
                    _zk_take(a["lots"] if a["cls"]["mode"] == "pool" else a["basis"], f)
                else:
                    amt = e.get("amt") or 0
                    if a["cls"]["mode"] == "pool":
                        back = _zk_scale(_zk_take(a["lots"], f), amt)   # الربح يتبع حول أصله
                        if e.get("cash"):
                            push_cash(back)
                    else:
                        basis = _zk_take(a["basis"], f)
                        if e.get("cash"):
                            if a["cls"]["mode"] == "muhtakir":
                                bought = min((l["bought"] for l in basis), default=None) or a["first"] or e["date"]
                                if e["date"] >= add_hijri_years(bought, 1):
                                    push_cash(old_money_back(e["date"], amt, f"ثمن {a['name']}"))
                                else:
                                    push_cash(_zk_scale(basis, amt))
                            else:
                                push_cash([{"s": e["date"], "v": amt, "src": f"ثمن {a['name']}"}])
                a["lots"], a["basis"] = _zk_clean(a["lots"]), _zk_clean(a["basis"])
        elif t == "lend":
            l = loans.get(e["l"])
            if l:
                if e.get("src") == "cash":
                    lots = pop_cash(e["amt"])
                elif e.get("src") == "asset":
                    a = assets.get(e.get("a"))
                    if a and a["qty"] > _ZK_TINY:
                        f = min(1, e["qty"] / a["qty"])
                        a["qty"] -= e["qty"]
                        lots = _zk_take(a["lots"], f)
                        a["lots"] = _zk_clean(a["lots"])
                    else:
                        lots = []
                else:
                    lots = [{"s": e["date"], "v": e["amt"]}]
                l["lots"] += [{**x, "s": x["s"] or e["date"], "src": f"دين لي على {l['person']}"} for x in _zk_scale(lots, e["amt"])]
                l["part"] += 1
        elif t == "repaid":
            l = loans.get(e["l"])
            if l and l["part"] > _ZK_TINY:
                f = min(1, e["part"] / l["part"])
                l["part"] = max(0.0, l["part"] - e["part"])
                taken = _zk_take(l["lots"], f)
                l["lots"] = _zk_clean(l["lots"])
                if l["tradeGood"]:
                    back = _zk_scale(taken, e["amt"])
                else:   # قرض حسن أو دين متعثر: عن سنة واحدة عند القبض، أو يُكمل حول أصله
                    total = _zk_sum(taken) or e["amt"]
                    k = e["amt"] / total
                    young = [{**x, "v": x["v"] * k} for x in taken if e["date"] < add_hijri_years(x["s"], 1)]
                    back = young + old_money_back(e["date"], e["amt"] - _zk_sum(young), f"ما قبضته من {l['person']}")
                if e.get("dest") == "cash":
                    push_cash(back)
                elif e.get("dest") == "asset":
                    a = assets.get(e.get("a"))
                    if a:
                        a["qty"] += e["qty"]
                        a["lots"] += back
        if i == len(evs) - 1 or evs[i + 1]["date"] != e["date"]:
            end_of_day(e["date"])
    cash = _zk_clean(st["cash"])

    def first_anniv(l):   # أول تمام حول بعد آخر سجل
        k = 0 if l.get("imm") else 1
        a = add_hijri_years(l["s"], k)
        while C and a <= C:
            k += 1
            a = add_hijri_years(l["s"], k)
        return a

    rows, notes, groups = [], [], [{"key": "cash", "label": "النقود في الحسابات", "lots": cash, "comp": "other"}]
    for a in assets.values():
        if a["qty"] <= _ZK_TINY and not a["lots"]:
            continue
        value = a["qty"] * unit_value(a)
        if a["cls"]["mode"] == "pool":
            groups.append({"key": f"a{a['id']}", "label": a["name"], "asset": a,
                           "lots": [{**l, "s": l["s"] or a["first"] or D} for l in _zk_scale(a["lots"], value)],
                           "comp": "gold" if a["kind"] == "ذهب" else "silver" if a["kind"] == "فضة" else "other",
                           "grams": zakat_pure_grams(a, a["qty"]), "value": value})
            if a["cls"].get("mufti") and a["cls"]["reason"] not in notes:
                notes.append(a["cls"]["reason"])
    for l in loans.values():
        if l["dir"] != "lent" or l["remaining"] <= _ZK_TINY:
            continue
        if not l.get("zakatKind"):
            missing.append({"type": "loan", "id": l["id"], "field": "kind", "text": f"الدين الذي لك على {l['person']}: قرض حسن أم دين تجارة؟"})
        if not l.get("hope"):
            missing.append({"type": "loan", "id": l["id"], "field": "hope", "text": f"الدين الذي لك على {l['person']}: مرجوّ السداد أم متعثر؟"})
        if l["tradeGood"]:
            deferred = bool(l.get("due")) and l["due"] > D
            if deferred and l.get("zakatValue") is None:
                missing.append({"type": "loan", "id": l["id"], "field": "value", "text": f"قيمة الدين المؤجل على {l['person']} لو بيع اليوم"})
            value = (l["zakatValue"] if l.get("zakatValue") is not None else l["remaining"] * l["rateNow"]) if deferred \
                else l["remaining"] * l["rateNow"]
            groups.append({"key": f"l{l['id']}", "label": f"دين تجارة لي على {l['person']}{' (مؤجل، بقيمته الحالية)' if deferred else ''}",
                           "lots": [{**x, "s": x["s"] or l["date"]} for x in _zk_scale(l["lots"], value)], "comp": "other"})
    for a in assets.values():
        if a["qty"] <= _ZK_TINY:
            continue
        if zakat_needs_purpose(a["kind"]) and not a.get("purpose"):
            missing.append({"type": "asset", "id": a["id"], "field": "purpose", "text": f"ما الغرض من «{a['name']}»؟",
                            "options": ZAKAT_PURPOSES[a["kind"]]})
        if zakat_needs_purity(a["kind"]) and not a.get("purity") and a.get("purpose") != "wear_f":
            missing.append({"type": "asset", "id": a["id"], "field": "purity",
                            "text": f"عيار «{a['name']}»؟" if a["kind"] == "ذهب" else f"درجة نقاء «{a['name']}» (بالألف، مثل 925)؟"})
        if zakat_needs_acquired(a["kind"]) and not a.get("acquired"):
            missing.append({"type": "asset", "id": a["id"], "field": "acquired", "text": f"كيف تملكت «{a['name']}»؟",
                            "options": ZAKAT_ACQUIRED})
        if a["kind"] == "فضة" and a["cls"]["mode"] == "pool" and not sp and not any(m.get("metal") == "silver" for m in missing):
            missing.append({"type": "price", "metal": "silver", "text": "سعر غرام الفضة الخالصة اليوم"})

    P = {"gold": 0.0, "silver": 0.0, "other": 0.0}
    all_parts = dict(P)
    Pv = U = 0.0
    upcoming = []
    for g in groups:
        total = _zk_sum(g["lots"])
        by = {}
        for l in g["lots"]:
            an = first_anniv(l)
            due = an <= D
            covered = (not due) and bool(C) and l["s"] <= C
            key = "due" if due else f"wait|{an}|{1 if covered else 0}"
            b = by.setdefault(key, {"due": due, "anniv": an, "covered": covered, "v": 0.0, "srcs": []})
            b["v"] += l["v"]
            if l.get("src") and l["src"] not in b["srcs"]:
                b["srcs"].append(l["src"])
        for b in by.values():
            share = b["v"] / total if total > _ZK_TINY else 0
            comp = b["v"] if g["comp"] == "other" else g["grams"] * share
            all_parts[g["comp"]] += comp
            if b["due"]:
                P[g["comp"]] += comp
                Pv += b["v"]
            else:
                U += b["v"]
                upcoming.append({"date": b["anniv"], "value": b["v"], "label": g["label"]})
            if b["due"]:
                reason = f"{g['asset']['cls']['reason']}، وحال عليه الحول" if g.get("asset") else \
                    "نقود حال عليها الحول" if g["key"] == "cash" else "دين تجارة مرجوّ يُزكّى كل سنة"
            elif b["covered"]:
                reason = "زُكّي في سجل سابق، وحوله القادم"
            elif g["key"] == "cash" and b["srcs"]:
                reason = f"{'، '.join(b['srcs'][:2])}: لم يكتمل حوله، ويكتمل"
            else:
                reason = "لم يكتمل حوله، ويكتمل"
            label = g["label"] + (f" ({_js_round(share * 100)}%)" if g["comp"] != "other" and share < 1 - _ZK_EPS else "")
            rows.append({"label": label, "value": b["v"], "inc": b["due"], "reason": reason, "date": None if b["due"] else b["anniv"],
                         "grams": g["grams"] * share if g["comp"] != "other" else None,
                         "mufti": bool(g["asset"]["cls"].get("mufti")) if g.get("asset") else False})
    aged = add_hijri_years(D, -1)
    prop_offset, prop_rows = 0.0, []
    for a in assets.values():
        if a["cls"]["mode"] == "pool" or a["qty"] <= _ZK_TINY:
            continue
        value = a["qty"] * unit_value(a)
        rows.append({"label": a["name"], "value": value, "inc": False, "reason": a["cls"]["reason"]})
        if zakat_offsetable(a) and a["first"] and a["first"] <= aged and value > _ZK_TINY:
            prop_offset += value
            prop_rows.append([a["name"], value])
    op = inp.get("otherProperty")
    if op and op.get("value", 0) > 0 and op.get("aged"):
        prop_offset += op["value"]
        prop_rows.append(["ممتلكات أخرى كتبتها", op["value"]])
    recv_offset = 0.0
    for l in loans.values():
        if l["dir"] != "lent" or l["remaining"] <= _ZK_TINY or l["tradeGood"]:
            continue
        value, bad = l["remaining"] * l["rateNow"], l.get("hope") == "bad"
        rows.append({"label": f"{'دين تجارة' if l.get('zakatKind') == 'trade' else 'قرض حسن'} لي على {l['person']}", "value": value,
                     "inc": False, "reason": "دين متعثر: لا يُحسب، ويُزكّى بعد قبضه عن سنة واحدة" if bad
                     else "قرض حسن: لا زكاة فيه حتى يُقبض، ثم عن سنة واحدة"})
        if not bad and l.get("zakatKind"):
            recv_offset += value
    items = [x for x in standalone if x["date"] <= D and (not C or x["date"] > C)]
    for x in items:
        rows.append({"label": x["label"], "value": x["value"], "inc": True, "reason": "قُبض بعد سنة أو أكثر: يُزكّى عن سنة واحدة يوم قبضه",
                     "date": x["date"], "standalone": True})

    debt = sum(d["value"] for d in inp.get("debts") or [])
    steps, left = [], debt
    for label, avail in (("مال لم يحل حوله", U), ("ممتلكات غير زكوية مرّت عليها سنة", prop_offset),
                         ("ديون مرجوّة لك خارج الوعاء", recv_offset)):
        used = min(left, avail)
        if debt > _ZK_TINY:
            steps.append({"label": label, "avail": avail, "used": used})
        left -= used
    uncovered = max(0.0, left)
    base = max(0.0, Pv - uncovered)
    cut = min(uncovered, Pv)
    B = dict(P)
    for k, per in (("other", 1), ("silver", sp), ("gold", gp)):   # من النقود أولاً ثم الفضة ثم الذهب
        if cut <= _ZK_TINY or not per:
            continue
        v = min(cut, B[k] * per)
        B[k] -= v / per
        cut -= v
    parts = parts_of(B)
    reached = parts >= 1 - _ZK_EPS and base > _ZK_TINY
    pool_zakat = base * ZAKAT_RATE if reached else 0.0
    items_zakat = sum(x["value"] * ZAKAT_RATE for x in items)
    zakat = pool_zakat + items_zakat
    upcoming.sort(key=lambda u: u["date"])
    if missing:
        verdict = {"type": "missing"}
    elif zakat > _ZK_TINY:
        verdict = {"type": "due", "amount": zakat}
    elif parts_of(all_parts) < 1 - _ZK_EPS:
        verdict = {"type": "below", "value": Pv + U}
    elif Pv > _ZK_TINY and uncovered > _ZK_TINY:
        verdict = {"type": "debt", "value": base}
    elif upcoming:
        verdict = {"type": "wait", "date": upcoming[0]["date"]}
    else:
        verdict = {"type": "none"}
    return {"date": D, "goldPrice": gp, "silverPrice": sp, "nisab": nisab, "rate": ZAKAT_RATE, "verdict": verdict,
            "zakat": zakat, "poolZakat": pool_zakat, "itemsZakat": items_zakat, "base": base, "completed": Pv,
            "notCompleted": U, "parts": parts, "reached": reached, "debt": debt, "uncovered": uncovered, "steps": steps,
            "propRows": prop_rows, "rows": rows, "upcoming": upcoming, "items": items, "missing": missing, "notes": notes}

# ---------------------------------------------------------------- كتابة ملفات Excel (بدون مكتبات)
def _col_letter(n):
    s, n = "", n + 1
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def write_xlsx(path, sheets):
    """sheets: قائمة من (اسم الورقة، العناوين، الصفوف). الأوراق من اليمين لليسار."""
    def cell(ref, v, style=0):
        if v is None or v == "":
            return ""
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            st = 2 if isinstance(v, float) and style == 0 else style
            if isinstance(v, float):
                v = round(v, 2)
            return f'<c r="{ref}" s="{st}"><v>{v}</v></c>'
        return (f'<c r="{ref}" s="{style}" t="inlineStr"><is><t xml:space="preserve">'
                f'{xml_escape(str(v))}</t></is></c>')

    names, used = [], set()
    for name, _, _ in sheets:
        n = "".join(ch for ch in name if ch not in '[]:*?/\\')[:28] or "ورقة"
        base, i = n, 2
        while n in used:
            n = f"{base} {i}"
            i += 1
        used.add(n)
        names.append(n)

    ns = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    rel_ns = 'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml",
                   '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                   '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                   '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                   '<Default Extension="xml" ContentType="application/xml"/>'
                   '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
                   '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
                   + "".join(f'<Override PartName="/xl/worksheets/sheet{i + 1}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
                             for i in range(len(sheets)))
                   + '</Types>')
        z.writestr("_rels/.rels",
                   '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                   '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
                   '</Relationships>')
        z.writestr("xl/workbook.xml",
                   f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><workbook {ns} {rel_ns}><sheets>'
                   + "".join(f'<sheet name="{xml_escape(n)}" sheetId="{i + 1}" r:id="rId{i + 1}"/>'
                             for i, n in enumerate(names))
                   + '</sheets></workbook>')
        z.writestr("xl/_rels/workbook.xml.rels",
                   '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                   '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   + "".join(f'<Relationship Id="rId{i + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{i + 1}.xml"/>'
                             for i in range(len(sheets)))
                   + f'<Relationship Id="rId{len(sheets) + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
                   '</Relationships>')
        z.writestr("xl/styles.xml",
                   f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><styleSheet {ns}>'
                   '<numFmts count="1"><numFmt numFmtId="164" formatCode="#,##0.00"/></numFmts>'
                   '<fonts count="2"><font><sz val="11"/><name val="Calibri"/></font>'
                   '<font><b/><sz val="11"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font></fonts>'
                   '<fills count="3"><fill><patternFill patternType="none"/></fill>'
                   '<fill><patternFill patternType="gray125"/></fill>'
                   '<fill><patternFill patternType="solid"><fgColor rgb="FF2563EB"/><bgColor indexed="64"/></patternFill></fill></fills>'
                   '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
                   '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
                   '<cellXfs count="3"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
                   '<xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1"/>'
                   '<xf numFmtId="164" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/></cellXfs>'
                   '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>'
                   '</styleSheet>')
        for i, (_, header, rows) in enumerate(sheets):
            all_rows = [list(header)] + [list(r) for r in rows]
            ncols = max((len(r) for r in all_rows), default=1)
            widths = [10] * ncols
            for r in all_rows:
                for j, v in enumerate(r):
                    s = fmt(v) if isinstance(v, float) else str(v)
                    widths[j] = min(50, max(widths[j], len(s) * 1.2 + 3))
            cols = "".join(f'<col min="{j + 1}" max="{j + 1}" width="{w:.1f}" customWidth="1"/>'
                           for j, w in enumerate(widths))
            xml_rows = []
            for ri, r in enumerate(all_rows):
                cells = "".join(cell(f"{_col_letter(j)}{ri + 1}", v, 1 if ri == 0 else 0)
                                for j, v in enumerate(r))
                xml_rows.append(f'<row r="{ri + 1}">{cells}</row>')
            z.writestr(f"xl/worksheets/sheet{i + 1}.xml",
                       f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><worksheet {ns}>'
                       '<sheetViews><sheetView workbookViewId="0" rightToLeft="1"/></sheetViews>'
                       f'<cols>{cols}</cols><sheetData>{"".join(xml_rows)}</sheetData></worksheet>')


# ---------------------------------------------------------------- تقرير HTML قابل للطباعة / PDF
def build_html(data):
    esc = html.escape

    def val(v):
        return fmt(v) if isinstance(v, float) else esc(str(v))

    parts = []
    cards = "".join(f'<div class="card"><div class="n">{esc(n)}</div><div class="v">{esc(v)}</div></div>'
                    for n, v in data.get("cards", []))
    if cards:
        parts.append(f'<div class="cards">{cards}</div>')

    visuals = []
    items = [(l, v) for l, v in data.get("donut") or [] if v > 0]
    if items:
        total = sum(v for _, v in items)
        stops, legend, acc = [], [], 0
        for i, (l, v) in enumerate(items):
            col = color_for(l, i)
            a0 = acc / total * 100
            acc += v
            stops.append(f"{col} {a0:.3f}% {acc / total * 100:.3f}%")
            legend.append(f'<li><span style="background:{col}"></span>{esc(l)}'
                          f'<b>{v / total * 100:.1f}%</b></li>')
        visuals.append(f'<div class="box"><h3>{esc(data.get("donut_title", "حسب التصنيف"))}</h3>'
                       f'<div class="donutwrap"><div class="donut" style="background:conic-gradient({",".join(stops)})">'
                       f'<div class="hole">{fmt(total)}</div></div><ul class="legend">{"".join(legend)}</ul></div></div>')
    if data.get("bars"):
        title, bars = data["bars"]
        vmax = max([v for _, v in bars] or [0]) or 1
        rows = "".join(f'<div class="bar"><span class="bl">{esc(str(l))}</span><span class="bt">'
                       f'<i style="width:{v / vmax * 100:.1f}%"></i></span><span class="bv">{fmt(v)}</span></div>'
                       for l, v in bars)
        visuals.append(f'<div class="box"><h3>{esc(title)}</h3>{rows}</div>')
    if visuals:
        parts.append(f'<div class="visuals">{"".join(visuals)}</div>')

    for t in data.get("tables", []):
        head = "".join(f"<th>{esc(h)}</th>" for h in t["header"])
        body = []
        for i, r in enumerate(t["rows"]):
            cls = ' class="total"' if t.get("total_last") and i == len(t["rows"]) - 1 else ""
            body.append(f"<tr{cls}>" + "".join(f"<td>{val(v)}</td>" for v in r) + "</tr>")
        parts.append(f'<h2>{esc(t["title"])}</h2><table><thead><tr>{head}</tr></thead>'
                     f'<tbody>{"".join(body)}</tbody></table>')

    return f"""<!doctype html>
<html lang="ar" dir="rtl"><head><meta charset="utf-8">
<title>{esc(data.get("title", APP_TITLE))}</title>
<style>
  * {{ box-sizing: border-box; -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
  body {{ font-family: "Segoe UI", Tahoma, Arial, sans-serif; color: #1f2937; margin: 28px; background: #fff; }}
  header {{ border-bottom: 3px solid #2563eb; padding-bottom: 10px; margin-bottom: 18px; }}
  header h1 {{ margin: 0; font-size: 22px; }}
  header p {{ margin: 4px 0 0; color: #6b7280; font-size: 13px; }}
  .cards {{ display: flex; gap: 10px; flex-wrap: wrap; margin-bottom: 18px; }}
  .card {{ flex: 1 1 140px; border: 1px solid #e3e7ee; border-radius: 10px; padding: 10px 14px; }}
  .card .n {{ color: #6b7280; font-size: 12px; }} .card .v {{ font-size: 19px; font-weight: 700; margin-top: 2px; }}
  .visuals {{ display: flex; gap: 14px; flex-wrap: wrap; margin-bottom: 8px; }}
  .box {{ flex: 1 1 320px; border: 1px solid #e3e7ee; border-radius: 10px; padding: 12px 16px; break-inside: avoid; }}
  .box h3 {{ margin: 0 0 10px; font-size: 14px; }}
  .donutwrap {{ display: flex; align-items: center; gap: 18px; }}
  .donut {{ width: 150px; height: 150px; border-radius: 50%; position: relative; flex: none; }}
  .hole {{ position: absolute; inset: 32px; background: #fff; border-radius: 50%; display: flex;
          align-items: center; justify-content: center; font-weight: 700; font-size: 14px; }}
  .legend {{ list-style: none; padding: 0; margin: 0; font-size: 13px; flex: 1; }}
  .legend li {{ display: flex; align-items: center; gap: 6px; margin: 4px 0; }}
  .legend span {{ width: 10px; height: 10px; border-radius: 3px; display: inline-block; }}
  .legend b {{ margin-inline-start: auto; }}
  .bar {{ display: flex; align-items: center; gap: 8px; font-size: 12px; margin: 3px 0; }}
  .bl {{ width: 110px; color: #6b7280; }} .bv {{ width: 90px; text-align: left; }}
  .bt {{ flex: 1; background: #eef1f6; border-radius: 4px; height: 12px; overflow: hidden; }}
  .bt i {{ display: block; height: 100%; background: #3b82f6; border-radius: 4px; }}
  h2 {{ font-size: 15px; margin: 22px 0 8px; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
  th {{ background: #f1f4f9; color: #4b5563; text-align: right; padding: 7px 9px; }}
  td {{ padding: 6px 9px; border-bottom: 1px solid #eef1f6; }}
  tr.total td {{ font-weight: 700; background: #e8effd; color: #1d4ed8; }}
  thead {{ display: table-header-group; }} tr {{ break-inside: avoid; }}
  footer {{ margin-top: 24px; color: #9ca3af; font-size: 11px; }}
  @page {{ size: A4; margin: 14mm; }}
</style></head><body>
<header><h1>{esc(data.get("title", ""))}</h1><p>{esc(data.get("subtitle", ""))}</p></header>
{"".join(parts)}
<footer>{esc(APP_TITLE)} — أُنشئ في {datetime.now():%Y-%m-%d %H:%M}</footer>
<script>window.addEventListener("load", function () {{ setTimeout(function () {{ window.print(); }}, 400); }});</script>
</body></html>"""


# ---------------------------------------------------------------- المزامنة (الدمج الذكي بين الأجهزة)
# الجداول المتزامنة بترتيب الاعتماد، مع «بصمة» لحساب معرّف ثابت للسجلات القديمة
# (نفس الحساب في نسخة الهاتف، فيحصل السجل المشترك على المعرّف نفسه في الجهازين).
SYNC_TABLES = {
    "accounts": "name",
    "categories": "name",
    "subcategories": "category_id || '|' || name",
    "projects": "name",
    "assets": "name",
    "recurring": "kind || '|' || amount || '|' || day || '|' || start_month",
    "zakat_records": "date || '|' || due",
    "expenses": "date || '|' || amount || '|' || category_id",
    "income": "date || '|' || amount || '|' || source",
    "transfers": "date || '|' || amount || '|' || from_id || '|' || to_id",
    "asset_tx": "asset_id || '|' || date || '|' || type || '|' || qty || '|' || amount",
    "asset_prices": "asset_id || '|' || date || '|' || price",
    "loans": "direction || '|' || person || '|' || date || '|' || amount",
    "loan_payments": "loan_id || '|' || date || '|' || amount",
}
SYNC_FKS = {  # العمود: الجدول الأب
    "subcategories": {"category_id": "categories"},
    "recurring": {"category_id": "categories", "sub_id": "subcategories", "account_id": "accounts"},
    "expenses": {"category_id": "categories", "sub_id": "subcategories", "project_id": "projects",
                 "account_id": "accounts", "recurring_id": "recurring", "zakat_id": "zakat_records"},
    "income": {"account_id": "accounts", "recurring_id": "recurring"},
    "transfers": {"from_id": "accounts", "to_id": "accounts"},
    "asset_tx": {"asset_id": "assets", "account_id": "accounts"},
    "asset_prices": {"asset_id": "assets"},
    "loans": {"account_id": "accounts", "asset_id": "assets"},
    "loan_payments": {"loan_id": "loans", "account_id": "accounts", "asset_id": "assets"},
}
SYNC_REQUIRED = {("subcategories", "category_id"), ("expenses", "category_id"), ("transfers", "from_id"),
                 ("transfers", "to_id"), ("asset_tx", "asset_id"), ("asset_prices", "asset_id"),
                 ("loan_payments", "loan_id")}
SYNC_NATURAL = {"accounts": ["name"], "categories": ["name"], "subcategories": ["category_id", "name"],
                "projects": ["name"], "assets": ["name"]}
ZAKAT_COLUMNS = [
    ("accounts", "held_since", "TEXT"), ("assets", "zakat_purpose", "TEXT"), ("assets", "purity", "REAL"),
    ("assets", "acquired", "TEXT"), ("loans", "zakat_kind", "TEXT"), ("loans", "zakat_hope", "TEXT"),
    ("loans", "zakat_value", "REAL"), ("income", "zakat_kind", "TEXT NOT NULL DEFAULT 'new'"),
    ("expenses", "zakat_id", "INTEGER"),
]
SQL_NOW = "strftime('%Y-%m-%dT%H:%M:%fZ','now')"
LEGACY_TIME = "2000-01-01T00:00:00.000Z"


def utc_now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


# ---------------------------------------------------------------- قاعدة البيانات
SCHEMA = """
CREATE TABLE IF NOT EXISTS categories (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    name      TEXT NOT NULL UNIQUE,
    budget    REAL NOT NULL DEFAULT 0,
    necessary INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS subcategories (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    category_id INTEGER NOT NULL REFERENCES categories(id) ON DELETE CASCADE,
    name        TEXT NOT NULL,
    UNIQUE (category_id, name)
);
CREATE TABLE IF NOT EXISTS expenses (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    date         TEXT NOT NULL,
    amount       REAL NOT NULL,
    category_id  INTEGER NOT NULL REFERENCES categories(id),
    sub_id       INTEGER,
    necessary    INTEGER NOT NULL DEFAULT 1,
    note         TEXT DEFAULT '',
    recurring_id INTEGER,
    exceptional  INTEGER NOT NULL DEFAULT 0,
    project_id   INTEGER
);
CREATE TABLE IF NOT EXISTS income (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    date         TEXT NOT NULL,
    amount       REAL NOT NULL,
    source       TEXT NOT NULL DEFAULT '',
    note         TEXT DEFAULT '',
    recurring_id INTEGER
);
CREATE TABLE IF NOT EXISTS recurring (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    kind        TEXT NOT NULL,
    amount      REAL NOT NULL,
    category_id INTEGER,
    sub_id      INTEGER,
    necessary   INTEGER NOT NULL DEFAULT 1,
    source      TEXT DEFAULT '',
    note        TEXT DEFAULT '',
    day         INTEGER NOT NULL,
    start_month TEXT NOT NULL,
    last_month  TEXT,
    active      INTEGER NOT NULL DEFAULT 1,
    total_count INTEGER,
    done_count  INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS projects (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    name       TEXT NOT NULL UNIQUE,
    budget     REAL NOT NULL DEFAULT 0,
    start_date TEXT NOT NULL,
    closed     INTEGER NOT NULL DEFAULT 0,
    note       TEXT DEFAULT '',
    completed_date TEXT
);
CREATE TABLE IF NOT EXISTS accounts (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    name         TEXT NOT NULL UNIQUE,
    kind         TEXT NOT NULL DEFAULT 'cash',
    opening      REAL NOT NULL DEFAULT 0,
    opening_date TEXT NOT NULL,
    note         TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS transfers (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    date    TEXT NOT NULL,
    from_id INTEGER NOT NULL,
    to_id   INTEGER NOT NULL,
    amount  REAL NOT NULL,
    note    TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS assets (
    id   INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    kind TEXT NOT NULL DEFAULT '',
    unit TEXT NOT NULL DEFAULT '',
    note TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS asset_tx (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    asset_id   INTEGER NOT NULL,
    date       TEXT NOT NULL,
    type       TEXT NOT NULL,
    qty        REAL NOT NULL,
    amount     REAL NOT NULL,
    account_id INTEGER,
    note       TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS asset_prices (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    asset_id INTEGER NOT NULL,
    date     TEXT NOT NULL,
    price    REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS loans (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    direction  TEXT NOT NULL,
    person     TEXT NOT NULL,
    date       TEXT NOT NULL,
    amount     REAL NOT NULL,
    due_date   TEXT,
    account_id INTEGER,
    note       TEXT DEFAULT '',
    currency   TEXT NOT NULL DEFAULT '',
    rate       REAL NOT NULL DEFAULT 1,
    asset_id   INTEGER
);
CREATE TABLE IF NOT EXISTS loan_payments (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    loan_id    INTEGER NOT NULL,
    date       TEXT NOT NULL,
    amount     REAL NOT NULL,
    account_id INTEGER,
    note       TEXT DEFAULT '',
    rate       REAL NOT NULL DEFAULT 1,
    asset_id   INTEGER
);
CREATE TABLE IF NOT EXISTS zakat_records (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    date         TEXT NOT NULL,
    gold_price   REAL,
    silver_price REAL,
    nisab        REAL,
    base         REAL,
    due          REAL NOT NULL DEFAULT 0,
    details      TEXT DEFAULT '',
    note         TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS settings (
    key   TEXT PRIMARY KEY,
    value TEXT
);
"""


class Database:
    PERIOD_EXPR = {
        "يومي": "e.date",
        "أسبوعي": "date(e.date, '-' || ((CAST(strftime('%w', e.date) AS INTEGER) + 1) % 7) || ' days')",
        "شهري": "substr(e.date,1,7)",
        "سنوي": "substr(e.date,1,4)",
    }

    def __init__(self, path=DB_PATH):
        self.path = os.path.abspath(path)
        self.conn = sqlite3.connect(self.path)
        self.migrate()

    # ------------------------------------------------ الإنشاء والترقية من النسخ السابقة
    def migrate(self):
        c = self.conn
        c.execute("PRAGMA foreign_keys = ON")
        had_subs = c.execute("SELECT 1 FROM sqlite_master WHERE name='subcategories'").fetchone()
        c.executescript(SCHEMA)
        if not had_subs:  # ترقية من نسخة قديمة: إضافة الأصناف الافتراضية للتصنيفات الموجودة
            for name, _, subs in DEFAULT_CATEGORIES:
                r = c.execute("SELECT id FROM categories WHERE name=?", (name,)).fetchone()
                if r:
                    c.executemany("INSERT OR IGNORE INTO subcategories(category_id, name) VALUES (?,?)",
                                  [(r[0], sub) for sub in subs])

        def cols(t):
            return {r[1] for r in c.execute(f"PRAGMA table_info({t})")}

        cc = cols("categories")
        if "budget" not in cc:
            c.execute("ALTER TABLE categories ADD COLUMN budget REAL NOT NULL DEFAULT 0")
        if "necessary" not in cc:
            c.execute("ALTER TABLE categories ADD COLUMN necessary INTEGER NOT NULL DEFAULT 1")
            for name, nec, _ in DEFAULT_CATEGORIES:
                c.execute("UPDATE categories SET necessary=? WHERE name=?", (nec, name))
        ec = cols("expenses")
        if "sub_id" not in ec:
            c.execute("ALTER TABLE expenses ADD COLUMN sub_id INTEGER")
        if "necessary" not in ec:
            c.execute("ALTER TABLE expenses ADD COLUMN necessary INTEGER NOT NULL DEFAULT 1")
            c.execute("UPDATE expenses SET necessary = (SELECT necessary FROM categories k "
                      "WHERE k.id = expenses.category_id)")
        if "recurring_id" not in ec:
            c.execute("ALTER TABLE expenses ADD COLUMN recurring_id INTEGER")
        if "exceptional" not in ec:
            c.execute("ALTER TABLE expenses ADD COLUMN exceptional INTEGER NOT NULL DEFAULT 0")
        if "project_id" not in ec:
            c.execute("ALTER TABLE expenses ADD COLUMN project_id INTEGER")
        if "completed_date" not in cols("projects"):
            c.execute("ALTER TABLE projects ADD COLUMN completed_date TEXT")
        rc = cols("recurring")
        if "total_count" not in rc:
            c.execute("ALTER TABLE recurring ADD COLUMN total_count INTEGER")
        if "done_count" not in rc:
            c.execute("ALTER TABLE recurring ADD COLUMN done_count INTEGER NOT NULL DEFAULT 0")
            c.execute("UPDATE recurring SET done_count = "
                      "(SELECT COUNT(*) FROM expenses x WHERE x.recurring_id = recurring.id) + "
                      "(SELECT COUNT(*) FROM income i WHERE i.recurring_id = recurring.id)")
        for t in ("expenses", "income", "recurring"):
            if "account_id" not in cols(t):
                c.execute(f"ALTER TABLE {t} ADD COLUMN account_id INTEGER")
        # الديون بعملة أجنبية: المبلغ بعملة الدين، وسعر الصرف، ومدخرات العملة إن خرج منها المبلغ
        lc = cols("loans")
        if "currency" not in lc:
            c.execute("ALTER TABLE loans ADD COLUMN currency TEXT NOT NULL DEFAULT ''")
        if "rate" not in lc:
            c.execute("ALTER TABLE loans ADD COLUMN rate REAL NOT NULL DEFAULT 1")
        if "asset_id" not in lc:
            c.execute("ALTER TABLE loans ADD COLUMN asset_id INTEGER")
        pc = cols("loan_payments")
        if "rate" not in pc:
            c.execute("ALTER TABLE loan_payments ADD COLUMN rate REAL NOT NULL DEFAULT 1")
        if "asset_id" not in pc:
            c.execute("ALTER TABLE loan_payments ADD COLUMN asset_id INTEGER")
        # حاسبة الزكاة (مطابقة لنسخة الهاتف): أعمدة جديدة بقيم افتراضية آمنة
        for t, col, d in ZAKAT_COLUMNS:
            if col not in cols(t):
                c.execute(f"ALTER TABLE {t} ADD COLUMN {col} {d}")
        c.executescript("""
            CREATE INDEX IF NOT EXISTS idx_exp_date ON expenses(date);
            CREATE INDEX IF NOT EXISTS idx_inc_date ON income(date);""")
        if not c.execute("SELECT 1 FROM categories LIMIT 1").fetchone():
            self.seed()
        self.ensure_default_account()
        self.setup_sync()
        c.commit()

    def setup_sync(self):
        """معرّف فريد ووقت تعديل لكل سجل، وسجل للمحذوفات — كله عبر محفّزات (Triggers) داخل القاعدة."""
        c = self.conn
        c.executescript("""
            CREATE TABLE IF NOT EXISTS deleted (uid TEXT PRIMARY KEY, tbl TEXT NOT NULL, deleted_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS sync_flag (v INTEGER NOT NULL);""")
        if not c.execute("SELECT 1 FROM sync_flag").fetchone():
            c.execute("INSERT INTO sync_flag(v) VALUES (0)")
        c.execute("UPDATE sync_flag SET v=1")
        for t, sig in SYNC_TABLES.items():
            cols = {r[1] for r in c.execute(f"PRAGMA table_info({t})")}
            if "uid" not in cols:
                c.execute(f"ALTER TABLE {t} ADD COLUMN uid TEXT")
            if "updated_at" not in cols:
                c.execute(f"ALTER TABLE {t} ADD COLUMN updated_at TEXT")
            c.execute(f"UPDATE {t} SET uid = 'L:{t}:' || id || ':' || hex(ifnull({sig}, '')) WHERE uid IS NULL")
            c.execute(f"UPDATE {t} SET updated_at = ? WHERE updated_at IS NULL", (LEGACY_TIME,))
            c.executescript(f"""
                CREATE UNIQUE INDEX IF NOT EXISTS idx_{t}_uid ON {t}(uid);
                CREATE TRIGGER IF NOT EXISTS sync_{t}_ins AFTER INSERT ON {t} WHEN NEW.uid IS NULL BEGIN
                  UPDATE {t} SET uid = lower(hex(randomblob(16))), updated_at = {SQL_NOW} WHERE rowid = NEW.rowid;
                END;
                CREATE TRIGGER IF NOT EXISTS sync_{t}_upd AFTER UPDATE ON {t}
                  WHEN (SELECT v FROM sync_flag) = 0 AND NEW.updated_at IS OLD.updated_at BEGIN
                  UPDATE {t} SET updated_at = {SQL_NOW} WHERE rowid = NEW.rowid;
                END;
                CREATE TRIGGER IF NOT EXISTS sync_{t}_del AFTER DELETE ON {t}
                  WHEN (SELECT v FROM sync_flag) = 0 AND OLD.uid IS NOT NULL BEGIN
                  INSERT OR REPLACE INTO deleted(uid, tbl, deleted_at) VALUES (OLD.uid, '{t}', {SQL_NOW});
                END;""")
        c.execute("UPDATE sync_flag SET v=0")

    def merge_from(self, path):
        """دمج نسخة من جهاز آخر: يضيف الجديد، ويعتمد الأحدث تعديلاً، ويطبّق المحذوفات. لا يحذف شيئاً آخر."""
        disk = sqlite3.connect(path)
        try:
            names = {r[0] for r in disk.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if not {"expenses", "categories"} <= names:
                raise ValueError("الملف ليس نسخة احتياطية صالحة لهذا التطبيق.")
            other = Database.__new__(Database)
            other.path, other.conn = path, sqlite3.connect(":memory:")
            disk.backup(other.conn)
        finally:
            disk.close()
        other.migrate()   # نفس البنية والمعرّفات الثابتة للسجلات القديمة
        R, L = other.conn, self.conn
        stats = {t: [0, 0, 0] for t in SYNC_TABLES}   # أُضيف، حُدّث، حُذف
        cols = lambda conn, t: [r[1] for r in conn.execute(f"PRAGMA table_info({t})")]
        L.execute("UPDATE sync_flag SET v=1")
        try:
            dels = {uid: (tbl, at) for uid, tbl, at in L.execute("SELECT uid, tbl, deleted_at FROM deleted")}
            for uid, tbl, at in R.execute("SELECT uid, tbl, deleted_at FROM deleted"):
                if tbl in SYNC_TABLES and (uid not in dels or at > dels[uid][1]):
                    dels[uid] = (tbl, at)
                    L.execute("INSERT OR REPLACE INTO deleted(uid, tbl, deleted_at) VALUES (?,?,?)", (uid, tbl, at))
            idmap = {}
            for t in SYNC_TABLES:
                lcols = cols(L, t)
                common = [c for c in cols(R, t) if c in lcols and c != "id"]
                idmap[t] = {}
                for row in R.execute(f"SELECT id, {', '.join(common)} FROM {t}").fetchall():
                    rid, v = row[0], dict(zip(common, row[1:]))
                    uid, upd = v["uid"], v["updated_at"] or ""
                    if uid in dels and dels[uid][1] >= upd:
                        continue
                    skip = False
                    for col, parent in SYNC_FKS.get(t, {}).items():
                        if v.get(col) is not None:
                            mapped = idmap[parent].get(v[col])
                            if mapped is None and (t, col) in SYNC_REQUIRED:
                                skip = True
                                break
                            v[col] = mapped
                    if skip:
                        continue
                    loc = L.execute(f"SELECT id, updated_at FROM {t} WHERE uid=?", (uid,)).fetchone()
                    if not loc and t in SYNC_NATURAL:
                        keys = SYNC_NATURAL[t]
                        loc = L.execute(f"SELECT id, updated_at FROM {t} WHERE " + " AND ".join(f"{k} IS ?" for k in keys),
                                        [v[k] for k in keys]).fetchone()
                    if loc:
                        idmap[t][rid] = loc[0]
                        if upd > (loc[1] or ""):
                            sets = [c for c in common if c != "uid"]
                            try:
                                L.execute(f"UPDATE {t} SET {', '.join(c + '=?' for c in sets)} WHERE id=?",
                                          [v[c] for c in sets] + [loc[0]])
                                stats[t][1] += 1
                            except sqlite3.IntegrityError:
                                pass
                        if t == "recurring":   # لا تُسجَّل الأشهر نفسها مرتين: نأخذ الأبعد في الجهازين
                            L.execute("UPDATE recurring SET last_month = max(ifnull(last_month,''), ?), "
                                      "done_count = max(done_count, ?) WHERE id=?",
                                      (v.get("last_month") or "", v.get("done_count") or 0, loc[0]))
                            L.execute("UPDATE recurring SET last_month = NULL WHERE id=? AND last_month = ''", (loc[0],))
                    else:
                        try:
                            cur = L.execute(f"INSERT INTO {t}({', '.join(common)}) VALUES ({', '.join('?' * len(common))})",
                                            [v[c] for c in common])
                            idmap[t][rid] = cur.lastrowid
                            stats[t][0] += 1
                        except sqlite3.IntegrityError:
                            pass
            for uid, (tbl, at) in dels.items():
                row = L.execute(f"SELECT id, updated_at FROM {tbl} WHERE uid=?", (uid,)).fetchone()
                if row and (row[1] or "") <= at:
                    try:
                        L.execute(f"DELETE FROM {tbl} WHERE id=?", (row[0],))
                        stats[tbl][2] += 1
                    except sqlite3.IntegrityError:
                        pass
            for key in ("currency", "budget"):   # الإعدادات الفارغة فقط تُكمَّل من الجهاز الآخر
                if not self.get_setting(key):
                    r = R.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
                    if r and r[0]:
                        L.execute("INSERT OR REPLACE INTO settings(key, value) VALUES (?,?)", (key, r[0]))
        except Exception:
            L.rollback()
            raise
        finally:
            L.execute("UPDATE sync_flag SET v=0")
            L.commit()
            R.close()
        return stats

    def ensure_default_account(self):
        """حساب «النقد» الافتراضي، وربط العمليات القديمة به."""
        c = self.conn
        if not c.execute("SELECT 1 FROM accounts LIMIT 1").fetchone():
            first = c.execute("SELECT MIN(d) FROM (SELECT MIN(date) d FROM expenses UNION ALL "
                              "SELECT MIN(date) FROM income)").fetchone()[0] or date.today().isoformat()
            c.execute("INSERT INTO accounts(name, kind, opening, opening_date) VALUES (?,?,?,?)",
                      ("النقد", "cash", 0, first))
        aid = self.default_account()
        for t in ("expenses", "income", "recurring"):
            c.execute(f"UPDATE {t} SET account_id=? WHERE account_id IS NULL", (aid,))

    def seed(self):
        for name, nec, subs in DEFAULT_CATEGORIES:
            cur = self.conn.execute("INSERT INTO categories(name, necessary) VALUES (?,?)", (name, nec))
            self.conn.executemany("INSERT INTO subcategories(category_id, name) VALUES (?,?)",
                                  [(cur.lastrowid, s) for s in subs])

    # ------------------------------------------------ الإعدادات وكلمة المرور
    def get_setting(self, key, default=""):
        r = self.conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return r[0] if r and r[0] is not None else default

    def set_setting(self, key, value):
        self.conn.execute("INSERT OR REPLACE INTO settings(key, value) VALUES (?,?)", (key, str(value)))
        self.conn.commit()

    def get_budget(self):
        try:
            return max(0.0, float(self.get_setting("budget", "0") or 0))
        except ValueError:
            return 0.0

    @staticmethod
    def _hash(pw, salt):
        return hashlib.pbkdf2_hmac("sha256", pw.encode("utf-8"), bytes.fromhex(salt), 200_000).hex()

    def has_password(self):
        return bool(self.get_setting("pw_hash"))

    def set_password(self, pw, hint=""):
        salt = secrets.token_hex(16)
        self.set_setting("pw_salt", salt)
        self.set_setting("pw_hash", self._hash(pw, salt))
        self.set_setting("pw_hint", hint)

    def check_password(self, pw):
        salt, h = self.get_setting("pw_salt"), self.get_setting("pw_hash")
        return bool(h) and secrets.compare_digest(self._hash(pw, salt), h)

    def clear_password(self):
        self.conn.execute("DELETE FROM settings WHERE key IN ('pw_salt','pw_hash','pw_hint')")
        self.conn.commit()

    # ------------------------------------------------ النسخ الاحتياطي والتصفير
    def backup_to(self, path):
        dst = sqlite3.connect(path)
        with dst:
            self.conn.backup(dst)
        dst.close()

    def default_backup_folder(self):
        return os.path.join(os.path.dirname(self.path), "expenses_backups")

    def auto_backup(self):
        folder = self.default_backup_folder()
        os.makedirs(folder, exist_ok=True)
        base = os.path.join(folder, f"backup_{datetime.now():%Y-%m-%d_%H-%M-%S}")
        path, n = base + ".db", 1
        while os.path.exists(path):
            n += 1
            path = f"{base}_{n}.db"
        self.backup_to(path)
        return path

    DAILY_KEEP = 7

    def daily_backup(self, today=None):
        """نسخة تلقائية مرة في اليوم (تُستدعى عند إغلاق البرنامج)، ويُحتفظ بآخر 7 نسخ يومية.
        تُحفظ في المجلد الذي اختاره المستخدم (OneDrive أو فلاشة...)، فإن تعذّر ففي المجلد الافتراضي.
        تعيد (المسار، رسالة الخطأ) أو None إذا لم يحن وقتها أو كانت معطّلة."""
        today = (today or date.today()).isoformat()
        if self.get_setting("auto_backup", "1") != "1" or self.get_setting("last_auto_backup") == today:
            return None
        chosen = self.get_setting("backup_folder", "")
        error = ""
        for folder in ([chosen] if chosen else []) + [self.default_backup_folder()]:
            try:
                os.makedirs(folder, exist_ok=True)
                path = os.path.join(folder, f"daily_{today}.db")
                self.backup_to(path + ".part")
                os.replace(path + ".part", path)
            except (OSError, sqlite3.Error) as e:
                error = error or f"{folder}: {e}"
                try:
                    os.remove(os.path.join(folder, f"daily_{today}.db.part"))
                except OSError:
                    pass
                continue
            old = sorted(f for f in os.listdir(folder) if re.fullmatch(r"daily_\d{4}-\d{2}-\d{2}\.db", f))
            for f in old[:-self.DAILY_KEEP]:
                try:
                    os.remove(os.path.join(folder, f))
                except OSError:
                    pass
            self.set_setting("last_auto_backup", today)
            self.set_setting("last_backup", today)
            self.set_setting("auto_backup_error", error if folder != chosen else "")
            return path, error
        self.set_setting("auto_backup_error", error)
        return None, error

    def restore_from(self, path):
        src = sqlite3.connect(path)
        try:
            names = {r[0] for r in src.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if not {"expenses", "categories"} <= names:
                raise ValueError("الملف ليس نسخة احتياطية صالحة لهذا التطبيق.")
            src.backup(self.conn)
        finally:
            src.close()
        self.migrate()

    def counts(self):
        q = lambda sql: self.conn.execute(sql).fetchone()
        e = q("SELECT COUNT(*), COALESCE(SUM(amount),0) FROM expenses")
        i = q("SELECT COUNT(*), COALESCE(SUM(amount),0) FROM income")
        return dict(expenses=e[0], expenses_sum=e[1], income=i[0], income_sum=i[1],
                    categories=q("SELECT COUNT(*) FROM categories")[0],
                    subs=q("SELECT COUNT(*) FROM subcategories")[0],
                    recurring=q("SELECT COUNT(*) FROM recurring")[0],
                    projects=q("SELECT COUNT(*) FROM projects")[0],
                    accounts=q("SELECT COUNT(*) FROM accounts")[0],
                    assets=q("SELECT COUNT(*) FROM assets")[0],
                    loans=q("SELECT COUNT(*) FROM loans")[0])

    def clear_transactions(self):
        self.conn.executescript("""
            DELETE FROM expenses; DELETE FROM income; DELETE FROM transfers; DELETE FROM asset_tx;
            DELETE FROM asset_prices; DELETE FROM loans; DELETE FROM loan_payments;
            DELETE FROM sqlite_sequence WHERE name IN ('expenses','income','transfers','asset_tx',
                'asset_prices','loans','loan_payments');""")
        self.conn.commit()

    def factory_reset(self):
        self.conn.executescript("""
            DELETE FROM expenses; DELETE FROM income; DELETE FROM recurring; DELETE FROM projects;
            DELETE FROM subcategories; DELETE FROM categories; DELETE FROM settings;
            DELETE FROM transfers; DELETE FROM asset_tx; DELETE FROM asset_prices; DELETE FROM assets;
            DELETE FROM loans; DELETE FROM loan_payments; DELETE FROM accounts;
            DELETE FROM sqlite_sequence;""")
        self.seed()
        self.ensure_default_account()
        self.conn.commit()

    # ------------------------------------------------ التصنيفات والأصناف
    def categories(self):
        return self.conn.execute(
            "SELECT id, name, budget, necessary FROM categories ORDER BY name").fetchall()

    def add_category(self, name, budget=0, necessary=1):
        self.conn.execute("INSERT INTO categories(name, budget, necessary) VALUES (?,?,?)",
                          (name, budget, necessary))
        self.conn.commit()

    def update_category(self, cid, name, budget, necessary):
        self.conn.execute("UPDATE categories SET name=?, budget=?, necessary=? WHERE id=?",
                          (name, budget, necessary, cid))
        self.conn.commit()

    def category_usage(self, cid):
        return (self.conn.execute("SELECT COUNT(*) FROM expenses WHERE category_id=?", (cid,)).fetchone()[0]
                + self.conn.execute("SELECT COUNT(*) FROM recurring WHERE category_id=?", (cid,)).fetchone()[0])

    def delete_category(self, cid):
        self.conn.execute("DELETE FROM subcategories WHERE category_id=?", (cid,))
        self.conn.execute("DELETE FROM categories WHERE id=?", (cid,))
        self.conn.commit()

    def subcategories(self):
        return self.conn.execute(
            "SELECT id, category_id, name FROM subcategories ORDER BY name").fetchall()

    def add_sub(self, cid, name):
        self.conn.execute("INSERT INTO subcategories(category_id, name) VALUES (?,?)", (cid, name))
        self.conn.commit()

    def rename_sub(self, sid, name):
        self.conn.execute("UPDATE subcategories SET name=? WHERE id=?", (name, sid))
        self.conn.commit()

    def sub_usage(self, sid):
        return self.conn.execute("SELECT COUNT(*) FROM expenses WHERE sub_id=?", (sid,)).fetchone()[0]

    def delete_sub(self, sid):
        self.conn.execute("UPDATE expenses SET sub_id=NULL WHERE sub_id=?", (sid,))
        self.conn.execute("UPDATE recurring SET sub_id=NULL WHERE sub_id=?", (sid,))
        self.conn.execute("DELETE FROM subcategories WHERE id=?", (sid,))
        self.conn.commit()

    def category_spent(self, start, end):
        return dict(self.conn.execute(
            "SELECT category_id, SUM(amount) FROM expenses WHERE date BETWEEN ? AND ? "
            "AND exceptional = 0 GROUP BY category_id", (start, end)).fetchall())

    def sub_counts(self):
        return dict(self.conn.execute(
            "SELECT sub_id, COUNT(*) FROM expenses WHERE sub_id IS NOT NULL GROUP BY sub_id").fetchall())

    def category_counts(self):
        return dict(self.conn.execute(
            "SELECT category_id, COUNT(*) FROM expenses GROUP BY category_id").fetchall())

    # ------------------------------------------------ المصروفات
    @staticmethod
    def _filters(start=None, end=None, cid=None, nec=None, exc=None, project=None):
        sql, args = "", []
        if exc is not None:
            sql += " AND e.exceptional = ?"
            args.append(exc)
        if project:
            sql += " AND e.project_id = ?"
            args.append(project)
        if start:
            sql += " AND e.date >= ?"
            args.append(start)
        if end:
            sql += " AND e.date <= ?"
            args.append(end)
        if cid:
            sql += " AND e.category_id = ?"
            args.append(cid)
        if nec is not None:
            sql += " AND e.necessary = ?"
            args.append(nec)
        return sql, args

    def add_expense(self, d, amount, cid, sid, nec, note, rid=None, exc=0, pid=None, acc=None):
        self.conn.execute(
            "INSERT INTO expenses(date, amount, category_id, sub_id, necessary, note, recurring_id, "
            "exceptional, project_id, account_id) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (d, amount, cid, sid, nec, note, rid, 1 if pid else exc, pid, acc or self.default_account()))
        self.conn.commit()

    def update_expense(self, eid, d, amount, cid, sid, nec, note, exc=0, pid=None, acc=None):
        self.conn.execute(
            "UPDATE expenses SET date=?, amount=?, category_id=?, sub_id=?, necessary=?, note=?, "
            "exceptional=?, project_id=?, account_id=? WHERE id=?",
            (d, amount, cid, sid, nec, note, 1 if pid else exc, pid, acc or self.default_account(), eid))
        self.conn.commit()

    def delete_expense(self, eid):
        self.conn.execute("DELETE FROM expenses WHERE id=?", (eid,))
        self.conn.commit()

    def expenses(self, start=None, end=None, cid=None, nec=None, text=None, exc=None, project=None):
        """الأعمدة: 0 id، 1 التاريخ، 2 المبلغ، 3 التصنيف، 4 الصنف، 5 ضروري، 6 ملاحظة، 7 cid، 8 sid،
        9 المتكررة، 10 استثنائي، 11 project_id، 12 اسم المشروع، 13 account_id، 14 اسم الحساب"""
        f, args = self._filters(start, end, cid, nec, exc, project)
        if text:
            f += " AND (e.note LIKE ? OR s.name LIKE ? OR c.name LIKE ? OR p.name LIKE ?)"
            args += [f"%{text}%"] * 4
        return self.conn.execute(
            "SELECT e.id, e.date, e.amount, c.name, COALESCE(s.name, ''), e.necessary, e.note, "
            "e.category_id, e.sub_id, e.recurring_id, e.exceptional, e.project_id, COALESCE(p.name, ''), "
            "e.account_id, COALESCE(a.name, '') "
            "FROM expenses e JOIN categories c ON c.id = e.category_id "
            "LEFT JOIN subcategories s ON s.id = e.sub_id LEFT JOIN projects p ON p.id = e.project_id "
            "LEFT JOIN accounts a ON a.id = e.account_id "
            f"WHERE 1=1 {f} ORDER BY e.date DESC, e.id DESC", args).fetchall()

    def sum_expenses(self, start=None, end=None, cid=None, nec=None, exc=None, project=None):
        f, args = self._filters(start, end, cid, nec, exc, project)
        return self.conn.execute(f"SELECT COALESCE(SUM(e.amount),0) FROM expenses e WHERE 1=1 {f}",
                                 args).fetchone()[0]

    # ------------------------------------------------ الدخل
    def add_income(self, d, amount, source, note, rid=None, acc=None):
        cur = self.conn.execute("INSERT INTO income(date, amount, source, note, recurring_id, account_id) "
                                "VALUES (?,?,?,?,?,?)", (d, amount, source, note, rid, acc or self.default_account()))
        self.conn.commit()
        return cur.lastrowid

    def update_income(self, iid, d, amount, source, note, acc=None):
        self.conn.execute("UPDATE income SET date=?, amount=?, source=?, note=?, account_id=? WHERE id=?",
                          (d, amount, source, note, acc or self.default_account(), iid))
        self.conn.commit()

    def delete_income(self, iid):
        self.conn.execute("DELETE FROM income WHERE id=?", (iid,))
        self.conn.commit()

    def income(self, start=None, end=None, text=None):
        sql, args = ("SELECT i.id, i.date, i.amount, i.source, i.note, i.recurring_id, i.account_id, "
                     "COALESCE(a.name, '') FROM income i LEFT JOIN accounts a ON a.id = i.account_id "
                     "WHERE 1=1"), []
        if start:
            sql += " AND i.date >= ?"
            args.append(start)
        if end:
            sql += " AND i.date <= ?"
            args.append(end)
        if text:
            sql += " AND (i.note LIKE ? OR i.source LIKE ?)"
            args += [f"%{text}%"] * 2
        return self.conn.execute(sql + " ORDER BY i.date DESC, i.id DESC", args).fetchall()

    def sum_income(self, start=None, end=None):
        sql, args = "SELECT COALESCE(SUM(amount),0) FROM income WHERE 1=1", []
        if start:
            sql += " AND date >= ?"
            args.append(start)
        if end:
            sql += " AND date <= ?"
            args.append(end)
        return self.conn.execute(sql, args).fetchone()[0]

    def income_sources(self):
        return [r[0] for r in self.conn.execute(
            "SELECT source FROM (SELECT source FROM income UNION ALL SELECT source FROM recurring "
            "WHERE kind='income') WHERE source <> '' GROUP BY source ORDER BY COUNT(*) DESC")]

    # ------------------------------------------------ التقارير
    def years(self):
        ys = [r[0] for r in self.conn.execute(
            "SELECT DISTINCT substr(date,1,4) FROM (SELECT date FROM expenses UNION "
            "SELECT date FROM income) ORDER BY 1 DESC")]
        cur = str(date.today().year)
        if cur not in ys:
            ys.insert(0, cur)
        return ys

    def monthly(self, year):
        cat = {(m, c): s for m, c, s in self.conn.execute(
            "SELECT CAST(substr(e.date,6,2) AS INTEGER), c.name, SUM(e.amount) FROM expenses e "
            "JOIN categories c ON c.id = e.category_id WHERE substr(e.date,1,4)=? GROUP BY 1, 2",
            (year,))}
        nec = {(m, n): s for m, n, s in self.conn.execute(
            "SELECT CAST(substr(date,6,2) AS INTEGER), necessary, SUM(amount) FROM expenses "
            "WHERE substr(date,1,4)=? GROUP BY 1, 2", (year,))}
        inc = dict(self.conn.execute(
            "SELECT CAST(substr(date,6,2) AS INTEGER), SUM(amount) FROM income "
            "WHERE substr(date,1,4)=? GROUP BY 1", (year,)).fetchall())
        exc = dict(self.conn.execute(
            "SELECT CAST(substr(date,6,2) AS INTEGER), SUM(amount) FROM expenses "
            "WHERE substr(date,1,4)=? AND exceptional=1 GROUP BY 1", (year,)).fetchall())
        inv = dict(self.conn.execute(
            "SELECT CAST(substr(date,6,2) AS INTEGER), SUM(CASE WHEN type='buy' THEN amount ELSE -amount END) "
            "FROM asset_tx WHERE substr(date,1,4)=? GROUP BY 1", (year,)).fetchall())
        return cat, nec, inc, exc, inv

    def report_by_period(self, period, start, end, cid=None, nec=None, exc=None):
        f, args = self._filters(start, end, cid, nec, exc)
        return self.conn.execute(
            f"SELECT {self.PERIOD_EXPR[period]} AS p, COUNT(*), SUM(e.amount), "
            "SUM(CASE WHEN e.necessary=1 THEN e.amount ELSE 0 END), "
            "SUM(CASE WHEN e.necessary=0 THEN e.amount ELSE 0 END), MAX(e.amount) "
            f"FROM expenses e WHERE 1=1 {f} GROUP BY p ORDER BY p", args).fetchall()

    def report_by_category(self, start=None, end=None, cid=None, nec=None, exc=None, project=None):
        """يرجع [(التصنيف، العدد، المجموع، [(الصنف، العدد، المجموع)])] مرتبة تنازلياً."""
        f, args = self._filters(start, end, cid, nec, exc, project)
        rows = self.conn.execute(
            "SELECT c.name, COALESCE(s.name, ''), COUNT(*), SUM(e.amount) FROM expenses e "
            "JOIN categories c ON c.id = e.category_id LEFT JOIN subcategories s ON s.id = e.sub_id "
            f"WHERE 1=1 {f} GROUP BY c.name, s.name", args).fetchall()
        agg = {}
        for cat, sub, n, total in rows:
            a = agg.setdefault(cat, [0, 0.0, []])
            a[0] += n
            a[1] += total
            a[2].append((sub, n, total))
        out = [(cat, n, total, sorted(subs, key=lambda x: -x[2]))
               for cat, (n, total, subs) in agg.items()]
        return sorted(out, key=lambda x: -x[2])

    def date_bounds(self):
        return self.conn.execute(
            "SELECT MIN(date), MAX(date) FROM (SELECT date FROM expenses UNION ALL "
            "SELECT date FROM income)").fetchone()

    # ------------------------------------------------ المشاريع
    def projects(self):
        """0 id، 1 الاسم، 2 الميزانية، 3 البداية، 4 مكتمل، 5 ملاحظة، 6 المصروف، 7 عدد الدفعات، 8 آخر دفعة،
        9 تاريخ الاكتمال"""
        return self.conn.execute(
            "SELECT p.id, p.name, p.budget, p.start_date, p.closed, p.note, COALESCE(SUM(e.amount),0), "
            "COUNT(e.id), MAX(e.date), p.completed_date FROM projects p LEFT JOIN expenses e ON e.project_id = p.id "
            "GROUP BY p.id ORDER BY p.closed, p.start_date DESC, p.id DESC").fetchall()

    def add_project(self, name, budget, start, note):
        cur = self.conn.execute("INSERT INTO projects(name, budget, start_date, note) VALUES (?,?,?,?)",
                                (name, budget, start, note))
        self.conn.commit()
        return cur.lastrowid

    def update_project(self, pid, name, budget, start, note):
        self.conn.execute("UPDATE projects SET name=?, budget=?, start_date=?, note=? WHERE id=?",
                          (name, budget, start, note, pid))
        self.conn.commit()

    def set_project_closed(self, pid, closed, completed_date=None):
        self.conn.execute("UPDATE projects SET closed=?, completed_date=? WHERE id=?",
                          (1 if closed else 0, completed_date if closed else None, pid))
        self.conn.commit()

    def delete_project(self, pid):
        self.conn.execute("UPDATE expenses SET project_id=NULL WHERE project_id=?", (pid,))
        self.conn.execute("DELETE FROM projects WHERE id=?", (pid,))
        self.conn.commit()

    def project_months(self, pid):
        return self.conn.execute(
            "SELECT substr(date,1,7), SUM(amount) FROM expenses WHERE project_id=? GROUP BY 1 ORDER BY 1",
            (pid,)).fetchall()

    # ------------------------------------------------ العمليات المتكررة
    REC_FIELDS = ("kind", "amount", "category_id", "sub_id", "necessary", "source", "note",
                  "day", "start_month", "total_count", "account_id")

    def recurring(self):
        return self.conn.execute(
            "SELECT r.id, r.kind, r.amount, r.category_id, r.sub_id, r.necessary, r.source, r.note, "
            "r.day, r.start_month, r.last_month, r.active, COALESCE(c.name,''), COALESCE(s.name,''), "
            "r.total_count, r.done_count, r.account_id "
            "FROM recurring r LEFT JOIN categories c ON c.id = r.category_id "
            "LEFT JOIN subcategories s ON s.id = r.sub_id ORDER BY r.active DESC, r.day").fetchall()

    def add_recurring(self, **kw):
        self.conn.execute(
            f"INSERT INTO recurring({', '.join(self.REC_FIELDS)}) VALUES ({', '.join('?' * len(self.REC_FIELDS))})",
            [kw.get(k) for k in self.REC_FIELDS])
        self.conn.commit()

    def update_recurring(self, rid, **kw):
        self.conn.execute(
            f"UPDATE recurring SET {', '.join(k + '=?' for k in self.REC_FIELDS)} WHERE id=?",
            [kw.get(k) for k in self.REC_FIELDS] + [rid])
        self.conn.commit()

    def delete_recurring(self, rid):
        self.conn.execute("DELETE FROM recurring WHERE id=?", (rid,))
        self.conn.commit()

    def set_recurring_active(self, rid, active, today=None):
        today = today or date.today()
        if active:
            # لا تُسجَّل الأشهر التي كانت فيها العملية موقوفة
            prev = ym_add(today.strftime("%Y-%m"), -1)
            start, last = self.conn.execute(
                "SELECT start_month, last_month FROM recurring WHERE id=?", (rid,)).fetchone()
            if (last or "") < prev and start <= prev:
                self.conn.execute("UPDATE recurring SET last_month=? WHERE id=?", (prev, rid))
        self.conn.execute("UPDATE recurring SET active=? WHERE id=?", (1 if active else 0, rid))
        self.conn.commit()

    def apply_recurring(self, today=None):
        """يسجل العمليات المتكررة المستحقة حتى اليوم. يرجع عدد العمليات المضافة."""
        today = today or date.today()
        cur = today.strftime("%Y-%m")
        added = 0
        for r in self.recurring():
            rid, kind, amount, cid, sid, nec, source, note, day, start, last, active = r[:12]
            total, done, acc = r[14], r[15], r[16] or self.default_account()
            if not active or (total and done >= total):
                continue
            ruid = self.conn.execute("SELECT uid FROM recurring WHERE id=?", (rid,)).fetchone()[0]
            ym = ym_add(last, 1) if last else start
            new_last, n = last, done
            while ym <= cur and not (total and n >= total):
                y, m = map(int, ym.split("-"))
                d = date(y, m, min(day, calendar.monthrange(y, m)[1]))
                if d > today:
                    break
                txt = f"{note} (قسط {n + 1} من {total})".strip() if total else note
                # معرّف ثابت (العملية المتكررة + الشهر): إذا سجّلها الجهاز الآخر أيضاً لا تتكرر عند الدمج
                uid = f"R:{ruid}:{ym}"
                if kind == "income":
                    self.conn.execute(
                        "INSERT OR IGNORE INTO income(date, amount, source, note, recurring_id, account_id, uid, "
                        "updated_at) VALUES (?,?,?,?,?,?,?,?)",
                        (d.isoformat(), amount, source, txt, rid, acc, uid, utc_now()))
                else:
                    self.conn.execute(
                        "INSERT OR IGNORE INTO expenses(date, amount, category_id, sub_id, necessary, note, "
                        "recurring_id, account_id, uid, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
                        (d.isoformat(), amount, cid, sid, nec, txt, rid, acc, uid, utc_now()))
                added += 1
                n += 1
                new_last = ym
                ym = ym_add(ym, 1)
            if new_last != last:
                self.conn.execute("UPDATE recurring SET last_month=?, done_count=? WHERE id=?",
                                  (new_last, n, rid))
        self.conn.commit()
        return added

    # ------------------------------------------------ الحسابات والتحويلات
    def default_account(self):
        r = self.conn.execute("SELECT id FROM accounts ORDER BY id LIMIT 1").fetchone()
        return r[0] if r else None

    def accounts(self):
        """0 id، 1 الاسم، 2 النوع، 3 الرصيد الافتتاحي، 4 تاريخه، 5 ملاحظة"""
        return self.conn.execute(
            "SELECT id, name, kind, opening, opening_date, note FROM accounts ORDER BY id").fetchall()

    def add_account(self, name, kind, opening, opening_date, note=""):
        self.conn.execute("INSERT INTO accounts(name, kind, opening, opening_date, note) VALUES (?,?,?,?,?)",
                          (name, kind, opening, opening_date, note))
        self.conn.commit()

    def update_account(self, aid, name, kind, opening, opening_date, note=""):
        self.conn.execute("UPDATE accounts SET name=?, kind=?, opening=?, opening_date=?, note=? WHERE id=?",
                          (name, kind, opening, opening_date, note, aid))
        self.conn.commit()

    def account_usage(self, aid):
        q = lambda sql: self.conn.execute(sql, (aid,) * sql.count("?")).fetchone()[0]
        return sum(q(sql) for sql in (
            "SELECT COUNT(*) FROM expenses WHERE account_id=?", "SELECT COUNT(*) FROM income WHERE account_id=?",
            "SELECT COUNT(*) FROM recurring WHERE account_id=?",
            "SELECT COUNT(*) FROM transfers WHERE from_id=? OR to_id=?",
            "SELECT COUNT(*) FROM asset_tx WHERE account_id=?", "SELECT COUNT(*) FROM loans WHERE account_id=?",
            "SELECT COUNT(*) FROM loan_payments WHERE account_id=?"))

    def delete_account(self, aid):
        self.conn.execute("DELETE FROM accounts WHERE id=?", (aid,))
        self.conn.commit()

    def add_transfer(self, d, from_id, to_id, amount, note=""):
        self.conn.execute("INSERT INTO transfers(date, from_id, to_id, amount, note) VALUES (?,?,?,?,?)",
                          (d, from_id, to_id, amount, note))
        self.conn.commit()

    def delete_transfer(self, tid):
        self.conn.execute("DELETE FROM transfers WHERE id=?", (tid,))
        self.conn.commit()

    def movements(self, aid):
        """كل حركات الحساب من تاريخ رصيده الافتتاحي: [(التاريخ، النوع، البيان، المبلغ ±، مفتاح)]."""
        acc = self.conn.execute("SELECT opening_date FROM accounts WHERE id=?", (aid,)).fetchone()
        if not acc:
            return []
        od = acc[0]
        q = lambda sql, *a: self.conn.execute(sql, a).fetchall()
        out = []
        for i, d, amt, src, note in q("SELECT id, date, amount, source, note FROM income "
                                      "WHERE account_id=? AND date>=?", aid, od):
            out.append((d, "دخل", src + (f" — {note}" if note else ""), amt, f"i{i}"))
        for i, d, amt, cat, sub, note in q(
                "SELECT e.id, e.date, e.amount, c.name, COALESCE(s.name,''), e.note FROM expenses e "
                "JOIN categories c ON c.id=e.category_id LEFT JOIN subcategories s ON s.id=e.sub_id "
                "WHERE e.account_id=? AND e.date>=?", aid, od):
            out.append((d, "مصروف", cat + (f" › {sub}" if sub else "") + (f" — {note}" if note else ""),
                        -amt, f"e{i}"))
        for i, d, amt, fid, tid, fn, tn, note in q(
                "SELECT t.id, t.date, t.amount, t.from_id, t.to_id, f.name, g.name, t.note FROM transfers t "
                "JOIN accounts f ON f.id=t.from_id JOIN accounts g ON g.id=t.to_id "
                "WHERE (t.from_id=? OR t.to_id=?) AND t.date>=?", aid, aid, od):
            n = f" — {note}" if note else ""
            if tid == aid:
                out.append((d, "تحويل", f"من {fn}{n}", amt, f"t{i}"))
            if fid == aid:
                out.append((d, "تحويل", f"إلى {tn}{n}", -amt, f"t{i}"))
        for i, d, typ, qty, amt, name, unit in q(
                "SELECT x.id, x.date, x.type, x.qty, x.amount, a.name, a.unit FROM asset_tx x "
                "JOIN assets a ON a.id=x.asset_id WHERE x.account_id=? AND x.date>=?", aid, od):
            buy = typ == "buy"
            out.append((d, "استثمار", f"{'شراء' if buy else 'بيع'} {name} ({qty:g} {unit})",
                        -amt if buy else amt, f"x{i}"))
        def fx(amt, cur, rate):
            return f" ({fmt(amt)} {cur} × {rate:g})" if cur else ""

        for i, d, amt, direction, person, cur, rate in q(
                "SELECT id, date, amount, direction, person, currency, rate FROM loans "
                "WHERE account_id=? AND date>=?", aid, od):
            lent = direction == "lent"
            out.append((d, "دين", (f"إقراض لـ {person}" if lent else f"اقتراض من {person}") + fx(amt, cur, rate),
                        -amt * rate if lent else amt * rate, f"l{i}"))
        for i, d, amt, direction, person, cur, rate in q(
                "SELECT p.id, p.date, p.amount, l.direction, l.person, l.currency, p.rate FROM loan_payments p "
                "JOIN loans l ON l.id=p.loan_id WHERE p.account_id=? AND p.date>=?", aid, od):
            lent = direction == "lent"
            out.append((d, "دين", (f"استرداد من {person}" if lent else f"سداد لـ {person}") + fx(amt, cur, rate),
                        amt * rate if lent else -amt * rate, f"p{i}"))
        return sorted(out, key=lambda m: (m[0], m[4]))

    def balances(self):
        return {a[0]: a[3] + sum(m[3] for m in self.movements(a[0])) for a in self.accounts()}

    # ------------------------------------------------ الادخار والاستثمار
    def assets(self):
        return self.conn.execute("SELECT id, name, kind, unit, note FROM assets ORDER BY name").fetchall()

    def add_asset(self, name, kind, unit, note=""):
        cur = self.conn.execute("INSERT INTO assets(name, kind, unit, note) VALUES (?,?,?,?)",
                                (name, kind, unit, note))
        self.conn.commit()
        return cur.lastrowid

    def update_asset(self, aid, name, kind, unit, note=""):
        self.conn.execute("UPDATE assets SET name=?, kind=?, unit=?, note=? WHERE id=?",
                          (name, kind, unit, note, aid))
        self.conn.commit()

    def delete_asset(self, aid):
        for t in ("asset_tx", "asset_prices"):
            self.conn.execute(f"DELETE FROM {t} WHERE asset_id=?", (aid,))
        self.conn.execute("DELETE FROM assets WHERE id=?", (aid,))
        self.conn.commit()

    def add_asset_tx(self, aid, d, typ, qty, amount, acc, note=""):
        self.conn.execute("INSERT INTO asset_tx(asset_id, date, type, qty, amount, account_id, note) "
                          "VALUES (?,?,?,?,?,?,?)", (aid, d, typ, qty, amount, acc, note))
        self.conn.execute("INSERT INTO asset_prices(asset_id, date, price) VALUES (?,?,?)",
                          (aid, d, amount / qty))
        self.conn.commit()

    def add_asset_price(self, aid, d, price):
        self.conn.execute("INSERT INTO asset_prices(asset_id, date, price) VALUES (?,?,?)", (aid, d, price))
        self.conn.commit()

    def delete_asset_tx(self, xid):
        self.conn.execute("DELETE FROM asset_tx WHERE id=?", (xid,))
        self.conn.commit()

    def delete_asset_price(self, pid):
        self.conn.execute("DELETE FROM asset_prices WHERE id=?", (pid,))
        self.conn.commit()

    def asset_loan_flows(self, aid):
        """حركات مدخرات العملة بسبب الديون: [(التاريخ، المفتاح، الكمية ±، السعر، البيان)].
        الإقراض منها أو سداد دين منها ينقصها، والاسترداد إليها أو الاقتراض إليها يزيدها."""
        out = []
        for i, d, amt, rate, direction, person in self.conn.execute(
                "SELECT id, date, amount, rate, direction, person FROM loans WHERE asset_id=?", (aid,)):
            lent = direction == "lent"
            out.append((d, f"L{i}", -amt if lent else amt, rate,
                        f"إقراض لـ {person}" if lent else f"اقتراض من {person}"))
        for i, d, amt, rate, direction, person in self.conn.execute(
                "SELECT p.id, p.date, p.amount, p.rate, l.direction, l.person FROM loan_payments p "
                "JOIN loans l ON l.id=p.loan_id WHERE p.asset_id=?", (aid,)):
            lent = direction == "lent"
            out.append((d, f"P{i}", amt if lent else -amt, rate,
                        f"استرداد من {person}" if lent else f"سداد لـ {person}"))
        return out

    def asset_loan_usage(self, aid):
        return (self.conn.execute("SELECT COUNT(*) FROM loans WHERE asset_id=?", (aid,)).fetchone()[0]
                + self.conn.execute("SELECT COUNT(*) FROM loan_payments WHERE asset_id=?", (aid,)).fetchone()[0])

    def asset_ops(self, aid):
        """عمليات الأصل وتحديثات سعره: [(مفتاح، التاريخ، العملية، الكمية، المبلغ، سعر الوحدة، الحساب، ملاحظة)]"""
        ops = [(f"x{i}", d, "شراء" if t == "buy" else "بيع", q, amt, amt / q, acc or "", note or "")
               for i, d, t, q, amt, acc, note in self.conn.execute(
                   "SELECT x.id, x.date, x.type, x.qty, x.amount, a.name, x.note FROM asset_tx x "
                   "LEFT JOIN accounts a ON a.id=x.account_id WHERE x.asset_id=?", (aid,))]
        for d, key, q, rate, desc in self.asset_loan_flows(aid):
            ops.append((key, d, desc, abs(q), abs(q) * rate, rate, "", "من صفحة الديون"))
        tx_prices = {(o[1], round(o[5], 6)) for o in ops}
        for i, d, price in self.conn.execute("SELECT id, date, price FROM asset_prices WHERE asset_id=?", (aid,)):
            if (d, round(price, 6)) not in tx_prices:  # الأسعار الناتجة عن عمليات الشراء/البيع لا تتكرر
                ops.append((f"p{i}", d, "تحديث السعر", None, None, price, "", ""))
        return sorted(ops, key=lambda o: (o[1], o[0]), reverse=True)

    def holding(self, aid):
        """حساب الكمية والتكلفة (بمتوسط التكلفة) والربح المحقق وغير المحقق."""
        qty = cost = realized = 0.0
        flows = [(d, 1, i, typ, q, amt) for i, d, typ, q, amt in self.conn.execute(
            "SELECT id, date, type, qty, amount FROM asset_tx WHERE asset_id=?", (aid,))]
        # الديون: ما خرج إلى دين يخرج بمتوسط التكلفة، وما عاد يدخل بسعر يوم عودته
        # في اليوم نفسه: ما دخل من الديون أولاً، ثم الشراء والبيع بترتيبها، ثم ما خرج إلى الديون
        flows += [(d, 0 if q > 0 else 2, n, "in" if q > 0 else "out", abs(q), abs(q) * rate)
                  for n, (d, _, q, rate, _) in enumerate(self.asset_loan_flows(aid))]
        for _, _, _, typ, q, amt in sorted(flows):
            if typ in ("buy", "in"):
                qty += q
                cost += amt
            else:
                avg = cost / qty if qty > 1e-12 else 0
                cost -= avg * q
                if typ == "sell":
                    realized += amt - avg * q
                qty -= q
        if abs(qty) < 1e-9:
            qty, cost = 0.0, 0.0
        pr = self.conn.execute("SELECT price, date FROM asset_prices WHERE asset_id=? "
                               "ORDER BY date DESC, id DESC LIMIT 1", (aid,)).fetchone()
        price, price_date = (pr[0], pr[1]) if pr else (None, None)
        value = qty * price if price is not None else cost
        return dict(qty=qty, cost=cost, avg=cost / qty if qty else 0, realized=realized, price=price,
                    price_date=price_date, value=value, unrealized=value - cost)

    # ------------------------------------------------ الديون والقروض
    def loans(self):
        """0 id، 1 الاتجاه، 2 الشخص، 3 التاريخ، 4 المبلغ (بعملة الدين)، 5 الاستحقاق، 6 account_id، 7 ملاحظة،
        8 المسدد، 9 آخر دفعة، 10 اسم الحساب، 11 العملة ('' = المحلية)، 12 سعر الصرف، 13 asset_id، 14 اسم الأصل"""
        return self.conn.execute(
            "SELECT l.id, l.direction, l.person, l.date, l.amount, l.due_date, l.account_id, l.note, "
            "COALESCE((SELECT SUM(amount) FROM loan_payments p WHERE p.loan_id=l.id),0), "
            "(SELECT MAX(date) FROM loan_payments p WHERE p.loan_id=l.id), COALESCE(a.name,''), "
            "COALESCE(l.currency,''), COALESCE(l.rate,1), l.asset_id, COALESCE(s.name,'') "
            "FROM loans l LEFT JOIN accounts a ON a.id=l.account_id LEFT JOIN assets s ON s.id=l.asset_id "
            "ORDER BY l.date DESC, l.id DESC").fetchall()

    def add_loan(self, direction, person, d, amount, due, acc, note="", currency="", rate=1.0, asset=None):
        cur = self.conn.execute(
            "INSERT INTO loans(direction, person, date, amount, due_date, account_id, note, currency, rate, asset_id) "
            "VALUES (?,?,?,?,?,?,?,?,?,?)",
            (direction, person, d, amount, due, None if asset else acc, note, currency or "",
             rate if currency else 1.0, asset))
        self.conn.commit()
        return cur.lastrowid

    def update_loan(self, lid, direction, person, d, amount, due, acc, note="", currency="", rate=1.0, asset=None):
        self.conn.execute(
            "UPDATE loans SET direction=?, person=?, date=?, amount=?, due_date=?, account_id=?, note=?, "
            "currency=?, rate=?, asset_id=? WHERE id=?",
            (direction, person, d, amount, due, None if asset else acc, note, currency or "",
             rate if currency else 1.0, asset, lid))
        self.conn.commit()

    def currency_assets(self, currency):
        """مدخراتك من عملة معيّنة (أصول نوعها «عملات أجنبية» ووحدتها هذه العملة)."""
        return self.conn.execute("SELECT id, name FROM assets WHERE kind='عملات أجنبية' AND unit=? ORDER BY name",
                                 (currency,)).fetchall()

    def currency_rate(self, currency):
        """آخر سعر صرف معروف للعملة من مدخراتها (تحديث السعر في الادخار والاستثمار)."""
        r = self.conn.execute(
            "SELECT p.price FROM asset_prices p JOIN assets a ON a.id=p.asset_id "
            "WHERE a.kind='عملات أجنبية' AND a.unit=? ORDER BY p.date DESC, p.id DESC LIMIT 1", (currency,)).fetchone()
        return r[0] if r else None

    def loan_rate_now(self, l):
        """سعر الصرف الحالي للدين: من مدخرات العملة إن وُجد، وإلا آخر سعر استُخدم في الدين أو دفعاته."""
        if not l[11]:
            return 1.0
        r = self.currency_rate(l[11])
        if r:
            return r
        last = self.conn.execute("SELECT rate FROM loan_payments WHERE loan_id=? ORDER BY date DESC, id DESC LIMIT 1",
                                 (l[0],)).fetchone()
        return last[0] if last else l[12]

    def loan_fx(self, l):
        """فرق سعر الصرف بعملتك المحلية: المحقق (من الدفعات) وغير المحقق (على المتبقي). موجب = ربح لك."""
        if not l[11]:
            return dict(realized=0.0, unrealized=0.0, rate_now=1.0)
        sign = 1 if l[1] == "lent" else -1
        realized = sign * sum(amt * (rate - l[12]) for amt, rate in self.conn.execute(
            "SELECT amount, rate FROM loan_payments WHERE loan_id=?", (l[0],)))
        now = self.loan_rate_now(l)
        left = max(0.0, l[4] - l[8])
        return dict(realized=realized, unrealized=sign * left * (now - l[12]), rate_now=now)

    def delete_loan(self, lid):
        self.conn.execute("DELETE FROM loan_payments WHERE loan_id=?", (lid,))
        self.conn.execute("DELETE FROM loans WHERE id=?", (lid,))
        self.conn.commit()

    def loan_payments(self, lid):
        """0 id، 1 التاريخ، 2 المبلغ (بعملة الدين)، 3 اسم الحساب أو المدخرات، 4 ملاحظة، 5 سعر الصرف"""
        return self.conn.execute(
            "SELECT p.id, p.date, p.amount, COALESCE(a.name, s.name, ''), p.note, COALESCE(p.rate,1) "
            "FROM loan_payments p LEFT JOIN accounts a ON a.id=p.account_id LEFT JOIN assets s ON s.id=p.asset_id "
            "WHERE p.loan_id=? ORDER BY p.date DESC, p.id DESC", (lid,)).fetchall()

    def add_loan_payment(self, lid, d, amount, acc, note="", rate=1.0, asset=None):
        self.conn.execute(
            "INSERT INTO loan_payments(loan_id, date, amount, account_id, note, rate, asset_id) VALUES (?,?,?,?,?,?,?)",
            (lid, d, amount, None if asset else acc, note, rate, asset))
        self.conn.commit()

    def delete_loan_payment(self, pid):
        self.conn.execute("DELETE FROM loan_payments WHERE id=?", (pid,))
        self.conn.commit()

    def people(self):
        return [r[0] for r in self.conn.execute(
            "SELECT person FROM loans GROUP BY person ORDER BY COUNT(*) DESC")]

    # ------------------------------------------------ صافي الثروة
    def net_worth(self):
        cash = sum(self.balances().values())
        invest = sum(self.holding(a[0])["value"] for a in self.assets())
        recv = pay = 0.0
        for l in self.loans():
            left = max(0.0, l[4] - l[8]) * self.loan_rate_now(l)   # بعملتك المحلية بسعر الصرف الحالي
            if l[1] == "lent":
                recv += left
            else:
                pay += left
        return dict(cash=cash, invest=invest, receivable=recv, payable=pay, net=cash + invest + recv - pay)

    # ------------------------------------------------ الزكاة (مثل نسخة الهاتف تماماً)
    def zakat_json(self, key):
        try:
            return json.loads(self.get_setting(key, "") or "{}") or {}
        except ValueError:
            return {}

    def zakat_prices(self):
        """آخر سعر مكتوب مع تاريخه، وإلا من آخر سجل زكاة (الإعدادات لا تنتقل بالدمج)."""
        num = lambda k: float(self.get_setting(k, "0") or 0)
        gold, gd = num("zakat_gold_price"), self.get_setting("zakat_gold_date", "")
        silver, sd = num("zakat_silver_price"), self.get_setting("zakat_silver_date", "")
        r = self.conn.execute("SELECT gold_price, silver_price, date FROM zakat_records ORDER BY date DESC, id DESC LIMIT 1").fetchone()
        if r and r[0] and (not gold or r[2] > gd):
            gold, gd = r[0], r[2]
        if r and r[1] and (not silver or r[2] > sd):
            silver, sd = r[1], r[2]
        return dict(gold=gold, goldDate=gd, silver=silver, silverDate=sd)

    @staticmethod
    def zakat_price_fresh(d, today=None):
        today = today or date.today().isoformat()
        return bool(d) and d <= today and (date.fromisoformat(today) - date.fromisoformat(d)).days <= ZAKAT_PRICE_DAYS

    def zakat_input(self, D=None, any_price=False):
        """يبني مدخلات zakat_compute مما سجّلته: الحسابات والدخل والمصروفات والتحويلات والأصول والديون."""
        D = D or date.today().isoformat()
        pr = self.zakat_prices()
        accs = self.conn.execute("SELECT id, name, opening, opening_date, held_since FROM accounts ORDER BY id").fetchall()
        od = {a[0]: a[3] for a in accs}
        in_acc = lambda aid, d: aid is not None and aid in od and d >= od[aid]
        q = lambda sql, *a: self.conn.execute(sql, a).fetchall()
        ev = []
        for d, amt, zk, src, aid in q("SELECT date, amount, zakat_kind, source, account_id FROM income"):
            if in_acc(aid, d):
                ev.append({"date": d, "t": "cash+", "amt": amt, "profit": zk == "profit", "src": src or "دخل"})
        for d, amt, aid in q("SELECT date, amount, account_id FROM expenses"):
            if in_acc(aid, d):
                ev.append({"date": d, "t": "cash-", "amt": amt})
        for d, amt, f, t in q("SELECT date, amount, from_id, to_id FROM transfers"):   # التحويل بين حساباتك لا يغيّر الحول
            net = (amt if in_acc(t, d) else 0) - (amt if in_acc(f, d) else 0)
            if net > 0:
                ev.append({"date": d, "t": "cash+", "amt": net, "src": "تحويل"})
            elif net < 0:
                ev.append({"date": d, "t": "cash-", "amt": -net})
        for d, typ, qty, amt, aid, asid in q("SELECT date, type, qty, amount, account_id, asset_id FROM asset_tx"):
            ev.append({"date": d, "t": "abuy" if typ == "buy" else "asell", "a": asid, "qty": qty, "amt": amt, "cash": in_acc(aid, d)})
        zl = {r[0]: r for r in q("SELECT id, zakat_kind, zakat_hope, zakat_value FROM loans")}
        loans, debts = [], []
        for l in self.loans():
            lid, direction, person, d, amount, due, aid, _, paid, _, _, cur, rate, asid = l[:14]
            rate_now, remaining, z = self.loan_rate_now(l), max(0.0, amount - paid), zl.get(lid, (None,) * 4)
            if direction == "lent":
                ev.append({"date": d, "t": "lend", "l": lid, "amt": amount * rate,
                           "src": "cash" if in_acc(aid, d) else "asset" if asid else "none", "a": asid, "qty": amount})
                loans.append({"id": lid, "dir": direction, "person": person, "date": d, "due": due or None, "remaining": remaining,
                              "rateNow": rate_now, "zakatKind": z[1] or None, "hope": z[2] or None, "zakatValue": z[3]})
            else:
                if in_acc(aid, d):
                    ev.append({"date": d, "t": "cash+", "amt": amount * rate, "src": f"قرض من {person}"})
                elif asid:
                    ev.append({"date": d, "t": "abuy", "a": asid, "qty": amount, "amt": amount * rate, "cash": False})
                if remaining > 0.005:
                    debts.append({"label": f"دين عليك لـ {person}", "value": remaining * rate_now})
            for pd, pamt, pacc, prate, pasid in q("SELECT date, amount, account_id, rate, asset_id FROM loan_payments "
                                                  "WHERE loan_id=? ORDER BY id", lid):
                prate = prate if prate is not None else 1
                if direction == "lent":
                    ev.append({"date": pd, "t": "repaid", "l": lid, "amt": pamt * prate, "part": pamt / amount if amount else 1,
                               "dest": "cash" if in_acc(pacc, pd) else "asset" if pasid else "none", "a": pasid, "qty": pamt})
                elif in_acc(pacc, pd):
                    ev.append({"date": pd, "t": "cash-", "amt": pamt * prate})
                elif pasid:
                    ev.append({"date": pd, "t": "aout", "a": pasid, "qty": pamt})
        assets = []
        for aid, name, kind, unit, purpose, purity, acquired in q(
                "SELECT id, name, kind, unit, zakat_purpose, purity, acquired FROM assets"):
            p = self.conn.execute("SELECT price FROM asset_prices WHERE asset_id=? ORDER BY date DESC, id DESC LIMIT 1", (aid,)).fetchone()
            assets.append({"id": aid, "name": name, "kind": kind, "unit": unit, "purpose": purpose, "purity": purity,
                           "acquired": acquired, "price": p[0] if p else None})
        extra, other = self.zakat_json("zakat_extra"), self.zakat_json("zakat_other")
        fresh = self.zakat_price_fresh
        cov = self.conn.execute("SELECT MAX(date) FROM zakat_records WHERE date < ?", (D,)).fetchone()[0]
        return {
            "date": D, "goldPrice": pr["gold"] if any_price or fresh(pr["goldDate"], D) else 0,
            "silverPrice": pr["silver"] if any_price or fresh(pr["silverDate"], D) else 0, "coveredUntil": cov,
            "accounts": [{"id": a[0], "name": a[1], "opening": a[2], "openingDate": a[3], "heldSince": a[4] or None} for a in accs],
            "assets": assets, "loans": loans, "debts": debts, "events": ev,
            "extras": [{"amount": extra["amount"], "date": extra.get("date") or D}] if (extra.get("amount") or 0) > 0 else [],
            "otherProperty": {"value": other["value"], "aged": bool(other.get("aged"))} if (other.get("value") or 0) > 0 else None,
        }

    def zakat_now(self, D=None, any_price=False):
        return zakat_compute(self.zakat_input(D, any_price))

    def zakat_category(self):
        r = self.conn.execute("SELECT id FROM categories WHERE name=?", (ZAKAT_CATEGORY,)).fetchone()
        if r:
            return r[0]
        cur = self.conn.execute("INSERT INTO categories(name, necessary) VALUES (?,1)", (ZAKAT_CATEGORY,))
        self.conn.commit()
        return cur.lastrowid

    def zakat_records(self):
        """0 id، 1 التاريخ، 2 سعر الذهب، 3 سعر الفضة، 4 النصاب، 5 الوعاء، 6 الواجب، 7 التفاصيل، 8 المدفوع"""
        return self.conn.execute(
            "SELECT z.id, z.date, z.gold_price, z.silver_price, z.nisab, z.base, z.due, z.details, "
            "COALESCE((SELECT SUM(amount) FROM expenses e WHERE e.zakat_id=z.id),0) FROM zakat_records z "
            "ORDER BY z.date DESC, z.id DESC").fetchall()

    def zakat_record(self, rid):
        return next((r for r in self.zakat_records() if r[0] == rid), None)

    def zakat_record_today(self, today=None):
        return self.conn.execute("SELECT id, due FROM zakat_records WHERE date=? ORDER BY id DESC LIMIT 1",
                                 (today or date.today().isoformat(),)).fetchone()

    def zakat_paid(self, rid):
        return self.conn.execute("SELECT COALESCE(SUM(amount),0) FROM expenses WHERE zakat_id=?", (rid,)).fetchone()[0]

    def save_zakat_record(self, r, today=None):
        """يحفظ حساب اليوم سجلاً (أو يحدّث سجل اليوم) ويعيد رقمه."""
        today = today or date.today().isoformat()
        details = json.dumps({"rows": [[x["label"], round(x["value"], 2), 1 if x["inc"] else 0, x["reason"]] for x in r["rows"]],
                              "completed": r["completed"], "notCompleted": r["notCompleted"], "debt": r["debt"],
                              "uncovered": r["uncovered"], "parts": r["parts"], "items": r["items"]}, ensure_ascii=False)
        args = (r["goldPrice"], r["silverPrice"] or None, r["nisab"], r["base"], round(r["zakat"], 2), details)
        rec = self.zakat_record_today(today)
        if rec:
            self.conn.execute("UPDATE zakat_records SET gold_price=?, silver_price=?, nisab=?, base=?, due=?, details=? WHERE id=?",
                              args + (rec[0],))
            rid = rec[0]
        else:
            rid = self.conn.execute("INSERT INTO zakat_records(date, gold_price, silver_price, nisab, base, due, details, note) "
                                    "VALUES (?,?,?,?,?,?,?,'')", (today,) + args).lastrowid
        self.conn.commit()
        return rid

    def add_zakat_payment(self, rid, d, amount, acc):
        rec_date = self.conn.execute("SELECT date FROM zakat_records WHERE id=?", (rid,)).fetchone()[0]
        self.conn.execute(
            "INSERT INTO expenses(date, amount, category_id, sub_id, necessary, note, exceptional, project_id, account_id, zakat_id) "
            "VALUES (?,?,?,NULL,1,?,0,NULL,?,?)", (d, amount, self.zakat_category(), f"زكاة {hijri_label_iso(rec_date)}", acc, rid))
        self.conn.commit()

    def delete_zakat_record(self, rid):
        """تبقى دفعاته مصروفات عادية في تصنيف «زكاة وصدقات»."""
        self.conn.execute("UPDATE expenses SET zakat_id=NULL WHERE zakat_id=?", (rid,))
        self.conn.execute("DELETE FROM zakat_records WHERE id=?", (rid,))
        self.conn.commit()

    def zakat_answer(self, typ, rid, field, value):
        """حفظ إجابة سؤال ناقص من أسئلة الحاسبة."""
        col = {("asset", "purpose"): ("assets", "zakat_purpose"), ("asset", "purity"): ("assets", "purity"),
               ("asset", "acquired"): ("assets", "acquired"), ("loan", "kind"): ("loans", "zakat_kind"),
               ("loan", "hope"): ("loans", "zakat_hope"), ("loan", "value"): ("loans", "zakat_value"),
               ("account", None): ("accounts", "held_since")}[(typ, field if typ != "account" else None)]
        if typ == "account":   # تاريخ التملك لا يكون بعد تاريخ الرصيد الافتتاحي
            od = self.conn.execute("SELECT opening_date FROM accounts WHERE id=?", (rid,)).fetchone()[0]
            value = min(value, od)
        self.conn.execute(f"UPDATE {col[0]} SET {col[1]}=? WHERE id=?", (value, rid))
        self.conn.commit()

    def zakat_fields(self, table, rid):
        cols = {"accounts": "held_since", "assets": "zakat_purpose, purity, acquired",
                "loans": "zakat_kind, zakat_hope, zakat_value", "income": "zakat_kind"}[table]
        return self.conn.execute(f"SELECT {cols} FROM {table} WHERE id=?", (rid,)).fetchone()

    def set_zakat_fields(self, table, rid, **kw):
        if kw:
            self.conn.execute(f"UPDATE {table} SET {', '.join(k + '=?' for k in kw)} WHERE id=?", (*kw.values(), rid))
            self.conn.commit()
