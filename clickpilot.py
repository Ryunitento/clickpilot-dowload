#!/usr/bin/env python3
"""
ClickPilot - ออโต้คลิกเกอร์ GUI เล็ก ๆ ไม่กวนสายตา
- ปรับความเร็วได้ตั้งแต่ 0.01 วินาที ไปจนถึงกี่วินาทีก็ได้
- วางกรอบจุดคลิกบนหน้าจอได้หลายจุด ลากย้าย / ปรับขนาดได้ไม่จำกัด
- คลิก / กดค้าง / ลาก (ลากตามความยาวของกรอบ) ใช้งานนอกแอปได้
- สอนปุ่มลัด เริ่ม / หยุด ได้เอง
"""
import ctypes
import json
import math
import os
import queue
import random
import sys
import threading
import time
import tkinter as tk
from tkinter import ttk

from pynput import keyboard, mouse

APP_NAME = "ClickPilot"
CONFIG_PATH = os.path.join(os.path.expanduser("~"), ".clickpilot.json")
IS_WIN = sys.platform.startswith("win")
MIN_INTERVAL = 0.01
FONT = "Segoe UI"

if IS_WIN:
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass
    try:  # ทำให้ sleep แม่นระดับ 1ms
        ctypes.windll.winmm.timeBeginPeriod(1)
    except Exception:
        pass

C = dict(
    bg="#12141a", card="#1b1f29", field="#252a36", line="#2f3545",
    text="#e8eaf0", muted="#8890a4", accent="#7c8cff",
    green="#34d399", red="#fb5b7a", dark="#0b0d12",
)
PALETTE = ["#7dd3fc"]
BLUE_FILL = "#7dd3fc"
BLUE_RING = "#0284c7"
BLUE_LIGHT = "#e0f2fe"
NAVY = "#0c4a6e"

BUTTONS = {
    "left": ("ซ้าย", mouse.Button.left),
    "right": ("ขวา", mouse.Button.right),
    "middle": ("กลาง", mouse.Button.middle),
}
ACTIONS = {
    "click": "คลิก", "hold": "กดค้าง",
    "drag_r": "ลาก →", "drag_l": "ลาก ←", "drag_u": "ลาก ↑", "drag_d": "ลาก ↓",
}
LABEL_TO_ACTION = {v: k for k, v in ACTIONS.items()}
LABEL_TO_BUTTON = {v[0]: k for k, v in BUTTONS.items()}

DEFAULTS = dict(
    interval=0.1, jitter=0, random_pos=False, repeat=0,
    start_key="f6", stop_key="f7", opacity=0.96, markers=[], paths=[],
)


def load_config():
    cfg = dict(DEFAULTS)
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            cfg.update(json.load(f))
    except Exception:
        pass
    return cfg


def key_name(k):
    if isinstance(k, keyboard.Key):
        return k.name
    ch = getattr(k, "char", None)
    if ch and ch.isprintable():
        return ch.lower()
    vk = getattr(k, "vk", None)
    return f"vk{vk}" if vk is not None else None


def key_label(name):
    return name.replace("_", " ").upper()


def set_click_through(win, on):
    """Windows: ให้กรอบโปร่งเมาส์ทะลุได้ตอนกำลังคลิก"""
    if not IS_WIN:
        return
    try:
        user32 = ctypes.windll.user32
        wid = win.winfo_id()
        hwnd = user32.GetParent(wid) or wid
        style = user32.GetWindowLongW(hwnd, -20)
        style = (style | 0x80020) if on else (style & ~0x20)
        user32.SetWindowLongW(hwnd, -20, style)
    except Exception:
        pass


TRANS = "#010203"


def make_shaped(win, canvas):
    """ทำให้พื้นหลังโปร่งใส เหลือแต่รูปทรงที่วาด (Windows / macOS)"""
    try:
        if IS_WIN:
            win.configure(bg=TRANS)
            canvas.configure(bg=TRANS)
            win.attributes("-transparentcolor", TRANS)
            return True
        if sys.platform == "darwin":
            win.attributes("-transparent", True)
            win.configure(bg="systemTransparent")
            canvas.configure(bg="systemTransparent")
            return True
    except tk.TclError:
        pass
    return False


