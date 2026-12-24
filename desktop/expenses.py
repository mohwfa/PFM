#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
المدير المالي الشخصي
تطبيق سطح مكتب لإدارة المصروفات والدخل والحسابات والاستثمار والديون وإعداد التقارير.
يعتمد فقط على مكتبة بايثون القياسية (tkinter + sqlite3).

هذا الملف يحتوي الواجهة الرسومية، أما الحسابات وقاعدة البيانات ففي pfm_core.py
"""

import csv
import os
import subprocess
import sys
import threading
import tkinter as tk
import tkinter.font as tkfont
import webbrowser
from datetime import date, datetime, timedelta
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk

from pfm_core import *  # noqa: F401,F403


FONT = "Segoe UI" if sys.platform.startswith("win") else "TkDefaultFont"
SCALE = 1.0  # معامل تكبير الشاشة (يُحسب عند التشغيل)


def px(n):
    """تحويل قياس بالبكسل حسب دقة الشاشة."""
    return int(round(n * SCALE))


def enable_high_dpi():
    """يمنع ويندوز من تمطيط النافذة (سبب ضبابية النصوص) على الشاشات ذات التكبير 125% فأكثر."""
    if not sys.platform.startswith("win"):
        return
    try:
        import ctypes
        try:  # لتظهر أيقونة التطبيق (لا أيقونة بايثون) في شريط المهام
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("PersonalFinance.App")
        except Exception:
            pass
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:
            ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


def set_app_icon(root):
    """أيقونة النافذة وشريط المهام (app.ico / app.png بجانب البرنامج). يعمل بدونها أيضاً."""
    ico, png = resource_path("app.ico"), resource_path("app.png")
    try:
        if sys.platform.startswith("win") and os.path.exists(ico):
            root.iconbitmap(default=ico)
        elif os.path.exists(png):
            root._app_icon = tk.PhotoImage(file=png)
            root.iconphoto(True, root._app_icon)
    except tk.TclError:
        pass


def apply_theme(root, dark=False):
    """ثيم مسطح حديث (فاتح أو داكن) مبني على ttk فقط."""
    global SCALE
    C.clear()
    C.update(DARK if dark else LIGHT)
    SCALE = max(1.0, root.winfo_fpixels("1i") / 96.0)
    for name in ("TkDefaultFont", "TkTextFont", "TkMenuFont", "TkHeadingFont"):
        try:
            f = tkfont.nametofont(name)
            if sys.platform.startswith("win"):
                f.configure(family="Segoe UI")
            f.configure(size=10)
        except tk.TclError:
            pass
    root.configure(bg=C["bg"])
    for k, v in {
        "*TCombobox*Listbox.background": C["card"], "*TCombobox*Listbox.foreground": C["text"],
        "*TCombobox*Listbox.selectBackground": C["accent"],
        "*TCombobox*Listbox.selectForeground": C["on_accent"],
        "*TCombobox*Listbox.font": (FONT, 10),
        "*Menu.background": C["card"], "*Menu.foreground": C["text"],
        "*Menu.activeBackground": C["accent"], "*Menu.activeForeground": C["on_accent"],
        "*Menu.font": (FONT, 10), "*Menu.relief": "flat",
    }.items():
        root.option_add(k, v)

    st = ttk.Style(root)
    st.theme_use("clam")
    st.configure(".", background=C["bg"], foreground=C["text"], font=(FONT, 10),
                 bordercolor=C["border"], lightcolor=C["border"], darkcolor=C["border"],
                 focuscolor=C["accent"], troughcolor=C["bg"], selectbackground=C["accent"],
                 selectforeground=C["on_accent"], insertcolor=C["text"])
    st.configure("TFrame", background=C["bg"])
    st.configure("Card.TFrame", background=C["card"], relief="solid", borderwidth=1)
    st.configure("Inner.TFrame", background=C["card"])
    st.configure("TLabel", background=C["bg"], foreground=C["text"])
    st.configure("Card.TLabel", background=C["card"], foreground=C["text"])
    st.configure("Muted.TLabel", background=C["card"], foreground=C["muted"], font=(FONT, 9))
    st.configure("MutedBg.TLabel", background=C["bg"], foreground=C["muted"], font=(FONT, 9))
    st.configure("Title.TLabel", background=C["card"], foreground=C["text"], font=(FONT, 12, "bold"))
    st.configure("Big.TLabel", background=C["bg"], foreground=C["text"], font=(FONT, 11, "bold"))
    st.configure("StatValue.TLabel", background=C["card"], foreground=C["text"],
                 font=(FONT, 14, "bold"))
    st.configure("StatName.TLabel", background=C["card"], foreground=C["muted"], font=(FONT, 9))

    st.configure("TLabelframe", background=C["card"], bordercolor=C["border"], relief="solid",
                 borderwidth=1, padding=px(12))
    st.configure("TLabelframe.Label", background=C["bg"], foreground=C["text"],
                 font=(FONT, 11, "bold"))

    st.configure("TNotebook", background=C["bg"], borderwidth=0, tabmargins=(0, 0, 0, 0))
    st.configure("TNotebook.Tab", background=C["bg"], foreground=C["muted"], borderwidth=0,
                 padding=(px(15), px(8)), font=(FONT, 10, "bold"), focuscolor=C["card"],
                 bordercolor=C["border"], lightcolor=C["bg"], darkcolor=C["bg"])
    st.map("TNotebook.Tab", background=[("selected", C["card"]), ("active", C["tab_active"])],
           foreground=[("selected", C["accent"])])

    st.configure("Pages.TNotebook", background=C["bg"], borderwidth=0, tabmargins=0)
    st.layout("Pages.TNotebook.Tab", [])  # الصفحات تُفتح من الشريط الجانبي
    st.configure("Pages.TNotebook", padding=0)

    btn = dict(background=C["btn"], foreground=C["text"], borderwidth=1,
               bordercolor=C["btn_border"], lightcolor=C["btn"], darkcolor=C["btn"],
               padding=(px(10), px(5)), relief="flat", focusthickness=0, arrowcolor=C["text"])
    st.configure("TButton", **btn)
    st.configure("TMenubutton", **btn)
    for w in ("TButton", "TMenubutton"):
        st.map(w, background=[("pressed", C["btn_pressed"]), ("active", C["btn_active"])],
               bordercolor=[("active", C["scroll"])])
    st.configure("Accent.TButton", background=C["accent"], foreground=C["on_accent"],
                 bordercolor=C["accent"], lightcolor=C["accent"], darkcolor=C["accent"],
                 font=(FONT, 10, "bold"), padding=(px(16), px(6)))
    st.map("Accent.TButton", background=[("pressed", C["accent_hover"]), ("active", C["accent_hover"])],
           bordercolor=[("active", C["accent_hover"])])
    st.configure("Danger.TButton", foreground=C["danger"])
    st.map("Danger.TButton", background=[("active", C["danger_soft"])])
    st.configure("DangerFill.TButton", background=C["danger_fill"], foreground="#ffffff",
                 bordercolor=C["danger_fill"], lightcolor=C["danger_fill"], darkcolor=C["danger_fill"],
                 font=(FONT, 10, "bold"))
    st.map("DangerFill.TButton", background=[("active", C["danger_hover"])],
           bordercolor=[("active", C["danger_hover"])])
    st.configure("Small.TButton", padding=(px(9), px(3)), width=0)
    st.map("Small.TButton", background=[("active", C["accent_soft"])],
           foreground=[("active", C["accent"])])
    st.configure("Icon.TButton", padding=(px(7), px(3)), width=0)
    for name, bg in (("Card", C["card"]), ("Bg", C["bg"])):
        st.configure(f"{name}.TCheckbutton", background=bg, foreground=C["text"], focuscolor=bg,
                     indicatorbackground=C["card"], indicatorforeground=C["accent"],
                     upperbordercolor=C["scroll"], lowerbordercolor=C["scroll"])
        st.map(f"{name}.TCheckbutton", background=[("active", bg)],
               foreground=[("disabled", C["muted"])],
               indicatorbackground=[("disabled", C["btn"]), ("selected", C["accent_soft"])])

    for w in ("TEntry", "TCombobox", "TSpinbox"):
        st.configure(w, fieldbackground=C["card"], background=C["card"], foreground=C["text"],
                     bordercolor=C["border"], lightcolor=C["card"], darkcolor=C["card"],
                     padding=(px(7), px(4)), arrowsize=px(13), arrowcolor=C["muted"],
                     insertcolor=C["text"])
        st.map(w, bordercolor=[("focus", C["accent"])], lightcolor=[("focus", C["accent"])])
    st.map("TCombobox", fieldbackground=[("readonly", C["card"])],
           foreground=[("readonly", C["text"])],
           selectbackground=[("readonly", C["card"])], selectforeground=[("readonly", C["text"])])

    st.configure("Treeview", background=C["card"], fieldbackground=C["card"],
                 foreground=C["text"], rowheight=px(30), borderwidth=0, font=(FONT, 10))
    st.map("Treeview", background=[("selected", C["accent_soft"])],
           foreground=[("selected", C["accent"])])
    st.configure("Treeview.Heading", background=C["heading"], foreground=C["muted"],
                 font=(FONT, 10, "bold"), borderwidth=0, relief="flat", padding=(px(8), px(7)))
    st.map("Treeview.Heading", background=[("active", C["heading_active"])])
    st.layout("Treeview", [("Treeview.treearea", {"sticky": "nswe"})])

    for orient in ("Vertical", "Horizontal"):
        st.configure(f"{orient}.TScrollbar", background=C["scroll"], troughcolor=C["card"],
                     bordercolor=C["card"], lightcolor=C["scroll"], darkcolor=C["scroll"],
                     arrowsize=0, gripcount=0, arrowcolor=C["card"])
        st.map(f"{orient}.TScrollbar", background=[("active", C["scroll_active"])])
    for name, color in (("Budget", C["accent"]), ("Over", C["danger"])):
        st.configure(f"{name}.Horizontal.TProgressbar", troughcolor=C["trough"], background=color,
                     bordercolor=C["trough"], lightcolor=color, darkcolor=color, thickness=px(10))
    return st


def center_window(win, master=None):
    win.update_idletasks()
    w, h = win.winfo_reqwidth(), win.winfo_reqheight()
    if master is not None and master.winfo_viewable():
        x = master.winfo_rootx() + (master.winfo_width() - w) // 2
        y = master.winfo_rooty() + (master.winfo_height() - h) // 3
    else:
        x = (win.winfo_screenwidth() - w) // 2
        y = (win.winfo_screenheight() - h) // 3
    win.geometry(f"+{max(0, x)}+{max(0, y)}")


# ---------------------------------------------------------------- عناصر الواجهة
class Table(ttk.Treeview):
    """جدول من اليمين لليسار بصفوف متناوبة الألوان. القيم تُمرَّر بترتيب القراءة (يمين ← يسار)."""
    def add(self, values, tags=(), iid=None):
        tags = tuple(tags)
        if "total" not in tags:
            self._n = getattr(self, "_n", 0) + 1
            if self._n % 2 == 0:
                tags += ("odd",)
        return self.insert("", "end", iid=iid, values=list(reversed(list(values))), tags=tags)

    def clear(self):
        self.delete(*self.get_children())
        self._n = 0


def make_tree(parent, columns, widths, height=8, hscroll=False):
    frame = ttk.Frame(parent, style="Card.TFrame", padding=1)
    cols = list(reversed(columns))
    tree = Table(frame, columns=cols, show="headings", height=height)
    for col, w in zip(cols, reversed(widths)):
        tree.heading(col, text=col, anchor="e")
        tree.column(col, width=px(w), minwidth=px(40), anchor="e", stretch=not hscroll)
    vsb = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=vsb.set)
    if hscroll:
        hsb = ttk.Scrollbar(frame, orient="horizontal", command=tree.xview)
        tree.configure(xscrollcommand=hsb.set)
        hsb.pack(side="bottom", fill="x")
    vsb.pack(side="left", fill="y")
    tree.pack(side="right", fill="both", expand=True)
    tree.tag_configure("odd", background=C["stripe"])
    tree.tag_configure("total", background=C["accent_soft"], foreground=C["accent"],
                       font=(FONT, 10, "bold"))
    tree.tag_configure("sub", foreground=C["muted"])
    tree.tag_configure("over", foreground=C["danger"])
    tree.tag_configure("near", foreground=C["warn"])
    tree.tag_configure("paused", foreground=C["muted"])
    tree.tag_configure("exc", foreground=C["exc"])
    tree.tag_configure("in", foreground=C["success"])
    tree.tag_configure("done", foreground=C["success"])
    return frame, tree


def scrollable(parent):
    """إطار قابل للتمرير عمودياً (يظهر شريط التمرير فقط عند الحاجة، للشاشات الصغيرة)."""
    canvas = tk.Canvas(parent, bg=C["bg"], highlightthickness=0, bd=0)
    vsb = ttk.Scrollbar(parent, orient="vertical", command=canvas.yview)
    canvas.configure(yscrollcommand=vsb.set)
    canvas.pack(side="right", fill="both", expand=True)
    inner = ttk.Frame(canvas)
    win = canvas.create_window(0, 0, window=inner, anchor="nw")

    def update(_e=None):
        canvas.configure(scrollregion=(0, 0, canvas.winfo_width(), inner.winfo_reqheight()))
        need = inner.winfo_reqheight() > canvas.winfo_height() + 2
        if need and not vsb.winfo_ismapped():
            vsb.pack(side="left", fill="y", before=canvas)
        elif not need and vsb.winfo_ismapped():
            vsb.pack_forget()
            canvas.yview_moveto(0)

    def wheel(e):
        if vsb.winfo_ismapped():
            canvas.yview_scroll(-1 if (e.delta > 0 or e.num == 4) else 1, "units")

    inner.bind("<Configure>", update)
    canvas.bind("<Configure>", lambda e: (canvas.itemconfigure(win, width=e.width), update()))
    canvas.bind("<Enter>", lambda e: [canvas.bind_all(s, wheel) for s in ("<MouseWheel>", "<Button-4>", "<Button-5>")])
    canvas.bind("<Leave>", lambda e: [canvas.unbind_all(s) for s in ("<MouseWheel>", "<Button-4>", "<Button-5>")])
    return inner


def stat_card(parent, name):
    card = ttk.Frame(parent, style="Card.TFrame", padding=(px(14), px(8)))
    card.pack(side="right", fill="x", expand=True, padx=px(4))
    name_lbl = ttk.Label(card, text=name, style="StatName.TLabel", anchor="e")
    name_lbl.pack(fill="x")
    val = ttk.Label(card, text="—", style="StatValue.TLabel", anchor="e")
    val.pack(fill="x")
    val.name_lbl = name_lbl
    return val


def lbl(parent, text, first=False, card=True):
    ttk.Label(parent, text=text, style="Card.TLabel" if card else "TLabel").pack(
        side="right", padx=(px(5), 0 if first else px(14)))


def set_combo(cb, var, values, default=None):
    cb["values"] = values
    if var.get() not in values:
        var.set(default if default is not None else (values[0] if values else ""))


class DatePicker(tk.Toplevel):
    """تقويم صغير لاختيار التاريخ."""
    def __init__(self, master, var, anchor, on_pick=None):
        super().__init__(master)
        self.withdraw()
        self.var, self.on_pick = var, on_pick
        self.title("اختر التاريخ")
        self.configure(bg=C["card"])
        self.resizable(False, False)
        self.transient(master.winfo_toplevel())
        d = parse_date(var.get()) or date.today()
        self.sel, self.y, self.m = d, d.year, d.month
        top = tk.Frame(self, bg=C["card"])
        top.pack(fill="x", padx=px(10), pady=(px(10), px(4)))
        nav = dict(bg=C["card"], fg=C["text"], bd=0, relief="flat", font=(FONT, 11), cursor="hand2",
                   activebackground=C["btn_active"], activeforeground=C["text"], width=3)
        tk.Button(top, text="▶", command=lambda: self.shift(-1), **nav).pack(side="right")
        tk.Button(top, text="◀", command=lambda: self.shift(1), **nav).pack(side="left")
        self.title_lbl = tk.Label(top, bg=C["card"], fg=C["text"], font=(FONT, 11, "bold"))
        self.title_lbl.pack(side="right", expand=True)
        self.grid_f = tk.Frame(self, bg=C["card"])
        self.grid_f.pack(padx=px(10), pady=px(4))
        bottom = tk.Frame(self, bg=C["card"])
        bottom.pack(fill="x", padx=px(10), pady=(0, px(10)))
        ttk.Button(bottom, text="اليوم", style="Small.TButton",
                   command=lambda: self.pick(date.today())).pack(side="right")
        self.bind("<Escape>", lambda e: self.destroy())
        self.draw()
        self.update_idletasks()
        x = anchor.winfo_rootx() + anchor.winfo_width() - self.winfo_reqwidth()
        y = anchor.winfo_rooty() + anchor.winfo_height() + px(4)
        self.geometry(f"+{max(0, x)}+{max(0, y)}")
        self.deiconify()
        self.grab_set()
        self.focus_set()

    def shift(self, delta):
        ym = ym_add(f"{self.y:04d}-{self.m:02d}", delta)
        self.y, self.m = map(int, ym.split("-"))
        self.draw()

    def draw(self):
        for w in self.grid_f.winfo_children():
            w.destroy()
        self.title_lbl.configure(text=f"{MONTHS_AR[self.m - 1]} {self.y}")
        for i, wd in enumerate(WEEKDAYS_SHORT):
            tk.Label(self.grid_f, text=wd, bg=C["card"], fg=C["muted"], font=(FONT, 8),
                     width=6).grid(row=0, column=6 - i, pady=(0, px(4)))
        offset = (date(self.y, self.m, 1).weekday() + 2) % 7  # السبت = 0
        today = date.today()
        for day in range(1, calendar.monthrange(self.y, self.m)[1] + 1):
            d = date(self.y, self.m, day)
            idx = offset + day - 1
            selected = d == self.sel
            bg = C["accent"] if selected else C["card"]
            fg = C["on_accent"] if selected else (C["accent"] if d == today else C["text"])
            cell = tk.Label(self.grid_f, text=str(day), bg=bg, fg=fg, width=4, pady=px(4),
                            cursor="hand2",
                            font=(FONT, 10, "bold" if d == today or selected else "normal"))
            cell.grid(row=idx // 7 + 1, column=6 - idx % 7, padx=1, pady=1)
            cell.bind("<Button-1>", lambda e, d=d: self.pick(d))
            if not selected:
                cell.bind("<Enter>", lambda e, c=cell: c.configure(bg=C["accent_soft"]))
                cell.bind("<Leave>", lambda e, c=cell: c.configure(bg=C["card"]))

    def pick(self, d):
        self.var.set(d.isoformat())
        self.destroy()
        if self.on_pick:
            self.on_pick()


def date_field(parent, var, on_pick=None, width=11):
    f = ttk.Frame(parent, style="Inner.TFrame")
    e = ttk.Entry(f, textvariable=var, width=width, justify="center")
    e.pack(side="right")
    b = ttk.Button(f, text="📅", style="Icon.TButton")
    b.configure(command=lambda: DatePicker(parent, var, b, on_pick))
    b.pack(side="right", padx=(px(3), 0))
    f.entry = e
    return f


class FormDialog(tk.Toplevel):
    """نافذة صغيرة بحقول إدخال. النتيجة في self.result (قائمة) أو None عند الإلغاء."""
    def __init__(self, master, title, fields, note=""):
        super().__init__(master)
        self.withdraw()
        self.title(title)
        self.configure(bg=C["bg"])
        self.resizable(False, False)
        if master.winfo_viewable():
            self.transient(master)
        self.result = None
        box = ttk.Frame(self, style="Card.TFrame", padding=px(20))
        box.pack(fill="both", expand=True, padx=px(12), pady=px(12))
        ttk.Label(box, text=title, style="Title.TLabel", anchor="e").pack(fill="x", pady=(0, px(8)))
        if note:
            ttk.Label(box, text=note, style="Muted.TLabel", anchor="e", justify="right",
                      wraplength=px(340)).pack(fill="x", pady=(0, px(8)))
        self.vars, first = [], None
        for label, secret, *default in fields:
            ttk.Label(box, text=label, style="Card.TLabel", anchor="e").pack(fill="x")
            v = tk.StringVar(value=default[0] if default else "")
            e = ttk.Entry(box, textvariable=v, show="•" if secret else "", justify="right", width=34)
            e.pack(fill="x", pady=(px(2), px(8)))
            e.bind("<Return>", lambda ev: self.ok())
            first = first or e
            self.vars.append(v)
        btns = ttk.Frame(box, style="Inner.TFrame")
        btns.pack(fill="x", pady=(px(6), 0))
        ttk.Button(btns, text="موافق", style="Accent.TButton", command=self.ok).pack(side="left")
        ttk.Button(btns, text="إلغاء", command=self.destroy).pack(side="left", padx=px(6))
        self.bind("<Escape>", lambda e: self.destroy())
        center_window(self, master)
        self.deiconify()
        first.focus_set()
        self.grab_set()
        self.wait_window()

    def ok(self):
        self.result = [v.get() for v in self.vars]
        self.destroy()


class LoginDialog(tk.Toplevel):
    def __init__(self, master, db):
        super().__init__(master)
        self.withdraw()
        self.db, self.ok = db, False
        self.title(APP_TITLE)
        self.configure(bg=C["bg"])
        self.resizable(False, False)
        box = ttk.Frame(self, style="Card.TFrame", padding=(px(36), px(28)))
        box.pack(padx=px(16), pady=px(16))
        tk.Label(box, text="🔒", bg=C["card"], fg=C["accent"], font=(FONT, 28)).pack()
        ttk.Label(box, text=APP_TITLE, style="Title.TLabel").pack(pady=(px(4), px(2)))
        ttk.Label(box, text="أدخل كلمة المرور للمتابعة", style="Muted.TLabel").pack(pady=(0, px(14)))
        self.v = tk.StringVar()
        e = ttk.Entry(box, textvariable=self.v, show="•", justify="center", width=28)
        e.pack(fill="x")
        e.bind("<Return>", lambda ev: self.check())
        self.err = ttk.Label(box, text="", style="Card.TLabel", foreground=C["danger"])
        self.err.pack(pady=px(6))
        hint = db.get_setting("pw_hint")
        if hint:
            ttk.Label(box, text=f"تلميح: {hint}", style="Muted.TLabel").pack(pady=(0, px(6)))
        ttk.Button(box, text="دخول", style="Accent.TButton", command=self.check).pack(fill="x")
        center_window(self)
        self.deiconify()
        e.focus_force()
        self.wait_window()

    def check(self):
        if self.db.check_password(self.v.get()):
            self.ok = True
            self.destroy()
        else:
            self.v.set("")
            self.err.configure(text="كلمة المرور غير صحيحة")


# ---------------------------------------------------------------- الرسوم البيانية
def _round_bar(canvas, x0, y0, x1, y1, color):
    r = min(px(5), (x1 - x0) / 2, max(y1 - y0, 0) / 2)
    if r < 2:
        canvas.create_rectangle(x0, y0, x1, y1, fill=color, outline="")
        return
    canvas.create_rectangle(x0, y0 + r, x1, y1, fill=color, outline="")
    canvas.create_rectangle(x0 + r, y0, x1 - r, y0 + r, fill=color, outline="")
    canvas.create_oval(x0, y0, x0 + 2 * r, y0 + 2 * r, fill=color, outline="")
    canvas.create_oval(x1 - 2 * r, y0, x1, y0 + 2 * r, fill=color, outline="")


def _short(v):
    return f"{v / 1000:.1f}k" if v >= 10000 else f"{v:,.0f}"


def draw_bars(canvas, labels, series, title=""):
    """series: [(الاسم، القيم، اللون)]. سلسلة واحدة = أعمدة مع إبراز الأعلى، أكثر = أعمدة مجمّعة."""
    canvas.delete("all")
    canvas.configure(bg=C["card"])
    w = max(canvas.winfo_width(), px(300))
    h = max(canvas.winfo_height(), px(140))
    canvas.create_text(w - px(16), px(16), text=title, anchor="e", fill=C["text"],
                       font=(FONT, 10, "bold"))
    allv = [v for _, vals, _ in series for v in vals]
    if not labels or not any(allv):
        canvas.create_text(w / 2, h / 2, text="لا توجد بيانات لعرضها", fill=C["muted"], font=(FONT, 10))
        return
    if len(series) > 1:  # مفتاح الألوان
        x = px(16)
        for name, _, color in series:
            canvas.create_rectangle(x, px(11), x + px(10), px(21), fill=color, outline="")
            t = canvas.create_text(x + px(14), px(16), text=name, anchor="w", fill=C["muted"],
                                   font=(FONT, 9))
            x = canvas.bbox(t)[2] + px(14)
    pad_l, pad_r, pad_t, pad_b = px(58), px(16), px(36), px(26)
    vmax = max(allv) or 1
    n, k = len(labels), len(series)
    plot_w, plot_h = w - pad_l - pad_r, h - pad_t - pad_b
    for i in range(5):
        y = pad_t + plot_h * i / 4
        canvas.create_line(pad_l, y, w - pad_r, y, fill=C["grid"])
        canvas.create_text(pad_l - px(6), y, text=_short(vmax * (4 - i) / 4), anchor="e",
                           font=(FONT, 8), fill=C["muted"])
    slot = plot_w / n
    group = max(min(slot * 0.66, px(40) * k), 2)
    bw = group / k
    imax = allv.index(max(allv)) if k == 1 else -1
    step = max(1, -(-n // 16))
    for i, lab in enumerate(labels):
        xc = pad_l + slot * i + slot / 2
        for j, (_, vals, color) in enumerate(series):
            v = vals[i]
            x0 = xc - group / 2 + j * bw
            y = pad_t + plot_h * (1 - v / vmax)
            col = (C["accent"] if i == imax else C["bar"]) if k == 1 else color
            if v > 0:
                _round_bar(canvas, x0 + (1 if k > 1 else 0), y, x0 + bw - (1 if k > 1 else 0),
                           pad_t + plot_h, col)
            if k == 1 and n <= 16 and v > 0:
                canvas.create_text(xc, y - px(7), text=_short(v), font=(FONT, 8), fill=C["text"])
        if i % step == 0:
            canvas.create_text(xc, pad_t + plot_h + px(12), text=str(lab)[:12], font=(FONT, 8),
                               fill=C["muted"])
    canvas.create_line(pad_l, pad_t + plot_h, w - pad_r, pad_t + plot_h, fill=C["axis"])


def draw_donut(canvas, items, title=""):
    canvas.delete("all")
    canvas.configure(bg=C["card"])
    w = max(canvas.winfo_width(), px(260))
    h = max(canvas.winfo_height(), px(140))
    canvas.create_text(w - px(16), px(16), text=title, anchor="e", fill=C["text"],
                       font=(FONT, 10, "bold"))
    items = sorted([(l, v) for l, v in items if v > 0], key=lambda x: -x[1])
    if not items:
        canvas.create_text(w / 2, h / 2, text="لا توجد بيانات لعرضها", fill=C["muted"], font=(FONT, 10))
        return
    if len(items) > 7:
        items = items[:6] + [("أخرى", sum(v for _, v in items[6:]))]
    total = sum(v for _, v in items)
    size = max(min(h - px(44), w * 0.42), px(60))
    x0, y0 = px(18), px(32) + (h - px(32) - size) / 2
    start = 90.0
    for i, (_, v) in enumerate(items):
        ext = -359.99 if len(items) == 1 else -360 * v / total
        canvas.create_arc(x0, y0, x0 + size, y0 + size, start=start, extent=ext,
                          fill=color_for(items[i][0], i), outline=C["card"], width=2,
                          style="pieslice")
        start += ext
    hole = size * 0.58
    cx, cy = x0 + size / 2, y0 + size / 2
    canvas.create_oval(cx - hole / 2, cy - hole / 2, cx + hole / 2, cy + hole / 2,
                       fill=C["card"], outline=C["card"])
    canvas.create_text(cx, cy, text=_short(total), font=(FONT, 10, "bold"), fill=C["text"])
    lx = w - px(16)
    line = min(px(20), (h - px(40)) / max(len(items), 1))
    ly = px(34) + max(0, (h - px(40) - line * len(items)) / 2)
    for i, (l, v) in enumerate(items):
        y = ly + i * line + line / 2
        canvas.create_rectangle(lx - px(10), y - px(5), lx, y + px(5),
                                fill=color_for(l, i), outline="")
        canvas.create_text(lx - px(16), y, text=l[:16], anchor="e", font=(FONT, 9), fill=C["text"])
        canvas.create_text(x0 + size + px(16), y, text=f"{v / total * 100:.0f}%", anchor="w",
                           font=(FONT, 9, "bold"), fill=C["muted"])


def draw_price_line(canvas, points, ref=None, title=""):
    """تطور السعر عبر الزمن مع خط متقطع لسعر الشراء المتوسط."""
    canvas.delete("all")
    canvas.configure(bg=C["card"])
    w = max(canvas.winfo_width(), px(300))
    h = max(canvas.winfo_height(), px(110))
    canvas.create_text(w - px(14), px(14), text=title, anchor="e", fill=C["text"], font=(FONT, 9, "bold"))
    if len(points) < 2:
        canvas.create_text(w / 2, h / 2 + px(6), text="يظهر الرسم بعد تسجيل سعرين على الأقل",
                           fill=C["muted"], font=(FONT, 9))
        return
    pad_l, pad_r, pad_t, pad_b = px(58), px(16), px(30), px(22)
    vals = [p for _, p in points] + ([ref] if ref else [])
    lo, hi = min(vals), max(vals)
    if hi - lo < 1e-9:
        lo, hi = lo * 0.95, hi * 1.05 + 1
    span = hi - lo
    lo, hi = lo - span * 0.1, hi + span * 0.1
    d0 = parse_date(points[0][0])
    days = max((parse_date(points[-1][0]) - d0).days, 1)
    pw, ph = w - pad_l - pad_r, h - pad_t - pad_b
    X = lambda d: pad_l + pw * (parse_date(d) - d0).days / days
    Y = lambda v: pad_t + ph * (1 - (v - lo) / (hi - lo))
    for i in range(3):
        v = lo + (hi - lo) * i / 2
        canvas.create_line(pad_l, Y(v), w - pad_r, Y(v), fill=C["grid"])
        canvas.create_text(pad_l - px(6), Y(v), text=_short(v) if v >= 100 else f"{v:.2f}", anchor="e",
                           font=(FONT, 8), fill=C["muted"])
    if ref:
        canvas.create_line(pad_l, Y(ref), w - pad_r, Y(ref), fill=C["warn"], dash=(4, 3))
        canvas.create_text(pad_l + px(4), Y(ref) - px(7), text="سعر الشراء", anchor="w", font=(FONT, 8),
                           fill=C["warn"])
    coords = [c for d, p in points for c in (X(d), Y(p))]
    canvas.create_line(*coords, fill=C["accent"], width=2, smooth=False)
    for d, p in points:
        canvas.create_oval(X(d) - 3, Y(p) - 3, X(d) + 3, Y(p) + 3, fill=C["accent"], outline=C["card"])
    canvas.create_text(pad_l, h - px(9), text=points[0][0], anchor="w", font=(FONT, 8), fill=C["muted"])
    canvas.create_text(w - pad_r, h - px(9), text=points[-1][0], anchor="e", font=(FONT, 8), fill=C["muted"])


def make_canvas(parent, height, func):
    """لوحة رسم تُعاد رسمها تلقائياً عند تغيير الحجم."""
    cv = tk.Canvas(parent, height=px(height), bg=C["card"], highlightthickness=1,
                   highlightbackground=C["border"])
    cv.draw_args = None
    cv.pending = None

    def redraw(_e=None):
        if cv.draw_args is not None and cv.winfo_exists():
            func(cv, *cv.draw_args)

    def on_resize(_e):
        if cv.pending:
            cv.after_cancel(cv.pending)
        cv.pending = cv.after(60, redraw)

    def show(*args):
        cv.draw_args = args
        cv.after(30, redraw)

    cv.bind("<Configure>", on_resize)
    cv.show = show
    return cv


def merge_summary(stats):
    names = {"expenses": "مصروفات", "income": "دخل", "transfers": "تحويلات", "asset_tx": "عمليات استثمار",
             "loans": "ديون", "loan_payments": "دفعات سداد", "recurring": "عمليات متكررة", "projects": "مشاريع",
             "categories": "تصنيفات", "subcategories": "أصناف", "accounts": "حسابات", "assets": "أصول",
             "asset_prices": "تحديثات أسعار", "zakat_records": "سجلات زكاة"}
    added = [f"{names[t]}: {n}" for t, (n, _, _) in stats.items() if n]
    upd = sum(u for _, u, _ in stats.values())
    dele = sum(d for _, _, d in stats.values())
    lines = [("أُضيف — " + "، ".join(added)) if added else "لا توجد سجلات جديدة."]
    if upd:
        lines.append(f"عدد السجلات المحدَّثة: {upd}")
    if dele:
        lines.append(f"عدد السجلات المحذوفة (حُذفت على الجهاز الآخر): {dele}")
    return "\n".join(lines)


# ---------------------------------------------------------------- التطبيق
class ExpensesApp(tk.Tk):
    def __init__(self, db):
        super().__init__()
        self.db = db
        self.closed = False
        self.withdraw()
        self.title(APP_TITLE)
        set_app_icon(self)
        self.theme_dark = theme_is_dark(db.get_setting("theme"))
        apply_theme(self, self.theme_dark)
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        w, h = min(px(1380), int(sw * 0.96)), min(px(800), int(sh * 0.9))
        self.geometry(f"{w}x{h}+{(sw - w) // 2}+{max(0, (sh - h) // 3)}")
        self.minsize(min(px(1020), w), min(px(660), h))
        if db.has_password() and not LoginDialog(self, db).ok:
            self.closed = True
            self.destroy()
            return
        added = db.apply_recurring()
        self.build_ui()
        self.deiconify()
        msgs = [f"تم تسجيل {added} عملية متكررة مستحقة تلقائياً"] if added else []
        today = date.today().isoformat()
        overdue = sum(1 for l in db.loans() if l[5] and l[5] < today and l[4] - l[8] > 0.005)
        if overdue:
            msgs.append(f"⚠ لديك {overdue} دين تجاوز موعد استحقاقه (صفحة أموالي)")
        if msgs:
            self.toast("   •   ".join(msgs), 10000)
        self.after(1500, self.check_zakat)
        self.bind_all("<Control-KeyPress>", self.on_ctrl_key)
        self.bind_all("<F5>", lambda e: self.on_tab_change())
        self.after(30000, self.watch_theme)
        self.update_ready = None   # (رقم البناء، مسار ملف التثبيت) بعد تنزيله والتحقق منه
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.after(4000, self.check_updates)
        if not db.get_setting("onboarded"):
            if db.counts()["expenses"] or db.counts()["income"] or db.get_setting("currency"):
                db.set_setting("onboarded", "1")  # مستخدم قديم لديه بيانات
            else:
                self.after(300, self.first_run)

    # ------------------------------------------------------------ البناء العام
    NAV = [
        ("home", "🏠", "الرئيسية", None),
        (None, None, "الحركات", None),
        ("exp", "💸", "المصروفات", "Ctrl+N"),
        ("inc", "💵", "الدخل", "Ctrl+I"),
        (None, None, "التقارير", None),
        ("month", "📅", "الملخص الشهري", None),
        ("rep", "📊", "التقارير", None),
        (None, None, "التخطيط", None),
        ("cat", "🏷", "التصنيفات والميزانيات", None),
        ("rec", "🔁", "المتكررة", None),
        ("proj", "🏗", "المشاريع", None),
        (None, None, "الأموال", None),
        ("wealth", "💼", "أموالي", None),
        ("zakat", "🤲", "الزكاة والصدقة", None),
    ]

    def build_ui(self, select="home"):
        for w in self.winfo_children():
            w.destroy()
        self.editing_id = self.editing_inc = self.editing_rec = None
        self.sel_cat = self.sel_proj = None
        self.sel_acc = self.sel_asset = self.sel_loan = None
        self.acc_combos = []
        self.search_entries = {}

        header = tk.Frame(self, bg=C["header"], height=px(54))
        header.pack(fill="x")
        header.pack_propagate(False)
        tk.Label(header, text="  💰  " + APP_TITLE, bg=C["header"], fg=C["header_text"],
                 font=(FONT, 14, "bold")).pack(side="right", padx=px(14))
        today = date.today()
        tk.Label(header, text=today_label(today),
                 bg=C["header"], fg=C["header_muted"], font=(FONT, 10)).pack(side="left", padx=px(18))
        self.btn_lock = tk.Button(header, text="🔒 قفل", bg=C["header"], fg=C["header_muted"], bd=0,
                                  relief="flat", font=(FONT, 10), cursor="hand2", command=self.lock,
                                  activebackground=C["header"], activeforeground=C["header_text"])
        if self.db.has_password():
            self.btn_lock.pack(side="left", padx=px(4))
        self.lbl_update = tk.Label(header, text="", bg=C["header"], fg="#fbbf24", font=(FONT, 10, "bold"),
                                   cursor="hand2")
        self.lbl_update.bind("<Button-1>", lambda e: self.on_update_click())
        self.lbl_toast = tk.Label(header, text="", bg=C["header"], fg=C["success"], font=(FONT, 10))
        self.lbl_toast.pack(side="left", expand=True)
        if getattr(self, "update_text", ""):
            self.lbl_update.configure(text=self.update_text)
            self.lbl_update.pack(side="left", padx=px(10), before=self.lbl_toast)

        body = tk.Frame(self, bg=C["bg"])
        body.pack(fill="both", expand=True)
        self.build_sidebar(body)
        self.nb = ttk.Notebook(body, style="Pages.TNotebook")
        self.nb.pack(side="right", fill="both", expand=True, padx=(px(10), px(12)), pady=(px(8), px(12)))
        self.tab_refresh = {}
        self.pages = {}
        for key, build, refresh in (
            ("home", self.build_home_tab, self.refresh_home),
            ("exp", self.build_expenses_tab, self.refresh_expenses),
            ("inc", self.build_income_tab, self.refresh_income),
            ("month", self.build_monthly_tab, self.refresh_monthly),
            ("rep", self.build_reports_tab, self.run_report),
            ("cat", self.build_categories_tab, self.reload_categories),
            ("rec", self.build_recurring_tab, self.refresh_recurring),
            ("proj", self.build_projects_tab, self.refresh_projects),
            ("wealth", self.build_wealth_tab, self.refresh_wealth),
            ("zakat", self.build_zakat_tab, self.refresh_zakat),
            ("set", self.build_settings_tab, self.refresh_settings),
        ):
            f = ttk.Frame(self.nb, padding=(px(4), px(4)))
            self.nb.add(f, text=key)
            build(f)
            self.tab_refresh[str(f)] = refresh
            self.pages[key] = f
        self.reload_accounts()
        self.reload_categories()
        self.reload_projects_combo()
        self.nb.select(self.pages.get(select, select) if isinstance(select, str) else select)
        self.on_tab_change()
        self.nb.bind("<<NotebookTabChanged>>", self.on_tab_change)

    def build_sidebar(self, parent):
        side = tk.Frame(parent, bg=C["card"], width=px(225), highlightthickness=1,
                        highlightbackground=C["border"])
        side.pack(side="right", fill="y")
        side.pack_propagate(False)
        self.nav_items = {}

        def item(key, icon, text, hint, pack_side="top"):
            row = tk.Frame(side, bg=C["card"], cursor="hand2")
            row.pack(side=pack_side, fill="x", padx=px(8), pady=px(1))
            bar = tk.Frame(row, bg=C["card"], width=px(4))
            bar.pack(side="right", fill="y")
            ico = tk.Label(row, text=icon, bg=C["card"], fg=C["text"], font=(FONT, 11), width=2)
            ico.pack(side="right", padx=(px(6), 0), pady=px(6))
            name = tk.Label(row, text=text, bg=C["card"], fg=C["text"], font=(FONT, 10), anchor="e")
            name.pack(side="right", padx=(px(6), 0), fill="x", expand=True)
            widgets = [row, ico, name]
            if hint:
                h = tk.Label(row, text=hint, bg=C["card"], fg=C["muted"], font=(FONT, 7))
                h.pack(side="left", padx=px(4))
                widgets.append(h)
            for w in widgets:
                w.bind("<Button-1>", lambda e, k=key: self.go(k))
                w.bind("<Enter>", lambda e, k=key: self.paint_nav(k, hover=True))
                w.bind("<Leave>", lambda e, k=key: self.paint_nav(k))
            self.nav_items[key] = (widgets, bar, name)

        tk.Frame(side, bg=C["card"], height=px(8)).pack(fill="x")
        for key, icon, text, hint in self.NAV:
            if key is None:
                tk.Label(side, text=text, bg=C["card"], fg=C["muted"], font=(FONT, 8, "bold"),
                         anchor="e").pack(fill="x", padx=px(18), pady=(px(10), px(2)))
            else:
                item(key, icon, text, hint)
        item("set", "⚙", "الإعدادات", None, pack_side="bottom")
        tk.Frame(side, bg=C["border"], height=1).pack(side="bottom", fill="x", padx=px(12), pady=px(4))
        tk.Label(side, text="Ctrl+F بحث   •   Ctrl+E تصدير\nCtrl+1…9 التنقل   •   F5 تحديث", bg=C["card"],
                 fg=C["muted"], font=(FONT, 7), justify="center").pack(side="bottom", pady=(0, px(4)))

    def current_page(self):
        cur = self.nb.select()
        return next((k for k, f in self.pages.items() if str(f) == cur), None)

    def paint_nav(self, key, hover=False):
        if key not in self.nav_items:
            return
        widgets, bar, name = self.nav_items[key]
        active = key == self.current_page()
        bg = C["accent_soft"] if active else (C["tab_active"] if hover else C["card"])
        for w in widgets:
            w.configure(bg=bg)
        name.configure(fg=C["accent"] if active else C["text"],
                       font=(FONT, 10, "bold") if active else (FONT, 10))
        bar.configure(bg=C["accent"] if active else bg)

    def go(self, key):
        if key in self.pages:
            self.nb.select(self.pages[key])

    def on_tab_change(self, _e=None):
        fn = self.tab_refresh.get(self.nb.select())
        if fn:
            fn()
        for k in getattr(self, "nav_items", {}):
            self.paint_nav(k)

    # ------------------------------------------------------------ اختصارات لوحة المفاتيح
    WIN_KEYS = {78: "n", 73: "i", 70: "f", 69: "e", **{48 + i: str(i) for i in range(10)}}

    def on_ctrl_key(self, e):
        k = (e.keysym or "").lower()
        if sys.platform.startswith("win"):
            k = self.WIN_KEYS.get(e.keycode, k)  # يعمل حتى مع لوحة المفاتيح العربية
        if k == "n":
            self.quick_add("exp")
        elif k == "i":
            self.quick_add("inc")
        elif k == "f":
            page = self.current_page()
            if page not in self.search_entries:
                page = "exp"
                self.go(page)
            ent = self.search_entries[page]
            ent.focus_set()
            ent.select_range(0, "end")
        elif k == "e":
            getter = {"exp": self.data_expenses, "inc": self.data_income, "month": self.data_monthly,
                      "rep": lambda: self.report_data, "proj": self.data_project,
                      "wealth": self.data_wealth, "zakat": self.data_zakat}.get(self.current_page())
            if getter:
                self.export("xlsx", getter)
            else:
                self.toast("التصدير متاح في صفحات المصروفات والدخل والتقارير والملخص والمشاريع وأموالي والزكاة")
        elif k.isdigit():
            keys = [n[0] for n in self.NAV if n[0]] + ["set"]
            i = 9 if k == "0" else int(k) - 1
            if i < len(keys):
                self.go(keys[i])
        else:
            return None
        return "break"

    def quick_add(self, page):
        self.go(page)
        if page == "exp":
            if self.editing_id:
                self.clear_form(keep=True)
            self.e_amount.focus_set()
        else:
            if self.editing_inc:
                self.clear_income_form(keep=True)
            self.e_iamount.focus_set()

    def tree_menu(self, tree, items):
        """قائمة الزر الأيمن على صفوف الجدول."""
        menu = tk.Menu(self, tearoff=0)
        for label, cmd in items:
            if label is None:
                menu.add_separator()
            else:
                menu.add_command(label=label, command=cmd)

        def popup(e):
            row = tree.identify_row(e.y)
            if not row:
                return
            if row not in tree.selection():
                tree.selection_set(row)
            tree.focus(row)
            try:
                menu.tk_popup(e.x_root, e.y_root)
            finally:
                menu.grab_release()

        tree.bind("<Button-3>", popup)
        if sys.platform == "darwin":
            tree.bind("<Button-2>", popup)

    # ------------------------------------------------------------ المظهر التلقائي
    def watch_theme(self):
        if not self.winfo_exists():
            return
        self.after(30000, self.watch_theme)
        if (self.db.get_setting("theme") or "auto") == "auto":
            dark = system_dark()
            if dark != self.theme_dark:
                self.reload_all(select=self.current_page() or "home")

    # ------------------------------------------------------------ التحقق من التحديثات
    def check_updates(self, manual=False):
        """يبحث عن نسخة أحدث، وفي النسخة المثبّتة ينزّلها في الخلفية ويتحقق منها، فتُثبَّت عند الإغلاق."""
        build = app_build()
        if build is None and not manual:
            return  # تشغيل من الملف المصدري: لا يوجد رقم إصدار
        if not manual and self.db.get_setting("update_check", "1") != "1":
            return
        if self.update_ready:
            if manual:
                self.ask_apply_update()
            return
        installed = installed_dir() is not None
        result = []

        def work():
            try:
                info = fetch_latest_release()
                path = None
                if info and installed and build is not None and info["build"] and info["build"] > build:
                    path = download_update(info)
                result.append((info, path))
            except Exception as ex:   # لا إنترنت، أو ملف لا يطابق بصمته
                result.append(ex)

        if manual and installed:
            self.toast("جارٍ البحث عن تحديث…")
        threading.Thread(target=work, daemon=True).start()

        def poll(n=0):
            if not self.winfo_exists():
                return
            if not result and n < 1200:   # حتى 5 دقائق للتنزيل
                return self.after(250, lambda: poll(n + 1))
            res = result[0] if result else None
            if not isinstance(res, tuple):
                if manual:
                    messagebox.showwarning(APP_TITLE, "تعذر التحقق من التحديثات أو تنزيلها.\n"
                                                      "تأكد من الاتصال بالإنترنت ثم حاول مرة أخرى."
                                           + (f"\n\n{res}" if isinstance(res, ValueError) else ""))
                return
            info, path = res
            latest = info["build"] if info else None
            if path:
                self.update_ready = (latest, path)
                self.show_update_label(f"✅ التحديث 1.0.{latest} جاهز — اضغط لإعادة التشغيل والتحديث، "
                                       "أو يُثبَّت عند إغلاق البرنامج")
                if manual:
                    self.ask_apply_update()
            elif isinstance(latest, int) and build is not None and latest > build:
                # غير مثبّت بملف التثبيت (نسخة قديمة أو مجلد منسوخ): التنزيل من صفحة الإصدارات
                self.show_update_label(f"🆕 تتوفر نسخة جديدة 1.0.{latest} — اضغط للتنزيل")
                if manual and messagebox.askyesno(APP_TITLE, f"تتوفر نسخة جديدة (1.0.{latest}).\n"
                                                             f"نسختك الحالية: 1.0.{build}\n\nفتح صفحة التنزيل الآن؟"):
                    webbrowser.open(RELEASES_PAGE)
            elif manual:
                messagebox.showinfo(APP_TITLE, "لديك أحدث نسخة." if build is not None else
                                    f"أحدث نسخة منشورة: 1.0.{latest}\n(أنت تشغّل البرنامج من الملف المصدري)")

        poll()

    def show_update_label(self, text):
        self.update_text = text
        self.lbl_update.configure(text=text)
        if not self.lbl_update.winfo_ismapped():
            self.lbl_update.pack(side="left", padx=px(10), before=self.lbl_toast)

    def on_update_click(self):
        if self.update_ready:
            self.ask_apply_update()
        else:
            webbrowser.open(RELEASES_PAGE)

    def ask_apply_update(self):
        if messagebox.askyesno(APP_TITLE, f"التحديث 1.0.{self.update_ready[0]} جاهز.\n\n"
                                          "يُغلق البرنامج ويُثبَّت التحديث، ثم يُفتح من جديد خلال ثوانٍ.\n"
                                          "بياناتك لا تتأثر، وتُحفظ منها نسخة احتياطية قبل التثبيت.\n\n"
                                          "التحديث الآن؟"):
            self.apply_update(relaunch=True)

    def apply_update(self, relaunch):
        """يشغّل ملف التثبيت بصمت ثم يُغلق البرنامج؛ ينتظر ملف التثبيت حتى يُغلق قبل استبدال ملفاته."""
        _build, path = self.update_ready
        self.update_ready = None
        try:
            self.db.auto_backup()
        except Exception:
            pass
        try:
            flags = 0x00000008 | 0x00000200 if sys.platform.startswith("win") else 0   # DETACHED + NEW_GROUP
            subprocess.Popen(update_command(path, relaunch), creationflags=flags, close_fds=True)
        except OSError as ex:
            if relaunch:
                messagebox.showerror(APP_TITLE, f"تعذر تشغيل التحديث:\n{ex}")
                return
        try:
            self.db.conn.close()
        except Exception:
            pass
        self.destroy()

    def on_close(self):
        try:
            self.db.daily_backup()   # نسخة احتياطية تلقائية مرة في اليوم
        except Exception:
            pass   # لا يمنع فشلُ النسخ إغلاقَ البرنامج، ويظهر التنبيه في الرئيسية عند التشغيل القادم
        if self.update_ready and os.path.exists(self.update_ready[1]):
            self.apply_update(relaunch=False)   # تثبيت صامت بعد الإغلاق، دون إعادة الفتح
        else:
            self.destroy()

    # ------------------------------------------------------------ معالج البدء
    def save_opening_rows(self, rows):
        """يحفظ الأرصدة الافتتاحية من المعالج: الصف الأول هو الحساب الافتراضي، والبقية حسابات جديدة."""
        today = date.today().isoformat()
        kinds = {v: k for k, v in ACCOUNT_KINDS.items()}
        existing = {a[1]: a for a in self.db.accounts()}
        for i, (v_name, v_kind, v_amt) in enumerate(rows):
            name = v_name.get().strip()
            try:
                bal = parse_amount(v_amt.get()) if v_amt.get().strip() not in ("", "0") else 0.0
            except ValueError:
                bal = 0.0
            kind = kinds.get(v_kind.get(), "other")
            if i == 0:
                aid = self.db.default_account()
                a = next(r for r in self.db.accounts() if r[0] == aid)
                self.db.update_account(aid, name or a[1], kind, bal, today if abs(bal - a[3]) > 0.005 else a[4], a[5] or "")
            elif name and name not in existing:
                self.db.add_account(name, kind, bal, today)
                existing[name] = True

    def first_run(self):
        if not self.winfo_exists():
            return
        w = tk.Toplevel(self)
        w.title("مرحباً بك")
        w.configure(bg=C["card"])
        w.resizable(False, False)
        w.transient(self)
        set_app_icon(w)
        v_cur = tk.StringVar(value=self.db.get_setting("currency", "") or DEFAULT_CURRENCY)
        # الأرصدة الافتتاحية: حساب «النقد» الموجود + أي حسابات أخرى (بنك، محفظة...)
        first = next((r for r in self.db.accounts() if r[0] == self.db.default_account()), None)
        kind_labels = list(ACCOUNT_KINDS.values())
        acc_rows = [(tk.StringVar(value=first[1] if first else "النقد"),
                     tk.StringVar(value=ACCOUNT_KINDS.get(first[2], "نقد") if first else "نقد"),
                     tk.StringVar(value=f"{first[3]:g}" if first and first[3] else ""))]
        v_theme = tk.StringVar(value=THEME_LABELS.get(self.db.get_setting("theme") or "auto"))
        steps = []
        box = tk.Frame(w, bg=C["card"], padx=px(28), pady=px(22))
        box.pack(fill="both", expand=True)
        dots = tk.Label(box, bg=C["card"], fg=C["accent"], font=(FONT, 12))
        dots.pack(anchor="center")
        title = tk.Label(box, bg=C["card"], fg=C["text"], font=(FONT, 15, "bold"))
        title.pack(anchor="e", pady=(px(8), px(4)))
        desc = tk.Label(box, bg=C["card"], fg=C["muted"], font=(FONT, 10), justify="right",
                        wraplength=px(420), anchor="e")
        desc.pack(anchor="e", fill="x")
        holder = tk.Frame(box, bg=C["card"], height=px(70))
        holder.pack(fill="x", pady=px(14))
        btns = tk.Frame(box, bg=C["card"])
        btns.pack(fill="x")
        state = {"i": 0}

        def finish(skip=False):
            if not skip:
                self.db.set_setting("currency", v_cur.get().strip())
                self.db.set_setting("theme", THEME_VALUES.get(v_theme.get(), "auto"))
                self.save_opening_rows(acc_rows)
            elif not self.db.get_setting("currency"):
                self.db.set_setting("currency", DEFAULT_CURRENCY)   # العملة الافتراضية: الدينار الليبي
            self.db.set_setting("onboarded", "1")
            w.destroy()
            self.reload_all(select="home")
            if not skip:
                self.toast("✓ جاهز! أضف أول مصروف بالضغط على Ctrl+N", 10000)

        def show(i):
            state["i"] = i
            for c in holder.winfo_children():
                c.destroy()
            for c in btns.winfo_children():
                c.destroy()
            dots.configure(text="  ".join("●" if j == i else "○" for j in range(3)))
            t, d, build = steps[i]
            title.configure(text=t)
            desc.configure(text=d)
            focus = build(holder)
            nxt = ttk.Button(btns, text="ابدأ الاستخدام ✓" if i == 2 else "التالي ←", style="Accent.TButton",
                             command=(lambda: finish()) if i == 2 else (lambda: show(i + 1)))
            nxt.pack(side="left")
            if i:
                ttk.Button(btns, text="→ السابق", command=lambda: show(i - 1)).pack(side="left", padx=px(6))
            ttk.Button(btns, text="تخطي", style="Small.TButton", command=lambda: finish(skip=True)).pack(side="right")
            w.bind("<Return>", lambda e: nxt.invoke())
            if focus:
                focus.focus_set()

        def step_currency(h):
            tk.Label(h, text="العملة:", bg=C["card"], fg=C["text"], font=(FONT, 10)).pack(side="right")
            cb = ttk.Combobox(h, textvariable=v_cur, width=12, justify="center",
                              values=CURRENCY_CHOICES)
            cb.pack(side="right", padx=px(8))
            tk.Label(h, text="المظهر:", bg=C["card"], fg=C["text"], font=(FONT, 10)).pack(side="right",
                                                                                         padx=(px(16), 0))
            ttk.Combobox(h, textvariable=v_theme, state="readonly", width=18, justify="right",
                         values=list(THEME_LABELS.values())).pack(side="right", padx=px(8))
            return cb

        def step_balance(h):
            head = tk.Frame(h, bg=C["card"])
            head.pack(fill="x")
            for txt, wd in (("الحساب", 18), ("النوع", 16), ("الرصيد الآن", 14)):
                tk.Label(head, text=txt, bg=C["card"], fg=C["muted"], font=(FONT, 9), width=wd,
                         anchor="e").pack(side="right", padx=px(3))
            rows_box = tk.Frame(h, bg=C["card"])
            rows_box.pack(fill="x")
            entries = []

            def draw():
                for c in rows_box.winfo_children():
                    c.destroy()
                entries.clear()
                for v_name, v_kind, v_amt in acc_rows:
                    r = tk.Frame(rows_box, bg=C["card"])
                    r.pack(fill="x", pady=px(3))
                    ttk.Entry(r, textvariable=v_name, width=18, justify="right").pack(side="right", padx=px(3))
                    ttk.Combobox(r, textvariable=v_kind, state="readonly", width=14, justify="right",
                                 values=kind_labels).pack(side="right", padx=px(3))
                    e = ttk.Entry(r, textvariable=v_amt, width=14, justify="center")
                    e.pack(side="right", padx=px(3))
                    entries.append(e)
                add_btn.configure(state="normal" if len(acc_rows) < 6 else "disabled")
                w.update_idletasks()

            def add_row():
                n = len(acc_rows)
                acc_rows.append((tk.StringVar(value="البنك" if n == 1 else ""),
                                 tk.StringVar(value="حساب مصرفي" if n == 1 else "محفظة إلكترونية"),
                                 tk.StringVar()))
                draw()
                entries[-1].focus_set()

            add_btn = ttk.Button(h, text="+ حساب آخر (بنك، محفظة...)", style="Small.TButton", command=add_row)
            add_btn.pack(anchor="e", pady=(px(6), 0))
            draw()
            return entries[0]

        def step_done(h):
            tk.Label(h, text="• Ctrl+N لإضافة مصروف بسرعة، و Ctrl+I لإضافة دخل\n"
                             "• الصفحة الرئيسية تعرض ملخص شهرك ومقارنته بالشهر الماضي\n"
                             "• يمكنك استخدام التطبيق على الهاتف ودمج البيانات من الإعدادات",
                     bg=C["card"], fg=C["text"], font=(FONT, 10), justify="right").pack(anchor="e")
            return None

        steps.extend([
            ("مرحباً بك في المدير المالي الشخصي 👋", "خطوتان سريعتان لتجهيز التطبيق. اختر عملتك أولاً "
             "(يمكنك تغيير كل شيء لاحقاً من الإعدادات).", step_currency),
            ("أرصدتك الافتتاحية", "اكتب المبلغ الموجود الآن في كل حساب: النقد معك، ورصيد البنك، والمحفظة. "
             "هذا «رصيد افتتاحي» تبدأ منه حساباتك من اليوم، ولا يُحسب دخلاً ولا يظهر في التقارير. "
             "ويمكنك تعديله لاحقاً من «أموالي ← الحسابات والأرصدة».", step_balance),
            ("كل شيء جاهز ✓", "بعض النصائح للبداية:", step_done),
        ])
        w.protocol("WM_DELETE_WINDOW", lambda: finish(skip=True))
        show(0)
        center_window(w, self)
        w.grab_set()

    def toast(self, text, ms=6000):
        self.lbl_toast.configure(text=text)
        lt = self.lbl_toast
        self.after(ms, lambda: lt.winfo_exists() and lt.configure(text=""))

    def lock(self):
        self.withdraw()
        if LoginDialog(self, self.db).ok:
            self.deiconify()
        else:
            self.destroy()

    def money(self, amount):
        cur = self.db.get_setting("currency", "")
        return f"{fmt(amount)} {cur}".strip()

    def month_nav(self, parent, var, callback):
        lbl(parent, "الشهر:", first=True, card=False)
        e = ttk.Entry(parent, textvariable=var, width=8, justify="center")
        e.pack(side="right")
        e.bind("<Return>", lambda ev: callback())

        def shift(k):
            s = var.get().strip()
            var.set(ym_add(s if valid_ym(s) else date.today().strftime("%Y-%m"), k))
            callback()

        ttk.Button(parent, text="▶", style="Icon.TButton", command=lambda: shift(-1)).pack(side="right", padx=(px(3), 0))
        ttk.Button(parent, text="◀", style="Icon.TButton", command=lambda: shift(1)).pack(side="right", padx=(px(2), 0))
        ttk.Button(parent, text="الكل", style="Small.TButton",
                   command=lambda: (var.set(""), callback())).pack(side="right", padx=(px(4), 0))

    def month_filter(self, var):
        m = var.get().strip()
        if not m:
            return None, None
        if not valid_ym(m):
            messagebox.showerror(APP_TITLE, "صيغة الشهر غير صحيحة. استخدم YYYY-MM أو اتركه فارغاً لكل الأشهر.")
            raise ValueError
        return month_range(m)

    def export_button(self, parent, getter, kinds=("csv", "xlsx", "pdf")):
        mb = ttk.Menubutton(parent, text="تصدير")
        menu = tk.Menu(mb, tearoff=0)
        labels = {"csv": "ملف CSV", "xlsx": "ملف Excel (xlsx)", "pdf": "تقرير للطباعة / PDF"}
        for k in kinds:
            menu.add_command(label=labels[k], command=lambda k=k: self.export(k, getter))
        mb["menu"] = menu
        return mb

    # ------------------------------------------------------------ الصفحة الرئيسية
    def build_home_tab(self, t):
        top = ttk.Frame(t)
        top.pack(fill="x", pady=(0, px(8)))
        self.lbl_hello = ttk.Label(top, style="Big.TLabel", anchor="e")
        self.lbl_hello.pack(side="right")
        ttk.Button(top, text="＋ مصروف  (Ctrl+N)", style="Accent.TButton",
                   command=lambda: self.quick_add("exp")).pack(side="left")
        ttk.Button(top, text="＋ دخل  (Ctrl+I)", command=lambda: self.quick_add("inc")).pack(side="left",
                                                                                         padx=px(6))
        self.home_alerts = ttk.Frame(t)
        self.home_alerts.pack(fill="x")

        cards = ttk.Frame(t)
        cards.pack(fill="x", pady=(0, px(10)))
        self.home_cards = {}
        for key, name in (("exp", "مصروفات هذا الشهر"), ("inc", "دخل هذا الشهر"), ("net", "صافي الشهر"),
                          ("worth", "صافي ثروتك")):
            card = ttk.Frame(cards, style="Card.TFrame", padding=(px(14), px(8)))
            card.pack(side="right", fill="both", expand=True, padx=px(4))
            ttk.Label(card, text=name, style="StatName.TLabel", anchor="e").pack(fill="x")
            val = ttk.Label(card, text="—", style="StatValue.TLabel", anchor="e")
            val.pack(fill="x")
            sub = ttk.Label(card, text="", style="Muted.TLabel", anchor="e")
            sub.pack(fill="x")
            self.home_cards[key] = (val, sub)

        charts = ttk.Frame(t)
        charts.pack(fill="x")
        charts.columnconfigure(0, weight=1, uniform="h")
        charts.columnconfigure(1, weight=1, uniform="h")
        self.home_donut = make_canvas(charts, 175, draw_donut)
        self.home_donut.grid(row=0, column=1, sticky="nsew", padx=(px(5), 0))
        self.home_bars = make_canvas(charts, 175, draw_bars)
        self.home_bars.grid(row=0, column=0, sticky="nsew", padx=(0, px(5)))

        lists = ttk.Frame(t)
        lists.pack(fill="both", expand=True, pady=(px(10), 0))
        lists.columnconfigure(0, weight=1, uniform="h")
        lists.columnconfigure(1, weight=1, uniform="h")
        lists.rowconfigure(1, weight=1)
        ttk.Label(lists, text="آخر العمليات", style="Big.TLabel", anchor="e").grid(row=0, column=1, sticky="e")
        ttk.Label(lists, text="ميزانيات هذا الشهر", style="Big.TLabel", anchor="e").grid(row=0, column=0,
                                                                                          sticky="e")
        fr, self.tree_recent = make_tree(lists, ("التاريخ", "المبلغ", "البيان", "ملاحظة"), (90, 95, 170, 170),
                                         height=4)
        fr.grid(row=1, column=1, sticky="nsew", padx=(px(5), 0), pady=(px(4), 0))
        self.tree_recent.bind("<Double-1>", lambda e: self.open_recent())
        fr, self.tree_hbud = make_tree(lists, ("التصنيف", "المصروف", "الميزانية", "النسبة"), (170, 95, 95, 70),
                                       height=4)
        fr.grid(row=1, column=0, sticky="nsew", padx=(0, px(5)), pady=(px(4), 0))
        self.tree_hbud.bind("<Double-1>", lambda e: self.go("cat"))

    def refresh_home(self):
        today = date.today()
        ym = today.strftime("%Y-%m")
        start, end = month_range(ym)
        hour = datetime.now().hour
        greet = "صباح الخير" if 4 <= hour < 12 else "مساء الخير"
        self.lbl_hello.configure(text=f"{greet} 👋   هذا ملخص {MONTHS_AR[today.month - 1]} {today.year}")

        exp = self.db.sum_expenses(start, end)
        inc = self.db.sum_income(start, end)
        net = inc - exp
        cur, old, pct = month_compare(lambda a, b: self.db.sum_expenses(a, b, exc=0), today)
        v, sub = self.home_cards["exp"]
        v.configure(text=self.money(exp))
        sub.configure(text=compare_text(pct),
                      foreground=C["muted"] if pct is None else C["success"] if pct < 0 else C["danger"])
        v, sub = self.home_cards["inc"]
        v.configure(text=self.money(inc), foreground=C["success"] if inc else C["text"])
        sub.configure(text=f"المتوسط اليومي للمصروف: {fmt(exp / today.day)}", foreground=C["muted"])
        v, sub = self.home_cards["net"]
        v.configure(text=self.money(net), foreground=C["danger"] if net < 0 else C["text"])
        sub.configure(text=f"نسبة الادخار: {net / inc * 100:.0f}%" if inc else "لم يُسجَّل دخل هذا الشهر",
                      foreground=C["muted"])
        nw = self.db.net_worth()
        v, sub = self.home_cards["worth"]
        v.configure(text=self.money(nw["net"]), foreground=C["danger"] if nw["net"] < 0 else C["text"])
        sub.configure(text=f"نقد: {_short(nw['cash'])}   •   استثمار: {_short(nw['invest'])}", foreground=C["muted"])

        cats = self.db.report_by_category(start, end)
        self.home_donut.show([(c[0], c[2]) for c in cats], "مصروفات الشهر حسب التصنيف")
        months = [ym_add(ym, k) for k in range(-5, 1)]
        ie, ii = [], []
        for m in months:
            a, b = month_range(m)
            ie.append(self.db.sum_expenses(a, b))
            ii.append(self.db.sum_income(a, b))
        self.home_bars.show([MONTHS_AR[int(m[5:]) - 1] for m in months],
                            [("المصروفات", ie, CHART_COLORS[0]), ("الدخل", ii, "#10b981")],
                            "آخر 6 أشهر")

        self.tree_recent.clear()
        self.recent_rows = {}
        rows = [("exp", r[0], r[1], r[2], with_icon(r[3]) + (f" / {r[4]}" if r[4] else ""), r[6])
                for r in self.db.expenses()[:12]]
        rows += [("inc", r[0], r[1], r[2], "💵  " + r[3], r[4]) for r in self.db.income()[:12]]
        rows.sort(key=lambda r: (r[2], r[1]), reverse=True)
        for kind, rid, d, amt, what, note in rows[:12]:
            iid = self.tree_recent.add((d, ("+" if kind == "inc" else "−") + fmt(amt), what, note or ""),
                                       tags=("in",) if kind == "inc" else ())
            self.recent_rows[iid] = (kind, rid)

        self.tree_hbud.clear()
        spent = self.db.category_spent(start, end)
        alerts = []
        budget = self.db.get_budget()
        total_reg = self.db.sum_expenses(start, end, exc=0)
        if budget > 0:
            r = total_reg / budget
            self.tree_hbud.add(("الميزانية العامة", fmt(total_reg), fmt(budget), f"{r * 100:.0f}%"),
                               tags=("over",) if r > 1 else ("near",) if r >= 0.8 else ("total",))
            if r > 1:
                alerts.append(("danger", f"⛔ تجاوزت الميزانية الشهرية العامة بـ {self.money(total_reg - budget)}"))
            elif r >= 0.8:
                alerts.append(("warn", f"⚠ صرفت {r * 100:.0f}% من الميزانية الشهرية العامة"))
        n_bud = 0
        for cid, name, b, _nec in sorted(self.db.categories(), key=lambda c: -(spent.get(c[0], 0) / c[2]
                                                                                 if c[2] else -1)):
            if b <= 0:
                continue
            n_bud += 1
            sp = spent.get(cid, 0)
            r = sp / b
            self.tree_hbud.add((with_icon(name), fmt(sp), fmt(b), f"{r * 100:.0f}%"),
                               tags=("over",) if r > 1 else ("near",) if r >= 0.8 else ())
            if r > 1:
                alerts.append(("danger", f"⛔ تجاوزت ميزانية «{name}»"))
        if not budget and not n_bud:
            self.tree_hbud.add(("لم تُحدَّد ميزانيات بعد — انقر مرتين لتحديدها", "", "", ""), tags=("sub",))
        overdue = sum(1 for l in self.db.loans() if l[5] and l[5] < today.isoformat() and l[4] - l[8] > 0.005)
        if overdue:
            alerts.append(("warn", f"⚠ لديك {overdue} دين تجاوز موعد استحقاقه (صفحة أموالي)"))
        if not any(a[3] for a in self.db.accounts()):
            alerts.append(("warn", "💰 سجّل الرصيد الافتتاحي لحساباتك (أموالي ← الحسابات والأرصدة) — "
                                   "لا تسجّله دخلاً، حتى لا يتضخم دخلك في التقارير"))
        if self.db.get_setting("auto_backup_error"):
            alerts.append(("warn", "💾 تعذّر الوصول إلى مجلد النسخ الاحتياطية الذي اخترته، فحُفظت النسخة في المجلد الافتراضي"))
        last_bk = self.db.get_setting("last_backup")
        if self.db.counts()["expenses"] > 20 and (not last_bk or last_bk < (today - timedelta(days=30)).isoformat()):
            alerts.append(("muted", "💾 لم تحفظ نسخة احتياطية منذ أكثر من شهر (الإعدادات ← النسخ الاحتياطي)"))
        for w in self.home_alerts.winfo_children():
            w.destroy()
        for kind, text in alerts[:3]:
            ttk.Label(self.home_alerts, text=text, anchor="e", style="TLabel",
                      foreground=C["danger"] if kind == "danger" else C["warn"] if kind == "warn" else C["muted"]
                      ).pack(fill="x", pady=(0, px(4)))

    def open_recent(self):
        sel = self.tree_recent.selection()
        if not sel:
            return
        kind, rid = self.recent_rows[sel[0]]
        tree, rows, edit = ((self.tree_exp, "exp_rows", self.edit_selected) if kind == "exp"
                            else (self.tree_inc, "inc_rows", self.edit_income))
        if kind == "exp":
            self.f_month.set("")
            self.f_cat.set(ALL), self.f_nec.set(ALL), self.f_exc.set(ALL), self.f_text.set("")
        else:
            self.i_month.set("")
            self.i_text.set("")
        self.go(kind)
        (self.refresh_expenses if kind == "exp" else self.refresh_income)()
        for iid, r in getattr(self, rows).items():
            if r[0] == rid:
                tree.selection_set(iid)
                tree.see(iid)
                edit()
                break

    # ------------------------------------------------------------ تبويب المصروفات
    def build_expenses_tab(self, t):
        self.v_date = tk.StringVar(value=date.today().isoformat())
        self.v_amount, self.v_cat, self.v_sub = tk.StringVar(), tk.StringVar(), tk.StringVar(value=NONE_SUB)
        self.v_nec, self.v_note = tk.StringVar(), tk.StringVar()   # الضرورة تُحدَّد مع كل مصروف

        form = ttk.LabelFrame(t, text=" إدخال مصروف ")
        form.pack(fill="x")
        r1 = ttk.Frame(form, style="Inner.TFrame")
        r1.pack(fill="x")
        lbl(r1, "التاريخ", first=True)
        df = date_field(r1, self.v_date)
        df.pack(side="right")
        lbl(r1, "المبلغ")
        self.e_amount = ttk.Entry(r1, textvariable=self.v_amount, width=11, justify="right")
        self.e_amount.pack(side="right")
        lbl(r1, "التصنيف")
        self.cb_cat = ttk.Combobox(r1, textvariable=self.v_cat, state="readonly", width=14, justify="right")
        self.cb_cat.pack(side="right")
        lbl(r1, "الصنف")
        self.cb_sub = ttk.Combobox(r1, textvariable=self.v_sub, state="readonly", width=14, justify="right")
        self.cb_sub.pack(side="right")
        lbl(r1, "الضرورة")
        self.cb_nec = ttk.Combobox(r1, textvariable=self.v_nec, state="readonly", width=9, justify="right",
                                   values=list(NEC_VALUES))
        self.cb_nec.pack(side="right")
        self.cb_cat.bind("<<ComboboxSelected>>", lambda e: self.on_exp_cat_change(True))

        r2 = ttk.Frame(form, style="Inner.TFrame")
        r2.pack(fill="x", pady=(px(10), 0))
        self.btn_save = ttk.Button(r2, text="إضافة", style="Accent.TButton", command=self.save_expense)
        self.btn_save.pack(side="left")
        self.btn_cancel = ttk.Button(r2, text="إلغاء التعديل", command=self.clear_form)
        self.v_proj, self.v_exc = tk.StringVar(value=NONE_SUB), tk.IntVar(value=0)
        lbl(r2, "المشروع", first=True)
        self.cb_proj = ttk.Combobox(r2, textvariable=self.v_proj, state="readonly", width=15, justify="right")
        self.cb_proj.pack(side="right")
        self.cb_proj.bind("<<ComboboxSelected>>", lambda e: self.on_proj_change())
        self.chk_exc = ttk.Checkbutton(r2, text="مصروف استثنائي", variable=self.v_exc, style="Card.TCheckbutton")
        self.chk_exc.pack(side="right", padx=(0, px(14)))
        self.v_acc = tk.StringVar()
        lbl(r2, "الحساب")
        self.acc_combo(r2, self.v_acc, 11).pack(side="right")
        lbl(r2, "ملاحظة")
        ne = ttk.Entry(r2, textvariable=self.v_note, justify="right")
        ne.pack(side="right", fill="x", expand=True, padx=(px(12), 0))
        for w in (df.entry, self.e_amount, ne):
            w.bind("<Return>", lambda e: self.save_expense())

        flt = ttk.Frame(t, padding=(0, px(12), 0, px(8)))
        flt.pack(fill="x")
        self.f_month = tk.StringVar(value=date.today().strftime("%Y-%m"))
        self.f_cat, self.f_nec, self.f_text = tk.StringVar(value=ALL), tk.StringVar(value=ALL), tk.StringVar()
        self.f_exc = tk.StringVar(value=ALL)
        self.month_nav(flt, self.f_month, self.refresh_expenses)
        lbl(flt, "التصنيف:", card=False)
        self.cb_fcat = ttk.Combobox(flt, textvariable=self.f_cat, state="readonly", width=11, justify="right")
        self.cb_fcat.pack(side="right")
        lbl(flt, "الضرورة:", card=False)
        cbn = ttk.Combobox(flt, textvariable=self.f_nec, state="readonly", width=8, justify="right",
                           values=[ALL] + list(NEC_VALUES))
        cbn.pack(side="right")
        lbl(flt, "النوع:", card=False)
        cbe = ttk.Combobox(flt, textvariable=self.f_exc, state="readonly", width=9, justify="right",
                           values=[ALL] + list(EXC_VALUES))
        cbe.pack(side="right")
        lbl(flt, "بحث:", card=False)
        se = ttk.Entry(flt, textvariable=self.f_text, width=9, justify="right")
        se.pack(side="right")
        for w in (self.cb_fcat, cbn, cbe):
            w.bind("<<ComboboxSelected>>", lambda e: self.refresh_expenses())
        se.bind("<Return>", lambda e: self.refresh_expenses())
        se.bind("<KeyRelease>", lambda e: self.debounce("exp_search", self.refresh_expenses))
        self.search_entries["exp"] = se
        self.export_button(flt, self.data_expenses).pack(side="left")

        bottom = ttk.Frame(t)
        bottom.pack(side="bottom", fill="x", pady=(px(10), 0))
        ttk.Button(bottom, text="حذف المحدد", style="Danger.TButton", command=self.delete_expense).pack(side="left")
        ttk.Button(bottom, text="تعديل المحدد", command=self.edit_selected).pack(side="left", padx=px(6))
        self.lbl_exp_total = ttk.Label(bottom, style="Big.TLabel", anchor="e")
        self.lbl_exp_total.pack(side="right")
        self.budget_row = ttk.Frame(t)
        self.budget_row.pack(side="bottom", fill="x", pady=(px(8), 0))
        self.lbl_exp_split = ttk.Label(self.budget_row, style="MutedBg.TLabel")
        self.lbl_exp_split.pack(side="left")
        self.budget_box = ttk.Frame(self.budget_row)
        self.lbl_budget = ttk.Label(self.budget_box, anchor="e")
        self.lbl_budget.pack(side="right", padx=(0, px(8)))
        self.pb_budget = ttk.Progressbar(self.budget_box, length=px(220), maximum=100,
                                         style="Budget.Horizontal.TProgressbar")
        self.pb_budget.pack(side="right")

        frame, self.tree_exp = make_tree(
            t, ("التاريخ", "المبلغ", "التصنيف", "الصنف", "الضرورة", "ملاحظة"),
            (100, 100, 130, 130, 90, 330), height=6)
        frame.pack(fill="both", expand=True)
        self.tree_exp.bind("<Double-1>", lambda e: self.edit_selected())
        self.tree_exp.bind("<Delete>", lambda e: self.delete_expense())
        self.tree_menu(self.tree_exp, [("✏  تعديل", self.edit_selected),
                                       ("⧉  تكرار (نسخة جديدة بتاريخ اليوم)", self.duplicate_expense),
                                       (None, None), ("🗑  حذف", self.delete_expense)])

    def on_exp_cat_change(self, user=False):
        info = self.cat_info.get(self.v_cat.get())
        subs = sorted(self.sub_map.get(info[0], {})) if info else []
        set_combo(self.cb_sub, self.v_sub, [NONE_SUB] + subs, NONE_SUB)

    def reload_projects_combo(self):
        rows = self.db.projects()
        self.proj_map = {r[1]: r[0] for r in rows}
        values = [NONE_SUB] + [r[1] for r in rows if not r[4]]
        if self.v_proj.get() in self.proj_map and self.v_proj.get() not in values:
            values.append(self.v_proj.get())  # مشروع مغلق أثناء تعديل دفعة قديمة
        set_combo(self.cb_proj, self.v_proj, values, NONE_SUB)
        self.on_proj_change()

    def on_proj_change(self):
        if self.v_proj.get() != NONE_SUB:
            self.v_exc.set(1)
            self.chk_exc.state(["disabled"])
        else:
            self.chk_exc.state(["!disabled"])

    def save_expense(self):
        d = parse_date(self.v_date.get())
        if not d:
            return messagebox.showerror(APP_TITLE, "صيغة التاريخ غير صحيحة.\nاستخدم: YYYY-MM-DD أو اختره من التقويم 📅")
        try:
            amount = parse_amount(self.v_amount.get())
        except ValueError:
            return messagebox.showerror(APP_TITLE, "أدخل مبلغاً صحيحاً أكبر من صفر.")
        info = self.cat_info.get(self.v_cat.get())
        if not info:
            return messagebox.showerror(APP_TITLE, "اختر تصنيفاً.")
        cid = info[0]
        sid = self.sub_map.get(cid, {}).get(self.v_sub.get())
        if self.v_nec.get() not in NEC_VALUES:
            messagebox.showerror(APP_TITLE, "حدّد الضرورة: ضروري أم غير ضروري؟")
            return self.cb_nec.focus_set()
        nec = NEC_VALUES[self.v_nec.get()]
        note = self.v_note.get().strip()
        pid = self.proj_map.get(self.v_proj.get())
        exc = 1 if pid else self.v_exc.get()
        acc = self.acc_map.get(self.v_acc.get())
        if self.editing_id:
            self.db.update_expense(self.editing_id, d.isoformat(), amount, cid, sid, nec, note, exc, pid, acc)
        else:
            self.db.add_expense(d.isoformat(), amount, cid, sid, nec, note, exc=exc, pid=pid, acc=acc)
            self.check_budgets(d, cid, amount, exc, pid)
        self.clear_form(keep=True)
        self.refresh_expenses()
        self.e_amount.focus_set()

    def check_budgets(self, d, cid, amount, exc=0, pid=None):
        """تنبيه عند تجاوز 80% أو 100% من الميزانية (مرة واحدة عند العبور).
        المصروفات الاستثنائية لا تُحسب في الميزانيات الشهرية، ودفعات المشاريع تُقارن بميزانية المشروع."""
        start, end = month_range(d.strftime("%Y-%m"))
        msgs = []
        if exc:
            checks = []
            if pid:
                p = self.db.conn.execute("SELECT name, budget FROM projects WHERE id=?", (pid,)).fetchone()
                checks.append((f"ميزانية مشروع {p[0]}", p[1], self.db.sum_expenses(project=pid)))
        else:
            checks = [(f"ميزانية {self.cat_name(cid)} لهذا الشهر", self.cat_budget(cid),
                       self.db.sum_expenses(start, end, cid, exc=0)),
                      ("الميزانية الشهرية العامة", self.db.get_budget(), self.db.sum_expenses(start, end, exc=0))]
        for name, budget, spent in checks:
            if budget <= 0:
                continue
            before = spent - amount
            if before <= budget < spent:
                msgs.append(f"⛔ تجاوزت «{name}»:\nصرفت {self.money(spent)} من أصل {self.money(budget)}")
            elif before < budget * 0.8 <= spent <= budget:
                msgs.append(f"⚠️ اقتربت من «{name}»: صرفت {spent / budget:.0%}\n"
                            f"({self.money(spent)} من أصل {self.money(budget)})")
        if msgs:
            messagebox.showwarning(APP_TITLE, "\n\n".join(msgs))

    def clear_form(self, keep=False):
        self.editing_id = None
        if not keep:
            self.v_date.set(date.today().isoformat())
        self.v_amount.set("")
        self.v_note.set("")
        self.v_nec.set("")
        self.v_exc.set(0)
        self.v_proj.set(NONE_SUB)
        self.reload_projects_combo()
        self.btn_save.configure(text="إضافة")
        self.btn_cancel.pack_forget()

    def edit_selected(self):
        sel = self.tree_exp.selection()
        if not sel:
            return
        r = self.exp_rows[sel[0]]
        self.editing_id = r[0]
        self.v_date.set(r[1])
        self.v_amount.set(f"{r[2]:g}")
        self.v_cat.set(r[3])
        self.on_exp_cat_change()
        self.v_sub.set(r[4] or NONE_SUB)
        self.v_nec.set(NEC_LABELS[r[5]])
        self.v_note.set(r[6] or "")
        self.v_exc.set(r[10])
        self.v_proj.set(r[12] or NONE_SUB)
        if r[14]:
            self.v_acc.set(r[14])
        self.reload_projects_combo()
        self.btn_save.configure(text="حفظ التعديل")
        self.btn_cancel.pack(side="left", padx=px(6), after=self.btn_save)
        self.e_amount.focus_set()

    def duplicate_expense(self):
        if not self.tree_exp.selection():
            return
        self.edit_selected()
        self.editing_id = None
        self.v_date.set(date.today().isoformat())
        self.btn_save.configure(text="إضافة")
        self.btn_cancel.pack_forget()
        self.toast("نسخة جديدة جاهزة بتاريخ اليوم — عدّل ما تريد ثم اضغط «إضافة»")

    def debounce(self, key, fn, ms=350):
        jobs = self.__dict__.setdefault("_jobs", {})
        if jobs.get(key):
            self.after_cancel(jobs[key])
        jobs[key] = self.after(ms, fn)

    def delete_expense(self):
        sel = self.tree_exp.selection()
        if not sel or not messagebox.askyesno(APP_TITLE, f"حذف {len(sel)} من المصروفات المحددة؟"):
            return
        for iid in sel:
            self.db.delete_expense(self.exp_rows[iid][0])
        self.clear_form(keep=True)
        self.refresh_expenses()

    def expense_filter(self):
        start, end = self.month_filter(self.f_month)
        info = self.cat_info.get(self.f_cat.get())
        return (start, end, info[0] if info else None, NEC_VALUES.get(self.f_nec.get()),
                self.f_text.get().strip() or None, EXC_VALUES.get(self.f_exc.get()))

    def refresh_expenses(self):
        try:
            f = self.expense_filter()
        except ValueError:
            return
        if self.editing_id is None:
            self.reload_projects_combo()
        rows = self.db.expenses(*f)
        self.tree_exp.clear()
        self.exp_rows = {}
        for r in rows:
            note = ("🔁 " if r[9] else "") + (f"🏗 {r[12]} — " if r[12] else "★ " if r[10] else "") + (r[6] or "")
            iid = self.tree_exp.add((r[1], fmt(r[2]), with_icon(r[3]), r[4] or NONE_SUB, NEC_LABELS[r[5]], note),
                                    tags=("exc",) if r[10] else ())
            self.exp_rows[iid] = r
        total = sum(r[2] for r in rows)
        nec = sum(r[2] for r in rows if r[5])
        exc = sum(r[2] for r in rows if r[10])
        self.lbl_exp_total.configure(
            text=f"العمليات: {len(rows)}   •   الإجمالي: {self.money(total)}"
                 + (f"   •   منها استثنائي: {fmt(exc)}" if exc else ""))
        self.lbl_exp_split.configure(text=f"ضروري: {fmt(nec)}   •   غير ضروري: {fmt(total - nec)}")
        self.update_budget(f)

    def update_budget(self, f):
        """شريط الميزانية الشهرية العامة (المصروفات العادية فقط، بدون الاستثنائية)."""
        budget = self.db.get_budget()
        start, end, cid, nec, text, _exc = f
        if budget <= 0 or not start or cid or nec is not None or text:
            self.budget_box.pack_forget()
            return
        total = self.db.sum_expenses(start, end, exc=0)
        pct = total / budget * 100
        left = budget - total
        over = left < 0
        self.pb_budget.configure(value=min(pct, 100),
                                 style="Over.Horizontal.TProgressbar" if over else "Budget.Horizontal.TProgressbar")
        self.lbl_budget.configure(
            foreground=C["danger"] if over else C["muted"],
            text=(f"تجاوزت الميزانية بـ {self.money(-left)}" if over
                  else f"المتبقي من الميزانية: {self.money(left)} ({pct:.0f}%)")
                 + ("  — دون المصروفات الاستثنائية" if self.db.sum_expenses(start, end, exc=1) else ""))
        self.budget_box.pack(side="right")

    def data_expenses(self):
        f = self.expense_filter()
        rows = self.db.expenses(*f)
        total = sum(r[2] for r in rows)
        nec = sum(r[2] for r in rows if r[5])
        exc = sum(r[2] for r in rows if r[10])
        m = self.f_month.get().strip()
        return dict(
            name="expenses", title="كشف المصروفات", subtitle=ym_label(m) if m else "كل الأشهر",
            cards=[("عدد العمليات", str(len(rows))), ("الإجمالي", self.money(total)),
                   ("منها استثنائي", self.money(exc)),
                   ("ضروري", self.money(nec)), ("غير ضروري", self.money(total - nec))],
            tables=[dict(title="المصروفات",
                         header=["التاريخ", "المبلغ", "التصنيف", "الصنف", "الضرورة", "النوع", "المشروع",
                                 "الحساب", "ملاحظة"],
                         rows=[(r[1], r[2], r[3], r[4], NEC_LABELS[r[5]], "استثنائي" if r[10] else "عادي",
                                r[12], r[14], r[6]) for r in rows])])

    # ------------------------------------------------------------ تبويب الدخل
    def build_income_tab(self, t):
        self.v_idate = tk.StringVar(value=date.today().isoformat())
        self.v_iamount, self.v_isource, self.v_inote = tk.StringVar(), tk.StringVar(), tk.StringVar()
        form = ttk.LabelFrame(t, text=" إدخال دخل ")
        form.pack(fill="x")
        r1 = ttk.Frame(form, style="Inner.TFrame")
        r1.pack(fill="x")
        self.btn_isave = ttk.Button(r1, text="إضافة", style="Accent.TButton", command=self.save_income)
        self.btn_isave.pack(side="left")
        self.btn_icancel = ttk.Button(r1, text="إلغاء التعديل", command=self.clear_income_form)
        lbl(r1, "التاريخ", first=True)
        df = date_field(r1, self.v_idate)
        df.pack(side="right")
        lbl(r1, "المبلغ")
        self.e_iamount = ttk.Entry(r1, textvariable=self.v_iamount, width=11, justify="right")
        self.e_iamount.pack(side="right")
        lbl(r1, "المصدر")
        self.cb_isource = ttk.Combobox(r1, textvariable=self.v_isource, width=14, justify="right")
        self.cb_isource.pack(side="right")
        self.v_iacc = tk.StringVar()
        lbl(r1, "الحساب")
        self.acc_combo(r1, self.v_iacc, 11).pack(side="right")
        lbl(r1, "ملاحظة")
        ne = ttk.Entry(r1, textvariable=self.v_inote, justify="right")
        ne.pack(side="right", fill="x", expand=True, padx=(px(12), 0))
        for w in (df.entry, self.e_iamount, self.cb_isource, ne):
            w.bind("<Return>", lambda e: self.save_income())
        r2 = ttk.Frame(form, style="Inner.TFrame")
        r2.pack(fill="x", pady=(px(6), 0))
        self.v_izk = tk.StringVar(value=INCOME_ZAKAT_KINDS["new"])
        ttk.Combobox(r2, textvariable=self.v_izk, state="readonly", width=34, justify="right",
                     values=list(INCOME_ZAKAT_KINDS.values())).pack(side="left")
        ttk.Label(r2, text="للزكاة:", style="Card.TLabel").pack(side="left", padx=(0, px(5)))
        ttk.Label(r2, text="أمثلة على المصادر: راتب، عمل حر، مكافأة، إيجار، أرباح",
                  style="Muted.TLabel", anchor="e").pack(side="right")

        flt = ttk.Frame(t, padding=(0, px(12), 0, px(8)))
        flt.pack(fill="x")
        self.i_month, self.i_text = tk.StringVar(value=date.today().strftime("%Y-%m")), tk.StringVar()
        self.month_nav(flt, self.i_month, self.refresh_income)
        lbl(flt, "بحث:", card=False)
        se = ttk.Entry(flt, textvariable=self.i_text, width=14, justify="right")
        se.pack(side="right")
        se.bind("<Return>", lambda e: self.refresh_income())
        se.bind("<KeyRelease>", lambda e: self.debounce("inc_search", self.refresh_income))
        self.search_entries["inc"] = se
        self.export_button(flt, self.data_income).pack(side="left")

        stats = ttk.Frame(t)
        stats.pack(fill="x", pady=(0, px(10)))
        self.si_inc = stat_card(stats, "الدخل")
        self.si_exp = stat_card(stats, "المصروفات")
        self.si_net = stat_card(stats, "الصافي (المتبقي)")
        self.si_rate = stat_card(stats, "نسبة الادخار")

        bottom = ttk.Frame(t)
        bottom.pack(side="bottom", fill="x", pady=(px(10), 0))
        ttk.Button(bottom, text="حذف المحدد", style="Danger.TButton", command=self.delete_income).pack(side="left")
        ttk.Button(bottom, text="تعديل المحدد", command=self.edit_income).pack(side="left", padx=px(6))
        self.lbl_inc_count = ttk.Label(bottom, style="MutedBg.TLabel", anchor="e")
        self.lbl_inc_count.pack(side="right")
        frame, self.tree_inc = make_tree(t, ("التاريخ", "المبلغ", "المصدر", "الحساب", "ملاحظة"),
                                         (110, 120, 190, 130, 330), height=5)
        frame.pack(fill="both", expand=True)
        self.tree_inc.bind("<Double-1>", lambda e: self.edit_income())
        self.tree_inc.bind("<Delete>", lambda e: self.delete_income())
        self.tree_menu(self.tree_inc, [("✏  تعديل", self.edit_income),
                                       ("⧉  تكرار (نسخة جديدة بتاريخ اليوم)", self.duplicate_income),
                                       (None, None), ("🗑  حذف", self.delete_income)])

    def save_income(self):
        d = parse_date(self.v_idate.get())
        if not d:
            return messagebox.showerror(APP_TITLE, "صيغة التاريخ غير صحيحة.")
        try:
            amount = parse_amount(self.v_iamount.get())
        except ValueError:
            return messagebox.showerror(APP_TITLE, "أدخل مبلغاً صحيحاً أكبر من صفر.")
        source = self.v_isource.get().strip()
        if not source:
            return messagebox.showerror(APP_TITLE, "اكتب مصدر الدخل (مثال: راتب).")
        acc = self.acc_map.get(self.v_iacc.get())
        zk = next((k for k, v in INCOME_ZAKAT_KINDS.items() if v == self.v_izk.get()), "new")
        if self.editing_inc:
            self.db.update_income(self.editing_inc, d.isoformat(), amount, source, self.v_inote.get().strip(), acc)
            iid = self.editing_inc
        else:
            iid = self.db.add_income(d.isoformat(), amount, source, self.v_inote.get().strip(), acc=acc)
        self.db.set_zakat_fields("income", iid, zakat_kind=zk)
        self.clear_income_form(keep=True)
        self.refresh_income()

    def clear_income_form(self, keep=False):
        self.editing_inc = None
        if not keep:
            self.v_idate.set(date.today().isoformat())
        self.v_iamount.set("")
        self.v_inote.set("")
        self.v_izk.set(INCOME_ZAKAT_KINDS["new"])
        self.btn_isave.configure(text="إضافة")
        self.btn_icancel.pack_forget()

    def edit_income(self):
        sel = self.tree_inc.selection()
        if not sel:
            return
        r = self.inc_rows[sel[0]]
        self.editing_inc = r[0]
        self.v_idate.set(r[1])
        self.v_iamount.set(f"{r[2]:g}")
        self.v_isource.set(r[3])
        self.v_inote.set(r[4] or "")
        if r[7]:
            self.v_iacc.set(r[7])
        self.v_izk.set(INCOME_ZAKAT_KINDS.get(self.db.zakat_fields("income", r[0])[0], INCOME_ZAKAT_KINDS["new"]))
        self.btn_isave.configure(text="حفظ التعديل")
        self.btn_icancel.pack(side="left", padx=px(6), after=self.btn_isave)

    def duplicate_income(self):
        if not self.tree_inc.selection():
            return
        self.edit_income()
        self.editing_inc = None
        self.v_idate.set(date.today().isoformat())
        self.btn_isave.configure(text="إضافة")
        self.btn_icancel.pack_forget()
        self.toast("نسخة جديدة جاهزة بتاريخ اليوم — عدّل ما تريد ثم اضغط «إضافة»")

    def delete_income(self):
        sel = self.tree_inc.selection()
        if not sel or not messagebox.askyesno(APP_TITLE, f"حذف {len(sel)} من عمليات الدخل المحددة؟"):
            return
        for iid in sel:
            self.db.delete_income(self.inc_rows[iid][0])
        self.clear_income_form(keep=True)
        self.refresh_income()

    def refresh_income(self):
        try:
            start, end = self.month_filter(self.i_month)
        except ValueError:
            return
        self.cb_isource["values"] = self.db.income_sources()
        rows = self.db.income(start, end, self.i_text.get().strip() or None)
        self.tree_inc.clear()
        self.inc_rows = {}
        for r in rows:
            iid = self.tree_inc.add((r[1], fmt(r[2]), r[3], r[7], ("🔁 " if r[5] else "") + (r[4] or "")))
            self.inc_rows[iid] = r
        inc = self.db.sum_income(start, end)
        exp = self.db.sum_expenses(start, end)
        net = inc - exp
        self.si_inc.configure(text=self.money(inc), foreground=C["success"])
        self.si_exp.configure(text=self.money(exp))
        self.si_net.configure(text=self.money(net), foreground=C["danger"] if net < 0 else C["text"])
        self.si_rate.configure(text=f"{net / inc * 100:.0f}%" if inc else "—",
                               foreground=C["danger"] if net < 0 else C["text"])
        self.lbl_inc_count.configure(text=f"عدد عمليات الدخل: {len(rows)}")

    def data_income(self):
        start, end = self.month_filter(self.i_month)
        rows = self.db.income(start, end, self.i_text.get().strip() or None)
        inc, exp = self.db.sum_income(start, end), self.db.sum_expenses(start, end)
        m = self.i_month.get().strip()
        return dict(
            name="income", title="كشف الدخل", subtitle=ym_label(m) if m else "كل الأشهر",
            cards=[("الدخل", self.money(inc)), ("المصروفات", self.money(exp)),
                   ("الصافي", self.money(inc - exp))],
            tables=[dict(title="الدخل", header=["التاريخ", "المبلغ", "المصدر", "الحساب", "ملاحظة"],
                         rows=[(r[1], r[2], r[3], r[7], r[4]) for r in rows])])

    # ------------------------------------------------------------ تبويب الملخص الشهري
    def build_monthly_tab(self, t):
        top = ttk.Frame(t)
        top.pack(fill="x", pady=(0, px(10)))
        lbl(top, "السنة:", first=True, card=False)
        self.v_year = tk.StringVar(value=str(date.today().year))
        self.cb_year = ttk.Combobox(top, textvariable=self.v_year, width=8, state="readonly")
        self.cb_year.pack(side="right")
        self.cb_year.bind("<<ComboboxSelected>>", lambda e: self.refresh_monthly())
        self.export_button(top, self.data_monthly).pack(side="left")
        stats = ttk.Frame(t)
        stats.pack(fill="x", pady=(0, px(10)))
        self.sm_inc = stat_card(stats, "دخل السنة")
        self.sm_exp = stat_card(stats, "مصروفات السنة")
        self.sm_exc = stat_card(stats, "منها استثنائية")
        self.sm_net = stat_card(stats, "الصافي")
        self.sm_inv = stat_card(stats, "المحوَّل للاستثمار")
        self.sm_unnec = stat_card(stats, "غير الضروري")
        self.month_canvas = make_canvas(t, 180, draw_bars)
        self.month_canvas.pack(side="bottom", fill="x", pady=(px(10), 0))
        self.month_holder = ttk.Frame(t)
        self.month_holder.pack(fill="both", expand=True)

    def refresh_monthly(self):
        set_combo(self.cb_year, self.v_year, self.db.years())
        d = self.monthly_data()
        for w in self.month_holder.winfo_children():
            w.destroy()
        frame, tree = make_tree(self.month_holder, d["header"],
                                [85, 100, 100, 100, 100, 110, 95, 95] + [90] * len(d["cats"]),
                                height=6, hscroll=True)
        frame.pack(fill="both", expand=True)
        for r in d["rows"]:
            tree.add([r[0]] + [fmt(v) if v else "-" for v in r[1:]],
                     tags=("over",) if r[4] < 0 else ())
        tree.add([d["total"][0]] + [fmt(v) for v in d["total"][1:]], tags=("total",))
        tree.after(50, lambda: tree.xview_moveto(1.0))  # البدء من اليمين (عمود الشهر)
        tot = d["total"]
        self.sm_inc.configure(text=self.money(tot[1]), foreground=C["success"])
        self.sm_exp.configure(text=self.money(tot[2]))
        self.sm_exc.configure(text=self.money(tot[3]), foreground=C["exc"] if tot[3] else C["text"])
        self.sm_net.configure(text=self.money(tot[4]), foreground=C["danger"] if tot[4] < 0 else C["text"])
        self.sm_inv.configure(text=self.money(tot[5]))
        self.sm_unnec.configure(text=f"{tot[7] / tot[2] * 100:.0f}% من المصروفات" if tot[2] else "—")
        regular = [r[2] - r[3] for r in d["rows"]]
        series = [("المصروفات العادية", regular, CHART_COLORS[0])]
        if tot[3]:
            series.append(("الاستثنائية", [r[3] for r in d["rows"]], "#8b5cf6"))
        series.append(("الدخل", [r[1] for r in d["rows"]], "#10b981"))
        self.month_canvas.show(MONTHS_AR, series, f"الدخل والمصروفات لسنة {self.v_year.get()}")

    def monthly_data(self):
        """الصف: الشهر، الدخل، المصروفات، منها استثنائي، الصافي، ضروري، غير ضروري، ثم التصنيفات."""
        year = self.v_year.get()
        cat, nec, inc, exc, inv = self.db.monthly(year)
        cats = sorted({c for _, c in cat})
        rows = []
        for m in range(1, 13):
            exp = sum(cat.get((m, c), 0) for c in cats)
            i = inc.get(m, 0)
            rows.append([MONTHS_AR[m - 1], i, exp, exc.get(m, 0), i - exp, inv.get(m, 0), nec.get((m, 1), 0),
                         nec.get((m, 0), 0)] + [cat.get((m, c), 0) for c in cats])
        total = ["الإجمالي"] + [sum(r[j] for r in rows) for j in range(1, len(rows[0]))]
        return dict(cats=cats, rows=rows, total=total,
                    header=["الشهر", "الدخل", "المصروفات", "منها استثنائي", "الصافي", "المحوَّل للاستثمار",
                            "ضروري", "غير ضروري"] + cats)

    def data_monthly(self):
        d = self.monthly_data()
        tot = d["total"]
        return dict(
            name=f"monthly_{self.v_year.get()}", title=f"الملخص الشهري لسنة {self.v_year.get()}",
            subtitle="الدخل والمصروفات موزعة على الأشهر والتصنيفات",
            cards=[("دخل السنة", self.money(tot[1])), ("مصروفات السنة", self.money(tot[2])),
                   ("منها استثنائية", self.money(tot[3])), ("الصافي", self.money(tot[4])),
                   ("المحوَّل للاستثمار", self.money(tot[5])),
                   ("ضروري", self.money(tot[6])), ("غير ضروري", self.money(tot[7]))],
            donut=[(c, tot[8 + i]) for i, c in enumerate(d["cats"])],
            donut_title="توزيع المصروفات على التصنيفات",
            bars=("المصروفات الشهرية", [(r[0], r[2]) for r in d["rows"]]),
            tables=[dict(title="الملخص الشهري", header=d["header"], rows=d["rows"] + [tot],
                         total_last=True)])

    # ------------------------------------------------------------ تبويب التقارير
    def build_reports_tab(self, t):
        self.r_period, self.r_from, self.r_to = tk.StringVar(value="يومي"), tk.StringVar(), tk.StringVar()
        self.r_cat, self.r_nec = tk.StringVar(value=ALL), tk.StringVar(value=ALL)
        self.r_incl = tk.IntVar(value=0)
        self.report_data = None
        ctl = ttk.LabelFrame(t, text=" إعدادات التقرير ")
        ctl.pack(fill="x")
        r1 = ttk.Frame(ctl, style="Inner.TFrame")
        r1.pack(fill="x")
        lbl(r1, "التجميع:", first=True)
        cb = ttk.Combobox(r1, textvariable=self.r_period, state="readonly", width=7,
                          values=list(Database.PERIOD_EXPR), justify="right")
        cb.pack(side="right")
        lbl(r1, "من:")
        date_field(r1, self.r_from, self.run_report).pack(side="right")
        lbl(r1, "إلى:")
        date_field(r1, self.r_to, self.run_report).pack(side="right")
        lbl(r1, "التصنيف:")
        self.cb_rcat = ttk.Combobox(r1, textvariable=self.r_cat, state="readonly", width=12, justify="right")
        self.cb_rcat.pack(side="right")
        lbl(r1, "الضرورة:")
        cbn = ttk.Combobox(r1, textvariable=self.r_nec, state="readonly", width=9, justify="right",
                           values=[ALL] + list(NEC_VALUES))
        cbn.pack(side="right")
        self.export_button(r1, lambda: self.report_data).pack(side="left")
        ttk.Button(r1, text="عرض", style="Accent.TButton", command=self.run_report).pack(side="left", padx=px(6))
        for w in (cb, self.cb_rcat, cbn):
            w.bind("<<ComboboxSelected>>", lambda e: self.run_report())

        presets = ttk.Frame(t)
        presets.pack(fill="x", pady=(px(8), 0))
        ttk.Label(presets, text="فترات جاهزة:", style="MutedBg.TLabel").pack(side="right", padx=(px(4), px(6)))
        for name in ("اليوم", "هذا الأسبوع", "هذا الشهر", "الشهر الماضي", "آخر 3 أشهر",
                     "آخر 6 أشهر", "هذه السنة", "السنة الماضية", "كل الفترات"):
            ttk.Button(presets, text=name, style="Small.TButton",
                       command=lambda n=name: self.apply_preset(n)).pack(side="right", padx=1)


        info = ttk.Frame(t)
        info.pack(fill="x", pady=(px(8), px(4)))
        ttk.Checkbutton(info, text="تضمين المصروفات الاستثنائية في الأرقام", variable=self.r_incl,
                        style="Bg.TCheckbutton", command=self.run_report).pack(side="left")
        self.lbl_rep = ttk.Label(info, style="MutedBg.TLabel", anchor="e")
        self.lbl_rep.pack(side="right")
        stats = ttk.Frame(t)
        stats.pack(fill="x", pady=(0, px(10)))
        self.sr_total = stat_card(stats, "إجمالي المصروفات")
        self.sr_davg = stat_card(stats, "المتوسط اليومي")
        self.sr_nec = stat_card(stats, "ضروري")
        self.sr_unnec = stat_card(stats, "غير ضروري")
        self.sr_exc = stat_card(stats, "الاستثنائية")
        self.sr_net = stat_card(stats, "الصافي (دخل − كل المصروفات)")

        body = ttk.Frame(t)
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=2, uniform="b")
        body.columnconfigure(1, weight=3, uniform="b")
        body.rowconfigure(0, weight=1)
        fr, self.tree_rcat = make_tree(body, ("التصنيف / الصنف", "العدد", "المبلغ", "النسبة"),
                                       (150, 50, 95, 75), height=4)
        fr.grid(row=0, column=0, sticky="nsew", padx=(0, px(5)))
        fr2, self.tree_rper = make_tree(body, ("الفترة", "العدد", "الإجمالي", "ضروري", "غير ضروري", "أعلى مصروف"),
                                        (170, 50, 100, 95, 95, 95), height=4)
        fr2.grid(row=0, column=1, sticky="nsew", padx=(px(5), 0))
        self.rep_donut = make_canvas(body, 165, draw_donut)
        self.rep_donut.grid(row=1, column=0, sticky="nsew", padx=(0, px(5)), pady=(px(10), 0))
        self.rep_bars = make_canvas(body, 165, draw_bars)
        self.rep_bars.grid(row=1, column=1, sticky="nsew", padx=(px(5), 0), pady=(px(10), 0))
        self.apply_preset("هذا الشهر", run=False)

    def apply_preset(self, name, run=True):
        today = date.today()
        first = today.replace(day=1)
        if name == "اليوم":
            s, e, p = today, today, "يومي"
        elif name == "هذا الأسبوع":  # الأسبوع يبدأ السبت
            s = today - timedelta(days=(today.weekday() + 2) % 7)
            e, p = s + timedelta(days=6), "يومي"
        elif name == "هذا الشهر":
            s, p = first, "يومي"
            e = first.replace(day=calendar.monthrange(today.year, today.month)[1])
        elif name == "الشهر الماضي":
            e = first - timedelta(days=1)
            s, p = e.replace(day=1), "يومي"
        elif name in ("آخر 3 أشهر", "آخر 6 أشهر"):
            n = 3 if "3" in name else 6
            y, m = map(int, ym_add(today.strftime("%Y-%m"), -(n - 1)).split("-"))
            s, e, p = date(y, m, 1), today, "شهري"
        elif name == "هذه السنة":
            s, e, p = date(today.year, 1, 1), date(today.year, 12, 31), "شهري"
        elif name == "السنة الماضية":
            s, e, p = date(today.year - 1, 1, 1), date(today.year - 1, 12, 31), "شهري"
        else:
            lo, hi = self.db.date_bounds()
            s = parse_date(lo) if lo else today
            e = parse_date(hi) if hi else today
            p = "سنوي" if (e - s).days > 730 else "شهري"
        self.r_from.set(s.isoformat())
        self.r_to.set(e.isoformat())
        self.r_period.set(p)
        if run:
            self.run_report()

    def run_report(self):
        s, e = parse_date(self.r_from.get()), parse_date(self.r_to.get())
        if not s or not e:
            return messagebox.showerror(APP_TITLE, "صيغة التاريخ غير صحيحة. استخدم YYYY-MM-DD")
        if s > e:
            s, e = e, s
        days = (e - s).days + 1
        s, e = s.isoformat(), e.isoformat()
        period = self.r_period.get()
        info = self.cat_info.get(self.r_cat.get())
        cid = info[0] if info else None
        nec = NEC_VALUES.get(self.r_nec.get())
        exc = None if self.r_incl.get() else 0
        per = self.db.report_by_period(period, s, e, cid, nec, exc)
        cats = self.db.report_by_category(s, e, cid, nec, exc)
        exc_rows = self.db.expenses(s, e, cid, nec, None, 1)
        exc_sum = sum(r[2] for r in exc_rows)
        total = sum(c[2] for c in cats)
        count = sum(c[1] for c in cats)
        nsum = sum(p[3] for p in per)
        usum = sum(p[4] for p in per)
        net = self.db.sum_income(s, e) - self.db.sum_expenses(s, e)
        filt = [x for x in (self.r_cat.get(), self.r_nec.get()) if x != ALL]
        excl_note = "" if exc is None or not exc_sum else \
            "   •   الاستثنائية مستبعدة من الأرقام والرسوم"
        self.lbl_rep.configure(text=f"الفترة: من {s} إلى {e} ({days} يوم)   •   عدد العمليات: {count}"
                                    + (f"   •   تصفية: {' / '.join(filt)}" if filt else "") + excl_note)
        self.sr_total.configure(text=self.money(total))
        self.sr_davg.configure(text=self.money(total / days))

        def pct(v):
            return f"  ({v / total * 100:.0f}%)" if total else ""

        self.sr_nec.configure(text=fmt(nsum) + pct(nsum))
        self.sr_unnec.configure(text=fmt(usum) + pct(usum), foreground=C["warn"] if usum else C["text"])
        self.sr_net.configure(text=self.money(net), foreground=C["danger"] if net < 0 else C["success"])
        self.sr_exc.configure(text=self.money(exc_sum), foreground=C["exc"] if exc_sum else C["text"])

        self.tree_rcat.clear()
        cat_rows = []
        for name, n, amt, subs in cats:
            p = f"{amt / total * 100:.1f}%" if total else "-"
            self.tree_rcat.add((with_icon(name), n, fmt(amt), p))
            cat_rows.append((name, "", n, amt, round(amt / total * 100, 1) if total else 0))
            if any(sname for sname, _, _ in subs):
                for sname, sn, samt in subs:
                    self.tree_rcat.add(("      ↳ " + (sname or "بدون صنف"), sn, fmt(samt),
                                        f"{samt / amt * 100:.0f}%"), tags=("sub",))
                    cat_rows.append((name, sname or "بدون صنف", sn, samt, round(samt / amt * 100, 1)))
        if cats:
            self.tree_rcat.add(("الإجمالي", count, fmt(total), "100%"), tags=("total",))

        self.tree_rper.clear()
        for key, n, amt, ns, us, mx in per:
            self.tree_rper.add((period_label(period, key), n, fmt(amt), fmt(ns), fmt(us), fmt(mx)))

        if period in ("يومي", "أسبوعي"):
            labels = [k[5:] for k, *_ in per]
        elif period == "شهري":
            labels = [f"{MONTHS_AR[int(k[5:7]) - 1]} {k[2:4]}" for k, *_ in per]
        else:
            labels = [k for k, *_ in per]
        self.rep_bars.show(labels, [("المصروفات", [p[2] for p in per], CHART_COLORS[0])],
                           f"المصروفات ({period})")
        self.rep_donut.show([(c[0], c[2]) for c in cats], "حسب التصنيف")

        details = self.db.expenses(s, e, cid, nec, None, exc)
        self.report_data = dict(
            name="report", title="تقرير المصروفات",
            subtitle=f"من {s} إلى {e} ({days} يوم) — التجميع: {period}"
                     + (f" — تصفية: {' / '.join(filt)}" if filt else "")
                     + (" — المصروفات الاستثنائية مستبعدة من الأرقام" if exc == 0 and exc_sum else ""),
            cards=[("إجمالي المصروفات", self.money(total)), ("المتوسط اليومي", self.money(total / days)),
                   ("ضروري", self.money(nsum)), ("غير ضروري", self.money(usum)),
                   ("المصروفات الاستثنائية" + ("" if exc is None else " (مستبعدة)"), self.money(exc_sum)),
                   ("الصافي (الدخل − كل المصروفات)", self.money(net))],
            donut=[(c[0], c[2]) for c in cats], donut_title="توزيع المصروفات على التصنيفات",
            bars=(f"المصروفات ({period})", [(period_label(period, p[0]), p[2]) for p in per]),
            tables=[
                dict(title="حسب الفترة", header=["الفترة", "العدد", "الإجمالي", "ضروري", "غير ضروري", "أعلى مصروف"],
                     rows=[(period_label(period, k), n, a, ns, us, mx) for k, n, a, ns, us, mx in per]),
                dict(title="حسب التصنيف والصنف", header=["التصنيف", "الصنف", "العدد", "المبلغ", "النسبة %"],
                     rows=cat_rows),
                dict(title="حسب الضرورة", header=["النوع", "المبلغ", "النسبة %"],
                     rows=[("ضروري", nsum, round(nsum / total * 100, 1) if total else 0),
                           ("غير ضروري", usum, round(usum / total * 100, 1) if total else 0)]),
                dict(title="المصروفات الاستثنائية", header=["التاريخ", "المبلغ", "التصنيف", "الصنف", "المشروع", "ملاحظة"],
                     rows=[(r[1], r[2], r[3], r[4], r[12], r[6]) for r in exc_rows]),
                dict(title="تفاصيل العمليات", header=["التاريخ", "المبلغ", "التصنيف", "الصنف", "الضرورة", "ملاحظة"],
                     rows=[(r[1], r[2], r[3], r[4], NEC_LABELS[r[5]], r[6]) for r in details]),
            ])
        if not exc_rows:
            self.report_data["tables"].pop(-2)

    # ------------------------------------------------------------ تبويب التصنيفات والأصناف
    def build_categories_tab(self, t):
        t.columnconfigure(0, weight=4, uniform="c")
        t.columnconfigure(1, weight=6, uniform="c")
        t.rowconfigure(0, weight=1)
        right = ttk.LabelFrame(t, text=" التصنيفات ")
        right.grid(row=0, column=1, sticky="nsew", padx=(px(6), 0))
        left = ttk.LabelFrame(t, text=" الأصناف ")
        left.grid(row=0, column=0, sticky="nsew", padx=(0, px(6)))

        self.v_cname, self.v_cbudget, self.v_cnec = tk.StringVar(), tk.StringVar(), tk.StringVar(value="ضروري")
        f = ttk.Frame(right, style="Inner.TFrame")
        f.pack(side="bottom", fill="x", pady=(px(10), 0))
        r1 = ttk.Frame(f, style="Inner.TFrame")
        r1.pack(fill="x")
        lbl(r1, "الاسم", first=True)
        e = ttk.Entry(r1, textvariable=self.v_cname, width=18, justify="right")
        e.pack(side="right")
        lbl(r1, "الميزانية الشهرية")
        ttk.Entry(r1, textvariable=self.v_cbudget, width=10, justify="center").pack(side="right")
        r2 = ttk.Frame(f, style="Inner.TFrame")
        r2.pack(fill="x", pady=(px(8), 0))
        ttk.Button(r2, text="حذف", style="Danger.TButton", command=self.delete_category).pack(side="left")
        ttk.Button(r2, text="حفظ التعديل", command=self.save_category).pack(side="left", padx=px(6))
        ttk.Button(r2, text="إضافة جديد", style="Accent.TButton", command=self.add_category).pack(side="left")
        ttk.Label(f, text="الميزانية 0 = بدون حد. الضرورة (ضروري / غير ضروري) تحدّدها مع كل مصروف.",
                  style="Muted.TLabel", anchor="e").pack(fill="x", pady=(px(8), 0))
        e.bind("<Return>", lambda ev: self.add_category())

        fr, self.tree_cat = make_tree(
            right, ("التصنيف", "الميزانية", "صُرف هذا الشهر", "النسبة", "العمليات"),
            (150, 100, 125, 80, 85), height=8)
        fr.pack(fill="both", expand=True)
        self.tree_cat.bind("<<TreeviewSelect>>", self.on_cat_select)

        self.v_sname = tk.StringVar()
        self.lbl_subs_title = ttk.Label(left, text="", style="Muted.TLabel", anchor="e")
        self.lbl_subs_title.pack(fill="x", pady=(0, px(8)))
        g = ttk.Frame(left, style="Inner.TFrame")
        g.pack(side="bottom", fill="x", pady=(px(10), 0))
        g1 = ttk.Frame(g, style="Inner.TFrame")
        g1.pack(fill="x")
        lbl(g1, "اسم الصنف", first=True)
        se = ttk.Entry(g1, textvariable=self.v_sname, justify="right")
        se.pack(side="right", fill="x", expand=True)
        se.bind("<Return>", lambda ev: self.add_sub())
        g2 = ttk.Frame(g, style="Inner.TFrame")
        g2.pack(fill="x", pady=(px(8), 0))
        ttk.Button(g2, text="حذف", style="Danger.TButton", command=self.delete_sub).pack(side="left")
        ttk.Button(g2, text="إعادة تسمية", command=self.rename_sub).pack(side="left", padx=px(6))
        ttk.Button(g2, text="إضافة صنف", style="Accent.TButton", command=self.add_sub).pack(side="left")
        fr2, self.tree_sub = make_tree(left, ("الصنف", "العمليات"), (220, 80), height=8)
        fr2.pack(fill="both", expand=True)
        self.tree_sub.bind("<<TreeviewSelect>>", self.on_sub_select)

    def cat_name(self, cid):
        return next((n for n, i in self.cat_info.items() if i[0] == cid), "")

    def cat_budget(self, cid):
        return next((i[1] for i in self.cat_info.values() if i[0] == cid), 0)

    def reload_categories(self):
        cats = self.db.categories()
        self.cat_info = {name: (cid, budget, nec) for cid, name, budget, nec in cats}
        self.sub_map = {}
        for sid, cid, name in self.db.subcategories():
            self.sub_map.setdefault(cid, {})[name] = sid
        names = [c[1] for c in cats]
        set_cat_colors(names)
        set_combo(self.cb_cat, self.v_cat, names)
        self.on_exp_cat_change()
        for cb, var in ((self.cb_fcat, self.f_cat), (self.cb_rcat, self.r_cat)):
            set_combo(cb, var, [ALL] + names, ALL)
        set_combo(self.cb_rcat2, self.v_rcat, names)
        self.on_rec_cat_change()

        start, end = month_range(date.today().strftime("%Y-%m"))
        spent = self.db.category_spent(start, end)
        counts = self.db.category_counts()
        self.tree_cat.clear()
        for cid, name, budget, nec in cats:
            s = spent.get(cid, 0)
            tags, pct = (), "—"
            if budget > 0:
                ratio = s / budget
                pct = f"{ratio * 100:.0f}%"
                tags = ("over",) if ratio > 1 else ("near",) if ratio >= 0.8 else ()
            self.tree_cat.add((with_icon(name), fmt(budget) if budget else "—", fmt(s), pct,
                               counts.get(cid, 0)), tags=tags, iid=f"c{cid}")
        if self.sel_cat and self.tree_cat.exists(f"c{self.sel_cat}"):
            self.tree_cat.selection_set(f"c{self.sel_cat}")
        else:
            self.sel_cat = None
        self.refresh_subs()

    def on_cat_select(self, _e=None):
        sel = self.tree_cat.selection()
        if not sel:
            return
        self.sel_cat = int(sel[0][1:])
        name = self.cat_name(self.sel_cat)
        _, budget, nec = self.cat_info[name]
        self.v_cname.set(name)
        self.v_cbudget.set(f"{budget:g}")
        self.v_cnec.set(NEC_LABELS[nec])
        self.refresh_subs()

    def refresh_subs(self):
        self.tree_sub.clear()
        if not self.sel_cat:
            self.lbl_subs_title.configure(text="اختر تصنيفاً من القائمة لعرض أصنافه وإضافة أصناف جديدة")
            return
        self.lbl_subs_title.configure(text=f"أصناف تصنيف «{self.cat_name(self.sel_cat)}»")
        counts = self.db.sub_counts()
        for name, sid in sorted(self.sub_map.get(self.sel_cat, {}).items()):
            self.tree_sub.add((name, counts.get(sid, 0)), iid=f"s{sid}")

    def on_sub_select(self, _e=None):
        sel = self.tree_sub.selection()
        if sel:
            self.v_sname.set(self.tree_sub.item(sel[0], "values")[-1])

    def category_form(self):
        name = self.v_cname.get().strip()
        if not name:
            messagebox.showerror(APP_TITLE, "اكتب اسم التصنيف.")
            return None
        try:
            budget = float(self.v_cbudget.get().replace(",", "") or 0)
            if budget < 0:
                raise ValueError
        except ValueError:
            messagebox.showerror(APP_TITLE, "أدخل رقماً صحيحاً للميزانية (0 = بدون).")
            return None
        return name, budget, NEC_VALUES.get(self.v_cnec.get(), 1)

    def add_category(self):
        f = self.category_form()
        if not f:
            return
        try:
            self.db.add_category(*f)
        except sqlite3.IntegrityError:
            return messagebox.showerror(APP_TITLE, "هذا التصنيف موجود مسبقاً.")
        self.sel_cat = self.db.conn.execute("SELECT id FROM categories WHERE name=?", (f[0],)).fetchone()[0]
        self.reload_categories()

    def save_category(self):
        if not self.sel_cat:
            return messagebox.showinfo(APP_TITLE, "اختر التصنيف الذي تريد تعديله من القائمة.")
        f = self.category_form()
        if not f:
            return
        try:
            self.db.update_category(self.sel_cat, *f)
        except sqlite3.IntegrityError:
            return messagebox.showerror(APP_TITLE, "هذا الاسم مستخدم لتصنيف آخر.")
        self.reload_categories()
        self.toast("تم حفظ التصنيف")

    def delete_category(self):
        if not self.sel_cat:
            return
        if self.db.category_usage(self.sel_cat):
            return messagebox.showwarning(
                APP_TITLE, "لا يمكن حذف تصنيف مرتبط بمصروفات أو عمليات متكررة.\n"
                           "عدّل تصنيف تلك العمليات أولاً، أو أعد تسمية هذا التصنيف.")
        if messagebox.askyesno(APP_TITLE, f"حذف تصنيف «{self.cat_name(self.sel_cat)}» وكل أصنافه؟"):
            self.db.delete_category(self.sel_cat)
            self.sel_cat = None
            self.reload_categories()

    def add_sub(self):
        name = self.v_sname.get().strip()
        if not self.sel_cat:
            return messagebox.showinfo(APP_TITLE, "اختر التصنيف أولاً من القائمة اليمنى.")
        if not name:
            return
        try:
            self.db.add_sub(self.sel_cat, name)
        except sqlite3.IntegrityError:
            return messagebox.showerror(APP_TITLE, "هذا الصنف موجود مسبقاً في هذا التصنيف.")
        self.v_sname.set("")
        self.reload_categories()

    def rename_sub(self):
        sel = self.tree_sub.selection()
        name = self.v_sname.get().strip()
        if not sel or not name:
            return
        try:
            self.db.rename_sub(int(sel[0][1:]), name)
        except sqlite3.IntegrityError:
            return messagebox.showerror(APP_TITLE, "هذا الاسم مستخدم لصنف آخر في التصنيف نفسه.")
        self.reload_categories()

    def delete_sub(self):
        sel = self.tree_sub.selection()
        if not sel:
            return
        sid = int(sel[0][1:])
        n = self.db.sub_usage(sid)
        msg = "حذف هذا الصنف؟" + (f"\nسيُزال من {n} عملية (تبقى العمليات ضمن التصنيف نفسه)." if n else "")
        if messagebox.askyesno(APP_TITLE, msg):
            self.db.delete_sub(sid)
            self.v_sname.set("")
            self.reload_categories()

    # ------------------------------------------------------------ تبويب العمليات المتكررة
    def build_recurring_tab(self, t):
        ttk.Label(t, text="تُسجَّل هذه العمليات تلقائياً كل شهر في اليوم المحدد عند فتح التطبيق "
                          "(مثل الإيجار، الاشتراكات، الراتب). للأقساط (سيارة، قرض...) حدّد «عدد الأقساط» "
                          "فيتوقف التسجيل تلقائياً بعد آخر قسط. إذا كان اليوم أكبر من عدد أيام الشهر "
                          "تُسجَّل في آخر يوم منه.", style="MutedBg.TLabel", anchor="e", justify="right",
                  wraplength=px(1050)).pack(fill="x", pady=(0, px(8)))
        self.v_rkind, self.v_ramount = tk.StringVar(value="مصروف"), tk.StringVar()
        self.v_rday = tk.StringVar(value=str(date.today().day))
        self.v_rstart = tk.StringVar(value=date.today().strftime("%Y-%m"))
        self.v_rcat, self.v_rsub = tk.StringVar(), tk.StringVar(value=NONE_SUB)
        self.v_rnec, self.v_rsource, self.v_rnote = tk.StringVar(value="ضروري"), tk.StringVar(), tk.StringVar()

        form = ttk.LabelFrame(t, text=" إضافة عملية متكررة ")
        form.pack(fill="x")
        r1 = ttk.Frame(form, style="Inner.TFrame")
        r1.pack(fill="x")
        lbl(r1, "النوع", first=True)
        cbk = ttk.Combobox(r1, textvariable=self.v_rkind, state="readonly", width=7, justify="right",
                           values=list(KIND_VALUES))
        cbk.pack(side="right")
        cbk.bind("<<ComboboxSelected>>", lambda e: self.on_rec_kind())
        lbl(r1, "المبلغ")
        ttk.Entry(r1, textvariable=self.v_ramount, width=11, justify="right").pack(side="right")
        lbl(r1, "يوم الشهر")
        ttk.Spinbox(r1, from_=1, to=31, textvariable=self.v_rday, width=4, justify="center").pack(side="right")
        lbl(r1, "يبدأ من شهر (YYYY-MM)")
        ttk.Entry(r1, textvariable=self.v_rstart, width=9, justify="center").pack(side="right")
        self.v_rcount = tk.StringVar()
        lbl(r1, "عدد الأقساط")
        ttk.Entry(r1, textvariable=self.v_rcount, width=6, justify="center").pack(side="right")
        ttk.Label(r1, text="(فارغ = بلا نهاية)", style="Muted.TLabel").pack(side="right", padx=(0, px(5)))

        r2 = ttk.Frame(form, style="Inner.TFrame")
        r2.pack(fill="x", pady=(px(10), 0))
        self.rec_exp_f = ttk.Frame(r2, style="Inner.TFrame")
        lbl(self.rec_exp_f, "التصنيف", first=True)
        self.cb_rcat2 = ttk.Combobox(self.rec_exp_f, textvariable=self.v_rcat, state="readonly", width=14,
                                     justify="right")
        self.cb_rcat2.pack(side="right")
        self.cb_rcat2.bind("<<ComboboxSelected>>", lambda e: self.on_rec_cat_change(True))
        lbl(self.rec_exp_f, "الصنف")
        self.cb_rsub = ttk.Combobox(self.rec_exp_f, textvariable=self.v_rsub, state="readonly", width=14,
                                    justify="right")
        self.cb_rsub.pack(side="right")
        lbl(self.rec_exp_f, "الضرورة")
        ttk.Combobox(self.rec_exp_f, textvariable=self.v_rnec, state="readonly", width=9, justify="right",
                     values=list(NEC_VALUES)).pack(side="right")
        self.rec_inc_f = ttk.Frame(r2, style="Inner.TFrame")
        lbl(self.rec_inc_f, "المصدر", first=True)
        self.cb_rsource = ttk.Combobox(self.rec_inc_f, textvariable=self.v_rsource, width=18, justify="right")
        self.cb_rsource.pack(side="right")
        self.rec_exp_f.pack(side="right")

        r3 = ttk.Frame(form, style="Inner.TFrame")
        r3.pack(fill="x", pady=(px(10), 0))
        self.btn_rsave = ttk.Button(r3, text="إضافة", style="Accent.TButton", command=self.save_recurring)
        self.btn_rsave.pack(side="left")
        self.btn_rcancel = ttk.Button(r3, text="إلغاء التعديل", command=self.clear_rec_form)
        self.v_racc = tk.StringVar()
        lbl(r3, "الحساب", first=True)
        self.acc_combo(r3, self.v_racc, 11).pack(side="right")
        lbl(r3, "ملاحظة")
        ttk.Entry(r3, textvariable=self.v_rnote, justify="right").pack(side="right", fill="x", expand=True,
                                                                         padx=(px(12), 0))

        bottom = ttk.Frame(t)
        bottom.pack(side="bottom", fill="x", pady=(px(10), 0))
        ttk.Button(bottom, text="حذف", style="Danger.TButton", command=self.delete_recurring).pack(side="left")
        ttk.Button(bottom, text="إيقاف / تفعيل", command=self.toggle_recurring).pack(side="left", padx=px(6))
        ttk.Button(bottom, text="تعديل", command=self.edit_recurring).pack(side="left")
        self.lbl_rec = ttk.Label(bottom, style="MutedBg.TLabel", anchor="e")
        self.lbl_rec.pack(side="right")
        fr, self.tree_rec = make_tree(
            t, ("الحالة", "النوع", "المبلغ", "التصنيف / المصدر", "الضرورة", "اليوم", "يبدأ من", "آخر تسجيل",
                "الأقساط", "ملاحظة"),
            (65, 55, 90, 170, 80, 45, 90, 95, 190, 150), height=5)
        fr.pack(fill="both", expand=True, pady=(px(12), 0))
        self.tree_rec.bind("<Double-1>", lambda e: self.edit_recurring())

    def on_rec_kind(self):
        inc = self.v_rkind.get() == "دخل"
        (self.rec_exp_f if inc else self.rec_inc_f).pack_forget()
        (self.rec_inc_f if inc else self.rec_exp_f).pack(side="right")

    def on_rec_cat_change(self, user=False):
        info = self.cat_info.get(self.v_rcat.get())
        subs = sorted(self.sub_map.get(info[0], {})) if info else []
        set_combo(self.cb_rsub, self.v_rsub, [NONE_SUB] + subs, NONE_SUB)

    def clear_rec_form(self):
        self.editing_rec = None
        self.v_ramount.set("")
        self.v_rnote.set("")
        self.v_rcount.set("")
        self.btn_rsave.configure(text="إضافة")
        self.btn_rcancel.pack_forget()

    def save_recurring(self):
        try:
            amount = parse_amount(self.v_ramount.get())
        except ValueError:
            return messagebox.showerror(APP_TITLE, "أدخل مبلغاً صحيحاً أكبر من صفر.")
        try:
            day = int(self.v_rday.get())
            if not 1 <= day <= 31:
                raise ValueError
        except ValueError:
            return messagebox.showerror(APP_TITLE, "يوم الشهر يجب أن يكون بين 1 و 31.")
        start = self.v_rstart.get().strip()
        if not valid_ym(start):
            return messagebox.showerror(APP_TITLE, "صيغة شهر البداية غير صحيحة. استخدم YYYY-MM")
        count = self.v_rcount.get().strip()
        try:
            count = int(count) if count else None
            if count is not None and count < 1:
                raise ValueError
        except ValueError:
            return messagebox.showerror(APP_TITLE, "عدد الأقساط يجب أن يكون رقماً صحيحاً (1 أو أكثر)، أو اتركه فارغاً.")
        kind = KIND_VALUES[self.v_rkind.get()]
        rec = dict(kind=kind, amount=amount, day=day, start_month=start, note=self.v_rnote.get().strip(),
                   category_id=None, sub_id=None, necessary=1, source="", total_count=count,
                   account_id=self.acc_map.get(self.v_racc.get()))
        if kind == "expense":
            info = self.cat_info.get(self.v_rcat.get())
            if not info:
                return messagebox.showerror(APP_TITLE, "اختر تصنيفاً.")
            rec.update(category_id=info[0], sub_id=self.sub_map.get(info[0], {}).get(self.v_rsub.get()),
                       necessary=NEC_VALUES[self.v_rnec.get()])
        else:
            rec["source"] = self.v_rsource.get().strip()
            if not rec["source"]:
                return messagebox.showerror(APP_TITLE, "اكتب مصدر الدخل (مثال: راتب).")
        if self.editing_rec:
            self.db.update_recurring(self.editing_rec, **rec)
        else:
            self.db.add_recurring(**rec)
        self.clear_rec_form()
        n = self.db.apply_recurring()
        self.refresh_recurring()
        if n:
            messagebox.showinfo(APP_TITLE, f"تم تسجيل {n} عملية مستحقة حتى اليوم.")

    def selected_rec(self):
        sel = self.tree_rec.selection()
        return self.rec_rows.get(sel[0]) if sel else None

    def edit_recurring(self):
        r = self.selected_rec()
        if not r:
            return
        (rid, kind, amount, cid, sid, nec, source, note, day, start, last, active, cname, sname) = r[:14]
        self.editing_rec = rid
        self.v_rcount.set(str(r[14]) if r[14] else "")
        if self.acc_name(r[16]):
            self.v_racc.set(self.acc_name(r[16]))
        self.v_rkind.set(KIND_LABELS[kind])
        self.on_rec_kind()
        self.v_ramount.set(f"{amount:g}")
        self.v_rday.set(str(day))
        self.v_rstart.set(start)
        self.v_rnote.set(note or "")
        if kind == "expense":
            self.v_rcat.set(cname)
            self.on_rec_cat_change()
            self.v_rsub.set(sname or NONE_SUB)
            self.v_rnec.set(NEC_LABELS[nec])
        else:
            self.v_rsource.set(source)
        self.btn_rsave.configure(text="حفظ التعديل")
        self.btn_rcancel.pack(side="left", padx=px(6), after=self.btn_rsave)

    def toggle_recurring(self):
        r = self.selected_rec()
        if not r:
            return
        self.db.set_recurring_active(r[0], not r[11])
        n = self.db.apply_recurring()
        self.refresh_recurring()
        if n:
            self.toast(f"تم تسجيل {n} عملية مستحقة")

    def delete_recurring(self):
        r = self.selected_rec()
        if r and messagebox.askyesno(APP_TITLE, "حذف هذه العملية المتكررة؟\n"
                                                "(العمليات التي سُجّلت سابقاً لن تُحذف)"):
            self.db.delete_recurring(r[0])
            self.clear_rec_form()
            self.refresh_recurring()

    def refresh_recurring(self):
        self.cb_rsource["values"] = self.db.income_sources()
        rows = self.db.recurring()
        self.tree_rec.clear()
        self.rec_rows = {}
        monthly_exp = monthly_inc = 0
        for r in rows:
            (rid, kind, amount, cid, sid, nec, source, note, day, start, last, active, cname, sname,
             total, done) = r[:16]
            finished = bool(total) and done >= total
            target = (cname + (f" › {sname}" if sname else "")) if kind == "expense" else source
            progress = (f"{done} من {total} — المتبقي {fmt((total - done) * amount)}" if total
                        else "مفتوح")
            status = "منتهٍ" if finished else "نشط" if active else "موقوف"
            iid = self.tree_rec.add((status, KIND_LABELS[kind], fmt(amount), target,
                                     NEC_LABELS[nec] if kind == "expense" else "—", day, ym_label(start),
                                     ym_label(last), progress, note or ""),
                                    tags=() if active and not finished else ("paused",))
            self.rec_rows[iid] = r
            if active and not finished:
                if kind == "expense":
                    monthly_exp += amount
                else:
                    monthly_inc += amount
        self.lbl_rec.configure(text=f"الالتزامات الشهرية الثابتة: مصروفات {self.money(monthly_exp)}"
                                    f"   •   دخل {self.money(monthly_inc)}")

    # ------------------------------------------------------------ تبويب المشاريع
    def build_projects_tab(self, t):
        ttk.Label(t, text="المشروع يجمع المصروفات الكبيرة متعددة الدفعات (بناء، صيانة منزل، تجهيز...) تحت ميزانية "
                          "واحدة. يبقى المشروع «جارياً» حتى تحدده بنفسك «مكتملاً»، مهما كان المصروف مقارنة بالميزانية. "
                          "دفعات المشاريع تُعامل كمصروفات استثنائية فلا تؤثر على ميزانيتك الشهرية. "
                          "لتسجيل دفعة: أدخلها من صفحة المصروفات واختر المشروع من خانة «المشروع».",
                  style="MutedBg.TLabel", anchor="e", justify="right", wraplength=px(1100)
                  ).pack(fill="x", pady=(0, px(8)))
        body = ttk.Frame(t)
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=1, uniform="p")
        body.columnconfigure(1, weight=1, uniform="p")
        body.rowconfigure(0, weight=1)
        right = ttk.LabelFrame(body, text=" المشاريع ")
        right.grid(row=0, column=1, sticky="nsew", padx=(px(6), 0))
        left = ttk.LabelFrame(body, text=" تفاصيل المشروع ")
        left.grid(row=0, column=0, sticky="nsew", padx=(0, px(6)))

        # نموذج المشروع
        self.v_pname, self.v_pbudget, self.v_pnote = tk.StringVar(), tk.StringVar(), tk.StringVar()
        self.v_pstart = tk.StringVar(value=date.today().isoformat())
        f = ttk.Frame(right, style="Inner.TFrame")
        f.pack(side="bottom", fill="x", pady=(px(10), 0))
        r1 = ttk.Frame(f, style="Inner.TFrame")
        r1.pack(fill="x")
        lbl(r1, "الاسم", first=True)
        ttk.Entry(r1, textvariable=self.v_pname, width=20, justify="right").pack(side="right")
        lbl(r1, "الميزانية")
        ttk.Entry(r1, textvariable=self.v_pbudget, width=11, justify="center").pack(side="right")
        r2 = ttk.Frame(f, style="Inner.TFrame")
        r2.pack(fill="x", pady=(px(8), 0))
        lbl(r2, "تاريخ البداية", first=True)
        date_field(r2, self.v_pstart).pack(side="right")
        lbl(r2, "ملاحظة")
        ttk.Entry(r2, textvariable=self.v_pnote, justify="right").pack(side="right", fill="x", expand=True)
        r3 = ttk.Frame(f, style="Inner.TFrame")
        r3.pack(fill="x", pady=(px(8), 0))
        ttk.Button(r3, text="حذف", style="Danger.TButton", command=self.delete_project).pack(side="left")
        self.btn_pdone = ttk.Button(r3, text="✓ تحديد كمكتمل", command=self.toggle_project)
        self.btn_pdone.pack(side="left", padx=px(6))
        ttk.Button(r3, text="حفظ التعديل", command=self.save_project).pack(side="left")
        ttk.Button(r3, text="مشروع جديد", style="Accent.TButton", command=self.add_project).pack(side="right")
        ttk.Label(f, text="الميزانية 0 = بدون حد. المشروع المكتمل لا يظهر في قائمة المشاريع عند إدخال مصروف.",
                  style="Muted.TLabel", anchor="e").pack(fill="x", pady=(px(6), 0))
        fr, self.tree_proj = make_tree(right, ("المشروع", "الحالة", "الميزانية", "المصروف", "المتبقي / الوفر", "النسبة"),
                                       (115, 60, 85, 85, 100, 50), height=6)
        fr.pack(fill="both", expand=True)
        self.tree_proj.bind("<<TreeviewSelect>>", self.on_proj_select)
        self.tree_proj.tag_configure("done", foreground=C["success"])

        # التفاصيل
        top = ttk.Frame(left, style="Inner.TFrame")
        top.pack(fill="x")
        self.export_button(top, self.data_project).pack(side="left")
        self.lbl_ptitle = ttk.Label(top, style="Title.TLabel", anchor="e")
        self.lbl_ptitle.pack(side="right")
        self.lbl_pinfo = ttk.Label(left, style="Muted.TLabel", anchor="e", justify="right", wraplength=px(500))
        self.lbl_pinfo.pack(fill="x", pady=(px(2), px(8)))
        pb = ttk.Frame(left, style="Inner.TFrame")
        pb.pack(fill="x")
        self.lbl_ppct = ttk.Label(pb, style="Card.TLabel")
        self.lbl_ppct.pack(side="right", padx=(0, px(8)))
        self.pb_proj = ttk.Progressbar(pb, maximum=100, style="Budget.Horizontal.TProgressbar")
        self.pb_proj.pack(side="right", fill="x", expand=True)
        stats = ttk.Frame(left, style="Inner.TFrame")
        stats.pack(fill="x", pady=(px(10), px(10)))
        self.sp_budget = stat_card(stats, "الميزانية")
        self.sp_spent = stat_card(stats, "المصروف حتى الآن")
        self.sp_left = stat_card(stats, "المتبقي")
        fr2, self.tree_pitems = make_tree(left, ("البند (التصنيف / الصنف)", "الدفعات", "المبلغ", "النسبة"),
                                          (190, 60, 100, 60), height=4)
        fr2.pack(fill="both", expand=True)
        fr3, self.tree_ppay = make_tree(left, ("التاريخ", "المبلغ", "البند", "ملاحظة"),
                                        (95, 95, 150, 170), height=4)
        fr3.pack(fill="both", expand=True, pady=(px(8), 0))

    def refresh_projects(self):
        rows = self.db.projects()
        self.proj_rows = {r[0]: r for r in rows}
        self.tree_proj.clear()
        for pid, name, budget, start, closed, note, spent, n, last, done_date in rows:
            tags, left, pct = (), "—", "—"
            if budget > 0:
                diff = budget - spent
                pct = f"{spent / budget * 100:.0f}%"
                if closed:  # مكتمل: نعرض الوفر أو التجاوز النهائي
                    left = f"وفر {fmt(diff)}" if diff >= 0 else f"تجاوز {fmt(-diff)}"
                    tags = ("done",) if diff >= 0 else ("over",)
                else:
                    left = fmt(diff)
                    tags = ("over",) if spent > budget else ("near",) if spent >= budget * 0.8 else ()
            elif closed:
                tags = ("done",)
            self.tree_proj.add((name, "✓ مكتمل" if closed else "جارٍ", fmt(budget) if budget else "—", fmt(spent),
                                left, pct), tags=tags, iid=f"p{pid}")
        if self.editing_id is None:
            self.reload_projects_combo()
        if self.sel_proj in self.proj_rows:
            self.tree_proj.selection_set(f"p{self.sel_proj}")
        else:
            self.sel_proj = None
        self.show_project()

    def on_proj_select(self, _e=None):
        sel = self.tree_proj.selection()
        if not sel:
            return
        self.sel_proj = int(sel[0][1:])
        pid, name, budget, start, closed, note, *_ = self.proj_rows[self.sel_proj]
        self.v_pname.set(name)
        self.v_pbudget.set(f"{budget:g}")
        self.v_pstart.set(start)
        self.v_pnote.set(note or "")
        self.show_project()

    def show_project(self):
        self.tree_pitems.clear()
        self.tree_ppay.clear()
        if not self.sel_proj:
            self.lbl_ptitle.configure(text="اختر مشروعاً من القائمة")
            self.lbl_pinfo.configure(text="أو أنشئ مشروعاً جديداً من النموذج أسفل قائمة المشاريع.")
            self.lbl_ppct.configure(text="")
            self.pb_proj.configure(value=0)
            for w in (self.sp_budget, self.sp_spent, self.sp_left):
                w.configure(text="—", foreground=C["text"])
            self.sp_left.name_lbl.configure(text="المتبقي")
            self.sp_spent.name_lbl.configure(text="المصروف حتى الآن")
            self.btn_pdone.configure(text="✓ تحديد كمكتمل")
            return
        self.proj_rows = {r[0]: r for r in self.db.projects()}  # أرقام محدّثة دائماً
        if self.sel_proj not in self.proj_rows:
            self.sel_proj = None
            return self.show_project()
        pid, name, budget, start, closed, note, spent, n, last, done_date = self.proj_rows[self.sel_proj]
        self.btn_pdone.configure(text="↺ إعادة فتح" if closed else "✓ تحديد كمكتمل")
        self.lbl_ptitle.configure(text=f"🏗  {name}" + ("   ✓ مكتمل" if closed else ""),
                                  foreground=C["success"] if closed else C["text"])
        dates = f"بدأ في {start}" + (f"   •   اكتمل في {done_date}" if closed and done_date else "")
        if closed and done_date:
            days = (parse_date(done_date) - parse_date(start)).days + 1
            dates += f" ({days} يوم)"
        self.lbl_pinfo.configure(text=f"{dates}   •   عدد الدفعات: {n}   •   آخر دفعة: {last or '—'}"
                                      + (f"\n{note}" if note else ""))
        self.sp_spent.name_lbl.configure(text="التكلفة النهائية" if closed else "المصروف حتى الآن")
        self.sp_spent.configure(text=fmt(spent))
        if budget > 0:
            pct = spent / budget * 100
            over = spent > budget
            diff = budget - spent
            self.sp_budget.configure(text=fmt(budget))
            if closed:
                self.sp_left.name_lbl.configure(text="تجاوز الميزانية" if over else "الوفر من الميزانية")
                self.sp_left.configure(text=fmt(abs(diff)), foreground=C["danger"] if over else C["success"])
                self.lbl_ppct.configure(
                    text=(f"اكتمل بتجاوز {pct - 100:.0f}% عن الميزانية" if over
                          else f"اكتمل بـ {pct:.0f}% من الميزانية"),
                    foreground=C["danger"] if over else C["success"])
            else:
                self.sp_left.name_lbl.configure(text="المتبقي")
                self.sp_left.configure(text=fmt(diff), foreground=C["danger"] if over else C["success"])
                self.lbl_ppct.configure(text=f"{pct:.0f}% من الميزانية", foreground=C["danger"] if over else C["text"])
            self.pb_proj.configure(value=min(pct, 100),
                                   style="Over.Horizontal.TProgressbar" if over else "Budget.Horizontal.TProgressbar")
        else:
            self.sp_left.name_lbl.configure(text="المتبقي")
            self.sp_budget.configure(text="بدون حد")
            self.sp_left.configure(text="—", foreground=C["text"])
            self.pb_proj.configure(value=0)
            self.lbl_ppct.configure(text="بدون ميزانية", foreground=C["muted"])
        for cat, cn, amt, subs in self.db.report_by_category(project=pid):
            self.tree_pitems.add((cat, cn, fmt(amt), f"{amt / spent * 100:.0f}%" if spent else "-"))
            if any(sname for sname, _, _ in subs):
                for sname, sn, samt in subs:
                    self.tree_pitems.add(("      ↳ " + (sname or "بدون صنف"), sn, fmt(samt),
                                          f"{samt / spent * 100:.0f}%" if spent else "-"), tags=("sub",))
        for r in self.db.expenses(project=pid):
            self.tree_ppay.add((r[1], fmt(r[2]), r[3] + (f" › {r[4]}" if r[4] else ""), r[6] or ""))

    def project_form(self):
        name = self.v_pname.get().strip()
        if not name:
            messagebox.showerror(APP_TITLE, "اكتب اسم المشروع.")
            return None
        try:
            budget = float(self.v_pbudget.get().replace(",", "") or 0)
            if budget < 0:
                raise ValueError
        except ValueError:
            messagebox.showerror(APP_TITLE, "أدخل رقماً صحيحاً للميزانية (0 = بدون حد).")
            return None
        start = parse_date(self.v_pstart.get())
        if not start:
            messagebox.showerror(APP_TITLE, "صيغة تاريخ البداية غير صحيحة.")
            return None
        return name, budget, start.isoformat(), self.v_pnote.get().strip()

    def add_project(self):
        f = self.project_form()
        if not f:
            return
        try:
            self.sel_proj = self.db.add_project(*f)
        except sqlite3.IntegrityError:
            return messagebox.showerror(APP_TITLE, "يوجد مشروع بهذا الاسم.")
        self.refresh_projects()
        self.toast("تم إنشاء المشروع — اختره من خانة «المشروع» عند إدخال دفعاته")

    def save_project(self):
        if not self.sel_proj:
            return messagebox.showinfo(APP_TITLE, "اختر المشروع الذي تريد تعديله من القائمة.")
        f = self.project_form()
        if not f:
            return
        try:
            self.db.update_project(self.sel_proj, *f)
        except sqlite3.IntegrityError:
            return messagebox.showerror(APP_TITLE, "يوجد مشروع آخر بهذا الاسم.")
        self.refresh_projects()
        self.toast("تم حفظ المشروع")

    def toggle_project(self):
        if not self.sel_proj:
            return messagebox.showinfo(APP_TITLE, "اختر المشروع من القائمة أولاً.")
        pid, name, budget, start, closed, note, spent, n, last, done_date = self.proj_rows[self.sel_proj]
        if closed:
            if messagebox.askyesno(APP_TITLE, f"إعادة فتح مشروع «{name}»؟\nسيعود للظهور في قائمة المشاريع عند إدخال مصروف."):
                self.db.set_project_closed(pid, False)
                self.refresh_projects()
            return
        d = FormDialog(self, "تحديد المشروع كمكتمل",
                       [("تاريخ الاكتمال (YYYY-MM-DD)", False, last or date.today().isoformat())],
                       note=f"التكلفة النهائية لمشروع «{name}»: {self.money(spent)}"
                            + (f"\nمن ميزانية {self.money(budget)}" if budget else "")
                            + "\nلن يظهر المشروع بعد ذلك في قائمة الاختيار عند إدخال المصروفات، "
                              "ويمكنك إعادة فتحه في أي وقت.")
        if d.result is None:
            return
        done = parse_date(d.result[0])
        if not done:
            return messagebox.showerror(APP_TITLE, "صيغة التاريخ غير صحيحة.")
        self.db.set_project_closed(pid, True, done.isoformat())
        self.refresh_projects()
        if budget:
            diff = budget - spent
            self.toast("اكتمل المشروع — " + (f"وفّرت {self.money(diff)} من الميزانية" if diff >= 0
                                               else f"تجاوزت الميزانية بـ {self.money(-diff)}"))
        else:
            self.toast("اكتمل المشروع")

    def delete_project(self):
        if not self.sel_proj:
            return
        name, n = self.proj_rows[self.sel_proj][1], self.proj_rows[self.sel_proj][7]
        msg = f"حذف مشروع «{name}»؟"
        if n:
            msg += f"\n\nدفعاته ({n}) لن تُحذف، بل تبقى مسجلة كمصروفات استثنائية بدون مشروع."
        if messagebox.askyesno(APP_TITLE, msg):
            self.db.delete_project(self.sel_proj)
            self.sel_proj = None
            self.refresh_projects()

    def data_project(self):
        if not self.sel_proj:
            messagebox.showinfo(APP_TITLE, "اختر مشروعاً أولاً.")
            return None
        pid, name, budget, start, closed, note, spent, n, last, done_date = self.proj_rows[self.sel_proj]
        cats = self.db.report_by_category(project=pid)
        items = []
        for cat, cn, amt, subs in cats:
            items.append((cat, "", cn, amt))
            items += [(cat, sname or "بدون صنف", sn, samt) for sname, sn, samt in subs if any(x[0] for x in subs)]
        pays = self.db.expenses(project=pid)
        return dict(
            name="project", title=f"تقرير مشروع: {name}",
            subtitle=f"بدأ في {start} — " + (f"مكتمل في {done_date}" if closed else "جارٍ")
                     + (f" — {note}" if note else ""),
            cards=[("الميزانية", self.money(budget) if budget else "بدون حد"),
                   ("التكلفة النهائية" if closed else "المصروف حتى الآن", self.money(spent)),
                   (("الوفر من الميزانية" if budget >= spent else "تجاوز الميزانية") if closed else "المتبقي",
                    self.money(abs(budget - spent) if closed else budget - spent) if budget else "—"),
                   ("عدد الدفعات", str(n))],
            donut=[(c[0], c[2]) for c in cats], donut_title="توزيع المصروف على البنود",
            bars=("المصروف حسب الشهر", [(ym_label(m), v) for m, v in self.db.project_months(pid)]),
            tables=[dict(title="البنود", header=["التصنيف", "الصنف", "الدفعات", "المبلغ"], rows=items),
                    dict(title="الدفعات", header=["التاريخ", "المبلغ", "التصنيف", "الصنف", "ملاحظة"],
                         rows=[(r[1], r[2], r[3], r[4], r[6]) for r in pays])])

    # ------------------------------------------------------------ تبويب أموالي
    def acc_combo(self, parent, var, width=12):
        cb = ttk.Combobox(parent, textvariable=var, state="readonly", width=width, justify="right")
        self.acc_combos.append((cb, var))
        return cb

    def reload_accounts(self):
        accs = self.db.accounts()
        self.acc_map = {a[1]: a[0] for a in accs}
        names = [a[1] for a in accs]
        for cb, var in self.acc_combos:
            if cb.winfo_exists():
                set_combo(cb, var, names)

    def acc_name(self, aid):
        return next((n for n, i in self.acc_map.items() if i == aid), "")

    def build_wealth_tab(self, t):
        top = ttk.Frame(t)
        top.pack(fill="x", pady=(0, px(10)))
        self.export_button(top, self.data_wealth).pack(side="left", anchor="n", padx=(0, px(4)))
        stats = ttk.Frame(top)
        stats.pack(side="right", fill="x", expand=True)
        self.sw_net = stat_card(stats, "صافي الثروة")
        self.sw_cash = stat_card(stats, "أرصدة الحسابات")
        self.sw_inv = stat_card(stats, "الاستثمارات (القيمة الحالية)")
        self.sw_recv = stat_card(stats, "لي عند الآخرين")
        self.sw_pay = stat_card(stats, "عليّ للآخرين")
        self.wnb = ttk.Notebook(t)
        self.wnb.pack(fill="both", expand=True)
        for name, build in (("الحسابات والأرصدة", self.build_accounts_page),
                            ("الادخار والاستثمار", self.build_assets_page),
                            ("الديون والقروض", self.build_loans_page)):
            f = ttk.Frame(self.wnb, padding=(0, px(10), 0, 0))
            self.wnb.add(f, text=name)
            build(f)

    def refresh_wealth(self):
        self.reload_accounts()
        nw = self.db.net_worth()
        self.sw_net.configure(text=self.money(nw["net"]), foreground=C["danger"] if nw["net"] < 0 else C["success"])
        self.sw_cash.configure(text=fmt(nw["cash"]), foreground=C["danger"] if nw["cash"] < 0 else C["text"])
        self.sw_inv.configure(text=fmt(nw["invest"]))
        self.sw_recv.configure(text=fmt(nw["receivable"]))
        self.sw_pay.configure(text=fmt(nw["payable"]), foreground=C["danger"] if nw["payable"] else C["text"])
        self.refresh_accounts_page()
        self.refresh_assets_page()
        self.refresh_loans_page()

    @staticmethod
    def two_columns(t, right_title, left_title):
        t.columnconfigure(0, weight=1, uniform="w")
        t.columnconfigure(1, weight=1, uniform="w")
        t.rowconfigure(0, weight=1)
        right = ttk.LabelFrame(t, text=f" {right_title} ")
        right.grid(row=0, column=1, sticky="nsew", padx=(px(6), 0))
        left = ttk.LabelFrame(t, text=f" {left_title} ")
        left.grid(row=0, column=0, sticky="nsew", padx=(0, px(6)))
        return right, left

    @staticmethod
    def row(parent, **pack):
        r = ttk.Frame(parent, style="Inner.TFrame")
        r.pack(fill="x", **pack)
        return r

    # ---------------- الحسابات
    def build_accounts_page(self, t):
        right, left = self.two_columns(t, "الحسابات وأرصدتها", "التحويل بين الحسابات وكشف الحساب")
        self.v_aname, self.v_akind = tk.StringVar(), tk.StringVar(value=ACCOUNT_KINDS["cash"])
        self.v_aopen, self.v_adate = tk.StringVar(value="0"), tk.StringVar(value=date.today().isoformat())
        self.v_aheld = tk.StringVar()
        f = ttk.Frame(right, style="Inner.TFrame")
        f.pack(side="bottom", fill="x", pady=(px(10), 0))
        r1 = self.row(f)
        lbl(r1, "الاسم", first=True)
        ttk.Entry(r1, textvariable=self.v_aname, width=16, justify="right").pack(side="right")
        lbl(r1, "النوع")
        ttk.Combobox(r1, textvariable=self.v_akind, state="readonly", width=14, justify="right",
                     values=list(ACCOUNT_KINDS.values())).pack(side="right")
        r2 = self.row(f, pady=(px(8), 0))
        lbl(r2, "الرصيد الافتتاحي", first=True)
        ttk.Entry(r2, textvariable=self.v_aopen, width=11, justify="center").pack(side="right")
        lbl(r2, "بتاريخ")
        date_field(r2, self.v_adate).pack(side="right")
        lbl(r2, "أملكه منذ")
        date_field(r2, self.v_aheld).pack(side="right")
        ttk.Label(f, text="الرصيد الافتتاحي هو ما كان في الحساب في ذلك التاريخ، وتُحتسب بعده كل العمليات "
                          "المسجلة على الحساب من ذلك التاريخ فصاعداً. «أملكه منذ» للزكاة: تاريخ تقريبي "
                          "لتملّك هذا الرصيد، ويُترك فارغاً إن لم يكن له رصيد.", style="Muted.TLabel", anchor="e",
                  justify="right", wraplength=px(520)).pack(fill="x", pady=(px(6), 0))
        r3 = self.row(f, pady=(px(8), 0))
        ttk.Button(r3, text="حذف", style="Danger.TButton", command=self.delete_account).pack(side="left")
        ttk.Button(r3, text="حفظ التعديل", command=self.save_account).pack(side="left", padx=px(6))
        ttk.Button(r3, text="إضافة حساب", style="Accent.TButton", command=self.add_account).pack(side="right")
        fr, self.tree_acc = make_tree(right, ("الحساب", "النوع", "الرصيد الافتتاحي", "الرصيد الحالي"),
                                      (115, 100, 135, 125), height=5)
        fr.pack(fill="both", expand=True)
        self.tree_acc.bind("<<TreeviewSelect>>", self.on_acc_select)

        self.v_tfrom, self.v_tto, self.v_tamount = tk.StringVar(), tk.StringVar(), tk.StringVar()
        self.v_tdate, self.v_tnote = tk.StringVar(value=date.today().isoformat()), tk.StringVar()
        g1 = self.row(left)
        lbl(g1, "من", first=True)
        self.acc_combo(g1, self.v_tfrom, 11).pack(side="right")
        lbl(g1, "إلى")
        self.acc_combo(g1, self.v_tto, 11).pack(side="right")
        lbl(g1, "المبلغ")
        ttk.Entry(g1, textvariable=self.v_tamount, width=10, justify="right").pack(side="right")
        g2 = self.row(left, pady=(px(8), 0))
        ttk.Button(g2, text="تحويل", style="Accent.TButton", command=self.do_transfer).pack(side="left")
        lbl(g2, "التاريخ", first=True)
        date_field(g2, self.v_tdate).pack(side="right")
        lbl(g2, "ملاحظة")
        ttk.Entry(g2, textvariable=self.v_tnote, justify="right").pack(side="right", fill="x", expand=True,
                                                                         padx=(px(8), 0))
        self.lbl_stmt = ttk.Label(left, style="Card.TLabel", anchor="e", font=(FONT, 10, "bold"))
        self.lbl_stmt.pack(fill="x", pady=(px(12), px(6)))
        b = self.row(left)
        b.pack(side="bottom", fill="x", pady=(px(8), 0))
        ttk.Button(b, text="حذف التحويل المحدد", style="Danger.TButton", command=self.delete_transfer).pack(side="left")
        ttk.Label(b, text="الحركات الأخرى تُعدَّل من صفحاتها", style="Muted.TLabel").pack(side="right")
        fr2, self.tree_stmt = make_tree(left, ("التاريخ", "النوع", "البيان", "المبلغ", "الرصيد"),
                                        (95, 60, 175, 95, 100), height=5)
        fr2.pack(fill="both", expand=True)

    def refresh_accounts_page(self):
        bal = self.db.balances()
        accs = self.db.accounts()
        self.acc_rows = {a[0]: a for a in accs}
        self.tree_acc.clear()
        for aid, name, kind, opening, odate, note in accs:
            b = bal.get(aid, 0)
            self.tree_acc.add((name, ACCOUNT_KINDS.get(kind, kind), fmt(opening), fmt(b)),
                              tags=("over",) if b < 0 else (), iid=f"a{aid}")
        self.tree_acc.add(("الإجمالي", "", "", fmt(sum(bal.values()))), tags=("total",))
        if self.sel_acc not in self.acc_rows:
            self.sel_acc = accs[0][0] if accs else None
        if self.sel_acc:
            self.tree_acc.selection_set(f"a{self.sel_acc}")
        self.show_statement()

    def on_acc_select(self, _e=None):
        sel = [i for i in self.tree_acc.selection() if i.startswith("a")]
        if not sel:
            return
        self.sel_acc = int(sel[0][1:])
        aid, name, kind, opening, odate, note = self.acc_rows[self.sel_acc]
        self.v_aname.set(name)
        self.v_akind.set(ACCOUNT_KINDS.get(kind, kind))
        self.v_aopen.set(f"{opening:g}")
        self.v_adate.set(odate)
        self.v_aheld.set(self.db.zakat_fields("accounts", aid)[0] or "")
        self.show_statement()

    def show_statement(self):
        self.tree_stmt.clear()
        self.stmt_keys = {}
        if not self.sel_acc:
            return
        aid, name, kind, opening, odate, note = self.acc_rows[self.sel_acc]
        moves = self.db.movements(aid)
        running, rows = opening, []
        for d, typ, desc, amt, key in moves:
            running += amt
            rows.append((d, typ, desc, amt, running, key))
        self.lbl_stmt.configure(text=f"كشف حساب «{name}» — الرصيد الحالي: {self.money(running)}",
                                foreground=C["danger"] if running < 0 else C["text"])
        for d, typ, desc, amt, run, key in reversed(rows):
            iid = self.tree_stmt.add((d, typ, desc, f"{'+' if amt >= 0 else '−'}{fmt(abs(amt))}", fmt(run)),
                                     tags=("in",) if amt > 0 else ())
            self.stmt_keys[iid] = key
        self.tree_stmt.add((odate, "افتتاحي", "الرصيد الافتتاحي", "", fmt(opening)), tags=("total",))

    def account_form(self):
        name = self.v_aname.get().strip()
        if not name:
            messagebox.showerror(APP_TITLE, "اكتب اسم الحساب (مثال: النقد، البنك الأهلي).")
            return None
        try:
            opening = float(self.v_aopen.get().replace(",", "") or 0)
        except ValueError:
            messagebox.showerror(APP_TITLE, "أدخل رقماً صحيحاً للرصيد الافتتاحي.")
            return None
        d = parse_date(self.v_adate.get())
        if not d:
            messagebox.showerror(APP_TITLE, "صيغة تاريخ الرصيد الافتتاحي غير صحيحة.")
            return None
        kind = next((k for k, v in ACCOUNT_KINDS.items() if v == self.v_akind.get()), "other")
        held = self.v_aheld.get().strip()
        if held:
            hd = parse_date(held)
            if not hd:
                messagebox.showerror(APP_TITLE, "صيغة تاريخ «أملكه منذ» غير صحيحة.")
                return None
            if hd > d:
                messagebox.showerror(APP_TITLE, "تاريخ «أملكه منذ» لا يكون بعد تاريخ الرصيد الافتتاحي.")
                return None
            held = hd.isoformat()
        self.acc_held = held or None
        return name, kind, opening, d.isoformat()

    def add_account(self):
        f = self.account_form()
        if not f:
            return
        try:
            self.db.add_account(*f)
        except sqlite3.IntegrityError:
            return messagebox.showerror(APP_TITLE, "يوجد حساب بهذا الاسم.")
        self.sel_acc = self.db.conn.execute("SELECT id FROM accounts WHERE name=?", (f[0],)).fetchone()[0]
        self.db.set_zakat_fields("accounts", self.sel_acc, held_since=self.acc_held)
        self.refresh_wealth()
        self.toast("تمت إضافة الحساب")

    def save_account(self):
        if not self.sel_acc:
            return
        f = self.account_form()
        if not f:
            return
        try:
            self.db.update_account(self.sel_acc, *f)
        except sqlite3.IntegrityError:
            return messagebox.showerror(APP_TITLE, "يوجد حساب آخر بهذا الاسم.")
        self.db.set_zakat_fields("accounts", self.sel_acc, held_since=self.acc_held)
        self.refresh_wealth()
        self.toast("تم حفظ الحساب")

    def delete_account(self):
        if not self.sel_acc:
            return
        if len(self.acc_rows) <= 1:
            return messagebox.showwarning(APP_TITLE, "يجب أن يبقى حساب واحد على الأقل.")
        n = self.db.account_usage(self.sel_acc)
        if n:
            return messagebox.showwarning(APP_TITLE, f"لا يمكن حذف حساب مرتبط بـ {n} عملية.\n"
                                                     "يمكنك إعادة تسميته بدلاً من ذلك.")
        if messagebox.askyesno(APP_TITLE, f"حذف حساب «{self.acc_rows[self.sel_acc][1]}»؟"):
            self.db.delete_account(self.sel_acc)
            self.sel_acc = None
            self.refresh_wealth()

    def do_transfer(self):
        fid, tid = self.acc_map.get(self.v_tfrom.get()), self.acc_map.get(self.v_tto.get())
        if not fid or not tid or fid == tid:
            return messagebox.showerror(APP_TITLE, "اختر حسابين مختلفين للتحويل.")
        try:
            amount = parse_amount(self.v_tamount.get())
        except ValueError:
            return messagebox.showerror(APP_TITLE, "أدخل مبلغاً صحيحاً أكبر من صفر.")
        d = parse_date(self.v_tdate.get())
        if not d:
            return messagebox.showerror(APP_TITLE, "صيغة التاريخ غير صحيحة.")
        self.db.add_transfer(d.isoformat(), fid, tid, amount, self.v_tnote.get().strip())
        self.v_tamount.set("")
        self.v_tnote.set("")
        self.refresh_wealth()
        self.toast(f"تم تحويل {self.money(amount)} من {self.v_tfrom.get()} إلى {self.v_tto.get()}")

    def delete_transfer(self):
        sel = self.tree_stmt.selection()
        key = self.stmt_keys.get(sel[0]) if sel else None
        if not key or not key.startswith("t"):
            return messagebox.showinfo(APP_TITLE, "اختر حركة تحويل من كشف الحساب.")
        if messagebox.askyesno(APP_TITLE, "حذف هذا التحويل؟ (يُحذف من الحسابين)"):
            self.db.delete_transfer(int(key[1:]))
            self.refresh_wealth()

    # ---------------- الادخار والاستثمار
    def build_assets_page(self, t):
        right, left = self.two_columns(t, "أصولي", "عمليات الأصل")
        # ---- إضافة أصل: النوع والوحدة فقط
        self.v_akind2, self.v_aunit2 = tk.StringVar(value=ASSET_KINDS[0]), tk.StringVar()
        f = ttk.Frame(right, style="Inner.TFrame")
        f.pack(side="bottom", fill="x", pady=(px(10), 0))
        r1 = self.row(f)
        lbl(r1, "الأصل", first=True)
        cbk = ttk.Combobox(r1, textvariable=self.v_akind2, state="readonly", width=13, justify="right",
                           values=ASSET_KINDS)
        cbk.pack(side="right")
        cbk.bind("<<ComboboxSelected>>", lambda e: self.on_asset_kind_change())
        lbl(r1, "الوحدة")
        self.cb_aunit2 = ttk.Combobox(r1, textvariable=self.v_aunit2, width=13, justify="right")
        self.cb_aunit2.pack(side="right")
        # حقول الزكاة: الغرض، والعيار أو النقاء، وطريقة التملك (تظهر بحسب نوع الأصل)
        self.v_azp, self.v_azk, self.v_aza = tk.StringVar(), tk.StringVar(), tk.StringVar()
        rz = self.row(f, pady=(px(8), 0))
        self.zk_asset_widgets = {}
        for key, text, var, w in (("purpose", "الغرض", self.v_azp, 20), ("purity", "العيار", self.v_azk, 9),
                                  ("acquired", "التملك", self.v_aza, 7)):
            lab = ttk.Label(rz, text=text, style="Card.TLabel")
            cb = ttk.Combobox(rz, textvariable=var, state="readonly", width=w, justify="right")
            self.zk_asset_widgets[key] = (lab, cb)
        r2 = self.row(f, pady=(px(8), 0))
        ttk.Button(r2, text="حذف", style="Danger.TButton", command=self.delete_asset).pack(side="left")
        ttk.Button(r2, text="حفظ التعديل", command=self.save_asset).pack(side="left", padx=px(6))
        ttk.Button(r2, text="إضافة أصل", style="Accent.TButton", command=self.add_asset).pack(side="right")
        ttk.Button(r2, text="تحديث الأسعار", command=self.bulk_price_update).pack(side="right", padx=px(6))
        self.on_asset_kind_change()
        fr, self.tree_ast = make_tree(right, ("الأصل", "الكمية", "سعر الشراء", "السعر الحالي", "القيمة الآن", "الربح"),
                                      (80, 95, 80, 85, 100, 100), height=4)
        fr.pack(fill="both", expand=True)
        self.tree_ast.bind("<<TreeviewSelect>>", self.on_asset_select)
        self.ast_chart = make_canvas(right, 130, draw_price_line)
        self.ast_chart.pack(fill="x", pady=(px(8), 0))

        # ---- تفاصيل الأصل والعمليات
        top = self.row(left)
        self.lbl_atitle = ttk.Label(top, style="Title.TLabel", anchor="e")
        self.lbl_atitle.pack(side="right")
        self.lbl_achange = ttk.Label(top, style="Card.TLabel", font=(FONT, 11, "bold"))
        self.lbl_achange.pack(side="left")
        self.lbl_ainfo = ttk.Label(left, style="Muted.TLabel", anchor="e", justify="right", wraplength=px(520))
        self.lbl_ainfo.pack(fill="x", pady=(px(2), px(6)))
        stats = self.row(left, pady=(0, px(8)))
        self.sa_cost = stat_card(stats, "تكلفة الشراء")
        self.sa_value = stat_card(stats, "القيمة الآن")
        self.sa_gain = stat_card(stats, "الربح / الخسارة")
        self.v_op, self.v_odate = tk.StringVar(value="شراء"), tk.StringVar(value=date.today().isoformat())
        self.v_oqty, self.v_oprice, self.v_oacc = tk.StringVar(), tk.StringVar(), tk.StringVar()
        o1 = self.row(left)
        lbl(o1, "العملية", first=True)
        cbo = ttk.Combobox(o1, textvariable=self.v_op, state="readonly", width=11, justify="right",
                           values=list(ASSET_OPS))
        cbo.pack(side="right")
        cbo.bind("<<ComboboxSelected>>", lambda e: self.on_op_change())
        lbl(o1, "التاريخ")
        date_field(o1, self.v_odate).pack(side="right")
        o2 = self.row(left, pady=(px(8), 0))
        self.lbl_oqty = ttk.Label(o2, text="الكمية", style="Card.TLabel")
        self.lbl_oqty.pack(side="right", padx=(px(5), 0))
        self.e_oqty = ttk.Entry(o2, textvariable=self.v_oqty, width=10, justify="right")
        self.e_oqty.pack(side="right")
        self.lbl_oprice = ttk.Label(o2, text="سعر الوحدة", style="Card.TLabel")
        self.lbl_oprice.pack(side="right", padx=(px(5), px(14)))
        self.e_oprice = ttk.Entry(o2, textvariable=self.v_oprice, width=11, justify="right")
        self.e_oprice.pack(side="right")
        o3 = self.row(left, pady=(px(8), 0))
        ttk.Button(o3, text="تسجيل", style="Accent.TButton", command=self.save_asset_op).pack(side="left")
        lbl(o3, "من / إلى حساب", first=True)
        self.cb_oacc = self.acc_combo(o3, self.v_oacc, 12)
        self.cb_oacc.pack(side="right")
        self.lbl_opreview = ttk.Label(left, style="Card.TLabel", anchor="e", justify="right",
                                      font=(FONT, 10, "bold"), wraplength=px(520))
        self.lbl_opreview.pack(fill="x", pady=(px(8), 0))
        for v in (self.v_oqty, self.v_oprice, self.v_op):
            v.trace_add("write", lambda *a: self.update_op_preview())
        b = self.row(left)
        b.pack(side="bottom", fill="x", pady=(px(8), 0))
        ttk.Button(b, text="حذف العملية المحددة", style="Danger.TButton", command=self.delete_asset_op).pack(side="left")
        fr2, self.tree_aops = make_tree(left, ("التاريخ", "العملية", "الكمية", "سعر الوحدة", "الإجمالي", "الحساب"),
                                        (90, 85, 75, 90, 95, 85), height=3)
        fr2.pack(fill="both", expand=True, pady=(px(8), 0))

    def on_asset_kind_change(self):
        units = ASSET_KIND_INFO[self.v_akind2.get()][0]
        self.cb_aunit2["values"] = units
        if self.v_aunit2.get() not in units:
            self.v_aunit2.set(units[0])
        self.zk_asset_layout()

    def zk_choices(self, kind):
        """خيارات حقول الزكاة لنوع الأصل: {الحقل: [(القيمة، النص)]}"""
        out = {}
        if zakat_needs_purpose(kind):
            out["purpose"] = [(k, l) for k, l, _ in ZAKAT_PURPOSES[kind]]
        if zakat_needs_purity(kind):
            out["purity"] = [(k, f"عيار {k}") for k in GOLD_KARATS] if kind == "ذهب" else [(k, f"{k}‰") for k in SILVER_PURITY]
        if zakat_needs_acquired(kind):
            out["acquired"] = list(ZAKAT_ACQUIRED)
        return out

    def zk_asset_layout(self):
        ch = self.zk_choices(self.v_akind2.get())
        self.zk_asset_widgets["purity"][0].configure(text="العيار" if self.v_akind2.get() == "ذهب" else "النقاء")
        first = True
        for key, (lab, cb) in self.zk_asset_widgets.items():
            lab.pack_forget()
            cb.pack_forget()
            if key in ch:
                cb["values"] = ["—"] + [l for _, l in ch[key]]
                lab.pack(side="right", padx=(px(5), 0 if first else px(14)))
                cb.pack(side="right")
                first = False

    def zk_asset_values(self, kind):
        """قيم حقول الزكاة المختارة في النموذج: (الغرض، العيار، التملك)"""
        ch, out = self.zk_choices(kind), []
        for key, var in (("purpose", self.v_azp), ("purity", self.v_azk), ("acquired", self.v_aza)):
            out.append(next((k for k, l in ch.get(key, []) if l == var.get()), None))
        return out

    def zk_asset_show(self, kind, values):
        ch = self.zk_choices(kind)
        for key, var, v in zip(("purpose", "purity", "acquired"), (self.v_azp, self.v_azk, self.v_aza), values):
            var.set(next((l for k, l in ch.get(key, []) if k == v or (key == "purity" and v and k == int(v))), "—"))

    def current_asset(self):
        return self.asset_rows.get(self.sel_asset) if self.sel_asset else None

    def on_op_change(self):
        a = self.current_asset()
        kind, unit = (a[2], a[3]) if a else ("أخرى", "وحدة")
        price = self.v_op.get() == "تحديث السعر"
        self.e_oqty.state(["disabled"] if price else ["!disabled"])
        if hasattr(self, "cb_oacc"):
            self.cb_oacc.state(["disabled"] if price else ["readonly", "!disabled"])
        self.lbl_oqty.configure(text=asset_qty_label(kind, unit))
        self.lbl_oprice.configure(text=("السعر الجديد — " if price else "") + asset_price_label(kind, unit)
                                  + (" عند البيع" if self.v_op.get() == "بيع" else ""))
        self.update_op_preview()

    @staticmethod
    def num(var):
        try:
            return parse_amount(var.get())
        except (ValueError, TypeError):
            return None

    def update_op_preview(self):
        """الإجمالي وأثر العملية يُحسبان فوراً أثناء الكتابة."""
        a = self.current_asset()
        if not a:
            self.lbl_opreview.configure(text="")
            return
        h = self.db.holding(a[0])
        unit, op = a[3], self.v_op.get()
        qty, price = self.num(self.v_oqty), self.num(self.v_oprice)
        text, color = "", C["text"]
        if op == "تحديث السعر":
            if price and h["qty"]:
                value = h["qty"] * price
                gain = value - h["cost"]
                pct = gain / h["cost"] * 100 if h["cost"] else 0
                text = (f"قيمة ما تملكه: {h['qty']:g} {unit} × {fmt(price)} = {self.money(value)}\n"
                        f"مقارنة بتكلفة الشراء {fmt(h['cost'])}: {'ربح' if gain >= 0 else 'خسارة'} "
                        f"{fmt(abs(gain))} ({pct:+.1f}%)")
                color = C["success"] if gain >= 0 else C["danger"]
            elif price:
                text = "لا تملك كمية من هذا الأصل حالياً."
        elif qty and price:
            total = qty * price
            text = f"الإجمالي: {qty:g} {unit} × {fmt(price)} = {self.money(total)}"
            if op == "بيع":
                if qty > h["qty"] + 1e-9:
                    text += f"\nالكمية أكبر مما تملك ({h['qty']:g} {unit})"
                    color = C["danger"]
                else:
                    gain = total - h["avg"] * qty
                    text += f"\n{'ربحك' if gain >= 0 else 'خسارتك'} من هذا البيع: {fmt(abs(gain))} " \
                            f"(سعر شرائك المتوسط {fmt(h['avg'])})"
                    color = C["success"] if gain >= 0 else C["danger"]
        self.lbl_opreview.configure(text=text, foreground=color)

    def refresh_assets_page(self):
        assets = self.db.assets()
        self.asset_rows = {a[0]: a for a in assets}
        self.tree_ast.clear()
        tc = tv = 0.0
        for aid, name, kind, unit, note in assets:
            h = self.db.holding(aid)
            tc += h["cost"]
            tv += h["value"]
            gain = h["unrealized"]
            self.tree_ast.add((name, f"{h['qty']:g} {unit}", fmt(h["avg"]) if h["qty"] else "—",
                               fmt(h["price"]) if h["price"] is not None else "—", fmt(h["value"]),
                               f"{'+' if gain >= 0 else '−'}{fmt(abs(gain))}"),
                              tags=("in",) if gain > 0 else ("over",) if gain < 0 else (), iid=f"s{aid}")
        if assets:
            g = tv - tc
            self.tree_ast.add(("الإجمالي", "", "", "", fmt(tv), f"{'+' if g >= 0 else '−'}{fmt(abs(g))}"),
                              tags=("total",))
        if self.sel_asset not in self.asset_rows:
            self.sel_asset = assets[0][0] if assets else None
        if self.sel_asset:
            self.tree_ast.selection_set(f"s{self.sel_asset}")
        self.show_asset()

    def on_asset_select(self, _e=None):
        sel = [i for i in self.tree_ast.selection() if i.startswith("s")]
        if not sel:
            return
        self.sel_asset = int(sel[0][1:])
        aid, name, kind, unit, note = self.asset_rows[self.sel_asset]
        if kind in ASSET_KIND_INFO:
            self.v_akind2.set(kind)
            self.on_asset_kind_change()
        self.v_aunit2.set(unit)
        self.zk_asset_show(kind, self.db.zakat_fields("assets", aid))
        self.show_asset()

    def show_asset(self):
        self.tree_aops.clear()
        self.aop_keys = {}
        a = self.current_asset()
        if not a:
            self.lbl_atitle.configure(text="لا توجد أصول بعد")
            self.lbl_achange.configure(text="")
            self.lbl_ainfo.configure(text="أضف أصلاً (ذهب، دولار، أرض...) من النموذج في الجهة اليمنى، ثم سجّل الشراء هنا.")
            for w in (self.sa_cost, self.sa_value, self.sa_gain):
                w.configure(text="—", foreground=C["text"])
            self.ast_chart.show([], None, "")
            self.on_op_change()
            return
        aid, name, kind, unit, note = a
        h = self.db.holding(aid)
        self.lbl_atitle.configure(text=name)
        if h["price"] is not None and h["avg"]:
            ch = (h["price"] - h["avg"]) / h["avg"] * 100
            self.lbl_achange.configure(text=f"{'▲' if ch >= 0 else '▼'} {ch:+.1f}%",
                                       foreground=C["success"] if ch >= 0 else C["danger"])
        else:
            self.lbl_achange.configure(text="")
        price = (f"{fmt(h['price'])} / {unit} (بتاريخ {h['price_date']})" if h["price"] is not None else "—")
        self.lbl_ainfo.configure(
            text=f"الكمية: {h['qty']:g} {unit}   •   سعر الشراء (المتوسط): "
                 f"{fmt(h['avg']) + ' / ' + unit if h['qty'] else '—'}   •   السعر الحالي: {price}"
                 + (f"\nربح محقق من عمليات بيع سابقة: {fmt(h['realized'])}" if h["realized"] else "")
                 + f"\nالزكاة: {self.zk_asset_reason(aid, kind, unit)}")
        self.sa_cost.configure(text=fmt(h["cost"]))
        self.sa_value.configure(text=fmt(h["value"]))
        g = h["unrealized"]
        self.sa_gain.configure(text=f"{'+' if g >= 0 else '−'}{fmt(abs(g))}",
                               foreground=C["success"] if g > 0 else C["danger"] if g < 0 else C["text"])
        for key, d, op, q, amt, p, acc, _note in self.db.asset_ops(aid):
            iid = self.tree_aops.add((d, op, f"{q:g}" if q is not None else "—", fmt(p),
                                      fmt(amt) if amt is not None else "—", acc or "—"),
                                     tags=("in",) if op == "بيع" else ("sub",) if op == "تحديث السعر" else ())
            self.aop_keys[iid] = key
        hist = sorted({(o[1], o[5]) for o in self.db.asset_ops(aid)})
        self.ast_chart.show(hist, h["avg"] if h["qty"] else None, f"تطور سعر {name} ({unit})")
        self.on_op_change()

    def zk_asset_reason(self, aid, kind, unit):
        purpose, purity, acquired = self.db.zakat_fields("assets", aid)
        a = {"kind": kind, "unit": unit, "purpose": purpose, "purity": purity, "acquired": acquired}
        c = zakat_classify(a)
        missing = [t for need, t in ((zakat_needs_purpose(kind) and not purpose, "الغرض"),
                                     (zakat_needs_purity(kind) and not purity and purpose != "wear_f", "العيار"),
                                     (zakat_needs_acquired(kind) and not acquired, "طريقة التملك")) if need]
        return f"حدّد {' و'.join(missing)} من النموذج في الجهة اليمنى" if missing else c["reason"]

    def asset_form(self):
        kind, unit = self.v_akind2.get(), self.v_aunit2.get().strip()
        if not unit:
            messagebox.showerror(APP_TITLE, "اختر وحدة الأصل.")
            return None
        purpose, purity, acquired = self.zk_asset_values(kind)
        self.asset_zk = dict(zakat_purpose=purpose, purity=purity, acquired=acquired)
        # مثل الهاتف: العيار والغرض في الاسم، فيمكن أن يكون لك ذهب للادخار وحلي للبس معاً
        p = next((l for k, l, _ in ZAKAT_PURPOSES.get(kind, []) if k == purpose), None)
        pur = (f" عيار {purity}" if kind == "ذهب" else f" {purity}‰") if purity else ""
        return asset_display_name(kind, unit) + pur + (f" — {p}" if p else ""), kind, unit, ""

    def add_asset(self):
        f = self.asset_form()
        if not f:
            return
        try:
            self.sel_asset = self.db.add_asset(*f)
            self.db.set_zakat_fields("assets", self.sel_asset, **self.asset_zk)
        except sqlite3.IntegrityError:
            self.sel_asset = self.db.conn.execute("SELECT id FROM assets WHERE name=?", (f[0],)).fetchone()[0]
            self.refresh_wealth()
            return messagebox.showinfo(APP_TITLE, f"«{f[0]}» موجود بالفعل في أصولك، وقد حددته لك.\n"
                                                  "سجّل عليه عملية الشراء الجديدة.")
        self.refresh_wealth()
        self.toast(f"تمت إضافة «{f[0]}» — سجّل الآن عملية الشراء من الجهة اليسرى")

    def save_asset(self):
        if not self.sel_asset:
            return
        f = self.asset_form()
        if not f:
            return
        old = self.asset_rows[self.sel_asset]
        if (old[2], old[3]) == (f[1], f[2]):   # النوع والوحدة كما هما: يبقى الاسم، وتُحفظ حقول الزكاة
            f = (old[1],) + f[1:]
        try:
            self.db.update_asset(self.sel_asset, *f)
        except sqlite3.IntegrityError:
            return messagebox.showerror(APP_TITLE, "يوجد أصل آخر بالاسم نفسه.")
        self.db.set_zakat_fields("assets", self.sel_asset, **self.asset_zk)
        self.refresh_wealth()
        self.toast("تم حفظ الأصل")

    def delete_asset(self):
        if not self.sel_asset:
            return
        name = self.asset_rows[self.sel_asset][1]
        if self.db.asset_loan_usage(self.sel_asset):
            return messagebox.showerror(APP_TITLE, f"«{name}» مرتبط بديون في صفحة الديون والقروض.\n"
                                                   "عدّل تلك الديون أو احذفها أولاً.")
        if messagebox.askyesno(APP_TITLE, f"حذف «{name}» وكل عملياته؟\n"
                                          "ستتغير أرصدة الحسابات المرتبطة بعمليات الشراء والبيع تبعاً لذلك."):
            self.db.delete_asset(self.sel_asset)
            self.sel_asset = None
            self.refresh_wealth()

    def save_asset_op(self):
        a = self.current_asset()
        if not a:
            return messagebox.showinfo(APP_TITLE, "أضف الأصل أو اختره من القائمة أولاً.")
        d = parse_date(self.v_odate.get())
        if not d:
            return messagebox.showerror(APP_TITLE, "صيغة التاريخ غير صحيحة.")
        price = self.num(self.v_oprice)
        if not price:
            return messagebox.showerror(APP_TITLE, f"أدخل {self.lbl_oprice.cget('text')} بشكل صحيح.")
        op = ASSET_OPS[self.v_op.get()]
        if op == "price":
            self.db.add_asset_price(a[0], d.isoformat(), price)
            self.toast(f"تم تحديث سعر {a[1]}")
        else:
            qty = self.num(self.v_oqty)
            if not qty:
                return messagebox.showerror(APP_TITLE, f"أدخل {self.lbl_oqty.cget('text')} بشكل صحيح.")
            if op == "sell" and qty > self.db.holding(a[0])["qty"] + 1e-9:
                return messagebox.showerror(APP_TITLE, "الكمية المباعة أكبر من الكمية التي تملكها.")
            self.db.add_asset_tx(a[0], d.isoformat(), op, qty, qty * price, self.acc_map.get(self.v_oacc.get()))
            self.toast(f"تم تسجيل {'الشراء' if op == 'buy' else 'البيع'}: {qty:g} {a[3]} — {self.money(qty * price)}")
        self.v_oqty.set("")
        self.v_oprice.set("")
        self.refresh_wealth()

    def delete_asset_op(self):
        sel = self.tree_aops.selection()
        key = self.aop_keys.get(sel[0]) if sel else None
        if key and key[0] in "LP":
            return messagebox.showinfo(APP_TITLE, "هذه الحركة مرتبطة بدين؛ عدّلها أو احذفها من صفحة الديون والقروض.")
        if not key or not messagebox.askyesno(APP_TITLE, "حذف العملية المحددة؟"):
            return
        (self.db.delete_asset_tx if key[0] == "x" else self.db.delete_asset_price)(int(key[1:]))
        self.refresh_wealth()

    def bulk_price_update(self):
        """نافذة واحدة لتحديث أسعار كل الأصول دفعة واحدة."""
        assets = [(a, self.db.holding(a[0])) for a in self.db.assets()]
        if not assets:
            return messagebox.showinfo(APP_TITLE, "لا توجد أصول بعد.")
        win = tk.Toplevel(self)
        win.withdraw()
        win.title("تحديث أسعار كل الأصول")
        win.configure(bg=C["bg"])
        win.resizable(False, False)
        win.transient(self)
        box = ttk.Frame(win, style="Card.TFrame", padding=px(18))
        box.pack(fill="both", expand=True, padx=px(12), pady=px(12))
        ttk.Label(box, text="تحديث أسعار كل الأصول", style="Title.TLabel", anchor="e").pack(fill="x")
        ttk.Label(box, text="اكتب السعر الجديد للأصول التي تغيّر سعرها، واترك الباقي فارغاً.",
                  style="Muted.TLabel", anchor="e").pack(fill="x", pady=(px(2), px(10)))
        v_date = tk.StringVar(value=date.today().isoformat())
        rd = self.row(box)
        lbl(rd, "التاريخ", first=True)
        date_field(rd, v_date).pack(side="right")
        grid = ttk.Frame(box, style="Inner.TFrame")
        grid.pack(fill="x", pady=(px(10), 0))
        for c, head in enumerate(("الأصل", "الكمية", "السعر الحالي", "السعر الجديد", "القيمة الجديدة / الربح")):
            ttk.Label(grid, text=head, style="Muted.TLabel").grid(row=0, column=4 - c, sticky="e", padx=px(6), pady=(0, px(4)))
        entries = []
        for i, (a, h) in enumerate(assets, start=1):
            v = tk.StringVar()
            ttk.Label(grid, text=a[1], style="Card.TLabel", font=(FONT, 10, "bold")).grid(row=i, column=4, sticky="e", padx=px(6), pady=px(3))
            ttk.Label(grid, text=f"{h['qty']:g} {a[3]}", style="Card.TLabel").grid(row=i, column=3, sticky="e", padx=px(6))
            ttk.Label(grid, text=fmt(h["price"]) if h["price"] is not None else "—", style="Card.TLabel"
                      ).grid(row=i, column=2, sticky="e", padx=px(6))
            ttk.Entry(grid, textvariable=v, width=11, justify="right").grid(row=i, column=1, padx=px(6))
            res = ttk.Label(grid, text="", style="Card.TLabel", width=26, anchor="e")
            res.grid(row=i, column=0, sticky="e", padx=px(6))

            def upd(*_a, v=v, h=h, res=res):
                p = self.num(v)
                if not p:
                    res.configure(text="")
                    return
                val = h["qty"] * p
                g = val - h["cost"]
                res.configure(text=f"{fmt(val)}  ({'+' if g >= 0 else '−'}{fmt(abs(g))})",
                              foreground=C["success"] if g >= 0 else C["danger"])
            v.trace_add("write", upd)
            entries.append((a, v))

        def save():
            d = parse_date(v_date.get())
            if not d:
                return messagebox.showerror(APP_TITLE, "صيغة التاريخ غير صحيحة.", parent=win)
            n = 0
            for a, v in entries:
                p = self.num(v)
                if p:
                    self.db.add_asset_price(a[0], d.isoformat(), p)
                    n += 1
            win.destroy()
            self.refresh_wealth()
            if n:
                self.toast(f"تم تحديث أسعار {n} أصل")

        bb = self.row(box, pady=(px(12), 0))
        ttk.Button(bb, text="حفظ الأسعار", style="Accent.TButton", command=save).pack(side="left")
        ttk.Button(bb, text="إلغاء", command=win.destroy).pack(side="left", padx=px(6))
        win.bind("<Escape>", lambda e: win.destroy())
        center_window(win, self)
        win.deiconify()
        win.grab_set()
        self.price_dialog = win

    # ---------------- الديون والقروض
    def build_loans_page(self, t):
        right, left = self.two_columns(t, "الديون والقروض", "السداد والاسترداد")
        self.v_ldir = tk.StringVar(value=list(LOAN_DIR_VALUES)[0])
        self.v_lperson, self.v_lamount, self.v_lnote = tk.StringVar(), tk.StringVar(), tk.StringVar()
        self.v_ldate, self.v_ldue, self.v_lacc = tk.StringVar(value=date.today().isoformat()), tk.StringVar(), \
            tk.StringVar()
        self.v_lcur, self.v_lrate = tk.StringVar(value=LOCAL_CURRENCY), tk.StringVar()
        self.lsrc_map, self.psrc_map = {}, {}
        f = ttk.Frame(right, style="Inner.TFrame")
        f.pack(side="bottom", fill="x", pady=(px(10), 0))
        r1 = self.row(f)
        lbl(r1, "النوع", first=True)
        ttk.Combobox(r1, textvariable=self.v_ldir, state="readonly", width=24, justify="right",
                     values=list(LOAN_DIR_VALUES)).pack(side="right")
        lbl(r1, "الشخص / الجهة")
        self.cb_lperson = ttk.Combobox(r1, textvariable=self.v_lperson, width=13, justify="right")
        self.cb_lperson.pack(side="right")
        r2 = self.row(f, pady=(px(8), 0))
        lbl(r2, "المبلغ", first=True)
        ttk.Entry(r2, textvariable=self.v_lamount, width=10, justify="right").pack(side="right")
        lbl(r2, "التاريخ")
        date_field(r2, self.v_ldate).pack(side="right")
        rc = self.row(f, pady=(px(8), 0))
        lbl(rc, "العملة", first=True)
        self.cb_lcur = ttk.Combobox(rc, textvariable=self.v_lcur, state="readonly", width=13, justify="right",
                                    values=[LOCAL_CURRENCY] + FOREIGN_CURRENCIES)
        self.cb_lcur.pack(side="right")
        self.cb_lcur.bind("<<ComboboxSelected>>", lambda e: self.on_loan_currency(True))
        lbl(rc, "سعر الصرف")
        self.e_lrate = ttk.Entry(rc, textvariable=self.v_lrate, width=8, justify="right")
        self.e_lrate.pack(side="right")
        self.lbl_lequiv = ttk.Label(rc, style="Muted.TLabel")
        self.lbl_lequiv.pack(side="right", padx=(px(6), 0))
        for v in (self.v_lamount, self.v_lrate):
            v.trace_add("write", lambda *a: self.show_loan_equiv())
        self.row_ldue = r3 = self.row(f, pady=(px(8), 0))
        lbl(r3, "الاستحقاق (اختياري)", first=True)
        date_field(r3, self.v_ldue).pack(side="right")
        # للزكاة (الديون التي لي فقط): نوعه، ورجاء سداده، وقيمة المؤجل لو بيع اليوم
        self.v_lzk, self.v_lzh, self.v_lzv = tk.StringVar(value="—"), tk.StringVar(value="—"), tk.StringVar()
        self.row_lzk = rz = self.row(f, pady=(px(8), 0))
        lbl(rz, "للزكاة", first=True)
        ttk.Combobox(rz, textvariable=self.v_lzk, state="readonly", width=9, justify="right",
                     values=["—"] + [l for _, l in ZAKAT_LOAN_KINDS]).pack(side="right")
        ttk.Combobox(rz, textvariable=self.v_lzh, state="readonly", width=11, justify="right",
                     values=["—"] + [l for _, l in ZAKAT_HOPE]).pack(side="right", padx=(0, px(6)))
        lbl(rz, "قيمة المؤجل")
        ttk.Entry(rz, textvariable=self.v_lzv, width=8, justify="right").pack(side="right")
        self.v_ldir.trace_add("write", lambda *a: self.zk_loan_layout())
        rs = self.row(f, pady=(px(8), 0))
        lbl(rs, "من / إلى (حساب أو مدخرات)", first=True)
        self.cb_lsrc = ttk.Combobox(rs, textvariable=self.v_lacc, state="readonly", width=26, justify="right")
        self.cb_lsrc.pack(side="right")
        self.cb_lsrc.bind("<<ComboboxSelected>>", lambda e: self.on_loan_source())
        r4 = self.row(f, pady=(px(8), 0))
        lbl(r4, "ملاحظة", first=True)
        ttk.Entry(r4, textvariable=self.v_lnote, justify="right").pack(side="right", fill="x", expand=True)
        r5 = self.row(f, pady=(px(8), 0))
        self.zk_loan_layout()
        ttk.Button(r5, text="حذف", style="Danger.TButton", command=self.delete_loan).pack(side="left")
        ttk.Button(r5, text="حفظ التعديل", command=self.save_loan).pack(side="left", padx=px(6))
        ttk.Button(r5, text="إضافة", style="Accent.TButton", command=self.add_loan).pack(side="right")
        fr, self.tree_loan = make_tree(right, ("النوع", "الشخص / الجهة", "المبلغ", "المتبقي", "الاستحقاق", "الحالة"),
                                       (60, 90, 110, 110, 80, 70), height=4)
        fr.pack(fill="both", expand=True)
        self.tree_loan.bind("<<TreeviewSelect>>", self.on_loan_select)

        self.lbl_ltitle = ttk.Label(left, style="Title.TLabel", anchor="e")
        self.lbl_ltitle.pack(fill="x")
        self.lbl_linfo = ttk.Label(left, style="Muted.TLabel", anchor="e", justify="right", wraplength=px(520))
        self.lbl_linfo.pack(fill="x", pady=(px(2), px(6)))
        pb = self.row(left)
        self.lbl_lpct = ttk.Label(pb, style="Card.TLabel")
        self.lbl_lpct.pack(side="right", padx=(0, px(8)))
        self.pb_loan = ttk.Progressbar(pb, maximum=100, style="Budget.Horizontal.TProgressbar")
        self.pb_loan.pack(side="right", fill="x", expand=True)
        stats = self.row(left, pady=(px(8), px(8)))
        self.sl_amount = stat_card(stats, "المبلغ")
        self.sl_paid = stat_card(stats, "المسدَّد")
        self.sl_left = stat_card(stats, "المتبقي")
        self.v_pdate, self.v_pamount = tk.StringVar(value=date.today().isoformat()), tk.StringVar()
        self.v_pacc, self.v_pnote2, self.v_prate = tk.StringVar(), tk.StringVar(), tk.StringVar()
        p1 = self.row(left)
        lbl(p1, "التاريخ", first=True)
        date_field(p1, self.v_pdate).pack(side="right")
        lbl(p1, "المبلغ")
        ttk.Entry(p1, textvariable=self.v_pamount, width=10, justify="right").pack(side="right")
        ttk.Button(p1, text="كامل المتبقي", style="Small.TButton", command=self.fill_loan_rest).pack(side="right", padx=(px(4), 0))
        p2 = self.row(left, pady=(px(8), 0))
        lbl(p2, "من / إلى", first=True)
        self.cb_psrc = ttk.Combobox(p2, textvariable=self.v_pacc, state="readonly", width=22, justify="right")
        self.cb_psrc.pack(side="right")
        self.cb_psrc.bind("<<ComboboxSelected>>", lambda e: self.on_pay_source())
        lbl(p2, "سعر الصرف")
        self.e_prate = ttk.Entry(p2, textvariable=self.v_prate, width=8, justify="right")
        self.e_prate.pack(side="right")
        p3 = self.row(left, pady=(px(8), 0))
        self.btn_lpay = ttk.Button(p3, text="تسجيل دفعة", style="Accent.TButton", command=self.add_loan_payment)
        self.btn_lpay.pack(side="left")
        lbl(p3, "ملاحظة", first=True)
        ttk.Entry(p3, textvariable=self.v_pnote2, justify="right").pack(side="right", fill="x", expand=True,
                                                                          padx=(0, px(8)))
        b = self.row(left)
        b.pack(side="bottom", fill="x", pady=(px(8), 0))
        ttk.Button(b, text="حذف الدفعة المحددة", style="Danger.TButton", command=self.delete_loan_payment).pack(side="left")
        fr2, self.tree_lpay = make_tree(left, ("التاريخ", "المبلغ", "من / إلى", "ملاحظة"), (95, 150, 120, 150), height=2)
        fr2.pack(fill="both", expand=True, pady=(px(8), 0))

    def zk_loan_layout(self):
        """حقول الزكاة تظهر للديون التي لي فقط."""
        if not hasattr(self, "row_lzk"):
            return
        if LOAN_DIR_VALUES.get(self.v_ldir.get()) == "lent":
            if not self.row_lzk.winfo_ismapped():
                self.row_lzk.pack(fill="x", pady=(px(8), 0), after=self.row_ldue)
        else:
            self.row_lzk.pack_forget()

    def zk_loan_values(self):
        kind = next((k for k, l in ZAKAT_LOAN_KINDS if l == self.v_lzk.get()), None)
        hope = next((k for k, l in ZAKAT_HOPE if l == self.v_lzh.get()), None)
        v = self.v_lzv.get().strip()
        try:
            value = parse_amount(v) if v else None
        except ValueError:
            messagebox.showerror(APP_TITLE, "أدخل رقماً صحيحاً لقيمة الدين لو بيع اليوم، أو اتركها فارغة.")
            return None
        return dict(zakat_kind=kind, zakat_hope=hope, zakat_value=value)

    # ---- العملة ومصدر المبلغ
    def loan_sources(self, currency):
        """الحسابات، ثم مدخراتك من عملة الدين إن كانت أجنبية: {الاسم الظاهر: ("acc"|"asset", id)}"""
        m = {name: ("acc", aid) for name, aid in self.acc_map.items()}
        if currency:
            for aid, name in self.db.currency_assets(currency):
                m[f"مدخراتي: {name}"] = ("asset", aid)
        return m

    def loan_currency(self):
        c = self.v_lcur.get()
        return "" if c == LOCAL_CURRENCY else c

    def on_loan_currency(self, user=False):
        cur = self.loan_currency()
        self.lsrc_map = self.loan_sources(cur)
        keep = self.v_lacc.get() if self.v_lacc.get() in self.lsrc_map else None
        default = next(iter(self.acc_map), "")
        set_combo(self.cb_lsrc, self.v_lacc, list(self.lsrc_map), keep or default)
        self.e_lrate.state(["!disabled"] if cur else ["disabled"])
        if not cur:
            self.v_lrate.set("")
        elif user:
            r = self.db.currency_rate(cur)
            self.v_lrate.set(f"{r:g}" if r else "")
        self.show_loan_equiv()

    def on_loan_source(self):
        src = self.lsrc_map.get(self.v_lacc.get())
        if src and src[0] == "asset" and not self.v_lrate.get().strip():
            r = self.db.currency_rate(self.loan_currency())
            if r:
                self.v_lrate.set(f"{r:g}")

    def show_loan_equiv(self):
        cur = self.loan_currency()
        txt = ""
        if cur:
            try:
                txt = f"= {fmt(parse_amount(self.v_lamount.get()) * parse_amount(self.v_lrate.get()))}"
            except ValueError:
                txt = ""
        self.lbl_lequiv.configure(text=txt)

    def on_pay_source(self):
        src = self.psrc_map.get(self.v_pacc.get())
        if src and src[0] == "asset" and self.sel_loan:
            r = self.db.currency_rate(self.loan_rows[self.sel_loan][11])
            if r:
                self.v_prate.set(f"{r:g}")

    def src_label(self, acc_name, asset_name):
        return f"مدخراتي: {asset_name}" if asset_name else acc_name

    def loan_status(self, l):
        left = l[4] - l[8]
        if left <= 0.005:
            return "مسدَّد ✓", ("done",)
        if l[5] and l[5] < date.today().isoformat():
            return "متأخر", ("over",)
        return "جارٍ", ()

    def refresh_loans_page(self):
        self.cb_lperson["values"] = self.db.people()
        self.on_loan_currency()
        loans = self.db.loans()
        self.loan_rows = {l[0]: l for l in loans}
        self.tree_loan.clear()
        # الجارية أولاً
        for l in sorted(loans, key=lambda l: l[4] - l[8] <= 0.005):
            status, tags = self.loan_status(l)
            self.tree_loan.add((LOAN_DIRS[l[1]], l[2], loan_amount_text(l[4], l[11]),
                                loan_amount_text(max(0, l[4] - l[8]), l[11]), l[5] or "—", status),
                               tags=tags, iid=f"l{l[0]}")
        if self.sel_loan in self.loan_rows:
            self.tree_loan.selection_set(f"l{self.sel_loan}")
        else:
            self.sel_loan = None
        self.show_loan()

    def on_loan_select(self, _e=None):
        sel = self.tree_loan.selection()
        if not sel:
            return
        self.sel_loan = int(sel[0][1:])
        l = self.loan_rows[self.sel_loan]
        self.v_ldir.set(next(k for k, v in LOAN_DIR_VALUES.items() if v == l[1]))
        self.v_lperson.set(l[2])
        self.v_ldate.set(l[3])
        self.v_lamount.set(f"{l[4]:g}")
        self.v_ldue.set(l[5] or "")
        self.v_lcur.set(l[11] or LOCAL_CURRENCY)
        self.on_loan_currency()
        self.v_lrate.set(f"{l[12]:g}" if l[11] else "")
        src = self.src_label(l[10], l[14])
        if src in self.lsrc_map:
            self.v_lacc.set(src)
        self.v_lnote.set(l[7] or "")
        zk, zh, zv = self.db.zakat_fields("loans", l[0])
        self.v_lzk.set(dict(ZAKAT_LOAN_KINDS).get(zk, "—"))
        self.v_lzh.set(dict(ZAKAT_HOPE).get(zh, "—"))
        self.v_lzv.set(f"{zv:g}" if zv is not None else "")
        self.show_loan()
        if src in self.psrc_map:
            self.v_pacc.set(src)

    def show_loan(self):
        self.tree_lpay.clear()
        self.lpay_keys = {}
        if not self.sel_loan:
            self.lbl_ltitle.configure(text="اختر ديناً من القائمة", foreground=C["text"])
            self.lbl_linfo.configure(text="سجّل هنا ما أقرضته لغيرك أو ما اقترضته، ثم دفعات السداد أو الاسترداد.")
            self.lbl_lpct.configure(text="")
            self.pb_loan.configure(value=0)
            for w in (self.sl_amount, self.sl_paid, self.sl_left):
                w.configure(text="—", foreground=C["text"])
            self.psrc_map = self.loan_sources("")
            set_combo(self.cb_psrc, self.v_pacc, list(self.psrc_map),
                      self.v_pacc.get() if self.v_pacc.get() in self.psrc_map else next(iter(self.acc_map), ""))
            self.e_prate.state(["disabled"])
            self.v_prate.set("")
            return
        l = self.loan_rows[self.sel_loan]
        lent = l[1] == "lent"
        status, _ = self.loan_status(l)
        left = max(0, l[4] - l[8])
        self.lbl_ltitle.configure(text=(f"أقرضتُ {l[2]}" if lent else f"اقترضتُ من {l[2]}") + f"   ({status})",
                                  foreground=C["success"] if status.startswith("مسدَّد") else
                                  C["danger"] if status == "متأخر" else C["text"])
        cur = l[11]
        src = self.src_label(l[10], l[14]) or "—"
        info = f"بتاريخ {l[3]}   •   {'من' if lent else 'إلى'}: {src}   •   الاستحقاق: {l[5] or 'غير محدد'}"
        if cur:
            fx = self.db.loan_fx(l)
            info += (f"\nسعر الصرف يوم الدين {l[12]:g}  =  {self.money(l[4] * l[12])}"
                     f"\nالسعر الحالي {fx['rate_now']:g}   •   المتبقي يعادل {self.money(left * fx['rate_now'])}")
            diff = fx["realized"] + fx["unrealized"]
            if abs(diff) > 0.005:
                info += f"\nفرق سعر الصرف: {'ربح' if diff > 0 else 'خسارة'} {self.money(abs(diff))}"
                if abs(fx["realized"]) > 0.005:
                    info += f" (منه {self.money(fx['realized'])} محقق من الدفعات)"
        if lent:
            zk, zh, _ = self.db.zakat_fields("loans", l[0])
            info += "\nالزكاة: " + ("دين متعثر: لا يُحسب، ويُزكّى بعد قبضه عن سنة واحدة" if zh == "bad" else
                                    "دين تجارة مرجوّ: يُزكّى كل سنة" if zk == "trade" and zh == "good" else
                                    "قرض حسن: لا زكاة فيه حتى يُقبض، ثم عن سنة واحدة" if zk == "qard" and zh == "good" else
                                    "حدّد نوعه ورجاء سداده من النموذج في الجهة اليمنى")
        self.lbl_linfo.configure(text=info + (f"\n{l[7]}" if l[7] else ""))
        pct = l[8] / l[4] * 100 if l[4] else 0
        self.pb_loan.configure(value=min(pct, 100))
        self.lbl_lpct.configure(text=f"{pct:.0f}% {'مُسترد' if lent else 'مُسدَّد'}")
        self.sl_paid.name_lbl.configure(text="المُسترد" if lent else "المسدَّد")
        self.btn_lpay.configure(text="تسجيل استرداد" if lent else "تسجيل سداد")
        self.sl_amount.configure(text=loan_amount_text(l[4], cur))
        self.sl_paid.configure(text=loan_amount_text(l[8], cur))
        self.sl_left.configure(text=loan_amount_text(left, cur),
                               foreground=C["success"] if left <= 0.005 else C["text"])
        # الدفعات: من الحسابات أو من/إلى مدخرات العملة نفسها
        self.psrc_map = self.loan_sources(cur)
        default = self.src_label(l[10], l[14])   # افتراضياً: حيث خرج الدين أو دخل
        if default not in self.psrc_map:
            default = next(iter(self.acc_map), "")
        set_combo(self.cb_psrc, self.v_pacc, list(self.psrc_map), default)
        self.e_prate.state(["!disabled"] if cur else ["disabled"])
        self.v_prate.set(f"{fx['rate_now']:g}" if cur else "")
        for pid, d, amt, acc, note, rate in self.db.loan_payments(l[0]):
            iid = self.tree_lpay.add((d, loan_amount_text(amt, cur) + (f" × {rate:g}" if cur else ""),
                                      acc or "—", note or ""))
            self.lpay_keys[iid] = pid

    def loan_form(self):
        person = self.v_lperson.get().strip()
        if not person:
            messagebox.showerror(APP_TITLE, "اكتب اسم الشخص أو الجهة.")
            return None
        try:
            amount = parse_amount(self.v_lamount.get())
        except ValueError:
            messagebox.showerror(APP_TITLE, "أدخل مبلغاً صحيحاً أكبر من صفر.")
            return None
        d = parse_date(self.v_ldate.get())
        due_s = self.v_ldue.get().strip()
        due = parse_date(due_s) if due_s else None
        if not d or (due_s and not due):
            messagebox.showerror(APP_TITLE, "صيغة التاريخ غير صحيحة.")
            return None
        cur, rate = self.loan_currency(), 1.0
        if cur:
            try:
                rate = parse_amount(self.v_lrate.get())
            except ValueError:
                messagebox.showerror(APP_TITLE, f"أدخل سعر صرف {cur} بعملتك المحلية (مثلاً 3.75).")
                return None
        kind, sid = self.lsrc_map.get(self.v_lacc.get(), ("acc", None))
        direction = LOAN_DIR_VALUES[self.v_ldir.get()]
        if kind == "asset" and direction == "lent":
            have = self.db.holding(sid)["qty"]
            old = self.loan_rows.get(self.sel_loan) if getattr(self, "editing_loan", False) else None
            if old and old[13] == sid and old[1] == "lent":
                have += old[4]   # عند التعديل: المبلغ القديم عاد إلى المدخرات
            if amount > have + 1e-9:
                messagebox.showerror(APP_TITLE, f"المبلغ أكبر مما في مدخراتك ({have:g} {cur}).")
                return None
        return (direction, person, d.isoformat(), amount, due.isoformat() if due else None,
                sid if kind == "acc" else None, self.v_lnote.get().strip(),
                dict(currency=cur, rate=rate, asset=sid if kind == "asset" else None))

    def add_loan(self):
        self.editing_loan = False
        f, z = self.loan_form(), self.zk_loan_values()
        if f and z is not None:
            self.sel_loan = self.db.add_loan(*f[:-1], **f[-1])
            if f[0] == "lent":
                self.db.set_zakat_fields("loans", self.sel_loan, **z)
            self.refresh_wealth()
            self.toast("تم تسجيل الدين")

    def save_loan(self):
        if not self.sel_loan:
            return
        self.editing_loan = True
        f, z = self.loan_form(), self.zk_loan_values()
        if f and z is not None:
            self.db.update_loan(self.sel_loan, *f[:-1], **f[-1])
            if f[0] == "lent":
                self.db.set_zakat_fields("loans", self.sel_loan, **z)
            self.refresh_wealth()
            self.toast("تم حفظ الدين")

    def delete_loan(self):
        if self.sel_loan and messagebox.askyesno(APP_TITLE, "حذف هذا الدين وكل دفعات سداده؟"):
            self.db.delete_loan(self.sel_loan)
            self.sel_loan = None
            self.refresh_wealth()

    def fill_loan_rest(self):
        if self.sel_loan:
            l = self.loan_rows[self.sel_loan]
            self.v_pamount.set(f"{max(0, l[4] - l[8]):g}")

    def add_loan_payment(self):
        if not self.sel_loan:
            return messagebox.showinfo(APP_TITLE, "اختر الدين من القائمة أولاً.")
        l = self.loan_rows[self.sel_loan]
        try:
            amount = parse_amount(self.v_pamount.get())
        except ValueError:
            return messagebox.showerror(APP_TITLE, "أدخل مبلغاً صحيحاً أكبر من صفر.")
        if amount > l[4] - l[8] + 0.005:
            return messagebox.showerror(APP_TITLE, f"المبلغ أكبر من المتبقي ({loan_amount_text(l[4] - l[8], l[11])}).")
        d = parse_date(self.v_pdate.get())
        if not d:
            return messagebox.showerror(APP_TITLE, "صيغة التاريخ غير صحيحة.")
        rate = 1.0
        if l[11]:
            try:
                rate = parse_amount(self.v_prate.get())
            except ValueError:
                return messagebox.showerror(APP_TITLE, f"أدخل سعر صرف {l[11]} يوم الدفعة.")
        kind, sid = self.psrc_map.get(self.v_pacc.get(), ("acc", None))
        if kind == "asset" and l[1] == "borrowed" and amount > self.db.holding(sid)["qty"] + 1e-9:
            return messagebox.showerror(APP_TITLE, f"المبلغ أكبر مما في مدخراتك ({self.db.holding(sid)['qty']:g} {l[11]}).")
        self.db.add_loan_payment(l[0], d.isoformat(), amount, sid if kind == "acc" else None,
                                 self.v_pnote2.get().strip(), rate=rate, asset=sid if kind == "asset" else None)
        self.v_pamount.set("")
        self.v_pnote2.set("")
        self.refresh_wealth()
        l = self.loan_rows[self.sel_loan]
        if l[4] - l[8] <= 0.005:
            self.toast(f"✓ تم سداد الدين بالكامل ({l[2]})")

    def delete_loan_payment(self):
        sel = self.tree_lpay.selection()
        if sel and messagebox.askyesno(APP_TITLE, "حذف الدفعة المحددة؟"):
            self.db.delete_loan_payment(self.lpay_keys[sel[0]])
            self.refresh_wealth()

    def data_wealth(self):
        nw = self.db.net_worth()
        bal = self.db.balances()
        accs = [(a[1], ACCOUNT_KINDS.get(a[2], a[2]), a[3], a[4], bal[a[0]]) for a in self.db.accounts()]
        assets = []
        for aid, name, kind, unit, note in self.db.assets():
            h = self.db.holding(aid)
            assets.append((name, kind, f"{h['qty']:g} {unit}", h["cost"], h["value"], h["unrealized"], h["realized"]))
        loans = []
        for l in self.db.loans():
            loans.append((LOAN_DIRS[l[1]], l[2], l[3], l[11] or "محلية", l[4], float(l[8]), max(0.0, l[4] - l[8]),
                          max(0.0, l[4] - l[8]) * self.db.loan_rate_now(l), l[5] or "", self.loan_status(l)[0]))
        return dict(
            name="wealth", title="تقرير الثروة والحسابات", subtitle=f"بتاريخ {date.today().isoformat()}",
            cards=[("صافي الثروة", self.money(nw["net"])), ("أرصدة الحسابات", self.money(nw["cash"])),
                   ("الاستثمارات", self.money(nw["invest"])), ("لي عند الآخرين", self.money(nw["receivable"])),
                   ("عليّ للآخرين", self.money(nw["payable"]))],
            donut=[("الحسابات", max(0, nw["cash"])), ("الاستثمارات", nw["invest"]),
                   ("لي عند الآخرين", nw["receivable"])], donut_title="توزيع الأصول",
            tables=[dict(title="الحسابات", header=["الحساب", "النوع", "الرصيد الافتتاحي", "بتاريخ", "الرصيد الحالي"],
                         rows=accs),
                    dict(title="الادخار والاستثمار", header=["الأصل", "النوع", "الكمية", "التكلفة", "القيمة الحالية",
                                                            "ربح غير محقق", "ربح محقق"], rows=assets),
                    dict(title="الديون والقروض", header=["النوع", "الشخص", "التاريخ", "العملة", "المبلغ", "المسدد",
                                                        "المتبقي", "المتبقي بالمحلية", "الاستحقاق", "الحالة"], rows=loans)])

    # ------------------------------------------------------------ تبويب الإعدادات
    def build_settings_tab(self, t):
        cols = ttk.Frame(scrollable(t))
        cols.pack(fill="both", expand=True, padx=(0, px(4)))
        right, left = ttk.Frame(cols), ttk.Frame(cols)
        right.grid(row=0, column=1, sticky="nsew", padx=(px(7), 0))
        left.grid(row=0, column=0, sticky="nsew", padx=(0, px(7)))
        cols.columnconfigure(0, weight=1, uniform="c")
        cols.columnconfigure(1, weight=1, uniform="c")
        wrap = px(440)

        gen = ttk.LabelFrame(right, text=" عام ")
        gen.pack(fill="x")
        self.v_currency, self.v_budget, self.v_theme = tk.StringVar(), tk.StringVar(), tk.StringVar()
        for i, (text, widget) in enumerate((
            ("رمز العملة (مثال: د.ل، ر.س، $):", ttk.Entry(gen, textvariable=self.v_currency, width=12, justify="center")),
            ("الميزانية الشهرية العامة (0 = بدون):", ttk.Entry(gen, textvariable=self.v_budget, width=12, justify="center")),
            ("مظهر التطبيق:", cb_theme := ttk.Combobox(gen, textvariable=self.v_theme, state="readonly", width=18,
                                                       justify="right", values=list(THEME_LABELS.values()))),
        )):
            ttk.Label(gen, text=text, style="Card.TLabel").grid(row=i, column=1, sticky="e", pady=px(4))
            widget.grid(row=i, column=0, sticky="w", padx=px(8), pady=px(4))
        ttk.Label(gen, text="الميزانية العامة تظهر كشريط أسفل قائمة المصروفات، ويمكن تحديد ميزانية لكل "
                            "تصنيف من صفحة التصنيفات.", style="Muted.TLabel", wraplength=wrap,
                  justify="right").grid(row=3, column=0, columnspan=2, sticky="e", pady=(px(4), px(8)))
        ttk.Button(gen, text="حفظ الإعدادات", style="Accent.TButton",
                   command=self.save_settings).grid(row=4, column=0, columnspan=2, sticky="e")
        gen.columnconfigure(0, weight=1)
        cb_theme.bind("<<ComboboxSelected>>", self.apply_theme_choice)

        sec = ttk.LabelFrame(right, text=" الأمان ")
        sec.pack(fill="x", pady=(px(12), 0))
        self.lbl_sec = ttk.Label(sec, style="Card.TLabel", anchor="e")
        self.lbl_sec.pack(fill="x")
        ttk.Label(sec, text="عند تعيين كلمة مرور ستُطلب في كل مرة تفتح فيها التطبيق، ويمكنك قفله "
                            "يدوياً من زر 🔒 أعلى النافذة.", style="Muted.TLabel", wraplength=wrap,
                  justify="right", anchor="e").pack(fill="x", pady=(px(4), px(8)))
        self.sec_btns = ttk.Frame(sec, style="Inner.TFrame")
        self.sec_btns.pack(anchor="e")

        info = ttk.LabelFrame(right, text=" معلومات البيانات ")
        info.pack(fill="x", pady=(px(12), 0))
        self.lbl_info = ttk.Label(info, style="Card.TLabel", anchor="e", justify="right")
        self.lbl_info.pack(fill="x")
        self.lbl_path = ttk.Label(info, style="Muted.TLabel", anchor="e", justify="right", wraplength=wrap)
        self.lbl_path.pack(fill="x", pady=(px(6), px(8)))
        ttk.Button(info, text="فتح مجلد البيانات", command=self.open_data_folder).pack(anchor="e")

        ab = ttk.LabelFrame(right, text=" حول البرنامج ")
        ab.pack(fill="x", pady=(px(12), 0))
        ttk.Label(ab, text=f"{APP_TITLE}   •   إعداد: {AUTHOR_NAME}", style="Card.TLabel", anchor="e").pack(fill="x")
        wr = ttk.Frame(ab, style="Inner.TFrame")
        wr.pack(fill="x", pady=(px(6), 0))
        ttk.Label(wr, text="للتواصل والاقتراحات عبر واتساب:", style="Card.TLabel").pack(side="right")
        wa = ttk.Label(wr, text="\u200e" + AUTHOR_WHATSAPP, style="Card.TLabel", foreground=C["accent"], cursor="hand2")
        wa.pack(side="right", padx=(px(6), 0))
        wa.bind("<Button-1>", lambda e: webbrowser.open(AUTHOR_WHATSAPP_URL))
        ttk.Button(wr, text="مراسلة", style="Small.TButton",
                   command=lambda: webbrowser.open(AUTHOR_WHATSAPP_URL)).pack(side="left")


        bk = ttk.LabelFrame(left, text=" النسخ الاحتياطي ")
        bk.pack(fill="x")
        ttk.Label(bk, text="احفظ نسخة من كل بياناتك في ملف، واسترجعها لاحقاً أو على جهاز آخر.",
                  style="Muted.TLabel", anchor="e", wraplength=wrap, justify="right").pack(fill="x", pady=(0, px(8)))
        row = ttk.Frame(bk, style="Inner.TFrame")
        row.pack(anchor="e")
        ttk.Button(row, text="إنشاء نسخة احتياطية", style="Accent.TButton",
                   command=self.do_backup).pack(side="right", padx=(0, px(6)))
        ttk.Button(row, text="دمج نسخة من جهاز آخر", command=self.do_merge).pack(side="right", padx=(0, px(6)))
        row2 = ttk.Frame(bk, style="Inner.TFrame")
        row2.pack(anchor="e", pady=(px(6), 0))
        ttk.Button(row2, text="استعادة (استبدال كامل)", style="Small.TButton", command=self.do_restore).pack(side="right")
        ttk.Label(bk, text="«الدمج» يضيف إلى بياناتك ما سجّلته على الهاتف دون أن يحذف شيئاً، "
                           "أما «الاستعادة» فتستبدل بياناتك كلها بمحتوى النسخة.", style="Muted.TLabel",
                  anchor="e", wraplength=wrap, justify="right").pack(fill="x", pady=(px(8), 0))
        ttk.Separator(bk).pack(fill="x", pady=(px(10), px(8)))
        self.v_autobk = tk.IntVar(value=1)
        ttk.Checkbutton(bk, text="نسخة احتياطية تلقائية كل يوم عند إغلاق البرنامج (تُحفظ آخر 7 نسخ)",
                        variable=self.v_autobk, style="Card.TCheckbutton",
                        command=self.toggle_auto_backup).pack(anchor="e")
        self.lbl_bk_folder = ttk.Label(bk, style="Muted.TLabel", anchor="e", justify="right", wraplength=wrap)
        self.lbl_bk_folder.pack(fill="x", pady=(px(4), px(4)))
        row3 = ttk.Frame(bk, style="Inner.TFrame")
        row3.pack(anchor="e")
        ttk.Button(row3, text="اختيار مجلد…", style="Small.TButton",
                   command=self.choose_backup_folder).pack(side="right")
        self.btn_bk_default = ttk.Button(row3, text="المجلد الافتراضي", style="Small.TButton",
                                         command=lambda: self.set_backup_folder(""))
        self.btn_bk_default.pack(side="right", padx=(px(6), 0))
        ttk.Button(row3, text="فتح المجلد", style="Small.TButton",
                   command=self.open_backup_folder).pack(side="right", padx=(px(6), 0))
        ttk.Label(bk, text="اختر مجلد OneDrive أو Google Drive أو فلاشة، لتبقى نسخك سليمة حتى لو تعطّل الجهاز.",
                  style="Muted.TLabel", anchor="e", wraplength=wrap, justify="right").pack(fill="x", pady=(px(4), 0))

        dz = ttk.LabelFrame(left, text=" تصفير النظام ")
        dz.pack(fill="x", pady=(px(12), 0))
        ttk.Label(dz, text="تُحفظ نسخة احتياطية تلقائياً قبل أي عملية تصفير.", style="Muted.TLabel",
                  anchor="e", wraplength=wrap, justify="right").pack(fill="x", pady=(0, px(10)))
        for title, desc, cmd in (
            ("حذف كل العمليات", "يحذف المصروفات والدخل والتحويلات وعمليات الاستثمار والديون، ويبقي "
                                "الحسابات والأصول والتصنيفات والمتكررة والإعدادات.", self.do_clear_transactions),
            ("تصفير النظام بالكامل", "يعيد التطبيق كما كان أول مرة: بدون عمليات، بالتصنيفات والأصناف "
                                     "الافتراضية، وبدون إعدادات أو كلمة مرور.", self.do_factory_reset),
        ):
            ttk.Label(dz, text=desc, style="Card.TLabel", anchor="e", wraplength=wrap,
                      justify="right").pack(fill="x", pady=(px(4), px(4)))
            ttk.Button(dz, text=title, style="DangerFill.TButton", width=0, command=cmd).pack(anchor="e", pady=(0, px(6)))

        zk = ttk.LabelFrame(left, text=" تنبيه الزكاة والصدقة ")
        zk.pack(fill="x", pady=(px(12), 0))
        self.v_zakat = tk.IntVar(value=1)
        zr = ttk.Frame(zk, style="Inner.TFrame")
        zr.pack(fill="x")
        ttk.Checkbutton(zr, text="تفعيل تنبيه الزكاة والصدقة", variable=self.v_zakat, style="Card.TCheckbutton",
                        command=self.toggle_zakat).pack(side="right")
        ttk.Button(zr, text="عرض تنبيه تجريبي", style="Small.TButton",
                   command=lambda: self.show_zakat(self.sample_zakat_event(), test=True)).pack(side="left")
        self.lbl_zakat_next = ttk.Label(zk, style="Muted.TLabel", anchor="e", justify="right", wraplength=wrap)
        self.lbl_zakat_next.pack(fill="x", pady=(px(6), 0))

        up = ttk.LabelFrame(left, text=" التحديثات ")
        up.pack(fill="x", pady=(px(12), 0))
        self.v_upd = tk.IntVar(value=1)
        ur = ttk.Frame(up, style="Inner.TFrame")
        ur.pack(fill="x")
        ttk.Checkbutton(ur, text="تنزيل التحديثات وتثبيتها تلقائياً", variable=self.v_upd,
                        style="Card.TCheckbutton", command=self.toggle_updates).pack(side="right")
        ttk.Button(ur, text="تحقق الآن", style="Small.TButton",
                   command=lambda: self.check_updates(manual=True)).pack(side="left")
        ttk.Button(ur, text="معالج البدء", style="Small.TButton",
                   command=self.first_run).pack(side="left", padx=(0, px(6)))
        ttk.Label(up, text="يُنزَّل التحديث في الخلفية ويُتحقَّق من سلامته، ثم يُثبَّت عند إغلاق البرنامج أو بالضغط على "
                           "إشعاره في أعلى النافذة. بياناتك لا تتأثر، وتُحفظ منها نسخة احتياطية قبل كل تحديث.",
                  style="Muted.TLabel", anchor="e", justify="right", wraplength=wrap).pack(fill="x", pady=(px(4), 0))
        self.lbl_ver = ttk.Label(up, style="Muted.TLabel", anchor="e")
        self.lbl_ver.pack(fill="x", pady=(px(4), 0))


    def refresh_settings(self):
        self.v_zakat.set(1 if self.db.get_setting("zakat_reminder", "1") == "1" else 0)
        nxt = next_zakat_dates(date.today())
        self.lbl_zakat_next.configure(text="المواعيد القادمة:   " + "   •   ".join(
            f"{t} ({d.day} {MONTHS_AR[d.month - 1]} {d.year})" for t, d in nxt))
        self.v_currency.set(self.db.get_setting("currency", ""))
        self.v_budget.set(f"{self.db.get_budget():g}")
        self.v_theme.set(THEME_LABELS.get(self.db.get_setting("theme") or "auto", THEME_LABELS["auto"]))
        self.v_upd.set(1 if self.db.get_setting("update_check", "1") == "1" else 0)
        self.v_autobk.set(1 if self.db.get_setting("auto_backup", "1") == "1" else 0)
        chosen = self.db.get_setting("backup_folder", "")
        last = self.db.get_setting("last_auto_backup", "")
        self.lbl_bk_folder.configure(text=f"المجلد: {chosen or self.db.default_backup_folder()}"
                                          + ("" if chosen else " (الافتراضي)")
                                          + (f"\nآخر نسخة تلقائية: {last}" if last else ""))
        self.btn_bk_default.configure(state="normal" if chosen else "disabled")
        b = app_build()
        self.lbl_ver.configure(text=f"إصدار البرنامج: 1.0.{b}" if b else "إصدار البرنامج: نسخة المصدر (غير مبنية)")
        n = self.db.counts()
        self.lbl_info.configure(
            text=f"المصروفات: {n['expenses']} عملية — {self.money(n['expenses_sum'])}\n"
                 f"الدخل: {n['income']} عملية — {self.money(n['income_sum'])}\n"
                 f"التصنيفات: {n['categories']}   •   الأصناف: {n['subs']}   •   المتكررة: {n['recurring']}"
                 f"   •   المشاريع: {n['projects']}\n"
                 f"الحسابات: {n['accounts']}   •   الأصول: {n['assets']}   •   الديون: {n['loans']}")
        self.lbl_path.configure(text=f"ملف البيانات: {self.db.path}")
        for w in self.sec_btns.winfo_children():
            w.destroy()
        if self.db.has_password():
            self.lbl_sec.configure(text="✅ التطبيق محمي بكلمة مرور", foreground=C["success"])
            ttk.Button(self.sec_btns, text="تغيير كلمة المرور", command=self.change_password).pack(side="right")
            ttk.Button(self.sec_btns, text="إزالة كلمة المرور", style="Danger.TButton",
                       command=self.remove_password).pack(side="right", padx=(0, px(6)))
            self.btn_lock.pack(side="left", padx=px(4), before=self.lbl_toast)
        else:
            self.lbl_sec.configure(text="التطبيق غير محمي بكلمة مرور", foreground=C["muted"])
            ttk.Button(self.sec_btns, text="تعيين كلمة مرور", style="Accent.TButton",
                       command=self.set_password).pack(side="right")
            self.btn_lock.pack_forget()

    def apply_theme_choice(self, _e=None):
        """تغيير المظهر فور اختياره، دون الحاجة إلى زر الحفظ."""
        theme = THEME_VALUES.get(self.v_theme.get(), "auto")
        if theme != (self.db.get_setting("theme") or "auto"):
            self.db.set_setting("theme", theme)
            self.reload_all()
            self.toast("تم تغيير المظهر")

    def save_settings(self):
        try:
            budget = float(self.v_budget.get().replace(",", "") or 0)
            if budget < 0:
                raise ValueError
        except ValueError:
            return messagebox.showerror(APP_TITLE, "أدخل رقماً صحيحاً للميزانية.")
        self.db.set_setting("currency", self.v_currency.get().strip())
        self.db.set_setting("budget", budget)
        theme = THEME_VALUES.get(self.v_theme.get(), "auto")
        if theme != (self.db.get_setting("theme") or "auto"):
            self.db.set_setting("theme", theme)
            self.reload_all()
        else:
            self.refresh_settings()
        self.toast("تم حفظ الإعدادات")

    def ask_current_password(self):
        d = FormDialog(self, "كلمة المرور الحالية", [("كلمة المرور الحالية", True)])
        if d.result is None:
            return False
        if not self.db.check_password(d.result[0]):
            messagebox.showerror(APP_TITLE, "كلمة المرور الحالية غير صحيحة.")
            return False
        return True

    def set_password(self, title="تعيين كلمة مرور"):
        d = FormDialog(self, title, [("كلمة المرور الجديدة", True), ("تأكيد كلمة المرور", True),
                                     ("تلميح يساعدك على التذكر (اختياري)", False)],
                       note="تنبيه: إذا نسيت كلمة المرور فلن تستطيع فتح التطبيق. "
                            "احتفظ بنسخة احتياطية من بياناتك.")
        if d.result is None:
            return
        pw, pw2, hint = d.result
        if len(pw) < 4:
            return messagebox.showerror(APP_TITLE, "كلمة المرور يجب أن تكون 4 أحرف على الأقل.")
        if pw != pw2:
            return messagebox.showerror(APP_TITLE, "كلمتا المرور غير متطابقتين.")
        self.db.set_password(pw, hint.strip())
        self.refresh_settings()
        messagebox.showinfo(APP_TITLE, "تم تعيين كلمة المرور.")

    def change_password(self):
        if self.ask_current_password():
            self.set_password("تغيير كلمة المرور")

    def remove_password(self):
        if self.ask_current_password():
            self.db.clear_password()
            self.refresh_settings()
            messagebox.showinfo(APP_TITLE, "تمت إزالة كلمة المرور.")

    def open_data_folder(self):
        folder = os.path.dirname(self.db.path)
        try:
            if sys.platform.startswith("win"):
                os.startfile(folder)
            else:
                webbrowser.open(Path(folder).as_uri())
        except OSError:
            messagebox.showinfo(APP_TITLE, folder)

    def toggle_auto_backup(self):
        self.db.set_setting("auto_backup", "1" if self.v_autobk.get() else "0")
        self.toast("النسخ الاحتياطي التلقائي مفعّل" if self.v_autobk.get() else "أُوقف النسخ الاحتياطي التلقائي")

    def choose_backup_folder(self):
        folder = filedialog.askdirectory(title="اختر مجلد النسخ الاحتياطية التلقائية")
        if folder:
            self.set_backup_folder(os.path.normpath(folder))

    def set_backup_folder(self, folder):
        self.db.set_setting("backup_folder", folder)
        self.db.set_setting("auto_backup_error", "")
        self.db.set_setting("last_auto_backup", "")   # تُحفظ أول نسخة في المجلد الجديد عند الإغلاق القادم
        self.refresh_settings()
        self.toast("ستُحفظ النسخ التلقائية في المجلد الذي اخترته" if folder else "عاد الحفظ إلى المجلد الافتراضي")

    def open_backup_folder(self):
        folder = self.db.get_setting("backup_folder", "") or self.db.default_backup_folder()
        os.makedirs(folder, exist_ok=True)
        try:
            if sys.platform.startswith("win"):
                os.startfile(folder)
            else:
                webbrowser.open(Path(folder).as_uri())
        except OSError:
            messagebox.showinfo(APP_TITLE, folder)

    def do_backup(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".db", initialfile=f"expenses_backup_{date.today()}.db",
            filetypes=[("نسخة احتياطية", "*.db"), ("كل الملفات", "*.*")])
        if path:
            self.db.backup_to(path)
            self.db.set_setting("last_backup", date.today().isoformat())
            messagebox.showinfo(APP_TITLE, f"تم حفظ النسخة الاحتياطية:\n{path}")

    def do_merge(self):
        path = filedialog.askopenfilename(title="اختر النسخة المصدَّرة من الهاتف أو من جهاز آخر",
                                          filetypes=[("نسخة احتياطية", "*.db"), ("كل الملفات", "*.*")])
        if not path or not messagebox.askyesno(
                APP_TITLE, "سيُضاف إلى بياناتك ما ينقصها من هذه النسخة، وتُحدَّث السجلات التي عُدّلت فيها، "
                           "وتُحذف التي حُذفت منها.\nلن يُحذف شيء آخر من بياناتك.\n"
                           "(ستُحفظ نسخة من بياناتك الحالية تلقائياً)\n\nمتابعة؟"):
            return
        auto = self.db.auto_backup()
        try:
            stats = self.db.merge_from(path)
        except (sqlite3.DatabaseError, ValueError) as e:
            return messagebox.showerror(APP_TITLE, f"تعذر الدمج:\n{e}")
        self.db.apply_recurring()
        self.reload_all()
        messagebox.showinfo(APP_TITLE, "تم الدمج بنجاح ✓\n\n" + merge_summary(stats) +
                            f"\n\nنسخة بياناتك قبل الدمج محفوظة في:\n{auto}")

    def do_restore(self):
        path = filedialog.askopenfilename(filetypes=[("نسخة احتياطية", "*.db"), ("كل الملفات", "*.*")])
        if not path or not messagebox.askyesno(
                APP_TITLE, "ستُستبدل كل البيانات الحالية بمحتوى النسخة المختارة.\n"
                           "(ستُحفظ نسخة من بياناتك الحالية تلقائياً)\n\nمتابعة؟"):
            return
        auto = self.db.auto_backup()
        try:
            self.db.restore_from(path)
        except (sqlite3.DatabaseError, ValueError) as e:
            return messagebox.showerror(APP_TITLE, f"تعذرت الاستعادة:\n{e}")
        self.reload_all()
        messagebox.showinfo(APP_TITLE, f"تمت الاستعادة بنجاح.\nنسخة بياناتك السابقة محفوظة في:\n{auto}")

    def confirm_dangerous(self, what):
        ans = simpledialog.askstring(APP_TITLE, f"{what}\n\nلا يمكن التراجع (إلا من النسخة الاحتياطية).\n"
                                                "للتأكيد اكتب كلمة: تأكيد", parent=self)
        if ans is None:
            return False
        if ans.strip() != "تأكيد":
            messagebox.showwarning(APP_TITLE, "لم تُكتب كلمة التأكيد بشكل صحيح. لم يتم حذف أي شيء.")
            return False
        return True

    def do_clear_transactions(self):
        if self.confirm_dangerous("سيتم حذف جميع المصروفات والدخل والتحويلات وعمليات الاستثمار والديون."):
            auto = self.db.auto_backup()
            self.db.clear_transactions()
            self.reload_all()
            messagebox.showinfo(APP_TITLE, f"تم حذف كل العمليات.\nنسخة احتياطية في:\n{auto}")

    def do_factory_reset(self):
        if self.confirm_dangerous("سيتم تصفير النظام بالكامل: العمليات والتصنيفات والأصناف "
                                  "والعمليات المتكررة والإعدادات."):
            auto = self.db.auto_backup()
            self.db.factory_reset()
            self.reload_all()
            messagebox.showinfo(APP_TITLE, f"تم تصفير النظام.\nنسخة احتياطية في:\n{auto}")

    def reload_all(self, select="set"):
        self.theme_dark = theme_is_dark(self.db.get_setting("theme"))
        apply_theme(self, self.theme_dark)
        self.build_ui(select=select)

    def toggle_updates(self):
        self.db.set_setting("update_check", "1" if self.v_upd.get() else "0")
        self.toast("التحديث التلقائي مفعّل" if self.v_upd.get() else
                   "أُوقف التحديث التلقائي — يمكنك التحقق يدوياً بزر «تحقق الآن»")

    # ------------------------------------------------------------ الزكاة والصدقة (الحساب نفسه في نسخة الهاتف)
    def build_zakat_tab(self, t):
        top = ttk.Frame(t)
        top.pack(fill="x", pady=(0, px(8)))
        hero = tk.Frame(top, bg="#047857")
        hero.pack(side="right", fill="both", expand=True)
        hl = dict(bg="#047857", anchor="e", justify="right")
        self.zk_h_date = tk.Label(hero, fg="#d1fae5", font=(FONT, 9), **hl)
        self.zk_h_date.pack(fill="x", padx=px(18), pady=(px(12), 0))
        self.zk_h_title = tk.Label(hero, fg="white", font=(FONT, 11, "bold"), **hl)
        self.zk_h_title.pack(fill="x", padx=px(18))
        self.zk_h_big = tk.Label(hero, fg="white", font=(FONT, 20, "bold"), **hl)
        self.zk_h_big.pack(fill="x", padx=px(18))
        self.zk_h_why = tk.Label(hero, fg="#d1fae5", font=(FONT, 10), wraplength=px(640), **hl)
        self.zk_h_why.pack(fill="x", padx=px(18), pady=(0, px(12)))
        btns = ttk.Frame(top)
        btns.pack(side="left", fill="y", padx=(0, px(10)))
        ttk.Button(btns, text="🧮  احسب / حدّث الأسعار", style="Accent.TButton", command=self.open_zakat_calc).pack(fill="x")
        self.btn_zk_missing = ttk.Button(btns, text="أكمل المعلومات", command=self.open_zakat_missing)
        self.btn_zk_record = ttk.Button(btns, text="🤲  سجّل إخراج الزكاة", style="Accent.TButton", command=self.record_zakat)
        self.zk_btns = btns
        self.zk_export = self.export_button(btns, self.data_zakat)
        self.zk_export.pack(side="bottom", fill="x", pady=(px(6), 0))
        self.lbl_zk_price = ttk.Label(t, style="MutedBg.TLabel", anchor="e", justify="right")
        self.lbl_zk_price.pack(fill="x")
        self.lbl_zk_notes = ttk.Label(t, style="MutedBg.TLabel", anchor="e", justify="right", foreground=C["warn"])
        self.lbl_zk_notes.pack(fill="x")
        ttk.Label(t, text=ZAKAT_DISCLAIMER, style="MutedBg.TLabel", anchor="center",
                  font=(FONT, 10, "bold")).pack(side="bottom", fill="x", pady=(px(8), 0))

        body = ttk.Frame(t)
        body.pack(fill="both", expand=True, pady=(px(6), 0))
        right, left = self.two_columns(body, "تفاصيل الحساب", "النصاب والوعاء")
        self.lbl_zk_why = ttk.Label(right, text="✓ يدخل في الزكاة الآن    ✗ لا يدخل — اختر بنداً لترى سببه كاملاً",
                                    style="Muted.TLabel", anchor="e", justify="right", wraplength=px(560))
        self.lbl_zk_why.pack(side="bottom", fill="x", pady=(px(4), 0))
        fr, self.tree_zk = make_tree(right, ("البند", "المبلغ", "السبب"), (190, 100, 330), height=8)
        fr.pack(fill="both", expand=True)
        self.tree_zk.bind("<<TreeviewSelect>>", self.on_zk_row)
        fr, self.tree_zk_sum = make_tree(left, ("البند", "القيمة"), (300, 130), height=6)
        fr.pack(fill="x")
        hr = self.row(left, pady=(px(8), px(2)))
        ttk.Label(hr, text="سجل الزكاة", style="Title.TLabel").pack(side="right")
        ttk.Label(hr, text="انقر مرتين على السجل لتسجيل دفعة أو حذفه", style="Muted.TLabel").pack(side="left")
        fr, self.tree_zk_rec = make_tree(left, ("الحول", "التاريخ", "الواجب", "المدفوع", "الباقي"),
                                         (130, 90, 85, 85, 80), height=2)
        fr.pack(fill="x")
        ttk.Label(left, text="لم يكتمل حوله بعد", style="Title.TLabel", anchor="e").pack(fill="x", pady=(px(8), px(2)))
        fr, self.tree_zk_up = make_tree(left, ("المال", "يكتمل", "القيمة"), (160, 190, 100), height=2)
        fr.pack(fill="both", expand=True)
        self.tree_zk_rec.bind("<Double-1>", lambda e: self.open_zakat_record_sel())
        self.tree_zk_rec.bind("<Return>", lambda e: self.open_zakat_record_sel())

    def on_zk_row(self, _e=None):
        sel = self.tree_zk.selection()
        x = self.zk_row_map.get(sel[0]) if sel else None
        if x:
            self.lbl_zk_why.configure(text=f"{x['label']}: {fmt(x['value'])} — {x['why']}")

    def zakat_verdict(self, r):
        """[العنوان، المبلغ أو التاريخ، السبب] — الجمل نفسها في الهاتف."""
        v, n = r["verdict"], len(r["missing"])
        if v["type"] == "missing":
            return "أكمل المعلومات أولاً", f"{n} {'أسئلة' if 2 < n < 11 else 'سؤال'}", "نحتاج بعض المعلومات لنحسب زكاتك بدقة."
        if v["type"] == "due":
            why = (f"2.5% من وعاء {fmt(r['base'])}، ومعها زكاة ما قبضته بعد سنين" if r["items"] and r["poolZakat"] > 0 else
                   "زكاة ما قبضته بعد سنة أو أكثر، عن سنة واحدة" if r["items"] else f"2.5% من وعاء {fmt(r['base'])} حال عليه الحول")
            return "زكاتك الآن", self.money(v["amount"]), why
        if v["type"] == "below":
            return "لا زكاة عليك الآن", "", f"مالك الزكوي {fmt(v['value'])} دون النصاب {fmt(r['nisab'])}"
        if v["type"] == "debt":
            return "لا زكاة عليك الآن", "", (f"تُخصم ديونك التي لا يقابلها شيء {fmt(r['uncovered'])}، فيبقى "
                                             f"{fmt(v['value'])} وهو دون النصاب {fmt(r['nisab'])}")
        if v["type"] == "wait":
            return "يكتمل الحول يوم", hijri_label_iso(v["date"]), \
                f"{v['date']} م" + (f" — على {fmt(r['upcoming'][0]['value'])}" if r["notCompleted"] else "")
        c = self.db.conn.execute("SELECT MAX(date) FROM zakat_records").fetchone()[0]
        return "لا زكاة عليك الآن", "", f"أخرجت زكاة الحول الماضي في {c}" if c else "لا يوجد مال زكوي مسجل"

    @staticmethod
    def both_dates(d):
        return f"{hijri_label_iso(d)} ({d})"

    def refresh_zakat(self):
        r = self.zk_result = self.db.zakat_now()
        title, big, why = self.zakat_verdict(r)
        self.zk_h_date.configure(text=today_label(date.today()))
        self.zk_h_title.configure(text=title)
        self.zk_h_big.configure(text=big)
        rec = self.db.zakat_record_today()
        if rec:
            paid = self.db.zakat_paid(rec[0])
            why += f"\nسُجّلت اليوم: المدفوع {fmt(paid)} من {fmt(rec[1])}" + (" ✓" if paid >= rec[1] - 0.005 else "")
        self.zk_h_why.configure(text=why)
        for b in (self.btn_zk_missing, self.btn_zk_record):
            b.pack_forget()
        if r["missing"]:
            self.btn_zk_missing.configure(text=f"أكمل المعلومات ({len(r['missing'])})")
            self.btn_zk_missing.pack(fill="x", pady=(px(6), 0))
        if r["verdict"]["type"] == "due" or rec:
            self.btn_zk_record.pack(fill="x", pady=(px(6), 0))
        pr = self.db.zakat_prices()
        self.lbl_zk_price.configure(
            text=(f"غرام الذهب عيار 24: {fmt(pr['gold'])} بتاريخ {pr['goldDate']}"
                  + ("" if self.db.zakat_price_fresh(pr["goldDate"]) else f" — قديم (أكثر من {ZAKAT_PRICE_DAYS} أيام)، حدّثه")
                  if pr["gold"] else "لم تكتب سعر الذهب بعد — اضغط «احسب / حدّث الأسعار»")
            + (f"   •   غرام الفضة: {fmt(pr['silver'])} بتاريخ {pr['silverDate']}" if pr["silver"] else ""),
            foreground=C["muted"] if pr["gold"] and self.db.zakat_price_fresh(pr["goldDate"]) else C["danger"])
        self.lbl_zk_notes.configure(text="اسأل مفتيًا: " + "   •   ".join(r["notes"]) if r["notes"] else "")
        self.tree_zk.clear()
        self.zk_row_map = {}
        for x in r["rows"]:
            reason = x["reason"] + (f" {self.both_dates(x['date'])}" if x.get("date") else "") + \
                (" • اسأل مفتيًا" if x.get("mufti") else "")
            label = ("✓ " if x["inc"] else "✗ ") + x["label"] + \
                (f" ({x['grams']:.6g} غ خالص)" if x.get("grams") is not None else "")
            iid = self.tree_zk.add((label, fmt(x["value"]), reason), tags=("in",) if x["inc"] else ("sub",))
            self.zk_row_map[iid] = dict(label=label[2:], value=x["value"], why=reason)
        if not r["rows"]:
            self.tree_zk.add(("لا يوجد مال مسجل بعد", "", "سجّل حساباتك وأصولك وديونك في «أموالي»"), tags=("sub",))
        s = self.tree_zk_sum
        s.clear()
        if r["nisab"]:
            s.add((f"النصاب: 85 غ ذهب × {fmt(r['goldPrice'])}", fmt(r["nisab"])))
        s.add(("ما حال حوله", fmt(r["completed"])))
        if r["notCompleted"]:
            s.add(("لم يكتمل حوله", fmt(r["notCompleted"])))
        if r["debt"]:
            s.add(("ديون عليك", fmt(r["debt"])), tags=("over",))
            for st in r["steps"]:
                if st["used"] > 0.005:
                    s.add((f"   يقابلها: {st['label']}", fmt(st["used"])), tags=("sub",))
            s.add(("   الباقي بلا مقابل يُخصم من الوعاء", fmt(r["uncovered"])), tags=("over",) if r["uncovered"] > 0.005 else ())
        s.add(("الوعاء بعد الديون", fmt(r["base"])))
        if r["nisab"]:
            s.add(("مجموع الأجزاء (ذهب ÷ 85 + فضة ÷ 595 + نقود ÷ النصاب)", f"{r['parts']:.3f}" + (" ✓" if r["reached"] else "")),
                  tags=("in",) if r["reached"] else ())
        s.add(("الزكاة", self.money(r["zakat"])), tags=("total",))
        self.tree_zk_up.clear()
        for u in r["upcoming"][:12]:
            self.tree_zk_up.add((u["label"], self.both_dates(u["date"]), fmt(u["value"])))
        self.tree_zk_rec.clear()
        for rid, d, gp, sp, nisab, base, due, details, paid in self.db.zakat_records():
            left = max(0.0, due - paid)
            self.tree_zk_rec.add((hijri_label_iso(d), d, fmt(due), fmt(paid), "✓" if left <= 0.005 else fmt(left)),
                                 tags=("done",) if left <= 0.005 else (), iid=f"z{rid}")

    def zk_window(self, title, width=470):
        win = tk.Toplevel(self)
        win.withdraw()
        win.title(title)
        win.configure(bg=C["bg"])
        win.resizable(False, False)
        win.transient(self)
        box = ttk.Frame(win, style="Card.TFrame", padding=px(18))
        box.pack(fill="both", expand=True, padx=px(12), pady=px(12))
        ttk.Label(box, text=title, style="Title.TLabel", anchor="e").pack(fill="x")
        win.bind("<Escape>", lambda e: win.destroy())
        win.wrap = px(width)
        return win, box

    def zk_show(self, win):
        center_window(win, self)
        win.deiconify()
        win.grab_set()
        win.focus_set()
        self.zakat_dialog = win

    def zk_note(self, box, text, **pack):
        ttk.Label(box, text=text, style="Muted.TLabel", anchor="e", justify="right",
                  wraplength=box.winfo_toplevel().wrap).pack(fill="x", **pack)

    # ---- الحاسبة: الأسعار، ومال غير مسجل، وممتلكات تقابل الدين
    def open_zakat_calc(self):
        pr, extra, other = self.db.zakat_prices(), self.db.zakat_json("zakat_extra"), self.db.zakat_json("zakat_other")
        win, box = self.zk_window("حاسبة الزكاة")
        self.zk_note(box, "نستخدم ما سجّلته في البرنامج (الحسابات، والدخل، والأصول، والديون). اكتب هنا ما ينقص فقط.",
                     pady=(px(2), px(10)))
        g = lambda x: f"{x:g}" if x else ""
        v_gold, v_silver = tk.StringVar(value=g(pr["gold"])), tk.StringVar(value=g(pr["silver"]))
        v_ea, v_ed = tk.StringVar(value=g(extra.get("amount"))), tk.StringVar(value=extra.get("date", ""))
        v_ov, v_aged = tk.StringVar(value=g(other.get("value"))), tk.IntVar(value=1 if other.get("aged") else 0)
        r = self.row(box)
        lbl(r, "سعر غرام الذهب عيار 24 اليوم", first=True)
        e_gold = ttk.Entry(r, textvariable=v_gold, width=11, justify="right")
        e_gold.pack(side="right")
        r = self.row(box, pady=(px(8), 0))
        lbl(r, "سعر غرام الفضة الخالصة", first=True)
        ttk.Entry(r, textvariable=v_silver, width=11, justify="right").pack(side="right")
        has_silver = self.db.conn.execute("SELECT 1 FROM assets WHERE kind='فضة' LIMIT 1").fetchone()
        lbl(r, "" if has_silver else "(اختياري)")
        self.zk_note(box, (f"آخر سعر للذهب كتبته: {fmt(pr['gold'])} بتاريخ {pr['goldDate']}. " if pr["gold"] else "")
                     + f"السعر يُقبل إذا كان عمره {ZAKAT_PRICE_DAYS} أيام أو أقل.", pady=(px(4), 0))
        ttk.Label(box, text="مال غير مسجل في البرنامج (اختياري)", style="Card.TLabel", anchor="e",
                  font=(FONT, 10, "bold")).pack(fill="x", pady=(px(12), px(2)))
        r = self.row(box)
        lbl(r, "المبلغ", first=True)
        ttk.Entry(r, textvariable=v_ea, width=11, justify="right").pack(side="right")
        lbl(r, "أملكه منذ")
        date_field(r, v_ed).pack(side="right")
        self.zk_note(box, "مثل نقد في البيت لم تسجله.")
        ttk.Label(box, text="ممتلكات أخرى تقابل الدين (اختياري)", style="Card.TLabel", anchor="e",
                  font=(FONT, 10, "bold")).pack(fill="x", pady=(px(12), px(2)))
        r = self.row(box)
        lbl(r, "قيمتها", first=True)
        ttk.Entry(r, textvariable=v_ov, width=11, justify="right").pack(side="right")
        ttk.Checkbutton(r, text="مرّت عليها سنة، وتُباع لسداد الدين", variable=v_aged,
                        style="Card.TCheckbutton").pack(side="right", padx=(0, px(14)))
        self.zk_note(box, "مثل سيارة زائدة عن الحاجة. لا تكتب بيت السكن ولا حلي اللبس.")

        def num(v):
            try:
                return parse_amount(v.get()) if v.get().strip() else 0.0
            except ValueError:
                return None

        def save():
            today = date.today().isoformat()
            gold, silver, ea, ov = num(v_gold), num(v_silver), num(v_ea), num(v_ov)
            if not gold:
                return messagebox.showerror(APP_TITLE, "اكتب سعر غرام الذهب عيار 24 اليوم.", parent=win)
            if None in (silver, ea, ov):
                return messagebox.showerror(APP_TITLE, "أدخل أرقاماً صحيحة.", parent=win)
            ed = v_ed.get().strip()
            if ea and ed:
                d = parse_date(ed)
                if not d:
                    return messagebox.showerror(APP_TITLE, "صيغة التاريخ غير صحيحة.", parent=win)
                if d.isoformat() > today:
                    return messagebox.showerror(APP_TITLE, "تاريخ التملك لا يكون بعد اليوم.", parent=win)
                ed = d.isoformat()
            self.db.set_setting("zakat_gold_price", gold)
            self.db.set_setting("zakat_gold_date", today)
            if silver:
                self.db.set_setting("zakat_silver_price", silver)
                self.db.set_setting("zakat_silver_date", today)
            self.db.set_setting("zakat_extra", json.dumps({"amount": ea, "date": ed or today}) if ea else "")
            self.db.set_setting("zakat_other", json.dumps({"value": ov, "aged": bool(v_aged.get())}) if ov else "")
            win.destroy()
            self.refresh_zakat()
            if self.zk_result["missing"]:
                self.open_zakat_missing()
            else:
                self.toast("تم الحساب ✓")

        b = self.row(box, pady=(px(14), 0))
        ttk.Button(b, text="احسب", style="Accent.TButton", command=save).pack(side="left")
        ttk.Button(b, text="إلغاء", command=win.destroy).pack(side="left", padx=px(6))
        win.bind("<Return>", lambda e: save())
        self.zk_show(win)
        e_gold.focus_set()

    # ---- الأسئلة الناقصة فقط
    def open_zakat_missing(self):
        r = self.db.zakat_now()
        if not r["missing"]:
            self.refresh_zakat()
            return self.toast("اكتملت المعلومات ✓")
        win, box = self.zk_window("أكمل المعلومات", 520)
        self.zk_note(box, "نسأل عن الناقص فقط، ولا نفترض شيئاً عن أموالك.", pady=(px(2), px(8)))
        answers = []
        for m in r["missing"]:
            ttk.Label(box, text=m["text"], style="Card.TLabel", anchor="e", justify="right",
                      wraplength=win.wrap, font=(FONT, 10, "bold")).pack(fill="x", pady=(px(8), px(2)))
            row = self.row(box)
            v = tk.StringVar()
            if m["type"] == "price":
                ttk.Button(row, text="أدخل الأسعار", command=lambda: (win.destroy(), self.open_zakat_calc())).pack(side="right")
                continue
            if m["type"] == "account":
                date_field(row, v).pack(side="right")
                ttk.Label(row, text=f"الرصيد الافتتاحي {fmt(m['amount'])} — اكتب تاريخاً تقريبياً",
                          style="Muted.TLabel").pack(side="right", padx=(0, px(8)))
                opts = None
            elif m.get("field") == "value":
                ttk.Entry(row, textvariable=v, width=14, justify="right").pack(side="right")
                opts = None
            else:
                if m.get("field") == "purity":
                    kind = self.db.conn.execute("SELECT kind FROM assets WHERE id=?", (m["id"],)).fetchone()[0]
                    opts = [(k, f"{k}‰") for k in SILVER_PURITY] if kind == "فضة" else [(k, f"عيار {k}") for k in GOLD_KARATS]
                else:
                    opts = {"kind": ZAKAT_LOAN_KINDS, "hope": ZAKAT_HOPE}.get(m.get("field")) or [o[:2] for o in m["options"]]
                ttk.Combobox(row, textvariable=v, state="readonly", width=30, justify="right",
                             values=[l for _, l in opts]).pack(side="right")
            answers.append((m, v, opts))

        def save():
            n = 0
            for m, v, opts in answers:
                val = v.get().strip()
                if not val:
                    continue
                if opts is not None:
                    val = next(k for k, l in opts if l == val)
                elif m["type"] == "account":
                    d = parse_date(val)
                    if not d:
                        return messagebox.showerror(APP_TITLE, "صيغة التاريخ غير صحيحة.", parent=win)
                    val = d.isoformat()
                else:
                    try:
                        val = parse_amount(val)
                    except ValueError:
                        return messagebox.showerror(APP_TITLE, "أدخل رقماً صحيحاً.", parent=win)
                self.db.zakat_answer(m["type"], m["id"], m.get("field"), val)
                n += 1
            win.destroy()
            self.refresh_zakat()
            left = len(self.zk_result["missing"])
            self.toast(f"حُفظت {n} إجابة" + (f" — بقي {left}" if left else " — اكتملت المعلومات ✓"))

        self._zk_answers, self._zk_save = answers, save   # للاختبار الآلي
        b = self.row(box, pady=(px(14), 0))
        if answers:
            ttk.Button(b, text="حفظ الإجابات", style="Accent.TButton", command=save).pack(side="left")
        ttk.Button(b, text="إغلاق", command=win.destroy).pack(side="left", padx=px(6))
        self.zk_show(win)

    # ---- تسجيل الإخراج (على أجزاء) والسجل
    def record_zakat(self):
        r, rec = self.db.zakat_now(), self.db.zakat_record_today()
        if r["verdict"]["type"] != "due" and not rec:
            return messagebox.showinfo(APP_TITLE, "لا زكاة واجبة الآن لتسجيلها.")
        rid = self.db.save_zakat_record(r) if r["verdict"]["type"] == "due" else rec[0]
        self.refresh_zakat()
        self.open_zakat_record(rid)

    def open_zakat_record_sel(self):
        sel = self.tree_zk_rec.selection()
        if sel and sel[0].startswith("z"):
            self.open_zakat_record(int(sel[0][1:]))

    def open_zakat_record(self, rid):
        rec = self.db.zakat_record(rid)
        if not rec:
            return
        _, d, gp, sp, nisab, base, due, details, paid = rec
        left = max(0.0, due - paid)
        win, box = self.zk_window(f"زكاة {hijri_label_iso(d)}", 560)
        self.zk_note(box, f"{d} م" + (f"   •   غرام الفضة {fmt(sp)}" if sp else ""))
        st = self.row(box, pady=(px(8), px(4)))
        for name, value, color in (("الواجب", fmt(due), C["text"]),
                                   ("المدفوع", fmt(paid), C["success"] if left <= 0.005 else C["text"]),
                                   ("الباقي", fmt(left), C["success"] if left <= 0.005 else C["danger"]),
                                   ("الوعاء", fmt(base or 0), C["text"]), ("غرام الذهب", fmt(gp or 0), C["text"]),
                                   ("النصاب", fmt(nisab or 0), C["text"])):
            stat_card(st, name).configure(text=value, foreground=color)
        if left > 0.005:
            ttk.Label(box, text="سجّل دفعة (يمكن الدفع على أجزاء)", style="Card.TLabel", anchor="e",
                      font=(FONT, 10, "bold")).pack(fill="x", pady=(px(8), px(2)))
            v_amt, v_date, v_acc = tk.StringVar(value=f"{round(left, 2):g}"), tk.StringVar(value=date.today().isoformat()), tk.StringVar()
            r = self.row(box)
            lbl(r, "المبلغ", first=True)
            ttk.Entry(r, textvariable=v_amt, width=11, justify="right").pack(side="right")
            ttk.Button(r, text="الباقي", style="Small.TButton",
                       command=lambda: v_amt.set(f"{round(left, 2):g}")).pack(side="right", padx=(px(4), 0))
            lbl(r, "التاريخ")
            date_field(r, v_date).pack(side="right")
            lbl(r, "من حساب")
            cb = ttk.Combobox(r, textvariable=v_acc, state="readonly", width=12, justify="right", values=list(self.acc_map))
            cb.pack(side="right")
            v_acc.set(next(iter(self.acc_map), ""))
            self.zk_note(box, f"تُسجَّل مصروفاً في تصنيف «{ZAKAT_CATEGORY}».")

            def pay():
                try:
                    amount = parse_amount(v_amt.get())
                except ValueError:
                    return messagebox.showerror(APP_TITLE, "أدخل مبلغاً صحيحاً أكبر من صفر.", parent=win)
                if amount > left + 0.005:
                    return messagebox.showerror(APP_TITLE, f"المبلغ أكبر من الباقي ({fmt(left)}).", parent=win)
                pd = parse_date(v_date.get())
                if not pd:
                    return messagebox.showerror(APP_TITLE, "صيغة التاريخ غير صحيحة.", parent=win)
                self.db.add_zakat_payment(rid, pd.isoformat(), amount, self.acc_map.get(v_acc.get()))
                win.destroy()
                self.reload_categories()
                self.refresh_zakat()
                done = self.db.zakat_paid(rid) >= due - 0.005
                self.toast("✓ أُخرجت الزكاة كاملة، تقبّل الله منك" if done else "تم تسجيل الدفعة ✓")
                if not done:
                    self.open_zakat_record(rid)

            ttk.Button(box, text="سجّل الدفعة", style="Accent.TButton", command=pay).pack(anchor="w", pady=(px(4), 0))
        else:
            ttk.Label(box, text="✓ أُخرجت الزكاة كاملة — تقبّل الله منك", style="Card.TLabel", anchor="e",
                      foreground=C["success"], font=(FONT, 11, "bold")).pack(fill="x", pady=(px(8), 0))
        pays = self.db.conn.execute(
            "SELECT e.date, e.amount, COALESCE(a.name,'') FROM expenses e LEFT JOIN accounts a ON a.id=e.account_id "
            "WHERE e.zakat_id=? ORDER BY e.date, e.id", (rid,)).fetchall()
        ttk.Label(box, text="الدفعات", style="Card.TLabel", anchor="e", font=(FONT, 10, "bold")).pack(fill="x", pady=(px(10), px(2)))
        fr, tp = make_tree(box, ("التاريخ", "المبلغ", "الحساب"), (120, 120, 160), height=max(1, min(len(pays), 4)))
        fr.pack(fill="x")
        for pd, amt, acc in pays:
            tp.add((pd, fmt(amt), acc))
        if not pays:
            tp.add(("لا توجد دفعات بعد", "", ""), tags=("sub",))
        try:
            rows = json.loads(details or "{}").get("rows", [])
        except ValueError:
            rows = []
        if rows:
            ttk.Label(box, text="تفاصيل الحساب يومها", style="Card.TLabel", anchor="e",
                      font=(FONT, 10, "bold")).pack(fill="x", pady=(px(10), px(2)))
            fr, td = make_tree(box, ("البند", "المبلغ", "السبب"), (170, 90, 260), height=min(len(rows), 6))
            fr.pack(fill="x")
            for lab, v, inc, why in rows:
                td.add((("✓ " if inc else "✗ ") + lab, fmt(v), why), tags=("in",) if inc else ("sub",))

        def delete():
            if messagebox.askyesno(APP_TITLE, "حذف سجل الزكاة؟\nتبقى دفعاته مصروفات عادية في تصنيف «زكاة وصدقات».",
                                   parent=win):
                self.db.delete_zakat_record(rid)
                win.destroy()
                self.refresh_zakat()
                self.toast("تم حذف السجل")

        b = self.row(box, pady=(px(12), 0))
        ttk.Button(b, text="إغلاق", command=win.destroy).pack(side="left")
        ttk.Button(b, text="حذف هذا السجل", style="Danger.TButton", command=delete).pack(side="right")
        self.zk_show(win)

    def data_zakat(self):
        r = self.db.zakat_now()
        title, big, why = self.zakat_verdict(r)
        pr = self.db.zakat_prices()
        recs = list(reversed(self.db.zakat_records()))
        return dict(
            name="zakat", title="حساب الزكاة", subtitle=f"{today_label(date.today())} — {ZAKAT_DISCLAIMER}",
            cards=[("الحكم", f"{title} {big}".strip()), ("السبب", why),
                   ("غرام الذهب", f"{fmt(pr['gold'])} ({pr['goldDate']})" if pr["gold"] else "—"),
                   ("النصاب", fmt(r["nisab"]) if r["nisab"] else "—"), ("ما حال حوله", fmt(r["completed"])),
                   ("لم يكتمل حوله", fmt(r["notCompleted"])), ("ديون بلا مقابل", fmt(r["uncovered"])),
                   ("الوعاء", fmt(r["base"])), ("الزكاة", fmt(r["zakat"]))],
            tables=[dict(title="البنود", header=["البند", "المبلغ", "دخل في الحساب", "السبب", "التاريخ"],
                         rows=[(x["label"], x["value"], "نعم" if x["inc"] else "لا", x["reason"],
                                self.both_dates(x["date"]) if x.get("date") else "") for x in r["rows"]]),
                    dict(title="سجل الزكاة", header=["التاريخ", "الهجري", "سعر الذهب", "الوعاء", "الواجب", "المدفوع"],
                         rows=[(z[1], hijri_label_iso(z[1]), z[2] or 0, z[5] or 0, z[6], z[8]) for z in recs])])

    # ------------------------------------------------------------ تنبيه الزكاة والصدقة
    def toggle_zakat(self):
        self.db.set_setting("zakat_reminder", "1" if self.v_zakat.get() else "0")
        self.toast("تم تفعيل تنبيه الزكاة والصدقة" if self.v_zakat.get() else "تم إيقاف تنبيه الزكاة والصدقة")

    def check_zakat(self):
        """يُعرض التنبيه مرة واحدة لكل مناسبة، ويُعاد الفحص كل ساعة إن بقي البرنامج مفتوحاً."""
        if not self.winfo_exists():
            return
        self.after(3600 * 1000, self.check_zakat)
        if self.db.get_setting("zakat_reminder", "1") != "1" or not self.winfo_viewable():
            return
        today = date.today()
        shown = set(filter(None, self.db.get_setting("zakat_shown", "").split(",")))
        try:
            hawl = self.zakat_hawl_event(today)
        except Exception:   # التنبيه لا يوقف البرنامج أبداً
            hawl = None
        for ev in ([hawl] if hawl else []) + sorted(zakat_events(today), key=lambda e: e[1]):
            if ev[1] <= today <= ev[2] and ev[0] not in shown:
                shown.add(ev[0])
                self.db.set_setting("zakat_shown", ",".join(sorted(shown)[-40:]))
                self.show_zakat(ev)
                break

    def sample_zakat_event(self):
        today = date.today()
        return next((e for e in sorted(zakat_events(today), key=lambda e: e[1]) if e[2] >= today),
                    zakat_events(today)[0])

    def zakat_hawl_event(self, today):
        """تنبيه اكتمال الحول: مرة واحدة لكل حول (يتجدد بعد كل سجل زكاة)."""
        iso = today.isoformat()
        if self.db.zakat_now(iso, any_price=True)["verdict"]["type"] != "due":
            return None
        c = self.db.conn.execute("SELECT MAX(date) FROM zakat_records WHERE date < ?", (iso,)).fetchone()[0] or "0"
        return (f"hawl_{c}", today, today, "🤲  حال الحول على مالك",
                "اكتمل الحول على مالك الذي بلغ النصاب، فحان وقت إخراج زكاته.\n"
                "افتح «الزكاة والصدقة» لترى التفاصيل وتسجّل إخراجها.", today.year)

    def show_zakat(self, ev, test=False):
        key, start, end, title, msg, _y = ev
        win = tk.Toplevel(self)
        win.withdraw()
        win.title("تنبيه الزكاة والصدقة")
        win.configure(bg=C["bg"])
        win.resizable(False, False)
        win.transient(self)
        head = tk.Frame(win, bg="#047857")
        head.pack(fill="x")
        tk.Label(head, text=title, bg="#047857", fg="white", font=(FONT, 15, "bold")).pack(anchor="e", padx=px(20), pady=(px(16), px(2)))
        tk.Label(head, text=f"تنبيه الزكاة والصدقة   •   {hijri_label(date.today())}" + ("   (تجربة)" if test else ""),
                 bg="#047857", fg="#d1fae5", font=(FONT, 9)).pack(anchor="e", padx=px(20), pady=(0, px(14)))
        box = ttk.Frame(win, style="Card.TFrame", padding=(px(22), px(16)))
        box.pack(fill="both", expand=True, padx=px(12), pady=px(12))
        ttk.Label(box, text=msg, style="Card.TLabel", anchor="e", justify="right", wraplength=px(430),
                  font=(FONT, 11)).pack(fill="x")
        try:   # حكم الحساب الآن (بآخر سعر ذهب مكتوب)
            r = self.db.zakat_now(any_price=True)
            t, big, why = self.zakat_verdict(r)
            est = ttk.Frame(box, style="Inner.TFrame")
            est.pack(fill="x", pady=(px(14), 0))
            ttk.Label(est, text=f"{t}: {big}" if big else t, style="Card.TLabel", anchor="e",
                      font=(FONT, 11, "bold")).pack(fill="x")
            note = why + ("\nبآخر سعر ذهب كتبته؛ حدّث السعر قبل الإخراج." if r["verdict"]["type"] == "due"
                          and not self.db.zakat_price_fresh(self.db.zakat_prices()["goldDate"]) else "")
            ttk.Label(est, text=note, style="Muted.TLabel", anchor="e", justify="right",
                      wraplength=px(430)).pack(fill="x", pady=(px(2), 0))
            ttk.Button(est, text="افتح حاسبة الزكاة", command=lambda: (win.destroy(), self.go("zakat"))
                       ).pack(anchor="e", pady=(px(6), 0))
        except Exception:
            pass
        ttk.Label(box, text=ZAKAT_DISCLAIMER, style="Muted.TLabel", anchor="center").pack(fill="x", pady=(px(10), 0))
        b = ttk.Frame(box, style="Inner.TFrame")
        b.pack(fill="x", pady=(px(16), 0))
        ttk.Button(b, text="جزاك الله خيراً", style="Accent.TButton", command=win.destroy).pack(side="left")

        def stop():
            self.db.set_setting("zakat_reminder", "0")
            win.destroy()
            self.toast("تم إيقاف تنبيه الزكاة والصدقة — يمكنك تفعيله من الإعدادات")
            if hasattr(self, "v_zakat"):
                self.v_zakat.set(0)
        ttk.Button(b, text="إيقاف هذه التنبيهات", command=stop).pack(side="left", padx=px(6))
        ttk.Label(b, text="يمكن إيقافه أو تفعيله من الإعدادات", style="Muted.TLabel").pack(side="right")
        win.bind("<Escape>", lambda e: win.destroy())
        center_window(win, self)
        win.deiconify()
        win.focus_set()
        self.zakat_window = win

    # ------------------------------------------------------------ التصدير
    def export(self, kind, getter):
        try:
            data = getter()
        except ValueError:
            return
        if not data:
            return
        if kind == "pdf":
            folder = os.path.join(os.path.dirname(self.db.path), "expenses_reports")
            os.makedirs(folder, exist_ok=True)
            path = os.path.join(folder, f"{data['name']}_{datetime.now():%Y-%m-%d_%H-%M-%S}.html")
            with open(path, "w", encoding="utf-8") as f:
                f.write(build_html(data))
            webbrowser.open(Path(path).as_uri())
            messagebox.showinfo(APP_TITLE, "فُتح التقرير في المتصفح وستظهر نافذة الطباعة.\n"
                                           "لحفظه كملف PDF اختر الطابعة «Microsoft Print to PDF» "
                                           "أو «حفظ كملف PDF».\n\n"
                                           f"نسخة من التقرير محفوظة في:\n{path}")
            return
        ext = ".xlsx" if kind == "xlsx" else ".csv"
        path = filedialog.asksaveasfilename(
            defaultextension=ext, initialfile=f"{data['name']}_{date.today()}{ext}",
            filetypes=[("Excel", "*.xlsx")] if kind == "xlsx" else [("CSV", "*.csv")])
        if not path:
            return
        if kind == "xlsx":
            sheets = []
            if data.get("cards"):
                sheets.append(("الملخص", ["البند", "القيمة"], data["cards"]))
            sheets += [(t["title"], t["header"], t["rows"]) for t in data["tables"]]
            write_xlsx(path, sheets)
        else:
            with open(path, "w", newline="", encoding="utf-8-sig") as f:  # يفتح بالعربية في Excel
                w = csv.writer(f)
                for i, t in enumerate(data["tables"]):
                    if len(data["tables"]) > 1:
                        if i:
                            w.writerow([])
                        w.writerow([t["title"]])
                    w.writerow(t["header"])
                    w.writerows(t["rows"])
        messagebox.showinfo(APP_TITLE, f"تم الحفظ:\n{path}")


def app_mutex():
    """علامة «البرنامج مفتوح» يقرؤها ملف التثبيت فينتظر إغلاقه قبل استبدال الملفات."""
    if not sys.platform.startswith("win"):
        return None
    try:
        import ctypes
        return ctypes.windll.kernel32.CreateMutexW(None, False, APP_MUTEX)
    except Exception:
        return None


def main():
    enable_high_dpi()
    _mutex = app_mutex()  # noqa: F841 — يبقى حتى يُغلق البرنامج
    db_path = sys.argv[1] if len(sys.argv) > 1 else DB_PATH
    app = ExpensesApp(Database(db_path))
    if not app.closed:
        app.mainloop()


if __name__ == "__main__":
    main()