# ───────────────────────── กรอบจุดคลิก ─────────────────────────
class Marker(tk.Toplevel):
    """ปุ่มจุดคลิกทรงกลม ลากย้าย/ปรับขนาดได้"""
    MIN = 40

    def __init__(self, app, cfg, index):
        super().__init__(app.root)
        self.app, self.cfg, self.index = app, cfg, index
        self.color = PALETTE[index % len(PALETTE)]
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.configure(bg=C["bg"])
        self.geometry(f"{cfg['w']}x{cfg['h']}{cfg['x']:+d}{cfg['y']:+d}")
        self.canvas = tk.Canvas(self, bg=C["bg"], highlightthickness=0, cursor="fleur")
        self.canvas.pack(fill="both", expand=True)
        self.shaped = make_shaped(self, self.canvas)
        self.attributes("-alpha", 0.72 if self.shaped else 0.55)
        self.canvas.bind("<Configure>", lambda e: self.draw())
        self.canvas.bind("<ButtonPress-1>", self._press)
        self.canvas.bind("<B1-Motion>", self._drag)
        self.canvas.bind("<ButtonRelease-1>", self._release)
        self.canvas.bind("<Motion>", self._hover)
        self.canvas.bind("<Button-3>", self._menu)
        self.canvas.bind("<Button-2>", self._menu)

    def set_index(self, i):
        self.index = i
        self.color = PALETTE[i % len(PALETTE)]
        self.draw()

    def sync(self):
        self.update_idletasks()
        self.cfg.update(x=self.winfo_x(), y=self.winfo_y(), w=self.winfo_width(), h=self.winfo_height())

    def _grip_pos(self, w, h):
        return w / 2 + (w / 2 - 3) * 0.7071, h / 2 + (h / 2 - 3) * 0.7071

    def draw(self):
        c = self.canvas
        c.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 10 or h < 10:
            return
        cx, cy = w / 2, h / 2
        c.create_oval(3, 3, w - 3, h - 3, fill=BLUE_FILL, outline=BLUE_RING, width=4)
        if w > 48 and h > 48:
            c.create_oval(12, 12, w - 12, h - 12, outline=BLUE_LIGHT, width=2)
        act = self.cfg["action"]
        if act.startswith("drag"):
            p = 14
            pts = {"drag_r": (p, cy, w - p, cy), "drag_l": (w - p, cy, p, cy),
                   "drag_u": (cx, h - p, cx, p), "drag_d": (cx, p, cx, h - p)}[act]
            c.create_line(*pts, fill=NAVY, width=4, arrow=tk.LAST, arrowshape=(16, 18, 7), capstyle="round")
            size_px = w if act in ("drag_r", "drag_l") else h
            c.create_text(cx, cy + 26, text=f"{size_px} px", fill=NAVY, font=(FONT, 9, "bold"))
        else:
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                r0, r1 = 17, 26
                if min(w, h) > 70:
                    c.create_line(cx + dx * r0, cy + dy * r0, cx + dx * r1, cy + dy * r1, fill=NAVY, width=2)
        c.create_oval(cx - 13, cy - 13, cx + 13, cy + 13, fill=NAVY, outline=BLUE_LIGHT, width=2)
        c.create_text(cx, cy, text=str(self.index + 1), fill="white", font=(FONT, 10, "bold"))
        gx, gy = self._grip_pos(w, h)
        c.create_oval(gx - 7, gy - 7, gx + 7, gy + 7, fill=BLUE_LIGHT, outline=BLUE_RING, width=3)

    def _in_grip(self, e):
        gx, gy = self._grip_pos(self.winfo_width(), self.winfo_height())
        return math.hypot(e.x - gx, e.y - gy) <= 14

    def _hover(self, e):
        try:
            self.canvas.configure(cursor="size_nw_se" if self._in_grip(e) else "fleur")
        except tk.TclError:
            pass

    def _press(self, e):
        self._o = (e.x_root, e.y_root, self.winfo_x(), self.winfo_y(), self.winfo_width(), self.winfo_height())
        self._resize = self._in_grip(e)

    def _drag(self, e):
        ox, oy, x, y, w, h = self._o
        dx, dy = e.x_root - ox, e.y_root - oy
        if self._resize:
            if self.cfg["action"].startswith("drag"):
                nw, nh = w + dx, h + dy          # โหมดลาก: ยืดเป็นวงรีได้อิสระ
            else:
                sz = (dx + dy) / 2               # โหมดอื่น: คงความกลม
                nw, nh = w + sz, h + sz
            self.geometry(f"{max(self.MIN, int(nw))}x{max(self.MIN, int(nh))}{x:+d}{y:+d}")
        else:
            self.geometry(f"{w}x{h}{x + dx:+d}{y + dy:+d}")

    def _release(self, e):
        self.sync()
        self.app.save()

    def _menu(self, e):
        m = tk.Menu(self, tearoff=0)
        m.add_command(label="ลบจุดนี้", command=lambda: self.app.remove_marker(self))
        m.tk_popup(e.x_root, e.y_root)


class Follower(tk.Toplevel):
    """ปุ่มใสที่วิ่งตามเมาส์ตอนกำลังลาก (Windows) ให้เห็นว่าลากไกลแค่ไหน"""
    S = 48

    def __init__(self, app):
        super().__init__(app.root)
        self.on = False
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.configure(bg=C["bg"])
        self.geometry(f"{self.S}x{self.S}+0+0")
        cv = tk.Canvas(self, bg=C["bg"], highlightthickness=0)
        cv.pack(fill="both", expand=True)
        make_shaped(self, cv)
        self.attributes("-alpha", 0.72)
        s = self.S
        cv.create_oval(3, 3, s - 3, s - 3, fill=BLUE_FILL, outline=BLUE_RING, width=4)
        cv.create_oval(11, 11, s - 11, s - 11, outline=BLUE_LIGHT, width=2)
        cv.create_oval(s / 2 - 6, s / 2 - 6, s / 2 + 6, s / 2 + 6, fill=NAVY, outline="")
        self.withdraw()

    def show_at(self, x, y):
        self.geometry(f"{self.S}x{self.S}{int(x - self.S / 2):+d}{int(y - self.S / 2):+d}")
        if not self.on:
            self.deiconify()
            self.attributes("-topmost", True)
            set_click_through(self, True)
            self.on = True

    def hide(self):
        if self.on:
            self.withdraw()
            self.on = False


class PathMarker(tk.Toplevel):
    """ปุ่มเส้นโค้ง: แสดงเส้นที่วาดไว้บนหน้าจอ จับที่เส้นเพื่อลากย้ายได้"""
    PAD = 20

    def __init__(self, app, cfg, index):
        super().__init__(app.root)
        self.app, self.cfg, self.index = app, cfg, index
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.configure(bg=C["bg"])
        self.canvas = tk.Canvas(self, bg=C["bg"], highlightthickness=0, cursor="fleur")
        self.canvas.pack(fill="both", expand=True)
        self.shaped = make_shaped(self, self.canvas)
        self.attributes("-alpha", 0.8 if self.shaped else 0.5)
        pts = cfg["points"]
        xs, ys = [q[0] for q in pts], [q[1] for q in pts]
        self.ox, self.oy = int(min(xs)) - self.PAD, int(min(ys)) - self.PAD
        w = int(max(xs) - min(xs)) + 2 * self.PAD
        h = int(max(ys) - min(ys)) + 2 * self.PAD
        self.geometry(f"{max(w, 40)}x{max(h, 40)}{self.ox:+d}{self.oy:+d}")
        self.draw()
        self.canvas.bind("<ButtonPress-1>", self._press)
        self.canvas.bind("<B1-Motion>", self._drag)
        self.canvas.bind("<ButtonRelease-1>", self._release)
        self.canvas.bind("<Button-3>", self._menu)
        self.canvas.bind("<Button-2>", self._menu)

    def set_index(self, i):
        self.index = i
        self.draw()

    def draw(self):
        c = self.canvas
        c.delete("all")
        pts = [(q[0] - self.ox, q[1] - self.oy) for q in self.cfg["points"]]
        flat = [v for q in pts for v in q]
        c.create_line(*flat, fill=BLUE_RING, width=13, capstyle="round", joinstyle="round")
        c.create_line(*flat, fill=BLUE_FILL, width=7, capstyle="round", joinstyle="round")
        x, y = pts[-1]
        c.create_oval(x - 9, y - 9, x + 9, y + 9, fill=BLUE_LIGHT, outline=BLUE_RING, width=3)
        x, y = pts[0]
        c.create_oval(x - 14, y - 14, x + 14, y + 14, fill=NAVY, outline=BLUE_LIGHT, width=3)
        c.create_text(x, y, text=str(self.index + 1), fill="white", font=(FONT, 10, "bold"))

    def sync(self):
        self.update_idletasks()
        dx, dy = self.winfo_x() - self.ox, self.winfo_y() - self.oy
        if dx or dy:
            self.cfg["points"] = [[q[0] + dx, q[1] + dy] for q in self.cfg["points"]]
            self.ox += dx
            self.oy += dy

    def _press(self, e):
        self._o = (e.x_root, e.y_root, self.winfo_x(), self.winfo_y())

    def _drag(self, e):
        ox, oy, x, y = self._o
        self.geometry(f"{self.winfo_width()}x{self.winfo_height()}{x + e.x_root - ox:+d}{y + e.y_root - oy:+d}")

    def _release(self, e):
        self.sync()
        self.app.save()

    def _menu(self, e):
        m = tk.Menu(self, tearoff=0)
        m.add_command(label="ลบเส้นนี้", command=lambda: self.app.remove_path(self.cfg))
        m.tk_popup(e.x_root, e.y_root)


# ───────────────────────── แอปหลัก ─────────────────────────
class App:
    def __init__(self):
        self.cfg = load_config()
        self.root = tk.Tk()
        self.root.title(APP_NAME)
        self.root.attributes("-topmost", True)
        self.root.attributes("-alpha", float(self.cfg["opacity"]))
        self.root.resizable(False, False)
        self.root.configure(bg=C["bg"])

        self.mouse = mouse.Controller()
        self.markers = []
        self.running = False
        self.stop_evt = threading.Event()
        self.ui_q = queue.Queue()
        self.pressed = set()
        self.teaching = None
        self.targets = []
        self.paths = [dict(p) for p in self.cfg.get("paths", [])]
        self.path_markers = []
        self.follow = None
        self.follower = Follower(self) if IS_WIN else None

        self.interval = max(MIN_INTERVAL, float(self.cfg["interval"]))
        self.jitter = float(self.cfg["jitter"])
        self.random_pos = bool(self.cfg["random_pos"])
        self.repeat = int(self.cfg["repeat"])
        self.keys = {"start": self.cfg["start_key"], "stop": self.cfg["stop_key"]}

        self.setup_style()
        self.build_ui()
        for m in self.cfg["markers"]:
            self.add_marker(m, save=False)
        for pa in list(self.paths):
            self.add_path(pa, save=False)
        if not self.markers and not self.paths:
            self.add_marker(save=False)

        self.listener = keyboard.Listener(on_press=self.on_key_press, on_release=self.on_key_release)
        self.listener.daemon = True
        self.listener.start()
        self.root.protocol("WM_DELETE_WINDOW", self.quit)
        self.root.after(15, self.poll)

    # ── สไตล์ ──
    def setup_style(self):
        st = ttk.Style(self.root)
        st.theme_use("clam")
        st.configure("TCombobox", fieldbackground=C["field"], background=C["field"], foreground=C["text"],
                     arrowcolor=C["muted"], bordercolor=C["line"], lightcolor=C["field"], darkcolor=C["field"],
                     selectbackground=C["field"], selectforeground=C["text"])
        st.map("TCombobox", fieldbackground=[("readonly", C["field"])], foreground=[("readonly", C["text"])],
               background=[("readonly", C["field"])])
        st.configure("Horizontal.TScale", background=C["card"], troughcolor=C["field"],
                     bordercolor=C["card"], lightcolor=C["accent"], darkcolor=C["accent"])
        self.root.option_add("*TCombobox*Listbox.background", C["field"])
        self.root.option_add("*TCombobox*Listbox.foreground", C["text"])
        self.root.option_add("*TCombobox*Listbox.selectBackground", C["accent"])
        self.root.option_add("*TCombobox*Listbox.selectForeground", C["dark"])
        self.root.option_add("*TCombobox*Listbox.font", (FONT, 9))

    def card(self, parent, title):
        outer = tk.Frame(parent, bg=C["card"], highlightbackground=C["line"], highlightthickness=1)
        outer.pack(fill="x", padx=10, pady=(0, 8))
        tk.Label(outer, text=title, bg=C["card"], fg=C["muted"], font=(FONT, 8, "bold")).pack(anchor="w", padx=10, pady=(8, 2))
        inner = tk.Frame(outer, bg=C["card"])
        inner.pack(fill="x", padx=10, pady=(0, 10))
        return inner

    def entry(self, parent, width, text=""):
        e = tk.Entry(parent, width=width, bg=C["field"], fg=C["text"], insertbackground=C["text"],
                     relief="flat", justify="center", font=(FONT, 10), highlightthickness=1,
                     highlightbackground=C["line"], highlightcolor=C["accent"],
                     disabledbackground=C["card"], disabledforeground=C["line"])
        e.insert(0, text)
        return e

    def small_btn(self, parent, text, cmd, fg=None):
        b = tk.Button(parent, text=text, command=cmd, bg=C["field"], fg=fg or C["text"], relief="flat",
                      activebackground=C["line"], activeforeground=C["text"], font=(FONT, 9), cursor="hand2",
                      bd=0, padx=8, pady=3)
        return b

    # ── UI ──
    def build_ui(self):
        r = self.root
        head = tk.Frame(r, bg=C["bg"])
        head.pack(fill="x", padx=12, pady=(10, 6))
        tk.Label(head, text="◉ " + APP_NAME, bg=C["bg"], fg=C["accent"], font=(FONT, 12, "bold")).pack(side="left")
        self.collapse_btn = tk.Label(head, text="▾", bg=C["bg"], fg=C["muted"], font=(FONT, 13), cursor="hand2")
        self.collapse_btn.pack(side="right")
        self.collapse_btn.bind("<Button-1>", lambda e: self.toggle_body())
        self.status = tk.Label(head, text="พร้อม", bg=C["field"], fg=C["muted"], font=(FONT, 8, "bold"), padx=8, pady=2)
        self.status.pack(side="right", padx=8)

        self.main_btn = tk.Button(r, text="", command=self.toggle, relief="flat", bd=0, cursor="hand2",
                                  font=(FONT, 12, "bold"), pady=8)
        self.main_btn.pack(fill="x", padx=10)
        self.counter = tk.Label(r, text="คลิกแล้ว 0 ครั้ง", bg=C["bg"], fg=C["muted"], font=(FONT, 8))
        self.counter.pack(pady=(4, 8))

        self.body = tk.Frame(r, bg=C["bg"])
        self.body.pack(fill="x")

        # ความเร็ว
        sp = self.card(self.body, "ความเร็ว (ช่วงห่างระหว่างการกดแต่ละครั้ง)")
        self.scale = ttk.Scale(sp, from_=0, to=1, orient="horizontal", command=self.on_slider)
        self.scale.pack(fill="x", pady=(0, 6))
        row = tk.Frame(sp, bg=C["card"])
        row.pack(fill="x")
        self.int_entry = self.entry(row, 8, f"{self.interval:g}")
        self.int_entry.pack(side="left")
        tk.Label(row, text="วินาที", bg=C["card"], fg=C["muted"], font=(FONT, 9)).pack(side="left", padx=4)
        for v in ("0.01", "0.1", "1", "10"):
            self.small_btn(row, v, lambda v=v: self.set_interval(float(v))).pack(side="right", padx=1)
        for ev in ("<KeyRelease>", "<FocusOut>", "<Return>"):
            self.int_entry.bind(ev, self.on_interval_entry)
        self.cps = tk.Label(sp, text="", bg=C["card"], fg=C["muted"], font=(FONT, 8))
        self.cps.pack(anchor="w", pady=(4, 0))

        # จุดคลิก
        pt = self.card(self.body, "จุดคลิก")
        self.rows = tk.Frame(pt, bg=C["card"])
        self.rows.pack(fill="x")
        add = tk.Button(pt, text="＋  เพิ่มจุดคลิก", command=lambda: self.add_marker(), bg=C["accent"], fg=C["dark"],
                        relief="flat", bd=0, font=(FONT, 9, "bold"), cursor="hand2", pady=4)
        add.pack(fill="x", pady=(8, 4))
        draw = tk.Button(pt, text="〰  วาดเส้นลาก (ยาว/โค้งได้ไม่จำกัด)", command=self.begin_draw, bg=C["field"],
                         fg=C["text"], relief="flat", bd=0, font=(FONT, 9, "bold"), cursor="hand2", pady=4,
                         activebackground=C["line"], activeforeground=C["text"])
        draw.pack(fill="x", pady=(0, 4))
        tk.Label(pt, text="ลากปุ่ม = ย้าย  ·  ลากจุดขาวที่ขอบ = ปรับขนาด  ·  คลิกขวา = ลบ",
                 bg=C["card"], fg=C["muted"], font=(FONT, 8)).pack(anchor="w")

        # ปุ่มลัด
        hk = self.card(self.body, "ปุ่มลัด (กดปุ่มที่ต้องการเพื่อสอน)")
        hrow = tk.Frame(hk, bg=C["card"])
        hrow.pack(fill="x")
        self.key_btns = {}
        for i, (k, label) in enumerate((("start", "เริ่ม"), ("stop", "หยุด"))):
            f = tk.Frame(hrow, bg=C["card"])
            f.pack(side="left", expand=True, fill="x", padx=(0 if i == 0 else 4, 0))
            tk.Label(f, text=label, bg=C["card"], fg=C["muted"], font=(FONT, 8)).pack(anchor="w")
            b = tk.Button(f, command=lambda k=k: self.begin_teach(k), relief="flat", bd=0, cursor="hand2",
                          bg=C["field"], fg=C["text"], font=(FONT, 10, "bold"), pady=5,
                          activebackground=C["line"], activeforeground=C["text"])
            b.pack(fill="x")
            self.key_btns[k] = b
        tk.Label(hk, text="ตั้งปุ่มเริ่มกับหยุดเป็นปุ่มเดียวกัน = สลับเริ่ม/หยุด", bg=C["card"], fg=C["muted"],
                 font=(FONT, 8)).pack(anchor="w", pady=(4, 0))

        # ตัวเลือก
        op = self.card(self.body, "ตัวเลือก")
        r1 = tk.Frame(op, bg=C["card"])
        r1.pack(fill="x")
        tk.Label(r1, text="จำนวนรอบ (0 = ไม่จำกัด)", bg=C["card"], fg=C["text"], font=(FONT, 9)).pack(side="left")
        self.rep_entry = self.entry(r1, 6, str(self.repeat))
        self.rep_entry.pack(side="right")
        r2 = tk.Frame(op, bg=C["card"])
        r2.pack(fill="x", pady=4)
        tk.Label(r2, text="สุ่มเวลา ± %", bg=C["card"], fg=C["text"], font=(FONT, 9)).pack(side="left")
        self.jit_entry = self.entry(r2, 6, f"{self.jitter:g}")
        self.jit_entry.pack(side="right")
        for e in (self.rep_entry, self.jit_entry):
            for ev in ("<KeyRelease>", "<FocusOut>"):
                e.bind(ev, self.on_options)
        self.rand_var = tk.BooleanVar(value=self.random_pos)
        tk.Checkbutton(op, text="สุ่มตำแหน่งคลิกภายในกรอบ", variable=self.rand_var, command=self.on_options,
                       bg=C["card"], fg=C["text"], selectcolor=C["field"], activebackground=C["card"],
                       activeforeground=C["text"], font=(FONT, 9), bd=0, highlightthickness=0).pack(anchor="w")
        r3 = tk.Frame(op, bg=C["card"])
        r3.pack(fill="x", pady=(4, 0))
        tk.Label(r3, text="ความโปร่งใสหน้าต่างนี้", bg=C["card"], fg=C["text"], font=(FONT, 9)).pack(side="left")
        self.op_scale = ttk.Scale(r3, from_=0.35, to=1, orient="horizontal", length=110, command=self.on_opacity)
        self.op_scale.set(float(self.cfg["opacity"]))
        self.op_scale.pack(side="right")

        self.set_interval(self.interval, save=False)
        self.update_key_ui()
        self.set_running_ui(False)

    def toggle_body(self):
        if self.body.winfo_manager():
            self.body.pack_forget()
            self.collapse_btn.config(text="▴")
        else:
            self.body.pack(fill="x")
            self.collapse_btn.config(text="▾")

    # ── ความเร็ว ──
    def interval_to_pos(self, t):
        return min(1, max(0, math.log(t / MIN_INTERVAL) / math.log(500)))

    def on_slider(self, v):
        t = MIN_INTERVAL * (500 ** float(v))
        t = round(t, 3) if t < 1 else round(t, 2)
        self.set_interval(max(MIN_INTERVAL, t), from_slider=True)

    def on_interval_entry(self, e):
        try:
            t = float(self.int_entry.get().replace(",", "."))
        except ValueError:
            return
        if t < MIN_INTERVAL:
            if e.type == tk.EventType.FocusOut or e.keysym == "Return":
                t = MIN_INTERVAL
            else:
                return
        self.set_interval(t, from_entry=True)

    def set_interval(self, t, from_slider=False, from_entry=False, save=True):
        self.interval = max(MIN_INTERVAL, float(t))
        if not from_entry:
            self.int_entry.delete(0, "end")
            self.int_entry.insert(0, f"{self.interval:g}")
        if not from_slider:
            self.scale.set(self.interval_to_pos(self.interval))
        cps = 1 / self.interval
        self.cps.config(text=f"≈ {cps:.1f} ครั้ง/วินาที" if cps >= 1 else f"≈ 1 ครั้งทุก {self.interval:g} วินาที")
        if save:
            self.save()

    def on_options(self, *_):
        try:
            self.repeat = max(0, int(float(self.rep_entry.get() or 0)))
        except ValueError:
            pass
        try:
            self.jitter = min(95, max(0, float(self.jit_entry.get() or 0)))
        except ValueError:
            pass
        self.random_pos = self.rand_var.get()
        self.save()

    def on_opacity(self, v):
        self.root.attributes("-alpha", float(v))
        self.cfg["opacity"] = float(v)

    # ── จุดคลิก ──
    def add_marker(self, cfg=None, save=True):
        if cfg is None:
            n = len(self.markers)
            sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
            cfg = dict(x=sw // 2 - 36 + n * 50, y=sh // 2 - 36 + n * 50, w=72, h=72,
                       button="left", action="click", dur=0.1)
        m = Marker(self, cfg, len(self.markers))
        self.markers.append(m)
        self.refresh_rows()
        if save:
            self.save()

    def remove_marker(self, m):
        self.markers.remove(m)
        m.destroy()
        for i, mk in enumerate(self.markers):
            mk.set_index(i)
        self.refresh_rows()
        self.save()

    def refresh_rows(self):
        for w in self.rows.winfo_children():
            w.destroy()
        if not self.markers and not self.paths:
            tk.Label(self.rows, text="ยังไม่มีจุดคลิก", bg=C["card"], fg=C["muted"], font=(FONT, 9)).pack(pady=4)
        for m in self.markers:
            row = tk.Frame(self.rows, bg=C["card"])
            row.pack(fill="x", pady=2)
            tk.Label(row, text=str(m.index + 1), bg=BLUE_FILL, fg=NAVY, width=3,
                     font=(FONT, 9, "bold")).pack(side="left")
            act = ttk.Combobox(row, values=list(ACTIONS.values()), width=7, state="readonly", font=(FONT, 9))
            act.set(ACTIONS[m.cfg["action"]])
            act.pack(side="left", padx=(6, 3))
            btn = ttk.Combobox(row, values=[v[0] for v in BUTTONS.values()], width=4, state="readonly", font=(FONT, 9))
            btn.set(BUTTONS[m.cfg["button"]][0])
            btn.pack(side="left", padx=3)
            dur = self.entry(row, 5, f"{m.cfg['dur']:g}")
            dur.pack(side="left", padx=3)
            tk.Label(row, text="วิ", bg=C["card"], fg=C["muted"], font=(FONT, 8)).pack(side="left")
            x = tk.Label(row, text="✕", bg=C["card"], fg=C["red"], font=(FONT, 10), cursor="hand2")
            x.pack(side="right")
            x.bind("<Button-1>", lambda e, m=m: self.remove_marker(m))
            dur.config(state="normal" if m.cfg["action"] != "click" else "disabled")

            def on_act(e, m=m, act=act, dur=dur):
                m.cfg["action"] = LABEL_TO_ACTION[act.get()]
                dur.config(state="normal" if m.cfg["action"] != "click" else "disabled")
                m.draw()
                self.save()

            def on_btn(e, m=m, btn=btn):
                m.cfg["button"] = LABEL_TO_BUTTON[btn.get()]
                self.save()

            def on_dur(e, m=m, dur=dur):
                try:
                    m.cfg["dur"] = max(0.0, float(dur.get().replace(",", ".")))
                    self.save()
                except ValueError:
                    pass

            act.bind("<<ComboboxSelected>>", on_act)
            btn.bind("<<ComboboxSelected>>", on_btn)
            dur.bind("<KeyRelease>", on_dur)

        for i, pa in enumerate(self.paths):
            row = tk.Frame(self.rows, bg=C["card"])
            row.pack(fill="x", pady=2)
            tk.Label(row, text="〰", bg=BLUE_FILL, fg=NAVY, width=3, font=(FONT, 9, "bold")).pack(side="left")
            tk.Label(row, text=f"เส้น {i + 1}", bg=C["card"], fg=C["text"], width=6, font=(FONT, 9)).pack(side="left", padx=(6, 0))
            btn = ttk.Combobox(row, values=[v[0] for v in BUTTONS.values()], width=4, state="readonly", font=(FONT, 9))
            btn.set(BUTTONS[pa["button"]][0])
            btn.pack(side="left", padx=3)
            dur = self.entry(row, 5, f"{pa['dur']:g}")
            dur.pack(side="left", padx=3)
            tk.Label(row, text="วิ", bg=C["card"], fg=C["muted"], font=(FONT, 8)).pack(side="left")
            x = tk.Label(row, text="✕", bg=C["card"], fg=C["red"], font=(FONT, 10), cursor="hand2")
            x.pack(side="right")
            x.bind("<Button-1>", lambda e, pa=pa: self.remove_path(pa))

            def on_pbtn(e, pa=pa, btn=btn):
                pa["button"] = LABEL_TO_BUTTON[btn.get()]
                self.save()

            def on_pdur(e, pa=pa, dur=dur):
                try:
                    pa["dur"] = max(0.0, float(dur.get().replace(",", ".")))
                    self.save()
                except ValueError:
                    pass

            btn.bind("<<ComboboxSelected>>", on_pbtn)
            dur.bind("<KeyRelease>", on_pdur)

    # ── เส้นลาก (วาดด้วยเมาส์/นิ้ว) ──
    def _overlay(self, hint):
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        ov = tk.Toplevel(self.root)
        ov.overrideredirect(True)
        ov.attributes("-topmost", True)
        ov.attributes("-alpha", 0.45)
        ov.geometry(f"{sw}x{sh}+0+0")
        cv = tk.Canvas(ov, bg="black", highlightthickness=0, cursor="crosshair")
        cv.pack(fill="both", expand=True)
        cv.create_text(sw // 2, 44, text=hint, fill="white", font=(FONT, 16, "bold"))
        ov.lift()
        ov.focus_force()
        return ov, cv

    def begin_draw(self):
        if self.running:
            return
        ov, cv = self._overlay("ลากวาดเส้นด้วยเมาส์/นิ้ว (โค้งได้)  ·  ปล่อยเพื่อบันทึก  ·  Esc = ยกเลิก")
        pts = []

        def press(e):
            pts.clear()
            pts.append((e.x_root, e.y_root))

        def motion(e):
            if not pts:
                return
            lx, ly = pts[-1]
            if abs(e.x_root - lx) + abs(e.y_root - ly) >= 3:
                cv.create_line(lx, ly, e.x_root, e.y_root, fill=BLUE_FILL, width=5, capstyle="round")
                pts.append((e.x_root, e.y_root))

        def release(e):
            ov.destroy()
            if len(pts) < 2:
                return
            p = list(pts)
            if len(p) > 3000:
                step = math.ceil(len(p) / 3000)
                p = p[::step] + [p[-1]]
            length = sum(math.dist(p[i], p[i + 1]) for i in range(len(p) - 1))
            pa = dict(points=[list(t) for t in p], button="left", dur=round(max(0.3, length / 1000), 2))
            self.add_path(pa)

        cv.bind("<ButtonPress-1>", press)
        cv.bind("<B1-Motion>", motion)
        cv.bind("<ButtonRelease-1>", release)
        ov.bind("<Escape>", lambda e: ov.destroy())

    def add_path(self, pa, save=True):
        if not any(q is pa for q in self.paths):
            self.paths.append(pa)
        self.path_markers.append(PathMarker(self, pa, len(self.path_markers)))
        self.refresh_rows()
        if save:
            self.save()

    def remove_path(self, pa):
        for pm in list(self.path_markers):
            if pm.cfg is pa:
                self.path_markers.remove(pm)
                pm.destroy()
        self.paths[:] = [q for q in self.paths if q is not pa]
        for i, pm in enumerate(self.path_markers):
            pm.set_index(i)
        self.refresh_rows()
        self.save()

    # ── ปุ่มลัด ──
    def begin_teach(self, which):
        self.teaching = which
        for k, b in self.key_btns.items():
            b.config(text="กดปุ่มที่ต้องการ… (Esc ยกเลิก)" if k == which else key_label(self.keys[k]),
                     bg=C["accent"] if k == which else C["field"], fg=C["dark"] if k == which else C["text"])

    def update_key_ui(self):
        for k, b in self.key_btns.items():
            b.config(text=key_label(self.keys[k]), bg=C["field"], fg=C["text"])
        self.set_running_ui(self.running)

    def on_key_press(self, key):
        name = key_name(key)
        if name is None or name in self.pressed:
            return
        self.pressed.add(name)
        self.ui_q.put(("key", name))

    def on_key_release(self, key):
        self.pressed.discard(key_name(key))

    def handle_key(self, name):
        if self.teaching:
            if name != "esc":
                self.keys[self.teaching] = name
                self.save()
            self.teaching = None
            self.update_key_ui()
            return
        s, p = self.keys["start"], self.keys["stop"]
        if name == s and name == p:
            self.toggle()
        elif name == s:
            self.start()
        elif name == p:
            self.stop()

    # ── เริ่ม / หยุด ──
    def toggle(self):
        self.stop() if self.running else self.start()

    def start(self):
        if self.running:
            return
        if not self.markers and not self.paths:
            self.status.config(text="เพิ่มจุดก่อน", fg=C["red"])
            return
        for m in self.markers + self.path_markers:
            m.sync()
        self.targets = [dict(m.cfg) for m in self.markers] + [dict(p, action="path") for p in self.paths]
        self.running = True
        self.stop_evt.clear()
        for m in self.markers + self.path_markers:
            if IS_WIN:
                set_click_through(m, True)
            else:
                m.withdraw()
        self.set_running_ui(True)
        threading.Thread(target=self.worker, daemon=True).start()

    def stop(self):
        if self.running:
            self.stop_evt.set()

    def set_running_ui(self, running):
        if running:
            self.main_btn.config(text=f"■  หยุด   [{key_label(self.keys['stop'])}]", bg=C["red"], fg="white",
                                 activebackground=C["red"], activeforeground="white")
            self.status.config(text="กำลังทำงาน", bg=C["green"], fg=C["dark"])
        else:
            self.main_btn.config(text=f"▶  เริ่ม   [{key_label(self.keys['start'])}]", bg=C["green"], fg=C["dark"],
                                 activebackground=C["green"], activeforeground=C["dark"])
            self.status.config(text="พร้อม", bg=C["field"], fg=C["muted"])

    def finish(self, n):
        self.running = False
        self.follow = None
        if self.follower:
            self.follower.hide()
        for m in self.markers + self.path_markers:
            if IS_WIN:
                set_click_through(m, False)
            else:
                m.deiconify()
                m.attributes("-topmost", True)
        self.counter.config(text=f"คลิกแล้ว {n} ครั้ง")
        self.set_running_ui(False)

    # ── ตัวทำงาน (thread) ──
    def wait_until(self, t):
        while not self.stop_evt.is_set():
            rem = t - time.perf_counter()
            if rem <= 0:
                return
            if rem > 0.004:
                self.stop_evt.wait(rem - 0.003)

    def perform(self, m):
        ms = self.mouse
        if m["action"] == "path":
            pts, btn, dur = m["points"], BUTTONS[m["button"]][1], max(0.0, float(m["dur"]))
            n = len(pts)
            ms.position = tuple(pts[0])
            ms.press(btn)
            try:
                t0 = time.perf_counter()
                for i in range(1, n):
                    if self.stop_evt.is_set():
                        break
                    self.wait_until(t0 + dur * i / (n - 1))
                    ms.position = self.follow = tuple(pts[i])
            finally:
                self.follow = None
                ms.release(btn)
            return
        x, y, w, h = m["x"], m["y"], m["w"], m["h"]
        btn = BUTTONS[m["button"]][1]
        act = m["action"]
        dur = max(0.0, float(m["dur"]))
        cx, cy = x + w // 2, y + h // 2
        if act.startswith("drag"):
            p = min(10, w // 4, h // 4)
            a, b = {"drag_r": ((x + p, cy), (x + w - p, cy)), "drag_l": ((x + w - p, cy), (x + p, cy)),
                    "drag_u": ((cx, y + h - p), (cx, y + p)), "drag_d": ((cx, y + p), (cx, y + h - p))}[act]
            ms.position = a
            ms.press(btn)
            try:
                steps = max(2, int(dur / 0.01))
                for s in range(1, steps + 1):
                    if self.stop_evt.is_set():
                        break
                    f = s / steps
                    ms.position = self.follow = (int(a[0] + (b[0] - a[0]) * f), int(a[1] + (b[1] - a[1]) * f))
                    if dur:
                        self.stop_evt.wait(dur / steps)
            finally:
                self.follow = None
                ms.release(btn)
            return
        px, py = cx, cy
        if self.random_pos and w > 12 and h > 12:
            px, py = random.randint(x + 4, x + w - 4), random.randint(y + 4, y + h - 4)
        ms.position = (px, py)
        if act == "hold":
            ms.press(btn)
            try:
                self.stop_evt.wait(dur)
            finally:
                ms.release(btn)
        else:
            ms.click(btn)

    def worker(self):
        n = i = 0
        last_ui = 0
        nxt = time.perf_counter()
        try:
            while not self.stop_evt.is_set():
                self.perform(self.targets[i % len(self.targets)])
                i += 1
                n += 1
                now = time.perf_counter()
                if now - last_ui > 0.1:
                    self.ui_q.put(("count", n))
                    last_ui = now
                if self.repeat and n >= self.repeat * len(self.targets):
                    break
                iv = self.interval
                if self.jitter:
                    iv = max(MIN_INTERVAL, iv * (1 + random.uniform(-self.jitter, self.jitter) / 100))
                nxt += iv
                now = time.perf_counter()
                if nxt < now:
                    nxt = now
                self.wait_until(nxt)
        finally:
            self.ui_q.put(("done", n))

    def poll(self):
        try:
            while True:
                kind, val = self.ui_q.get_nowait()
                if kind == "key":
                    self.handle_key(val)
                elif kind == "count":
                    self.counter.config(text=f"คลิกแล้ว {val} ครั้ง")
                elif kind == "done":
                    self.finish(val)
        except queue.Empty:
            pass
        if self.follower:
            f = self.follow
            if f:
                self.follower.show_at(*f)
            else:
                self.follower.hide()
        self.root.after(15, self.poll)

    # ── บันทึก / ออก ──
    def save(self):
        for m in self.markers + self.path_markers:
            m.sync()
        data = dict(interval=self.interval, jitter=self.jitter, random_pos=self.random_pos, repeat=self.repeat,
                    start_key=self.keys["start"], stop_key=self.keys["stop"],
                    opacity=self.cfg["opacity"], markers=[m.cfg for m in self.markers], paths=self.paths)
        try:
            with open(CONFIG_PATH, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def quit(self):
        self.stop_evt.set()
        self.save()
        try:
            self.listener.stop()
        except Exception:
            pass
        self.root.destroy()

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    App().run()
