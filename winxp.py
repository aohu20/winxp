#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Windows XP Desktop Simulator (pure tkinter, standard library only)."""
import base64
import datetime
import gzip
import io
import json
import math
import os
import queue
import random
import re
import shutil
import struct
import subprocess
import sys
import threading
import time
import tkinter as tk
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser
from tkinter import font as tkfont

VERSION = "2.11"
TASKBAR_H = 30

# ---------------------------------------------------------------- real XP assets
# Assets live in the "assets" folder next to this file (override with $WINXP_ASSETS).
# --classic forces the original hand-drawn vector style; anything missing also falls back to it.
FORCE_DRAWN = False
_ASSET_ROOT = [None]


def _asset_dir():
    env = os.environ.get("WINXP_ASSETS")
    if env and os.path.isdir(env):
        return env
    base = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base, "assets")


def assets_root():
    if _ASSET_ROOT[0] is None:
        _ASSET_ROOT[0] = _asset_dir()
    return _ASSET_ROOT[0]


_ASSET = {"tk": None, "icons": {}, "icons7": {}, "walls": {}, "imgs": {}, "index": None, "index7": None}
WIN7_ICON_MODE = [False]


def _asset_reset(c):
    tkx = c.tk
    if _ASSET["tk"] is not tkx:
        _ASSET["tk"] = tkx
        _ASSET["icons"].clear()
        _ASSET["icons7"].clear()
        _ASSET["walls"].clear()
        _ASSET["imgs"].clear()


def _icon_index():
    if _ASSET["index"] is None:
        idx = {}
        try:
            root = assets_root()
            for fn in os.listdir(os.path.join(root, "icons")):
                if fn.endswith(".png") and "_" in fn:
                    k, s = fn[:-4].rsplit("_", 1)
                    if s.isdigit():
                        idx.setdefault(k, {})[int(s)] = os.path.join(root, "icons", fn)
        except Exception:
            pass
        _ASSET["index"] = idx
    return _ASSET["index"]


def _icon_index7():
    if _ASSET["index7"] is None:
        idx = {}
        try:
            root = assets_root()
            for fn in os.listdir(os.path.join(root, "icons7")):
                if fn.endswith(".png") and "_" in fn:
                    k, sz = fn[:-4].rsplit("_", 1)
                    if sz.isdigit():
                        idx.setdefault(k, {})[int(sz)] = os.path.join(root, "icons7", fn)
        except Exception:
            pass
        _ASSET["index7"] = idx
    return _ASSET["index7"]


def has_assets():
    return (not FORCE_DRAWN) and bool(_icon_index())


def draw_asset_icon(c, x, y, s, kind, tags=()):
    if FORCE_DRAWN:
        return False
    cache = _ASSET["icons"]
    key = (kind, 0)
    sizes = None
    if WIN7_ICON_MODE[0]:
        sizes = _icon_index7().get(kind)
        if sizes:
            cache = _ASSET["icons7"]
            key = (kind, 0)
    if not sizes:
        sizes = _icon_index().get(kind)
        cache = _ASSET["icons"]
    if not sizes:
        return False
    _asset_reset(c)
    if cache is _ASSET["icons7"] and _ASSET["tk"] is not None:
        pass
    asz = min(sizes, key=lambda v: abs(v - s))
    key = (kind, asz)
    img = cache.get(key)
    if img is None:
        try:
            img = tk.PhotoImage(master=c, file=sizes[asz])
        except Exception:
            return False
        cache[key] = img
    c.create_image(x + s / 2.0, y + s / 2.0, image=img, tags=tags)
    return True


def asset_photo(c, rel, w=None, h=None):
    """Load assets/<rel>; scaled to w x h with Pillow when available, otherwise native size."""
    if FORCE_DRAWN:
        return None
    _asset_reset(c)
    key = (rel, w, h)
    img = _ASSET["imgs"].get(key)
    if img is not None:
        return img
    p = os.path.join(assets_root(), rel)
    if not os.path.isfile(p):
        return None
    try:
        if w and h:
            from PIL import Image, ImageTk
            im = Image.open(p)
            if im.mode not in ("RGB", "RGBA"):
                im = im.convert("RGBA")
            im = im.resize((int(w), int(h)), Image.LANCZOS)
            img = ImageTk.PhotoImage(im, master=c)
        else:
            img = tk.PhotoImage(master=c, file=p)
    except Exception:
        try:
            img = tk.PhotoImage(master=c, file=p)
        except Exception:
            return None
    if len(_ASSET["imgs"]) > 80:
        _ASSET["imgs"].clear()
    _ASSET["imgs"][key] = img
    return img


_SND = {"ok": None, "mgr": None}


def play_sound(name):
    """Play assets/sounds/<name>.wav asynchronously on Windows (no-op elsewhere)."""
    if FORCE_DRAWN or not sys.platform.startswith("win"):
        return
    try:
        import winsound
        p = os.path.join(assets_root(), "sounds", name + ".wav")
        if os.path.isfile(p):
            winsound.PlaySound(p, winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
    except Exception:
        pass

UI_FONT = "TkDefaultFont"
MONO_FONT = "DejaVu Sans Mono"
_FONTS = {}


def init_fonts(root):
    global UI_FONT, MONO_FONT
    fams = set(tkfont.families(root))
    for f in ("AR PL UMing CN", "SimSun", "NSimSun", "Microsoft YaHei", "WenQuanYi Micro Hei",
              "Noto Sans CJK SC", "Droid Sans Fallback", "DejaVu Sans"):
        if f in fams:
            UI_FONT = f
            break
    for f in ("DejaVu Sans Mono", "Liberation Mono", "Consolas", "Courier New", "Courier"):
        if f in fams:
            MONO_FONT = f
            break


def F(size=9, bold=False):
    return (UI_FONT, size, "bold") if bold else (UI_FONT, size)


def Fm(size=10, bold=False):
    return (MONO_FONT, size, "bold") if bold else (MONO_FONT, size)


def _font_obj(font):
    key = font if isinstance(font, tuple) else (font,)
    if key not in _FONTS:
        _FONTS[key] = tkfont.Font(font=font)
    return _FONTS[key]


def top_widget(w):
    w.tk.call("raise", w._w)


def win32_u32():
    import ctypes
    from ctypes import wintypes
    u = ctypes.windll.user32
    try:
        u.SetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.LONG]
        u.SetWindowLongW.restype = wintypes.LONG
        u.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
        u.GetWindowLongW.restype = wintypes.LONG
        u.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                                   ctypes.c_int, ctypes.c_int, ctypes.c_uint]
        u.SetWindowPos.restype = wintypes.BOOL
        u.SetParent.argtypes = [wintypes.HWND, wintypes.HWND]
        u.SetParent.restype = wintypes.HWND
        u.GetClientRect.argtypes = [wintypes.HWND, ctypes.c_void_p]
        u.GetClientRect.restype = wintypes.BOOL
        u.IsWindow.argtypes = [wintypes.HWND]
        u.IsWindow.restype = wintypes.BOOL
        u.GetParent.argtypes = [wintypes.HWND]
        u.GetParent.restype = wintypes.HWND
        u.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
        u.BringWindowToTop.argtypes = [wintypes.HWND]
        u.SetForegroundWindow.argtypes = [wintypes.HWND]
    except Exception:
        pass
    return u


def win32_force_foreground(hwnd):
    if not sys.platform.startswith("win"):
        return
    try:
        import ctypes
        u = win32_u32()
        try:
            parent = u.GetParent(hwnd)
            if parent:
                hwnd = parent
        except Exception:
            pass
        for fn in (lambda: u.ShowWindow(hwnd, 9), lambda: u.SetForegroundWindow(hwnd),
                   lambda: u.BringWindowToTop(hwnd),
                   lambda: u.SetWindowPos(hwnd, -1, 0, 0, 0, 0, 3),
                   lambda: u.SetWindowPos(hwnd, -2, 0, 0, 0, 0, 3)):
            try:
                fn()
            except Exception:
                pass
    except Exception:
        pass


def force_foreground(w, hold_ms=220):
    try:
        w.lift()
    except Exception:
        pass
    try:
        w.attributes("-topmost", True)
    except Exception:
        pass
    try:
        w.focus_force()
    except Exception:
        pass
    try:
        win32_force_foreground(w.winfo_id())
    except Exception:
        pass
    def _release():
        try:
            w.attributes("-topmost", False)
        except Exception:
            pass
        try:
            w.lift()
        except Exception:
            pass
    try:
        w.after(hold_ms, _release)
    except Exception:
        pass


def truncate(text, font, maxw):
    f = _font_obj(font)
    if f.measure(text) <= maxw:
        return text
    t = text
    while t and f.measure(t + "…") > maxw:
        t = t[:-1]
    return t + "…"


def wrap_label(text, font, maxw, maxlines=3):
    f = _font_obj(font)
    toks = []
    buf = ""
    for ch in text:
        if ord(ch) > 0x2E80:
            if buf:
                toks.append(buf)
                buf = ""
            toks.append(ch)
        elif ch == " ":
            if buf:
                toks.append(buf)
                buf = ""
            toks.append(" ")
        else:
            buf += ch
    if buf:
        toks.append(buf)
    lines = []
    cur = ""
    for t in toks:
        if not cur.strip() or f.measure((cur + t).strip()) <= maxw:
            cur += t
        else:
            lines.append(cur.strip())
            cur = "" if t == " " else t
    if cur.strip():
        lines.append(cur.strip())
    if len(lines) > maxlines:
        lines = lines[:maxlines]
        lines[-1] = truncate(lines[-1], font, maxw)
    return "\n".join(lines)


# ---------------------------------------------------------------- color helpers
def _rgb(h):
    return int(h[1:3], 16), int(h[3:5], 16), int(h[5:7], 16)


def lerp(c1, c2, t):
    r1, g1, b1 = _rgb(c1)
    r2, g2, b2 = _rgb(c2)
    r = int(round(r1 + (r2 - r1) * t))
    g = int(round(g1 + (g2 - g1) * t))
    b = int(round(b1 + (b2 - b1) * t))
    return "#%02x%02x%02x" % (r, g, b)


def grad_color(stops, t):
    if t <= stops[0][0]:
        return stops[0][1]
    for i in range(len(stops) - 1):
        a, ca = stops[i]
        b, cb = stops[i + 1]
        if t <= b:
            k = (t - a) / max(1e-6, b - a)
            return lerp(ca, cb, k)
    return stops[-1][1]


def rr_points(x0, y0, x1, y1, r, steps=5):
    pts = []
    corners = ((x0 + r, y0 + r, math.pi, 1.5 * math.pi),
               (x1 - r, y0 + r, 1.5 * math.pi, 2.0 * math.pi),
               (x1 - r, y1 - r, 0.0, 0.5 * math.pi),
               (x0 + r, y1 - r, 0.5 * math.pi, math.pi))
    for cx, cy, a0, a1 in corners:
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            pts.append(cx + r * math.cos(a))
            pts.append(cy + r * math.sin(a))
    return pts


def grad_round(c, x0, y0, x1, y1, r, stops, tags=(), outline=None, ow=1):
    w = x1 - x0
    h = int(round(y1 - y0))
    for i in range(h + 1):
        yy = y0 + i
        if i < r:
            dx = r - math.sqrt(max(0.0, r * r - (r - i - 0.5) ** 2))
        elif i > h - r:
            j = h - i
            dx = r - math.sqrt(max(0.0, r * r - (r - j - 0.5) ** 2))
        else:
            dx = 0.0
        col = grad_color(stops, i / float(max(1, h)))
        c.create_line(x0 + dx, yy, x1 - dx, yy, fill=col, width=1, tags=tags)
    if outline:
        c.create_polygon(rr_points(x0 + 0.5, y0 + 0.5, x1 - 0.5, y1 - 0.5, r),
                         fill="", outline=outline, width=ow, tags=tags)


def hgrad(c, x0, y0, x1, y1, stops, tags=(), steps=40):
    col = []
    for i in range(steps):
        t = i / float(max(1, steps - 1))
        xa = x0 + (x1 - x0) * i / steps
        xb = x0 + (x1 - x0) * (i + 1) / steps
        c.create_rectangle(xa, y0, xb, y1, fill=grad_color(stops, t), outline="", tags=tags)


TITLE_ACT = [(0.0, "#4E9BFB"), (0.06, "#2E84F7"), (0.2, "#0E64EE"), (0.45, "#0659E4"), (1.0, "#0352DC")]
TITLE_INACT = [(0.0, "#C6DAFB"), (0.2, "#ABC6F4"), (1.0, "#8FB1EC")]
BTN_STOPS = [(0.0, "#FFFFFF"), (0.12, "#F8F7F2"), (0.85, "#ECE9D8"), (1.0, "#DDD9C8")]
BTN_HOVER = [(0.0, "#FFFDF3"), (0.5, "#FBF6E6"), (1.0, "#F1E8CD")]
BTN_PRESS = [(0.0, "#DCD9CC"), (1.0, "#EFEDE4")]
MENU_HL = "#316AC5"


# ---------------------------------------------------------------- icon painting
def draw_flag(c, x, y, s, tags=()):
    """Windows flag: four waving panes."""
    w = s / 2.0
    panes = [(0, 0, "#F25022"), (1, 0, "#7FBA00"), (0, 1, "#00A4EF"), (1, 1, "#FFB900")]
    for px, py, col in panes:
        bx = x + px * (w + s * 0.07)
        by = y + py * (w + s * 0.07)
        pts = []
        n = 5
        for i in range(n + 1):
            t = i / float(n)
            pts.append((bx + t * w, by + math.sin(t * math.pi * 1.6 + px * 0.6 + py * 0.4) * w * 0.16))
        for i in range(n, -1, -1):
            t = i / float(n)
            pts.append((bx + t * w, by + w * 0.86 + math.sin(t * math.pi * 1.6 + px * 0.6 + py * 0.4) * w * 0.16))
        flat = []
        for a, b in pts:
            flat += [a, b]
        c.create_polygon(flat, fill=col, outline="", tags=tags)


def draw_user(c, x, y, s, tags=()):
    if draw_asset_icon(c, x, y, s, "user", tags):
        return
    u = s / 48.0
    c.create_rectangle(x, y, x + s, y + s, fill="#5B8FE8", outline="#2E63C2", tags=tags)
    c.create_oval(x + 10 * u, y + 6 * u, x + 38 * u, y + 34 * u, fill="#FFD9A8", outline="#B98A5A", tags=tags)
    c.create_arc(x + 8 * u, y + 2 * u, x + 40 * u, y + 28 * u, start=0, extent=180, style="chord",
                 fill="#7A4A1E", outline="#5A3410", tags=tags)
    c.create_oval(x + 18 * u, y + 18 * u, x + 21 * u, y + 21 * u, fill="#333333", outline="", tags=tags)
    c.create_oval(x + 27 * u, y + 18 * u, x + 30 * u, y + 21 * u, fill="#333333", outline="", tags=tags)
    c.create_arc(x + 18 * u, y + 20 * u, x + 30 * u, y + 30 * u, start=200, extent=140, style="arc",
                 outline="#8A4A2A", width=max(1, int(2 * u)), tags=tags)
    c.create_arc(x + 2 * u, y + 34 * u, x + 46 * u, y + 64 * u, start=0, extent=180, style="chord",
                 fill="#3C6FD0", outline="#2A55A8", tags=tags)


def draw_msg_icon(c, x, y, s, kind, tags=()):
    ak = {"error": "msg_error", "warn": "msg_warn", "question": "msg_question"}.get(kind, "msg_info")
    if draw_asset_icon(c, x, y, s, ak, tags):
        return
    u = s / 32.0
    if kind == "error":
        c.create_oval(x + 2 * u, y + 2 * u, x + 30 * u, y + 30 * u, fill="#E33B2E", outline="#A61B10", width=2, tags=tags)
        c.create_line(x + 10 * u, y + 10 * u, x + 22 * u, y + 22 * u, fill="white", width=3, tags=tags)
        c.create_line(x + 22 * u, y + 10 * u, x + 10 * u, y + 22 * u, fill="white", width=3, tags=tags)
    elif kind == "warn":
        c.create_polygon(x + 16 * u, y + 2 * u, x + 31 * u, y + 29 * u, x + 1 * u, y + 29 * u,
                         fill="#FFD23C", outline="#B88A00", width=2, tags=tags)
        c.create_text(x + 16 * u, y + 19 * u, text="!", fill="black", font=("DejaVu Sans", int(15 * u), "bold"), tags=tags)
    elif kind == "question":
        c.create_oval(x + 2 * u, y + 2 * u, x + 30 * u, y + 30 * u, fill="#2F7BE0", outline="#154A9E", width=2, tags=tags)
        c.create_text(x + 16 * u, y + 15 * u, text="?", fill="white", font=("DejaVu Sans", int(16 * u), "bold"), tags=tags)
    else:
        c.create_oval(x + 2 * u, y + 2 * u, x + 30 * u, y + 30 * u, fill="#2F7BE0", outline="#154A9E", width=2, tags=tags)
        c.create_text(x + 16 * u, y + 15 * u, text="i", fill="white", font=("DejaVu Serif", int(16 * u), "bold"), tags=tags)


def draw_icon(c, x, y, s, kind, tags=()):
    if draw_asset_icon(c, x, y, s, kind, tags):
        return
    u = s / 48.0
    tc = tags

    def rect(x0, y0, x1, y1, fill, outline="", w=1):
        return c.create_rectangle(x + x0 * u, y + y0 * u, x + x1 * u, y + y1 * u, fill=fill, outline=outline,
                                  width=w if s > 24 else 1, tags=tc)

    def oval(x0, y0, x1, y1, fill, outline="", w=1):
        return c.create_oval(x + x0 * u, y + y0 * u, x + x1 * u, y + y1 * u, fill=fill, outline=outline,
                             width=w if s > 24 else 1, tags=tc)

    def poly(pts, fill, outline="", w=1):
        flat = []
        for px, py in pts:
            flat += [x + px * u, y + py * u]
        return c.create_polygon(flat, fill=fill, outline=outline, width=w if s > 24 else 1, tags=tc)

    def line(x0, y0, x1, y1, fill, w=1):
        return c.create_line(x + x0 * u, y + y0 * u, x + x1 * u, y + y1 * u, fill=fill, width=max(1, w * u) if s > 24 else 1, tags=tc)

    def txt(cx, cy, text, size, fill, bold=False, fam=None, anchor="center"):
        return c.create_text(x + cx * u, y + cy * u, text=text, fill=fill, anchor=anchor,
                             font=(fam or UI_FONT, max(5, int(round(size * u))), "bold" if bold else "normal"), tags=tc)

    def arc(x0, y0, x1, y1, start, extent, fill, w=2, style="arc"):
        return c.create_arc(x + x0 * u, y + y0 * u, x + x1 * u, y + y1 * u, start=start, extent=extent,
                            style=style, outline=fill, width=max(1, int(round(w * u))) if s > 24 else 1, tags=tc)

    if kind == "win7":
        rect(4, 8, 44, 40, "#1E5FAE", "#0C3E82", 2)
        for i, (qx, qy) in enumerate(((10, 14), (27, 14), (10, 27), (27, 27))):
            rect(qx, qy, qx + 13, qy + 11, WIN7_COLORS[i])
        rect(2, 3, 46, 7, "#3E8BE8")
    elif kind == "computer":
        rect(2, 4, 40, 31, "#2B6FD6", "#1B4F9C", 2)
        rect(5, 7, 37, 27, "#4A9BF5")
        rect(5, 7, 37, 12, "#8CC4FF")
        rect(5, 22, 37, 27, "#2F77DA")
        rect(18, 31, 24, 35, "#9AA3AB")
        rect(12, 35, 30, 38, "#C2C9D0", "#6F777E")
        rect(38, 18, 47, 42, "#DDD8CB", "#8A8578")
        rect(40, 22, 45, 24, "#8FA0B4")
        rect(40, 28, 45, 29, "#8FA0B4")
        oval(42, 36, 45, 39, "#37C837")
        rect(8, 41, 32, 45, "#B9C0C7", "#8A9098")

    elif kind == "folder":
        poly([(3, 10), (17, 10), (21, 15), (45, 15), (45, 41), (3, 41)], "#E0A100", "#A67600")
        rect(14, 5, 35, 23, "#FFFFFF", "#8A8A8A")
        line(17, 10, 31, 10, "#9BB4D4")
        line(17, 14, 31, 14, "#9BB4D4")
        rect(3, 20, 45, 41, "#FFD45E", "#C08A00")
        rect(5, 22, 43, 24, "#FFE99E")

    elif kind == "docs":
        poly([(3, 10), (17, 10), (21, 15), (45, 15), (45, 41), (3, 41)], "#E0A100", "#A67600")
        rect(12, 4, 36, 25, "#FFFFFF", "#8A8A8A")
        line(15, 9, 33, 9, "#9BB4D4")
        line(15, 13, 33, 13, "#9BB4D4")
        line(15, 17, 28, 17, "#9BB4D4")
        rect(3, 22, 45, 41, "#FFD45E", "#C08A00")

    elif kind == "pics":
        rect(5, 10, 43, 40, "#FFFFFF", "#3C6FB8", 2)
        rect(8, 13, 40, 37, "#7CC4F2")
        oval(28, 16, 36, 24, "#FFE25A", "#D9A600")
        poly([(8, 37), (20, 22), (29, 33), (34, 27), (40, 37)], "#4BA83A")

    elif kind == "recycle":
        poly([(11, 14), (37, 14), (34, 43), (14, 43)], "#C3CDD6", "#6F7A85", 2)
        poly([(31, 15), (37, 15), (34, 42), (29, 42)], "#9FACB8")
        rect(8, 10, 40, 15, "#DCE3E8", "#6F7A85")
        rect(19, 7, 29, 10, "#B8C2CB", "#6F7A85")
        txt(24, 29, "♻", 17, "#2F86D8", True, "DejaVu Sans")

    elif kind == "ie":
        oval(4, 3, 43, 42, "#EAF4FF", "#4A8FE0")
        txt(22, 23, "e", 34, "#1E73D8", True, "DejaVu Serif")
        arc(2, 14, 46, 34, 200, 300, "#FFC400", 3)

    elif kind == "notepad":
        rect(9, 4, 39, 44, "#FFFFFF", "#6C8FBF", 2)
        rect(9, 4, 39, 11, "#3C7FE0", "#2F63B0")
        rect(7, 4, 41, 7, "#7AA7E8", "#2F63B0")
        for yy in (16, 21, 26, 31, 36):
            line(14, yy, 34, yy, "#9DB8D9")
        line(14, 41, 28, 41, "#9DB8D9")

    elif kind == "calc":
        rect(8, 3, 40, 45, "#DCDCDC", "#6B6B6B", 2)
        rect(12, 7, 36, 17, "#B7D8A6", "#4F7A3C")
        txt(34, 12, "0", 7, "#1E3A12", False, MONO_FONT, "e")
        for r in range(3):
            for cc in range(3):
                rect(13 + cc * 8, 22 + r * 7, 19 + cc * 8, 27 + r * 7, "#7C8FA3", "#3F4C59")
        rect(13, 38, 27, 43, "#7C8FA3", "#3F4C59")

    elif kind == "mine":
        rect(3, 3, 45, 45, "#C0C0C0", "#7A7A7A", 2)
        rect(6, 6, 42, 42, "#D4D4D4", "")
        oval(15, 15, 35, 35, "#1A1A1A")
        for a in range(8):
            ang = a * math.pi / 4
            line(25 + 6 * math.cos(ang), 25 + 6 * math.sin(ang), 25 + 13 * math.cos(ang), 25 + 13 * math.sin(ang), "#1A1A1A", 2)
        oval(19, 19, 23, 23, "#FFFFFF")
        line(31, 12, 31, 27, "#222222", 2)
        poly([(31, 12), (40, 15), (31, 19)], "#E33B2E")

    elif kind == "paint":
        oval(4, 10, 44, 40, "#E8B36A", "#9C6B2A", 2)
        oval(10, 20, 17, 27, "#E33B2E")
        oval(17, 27, 24, 34, "#2F86D8")
        oval(27, 27, 34, 34, "#39A845")
        oval(31, 17, 38, 24, "#F5D400")
        oval(14, 15, 21, 22, "#8A4FC4")
        line(28, 29, 44, 9, "#7A4A1E", 3)
        line(41, 6, 46, 11, "#E33B2E", 4)

    elif kind == "cmd":
        rect(3, 7, 45, 41, "#000000", "#555555", 2)
        rect(6, 10, 42, 14, "#1F3F8F")
        txt(9, 25, "C:\\_", 13, "#E8E8E8", False, MONO_FONT, "w")

    elif kind == "wmp":
        oval(3, 3, 45, 45, "#F28C1E", "#B85E00", 2)
        oval(8, 8, 40, 40, "#FFB347")
        poly([(19, 14), (35, 24), (19, 34)], "#FFFFFF", "#FFFFFF")

    elif kind == "sysprops":
        rect(4, 8, 44, 40, "#2F6FD6", "#1B4F9C", 2)
        rect(7, 11, 41, 16, "#6FA9F5")
        rect(10, 20, 26, 22, "#FFFFFF")
        rect(10, 25, 22, 27, "#FFFFFF")
        oval(26, 20, 42, 36, "#FFD23C", "#B88A00")
        txt(34, 27, "?", 10, "#333333", True, "DejaVu Sans")

    elif kind == "display":
        rect(3, 6, 45, 34, "#2B6FD6", "#1B4F9C", 2)
        rect(6, 9, 42, 31, "#5CA6F7")
        rect(6, 9, 42, 14, "#A5D2FF")
        poly([(10, 31), (20, 18), (28, 27), (33, 21), (39, 31)], "#3F9A3A")
        oval(30, 12, 36, 18, "#FFE25A")
        rect(20, 34, 28, 38, "#9AA3AB")
        rect(13, 38, 35, 42, "#C2C9D0", "#6F777E")

    elif kind == "media":
        rect(4, 12, 44, 36, "#3B3F46", "#1E2126", 2)
        rect(8, 16, 25, 32, "#7CC4F2")
        oval(28, 14, 40, 26, "#222222", "#666666")
        oval(32, 18, 36, 22, "#AAAAAA")
        rect(8, 38, 40, 40, "#C2C9D0")

    elif kind == "txt":
        poly([(9, 4), (33, 4), (40, 11), (40, 44), (9, 44)], "#FFFFFF", "#6C8FBF", 2)
        poly([(33, 4), (40, 11), (33, 11)], "#C6D8EE", "#6C8FBF")
        for yy in (18, 23, 28, 33, 38):
            line(14, yy, 34, yy, "#9DB8D9")

    elif kind == "dl":
        poly([(7, 6), (34, 6), (41, 13), (41, 42), (7, 42)], "#FFFFFF", "#6C8FBF", 2)
        poly([(34, 6), (41, 13), (34, 13)], "#C6D8EE", "#6C8FBF")
        rect(13, 9, 31, 16, "#2F7BE0", "")
        line(24, 21, 24, 33, "#1A5FBF")
        poly([(19, 30), (24, 36), (29, 30)], "#1A5FBF", "#1A5FBF")

    elif kind == "solitaire":
        rect(6, 8, 28, 38, "#FFFFFF", "#556677", 2)
        txt(17, 16, "A", 9, "#D03030", True, "DejaVu Sans", "center")
        txt(17, 28, "♥", 14, "#D03030", False, "DejaVu Sans", "center")
        rect(18, 14, 42, 44, "#FFFFFF", "#556677", 2)
        txt(30, 22, "K", 9, "#111111", True, "DejaVu Sans", "center")
        txt(30, 34, "♠", 14, "#111111", False, "DejaVu Sans", "center")

    elif kind == "help":
        oval(3, 3, 45, 45, "#2F7BE0", "#154A9E", 2)
        txt(24, 23, "?", 27, "#FFFFFF", True, "DejaVu Sans")

    elif kind == "search":
        oval(5, 5, 31, 31, "#BFE0FF", "#1E5FC0", 3)
        line(28, 28, 43, 43, "#7A4A1E", 5)
        arc(10, 10, 26, 26, 100, 90, "#FFFFFF", 2)

    elif kind == "run":
        rect(4, 10, 44, 38, "#FFFFFF", "#3C6FB8", 2)
        rect(4, 10, 44, 16, "#3C7FE0", "#2F63B0")
        poly([(14, 24), (24, 24), (24, 19), (34, 27), (24, 35), (24, 30), (14, 30)], "#2FA83A", "#1C6E24")

    elif kind == "logoff":
        oval(3, 3, 45, 45, "#E8A31E", "#9C6400", 2)
        poly([(13, 22), (24, 22), (24, 15), (36, 24), (24, 33), (24, 26), (13, 26)], "#FFFFFF", "#FFFFFF")

    elif kind == "shutdown":
        oval(3, 3, 45, 45, "#E33B2E", "#9C1A10", 2)
        arc(11, 10, 37, 36, -60, 300, "#FFFFFF", 4)
        line(24, 8, 24, 24, "#FFFFFF", 4)

    elif kind == "restart":
        oval(3, 3, 45, 45, "#3FA83A", "#1C6E24", 2)
        arc(10, 10, 38, 38, 30, 300, "#FFFFFF", 4)
        poly([(34, 10), (42, 20), (31, 20)], "#FFFFFF", "#FFFFFF")

    elif kind == "standby":
        oval(3, 3, 45, 45, "#E8A31E", "#9C6400", 2)
        arc(11, 11, 37, 37, 60, 250, "#FFFFFF", 4)

    elif kind == "volume":
        poly([(5, 18), (14, 18), (24, 9), (24, 39), (14, 30), (5, 30)], "#C8D4DE", "#3F4F5F")
        arc(20, 12, 40, 36, -55, 110, "#3F4F5F", 2)
        arc(24, 8, 46, 40, -50, 100, "#3F4F5F", 2)

    elif kind == "hd":
        rect(4, 12, 44, 38, "#C8CCD2", "#6F777E", 2)
        rect(4, 12, 44, 22, "#E4E7EB", "#6F777E")
        rect(10, 26, 30, 29, "#7C8FA3")
        oval(34, 29, 40, 35, "#37C837")
        rect(8, 16, 20, 19, "#A8B2BE")

    elif kind == "cd":
        oval(3, 6, 45, 44, "#D8DCE2", "#6F777E", 2)
        oval(13, 16, 35, 36, "#F4F6F8", "#8A929C")
        oval(21, 23, 27, 29, "#9AA3AD")
        arc(5, 8, 43, 42, 30, 80, "#E86AB0", 3)
        arc(5, 8, 43, 42, 150, 70, "#5CA6F7", 3)

    elif kind == "floppy":
        rect(6, 6, 42, 42, "#3F6FB5", "#23477F", 2)
        rect(16, 6, 32, 20, "#D8DCE2", "#23477F")
        rect(21, 9, 28, 18, "#7C8FA3")
        rect(10, 28, 38, 42, "#FFFFFF", "#23477F")
        line(14, 32, 34, 32, "#9DB8D9")
        line(14, 36, 34, 36, "#9DB8D9")

    elif kind == "msg":
        poly([(5, 8), (43, 8), (43, 32), (22, 32), (12, 42), (12, 32), (5, 32)], "#FFFFFF", "#3C6FB8", 2)
        line(12, 16, 36, 16, "#6F8FB8")
        line(12, 22, 36, 22, "#6F8FB8")

    elif kind == "net":
        oval(3, 12, 30, 39, "#2F86D8", "#154A9E")
        arc(8, 12, 24, 39, 0, 360, "#BFE0FF", 1)
        arc(3, 19, 30, 30, 0, 360, "#BFE0FF", 1)
        rect(22, 22, 46, 42, "#E4E7EB", "#6F777E")
        rect(26, 26, 42, 34, "#5CA6F7")

    elif kind == "searchfile":
        rect(8, 4, 40, 44, "#FFFFFF", "#6C8FBF", 2)
        line(14, 12, 34, 12, "#9DB8D9")
        line(14, 18, 34, 18, "#9DB8D9")
        line(14, 24, 26, 24, "#9DB8D9")

    elif kind == "clock":
        oval(4, 4, 44, 44, "#FFFFFF", "#3C6FB8", 3)
        line(24, 24, 24, 12, "#333333", 3)
        line(24, 24, 34, 28, "#333333", 3)

    elif kind == "gear":
        oval(10, 10, 38, 38, "#C8CCD2", "#4F5F6F", 2)
        oval(18, 18, 30, 30, "#ECE9D8", "#4F5F6F", 2)
        for a in range(8):
            ang = a * math.pi / 4
            line(24 + 12 * math.cos(ang), 24 + 12 * math.sin(ang), 24 + 17 * math.cos(ang), 24 + 17 * math.sin(ang), "#4F5F6F", 3)

    else:
        rect(6, 6, 42, 42, "#ECE9D8", "#888888", 2)


# ---------------------------------------------------------------- small widgets
WIN7_COLORS = ("#F25022", "#7FBA00", "#00A4EF", "#FFB900")


def draw_win7_logo(c, cx, cy, s, tags=(), glow=False):
    gap = max(2, s * 0.06)
    pw = (s - gap) / 2.0
    xs = (cx - s / 2.0, cx + gap / 2.0)
    ys = (cy - s / 2.0, cy + gap / 2.0)
    if glow:
        for k in range(3):
            d = s * 0.55 + k * s * 0.10
            c.create_oval(cx - d, cy - d * 0.7, cx + d, cy + d * 0.7, outline="", fill="#123A6B", stipple="gray25", tags=tags)
    for i, (x, y) in enumerate(((xs[0], ys[0]), (xs[1], ys[0]), (xs[0], ys[1]), (xs[1], ys[1]))):
        c.create_rectangle(x, y, x + pw, y + pw, fill=WIN7_COLORS[i], outline="", tags=tags)
    c.create_rectangle(cx - s / 2.0, cy - s / 2.0, cx + s / 2.0, cy + s / 2.0, outline="#FFFFFF", width=max(1, int(s * 0.045)), tags=tags)


class XPButton(tk.Canvas):
    def __init__(self, parent, text="", command=None, width=None, height=23, bg="#ECE9D8",
                 default=False, disabled=False, font=None, pad=16, fg="#000000"):
        self.text = text
        self.command = command
        self.default = default
        self.disabled = disabled
        self._bg = bg
        self.fg = fg
        self._state = "normal"
        f = font or F(9)
        if width is None:
            width = max(66, _font_obj(f).measure(text) + pad * 2)
        self.cw = int(width)
        self.ch = int(height)
        super().__init__(parent, width=self.cw, height=self.ch, bg=bg, highlightthickness=0, bd=0)
        self._font = f
        self._redraw()
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<Button-1>", self._on_press)
        self.bind("<ButtonRelease-1>", self._on_release)

    def _redraw(self):
        c = self
        c.delete("all")
        W, H = self.cw, self.ch
        st = self._state
        if self.disabled:
            border = "#B5B3AA"
            stops = [(0.0, "#F6F4EF"), (1.0, "#ECE9DE")]
            tcol = "#9C9A94"
        elif st == "pressed":
            border = "#003C74"
            stops = BTN_PRESS
            tcol = "#000000"
        elif st == "hover" or self.default:
            border = "#003C74"
            stops = BTN_HOVER
            tcol = "#000000"
        else:
            border = "#7C9DBF"
            stops = BTN_STOPS
            tcol = "#000000"
        grad_round(c, 0, 0, W - 1, H - 1, 3, stops, tags=("bg",))
        c.create_polygon(rr_points(0.5, 0.5, W - 0.5, H - 0.5, 3), fill="", outline=border, width=1, tags=("bg",))
        if self.default and not self.disabled:
            c.create_polygon(rr_points(2.0, 2.0, W - 2.0, H - 2.0, 2), fill="", outline="#6E9CC4", width=1, tags=("bg",))
        if not self.disabled:
            tcol = self.fg
        c.create_text(W // 2, H // 2, text=self.text, fill=tcol, font=self._font)

    def set_disabled(self, v):
        self.disabled = v
        self._redraw()

    def _on_enter(self, e):
        if self.disabled:
            return
        self._state = "hover"
        self._redraw()

    def _on_leave(self, e):
        self._state = "normal"
        self._redraw()

    def _on_press(self, e):
        if self.disabled:
            return
        self._state = "pressed"
        self._redraw()

    def _on_release(self, e):
        if self.disabled:
            return
        was = self._state
        self._state = "hover"
        self._redraw()
        if was == "pressed" and 0 <= e.x < self.cw and 0 <= e.y < self.ch and self.command:
            self.command()


class XPMenu:
    ITEM_H = 23
    SEP_H = 7

    def __init__(self, app, items, x, y, owner=None):
        self.app = app
        self.owner = owner
        self.sub = None
        self.items = [it for it in items if it is not None]
        self.rows = []
        maxw = 120
        f = F(9)
        fs = F(8)
        for it in self.items:
            if it.get("sep"):
                continue
            w = _font_obj(f).measure(it.get("label", "")) + 46
            if it.get("sub"):
                w += 20
            if it.get("shortcut"):
                w += _font_obj(fs).measure(it["shortcut"]) + 24
            maxw = max(maxw, w)
        self.w = min(int(maxw), 360)
        h = 4
        for it in self.items:
            h += self.SEP_H if it.get("sep") else self.ITEM_H
        self.h = h + 4
        self.holder = tk.Frame(app.root, bg="#8E8E8E")
        self.holder._xpmenu = True
        self.c = tk.Canvas(self.holder, width=self.w, height=self.h, bg="#FFFFFF", highlightthickness=0, bd=0)
        self.c.pack(padx=1, pady=1)
        # position with screen clamping
        px, py = x, y
        if px + self.w + 2 > app.W:
            px = max(0, app.W - self.w - 2)
        if py + self.h + 2 > app.H:
            py = max(0, app.H - self.h - 2)
        self.x, self.y = px, py
        self.holder.place(x=px, y=py)
        self.holder.lift()
        self.hover = None
        self._after = None
        self._draw()
        self.c.bind("<Motion>", self._on_motion)
        self.c.bind("<Button-1>", self._on_click)
        self.c.bind("<ButtonRelease-1>", self._on_release)
        self.c.bind("<Leave>", self._on_leave)
        app.menus.append(self)

    def _draw(self):
        c = self.c
        c.delete("all")
        y = 2
        self.rows = []
        f = F(9)
        fs = F(8)
        for it in self.items:
            if it.get("sep"):
                c.create_line(26, y + 3, self.w - 8, y + 3, fill="#D6D3CE")
                self.rows.append((y, y + self.SEP_H, None))
                y += self.SEP_H
                continue
            y0, y1 = y, y + self.ITEM_H
            self.rows.append((y0, y1, it))
            y = y1
        for y0, y1, it in self.rows:
            if it is None:
                continue
            mid = (y0 + y1) // 2
            hov = self.hover is it and it.get("enabled", True)
            if hov:
                c.create_rectangle(2, y0, self.w - 2, y1, fill=MENU_HL, outline="")
            en = it.get("enabled", True)
            tcol = "#FFFFFF" if hov else ("#A0A0A0" if not en else "#000000")
            scol = "#E2EBFF" if hov else "#7A7A7A"
            if it.get("icon"):
                draw_icon(c, 6, y0 + 3, 17, it["icon"])
            elif it.get("checked"):
                c.create_line(8, mid, 12, mid + 4, 18, mid - 4, fill="#000000" if not hov else "#FFFFFF", width=2)
            c.create_text(28, mid, text=it.get("label", ""), anchor="w", fill=tcol, font=f)
            if it.get("shortcut"):
                c.create_text(self.w - 10 - (14 if it.get("sub") else 0), mid, text=it["shortcut"], anchor="e", fill=scol, font=fs)
            if it.get("sub"):
                ax = self.w - 15
                c.create_polygon(ax, mid - 4, ax + 7, mid, ax, mid + 4, fill=tcol, outline="")

    def _row_at(self, y):
        for y0, y1, it in self.rows:
            if y0 <= y < y1:
                return it
        return None

    def _on_motion(self, e):
        it = self._row_at(e.y)
        if it is not self.hover:
            self.hover = it
            self._draw()
            if self._after:
                try:
                    self.app.root.after_cancel(self._after)
                except Exception:
                    pass
                self._after = None
            if it and it.get("sub") and it.get("enabled", True):
                self._after = self.app.root.after(140, lambda: self._open_sub(it))

    def _on_leave(self, e):
        x, y = self.app.root.winfo_pointerxy()
        if self.sub and self.sub.contains_point(x, y):
            return

    def contains_point(self, rx, ry):
        return self.x <= rx <= self.x + self.w + 2 and self.y <= ry <= self.y + self.h + 2

    def _open_sub(self, it):
        if self.sub:
            return
        # right side of this menu
        items = it["sub"]() if callable(it["sub"]) else it["sub"]
        sub = XPMenu(self.app, items, self.x + self.w + 2, self.y + self._row_top(it), owner=self)
        if sub.x < self.x + self.w:
            sub.x = max(0, self.x - sub.w - 2)
            sub.holder.place(x=sub.x, y=sub.y)
        self.sub = sub

    def _row_top(self, it):
        for y0, y1, row in self.rows:
            if row is it:
                return y0 - 2
        return 0

    def close_sub(self):
        if self.sub:
            self.sub.close()
            self.sub = None

    def _on_click(self, e):
        it = self._row_at(e.y)
        if it is None or not it.get("enabled", True):
            return
        if it.get("sub"):
            if not self.sub:
                self._open_sub(it)
            return
        cmd = it.get("cmd")
        self.app.close_all_menus()
        if cmd:
            try:
                self.app.root.after(10, cmd)
            except Exception:
                pass

    def _on_release(self, e):
        pass

    def close(self):
        self.close_sub()
        try:
            self.holder.destroy()
        except Exception:
            pass
        if self in self.app.menus:
            self.app.menus.remove(self)
        if self.owner is not None and hasattr(self.owner, "_close"):
            try:
                self.owner._close()
            except Exception:
                pass


class MenuBar(tk.Frame):
    def __init__(self, parent, win, menus):
        super().__init__(parent, bg="#ECE9D8", height=22)
        self.win = win
        self.app = win.app
        self.menus = menus
        self.active_idx = None
        self._menu = None
        self.btns = []
        for i, (label, items) in enumerate(menus):
            lb = tk.Label(self, text=label, bg="#ECE9D8", fg="#000000", font=F(9), padx=7, pady=2)
            lb.pack(side="left")
            lb.bind("<Button-1>", lambda e, i=i: self._on_click(i))
            lb.bind("<Enter>", lambda e, i=i: self._hover(i))
            self.btns.append(lb)
        kids = [k for k in self.master.pack_slaves() if k is not self]
        if kids:
            self.pack(side="top", fill="x", before=kids[0])
        else:
            self.pack(side="top", fill="x")

    def _hover(self, i):
        if self.active_idx is not None and self.active_idx != i:
            self._open(i)

    def _on_click(self, i):
        self._open(i)
        # 阻止事件继续冒泡到 root 的全局点击处理（否则刚打开的菜单会被立刻关闭）
        return "break"

    def _open(self, i):
        cur = self._menu
        if self.active_idx == i and cur is not None:
            self._menu = None
            cur.close()
            self._close()
            return
        self.app.hide_popup()
        if cur is not None:
            self._menu = None
            cur.close()
        else:
            self.app.close_all_menus()
        self._close()
        self.active_idx = i
        lb = self.btns[i]
        for j, b in enumerate(self.btns):
            b.configure(bg=MENU_HL if j == i else "#ECE9D8", fg="#FFFFFF" if j == i else "#000000")
        label, items = self.menus[i]
        if callable(items):
            items = items()
        x = self.winfo_rootx() + lb.winfo_x() - self.app.root.winfo_rootx()
        y = self.winfo_rooty() + lb.winfo_height() - self.app.root.winfo_rooty()
        m = XPMenu(self.app, items, x, y, owner=self)
        self._menu = m
        self.app.menu_owner_cb = self._close

    def _close(self):
        for b in self.btns:
            b.configure(bg="#ECE9D8", fg="#000000")
        self.active_idx = None
        self._menu = None

    def _close_if_owner(self):
        if self.active_idx is not None and not getattr(self, "_menu", None):
            self._close()

# ---------------------------------------------------------------- window
CURSORS = {"e": "sb_h_double_arrow", "w": "sb_h_double_arrow", "s": "sb_v_double_arrow",
           "n": "sb_v_double_arrow", "se": "size_nw_se", "nw": "size_nw_se",
           "sw": "size_ne_sw", "ne": "size_ne_sw"}


class XPWindow:
    TH = 30

    def __init__(self, app, mgr, app_id, title, w, h, icon="txt", resizable=True, x=None, y=None):
        self.app = app
        self.mgr = mgr
        self.app_id = app_id
        self.title = title
        self.w = int(w)
        self.h = int(h)
        self.icon = icon
        self.resizable = resizable
        self.state = "normal"
        self.active = False
        self.alive = True
        self.on_close = None
        self._hover_btn = None
        self._drag = None
        self._resize = None
        self._afters = set()
        self.min_w = 180
        self.min_h = 110
        if x is None or y is None:
            x, y = mgr.next_pos(self.w, self.h)
        x = max(0, min(int(x), app.W - 80))
        y = max(0, min(int(y), app.H - TASKBAR_H - 40))
        self.geo = [x, y, self.w, self.h]
        self.normal_geo = [x, y, self.w, self.h]
        self._pre_min = "normal"
        self.canvas = tk.Canvas(app.root, width=self.w, height=self.h, bg="#ECE9D8",
                                highlightthickness=0, bd=0)
        self.canvas._win = self
        self.content = tk.Frame(self.canvas, bg="#ECE9D8", bd=0, highlightthickness=0)
        self.content._win = self
        self._citem = self.canvas.create_window(3, self.TH, window=self.content, anchor="nw",
                                                width=self.w - 6, height=self.h - self.TH - 3,
                                                tags=("contentwin",))
        self._bind_events()
        self._draw_frame()
        self.canvas.place(x=x, y=y)

    # ---- drawing
    def _btn_boxes(self):
        bx = self.w - 5 - 21
        boxes = {"close": (bx, 4, bx + 21, 25)}
        if self.resizable:
            boxes["max"] = (bx - 25, 4, bx - 4, 25)
            boxes["min"] = (bx - 50, 4, bx - 29, 25)
        return boxes

    def _draw_frame_win7(self):
        c = self.canvas
        W, H = self.w, self.h
        TH = self.TH
        act = self.active
        edge = [(0.0, "#C6E0FB"), (0.35, "#9CC0E8"), (1.0, "#6F97C4")] if act else \
               [(0.0, "#E6EDF5"), (0.35, "#C8D4E2"), (1.0, "#A7B5C6")]
        for y in range(H):
            col = grad_color(edge, y / float(max(1, H - 1)))
            c.create_line(0, y, W, y, fill=col, tags=("frame",))
        for x in range(0, 4):
            c.create_line(x, 0, x, H, fill=grad_color(edge, x / 4.0), tags=("frame",))
            c.create_line(W - 1 - x, 0, W - 1 - x, H, fill=grad_color(edge, x / 4.0), tags=("frame",))
        tstops = [(0.0, "#F2F8FE"), (0.45, "#D4E5F8"), (1.0, "#B4CFEA")] if act else \
                 [(0.0, "#FBFDFF"), (0.45, "#E8EFF7"), (1.0, "#D3DEEA")]
        c.create_rectangle(4, 4, W - 4, TH, fill="#D4E5F8", outline="", tags=("frame",))
        for y in range(3, TH):
            col = grad_color(tstops, (y - 3) / float(max(1, TH - 4)))
            c.create_line(3, y, W - 3, y, fill=col, tags=("frame",))
        c.create_line(3, TH, W - 3, TH, fill="#7EA1C7", tags=("frame",))
        c.create_line(4, 4, W - 4, 4, fill="#FFFFFF", tags=("frame",))
        c.create_rectangle(4, TH + 1, W - 4, H - 4, fill="#F0F0F0", outline="", tags=("frame",))
        c.tag_lower("frame")
        draw_icon(c, 8, 6, 17, self.icon, tags=("frame",))
        tfont = F(9)
        maxw = W - 30 - (82 if self.resizable else 34)
        ttxt = truncate(self.title, tfont, max(20, maxw))
        c.create_text(30, 16, text=ttxt, anchor="w", fill="#14385F" if act else "#62758B", font=tfont, tags=("frame",))
        self._draw_title_buttons_win7()

    def _draw_title_buttons_win7(self):
        c = self.canvas
        boxes = self._btn_boxes()
        for kind in ("close", "max", "min"):
            if kind not in boxes:
                continue
            x0, y0, x1, y1 = boxes[kind]
            hov = self._hover_btn == kind
            if kind == "close":
                stops = [(0.0, "#F7B5AA"), (0.35, "#E85543"), (0.85, "#C9271B"), (1.0, "#A91B12")] if hov else \
                        [(0.0, "#E9A99F"), (0.35, "#D25243"), (0.85, "#AE2A1E"), (1.0, "#8D1B12")]
                outline = "#7A1A12"
            else:
                stops = [(0.0, "#F4FAFF"), (0.4, "#CFE2F7"), (0.85, "#9CBEE3"), (1.0, "#7EA5D0")] if hov else \
                        [(0.0, "#E6F0FB"), (0.4, "#BBD4EE"), (0.85, "#8BAFD7"), (1.0, "#7499C2")]
                outline = "#567AA3"
            grad_round(c, x0, y0, x1, y1, 3, stops, tags=("frame",), outline=outline)
            gl = "#FFFFFF" if kind != "close" else "#FFFFFF"
            if kind == "close":
                for ax, ay, bx, by in ((6, 6, 15, 15), (15, 6, 6, 15)):
                    c.create_line(x0 + ax, y0 + ay, x0 + bx, y0 + by, fill=gl, width=2, tags=("frame",))
            elif kind == "min":
                c.create_rectangle(x0 + 5, y0 + 13, x0 + 15, y0 + 15, fill="#173A60", outline="", tags=("frame",))
            elif kind == "max":
                if self.state == "max":
                    c.create_rectangle(x0 + 4, y0 + 7, x0 + 14, y0 + 16, outline="#173A60", width=2, tags=("frame",))
                    c.create_rectangle(x0 + 8, y0 + 4, x0 + 17, y0 + 13, outline="#173A60", width=2, tags=("frame",))
                else:
                    c.create_rectangle(x0 + 4, y0 + 4, x0 + 16, y0 + 16, outline="#173A60", width=2, tags=("frame",))
                    c.create_line(x0 + 5, y0 + 4, x0 + 15, y0 + 4, fill="#173A60", width=2, tags=("frame",))

    def _draw_frame(self):
        if self.app.win7:
            self._draw_frame_win7()
            return
        c = self.canvas
        W, H = self.w, self.h
        TH = self.TH
        act = self.active
        border = "#0050EE" if act else "#7BA2E7"
        stops = TITLE_ACT if act else TITLE_INACT
        rt = 7
        n = TH - 1
        for y in range(n):
            if y < rt:
                dx = rt - math.sqrt(max(0.0, rt * rt - (rt - y - 0.5) ** 2))
            else:
                dx = 0.0
            col = grad_color(stops, y / float(n - 1))
            c.create_line(dx, y, W - dx, y, fill=col, width=1, tags=("frame",))
        # body + borders
        c.create_rectangle(3, TH, W - 3, H - 3, fill="#ECE9D8", outline="", tags=("frame",))
        c.create_rectangle(0, TH - 1, W, TH, fill=border, outline="", tags=("frame",))
        c.create_rectangle(0, TH, 3, H - 2, fill=border, outline="", tags=("frame",))
        c.create_rectangle(W - 3, TH, W, H - 2, fill=border, outline="", tags=("frame",))
        c.create_rectangle(0, H - 3, W, H, fill=border, outline="", tags=("frame",))
        c.tag_lower("frame")
        # icon + title
        draw_icon(c, 7, 6, 17, self.icon, tags=("frame",))
        tfont = F(9, True)
        maxw = W - 28 - (82 if self.resizable else 34)
        ttxt = truncate(self.title, tfont, max(20, maxw))
        c.create_text(29, 15, text=ttxt, anchor="w", fill="#FFFFFF" if act else "#F2F7FF",
                      font=tfont, tags=("frame",))
        self._draw_title_buttons()

    def _draw_title_buttons(self):
        c = self.canvas
        boxes = self._btn_boxes()
        for kind in ("close", "max", "min"):
            if kind not in boxes:
                continue
            x0, y0, x1, y1 = boxes[kind]
            hov = self._hover_btn == kind
            if kind == "close":
                stops = [(0.0, "#FFC2B0"), (0.3, "#F47A5E"), (0.85, "#D74627"), (1.0, "#BF3414")] if hov else \
                        [(0.0, "#F4A48E"), (0.3, "#E65A40"), (0.85, "#CE3A1C"), (1.0, "#B22A10")]
                outline = "#6E1608"
            else:
                stops = [(0.0, "#B4D4FF"), (0.35, "#6BA6FA"), (0.85, "#2C6CE3"), (1.0, "#1F58CC")] if hov else \
                        [(0.0, "#8ABAFC"), (0.35, "#4A8CF3"), (0.85, "#205FD8"), (1.0, "#1A4EC2")]
                outline = "#10388F"
            grad_round(c, x0, y0, x1, y1, 3, stops, tags=("frame",), outline=outline)
            if kind == "close":
                for ax, ay, bx, by in ((6, 6, 15, 15), (15, 6, 6, 15)):
                    c.create_line(x0 + ax, y0 + ay, x0 + bx, y0 + by, fill="#7A1A0A", width=3, tags=("frame",))
                    c.create_line(x0 + ax, y0 + ay, x0 + bx, y0 + by, fill="#FFFFFF", width=2, tags=("frame",))
            elif kind == "min":
                c.create_rectangle(x0 + 5, y0 + 13, x0 + 15, y0 + 15, fill="#FFFFFF", outline="", tags=("frame",))
            elif kind == "max":
                if self.state == "max":
                    c.create_rectangle(x0 + 4, y0 + 7, x0 + 14, y0 + 16, outline="#FFFFFF", width=2, tags=("frame",))
                    c.create_rectangle(x0 + 8, y0 + 4, x0 + 17, y0 + 13, outline="#FFFFFF", width=2, tags=("frame",))
                else:
                    c.create_rectangle(x0 + 4, y0 + 4, x0 + 16, y0 + 16, outline="#FFFFFF", width=2, tags=("frame",))
                    c.create_line(x0 + 5, y0 + 4, x0 + 15, y0 + 4, fill="#FFFFFF", width=2, tags=("frame",))

    # ---- events
    def _bind_events(self):
        c = self.canvas
        c.bind("<Button-1>", self._on_press)
        c.bind("<B1-Motion>", self._on_motion)
        c.bind("<ButtonRelease-1>", self._on_release)
        c.bind("<Double-Button-1>", self._on_double)
        c.bind("<Motion>", self._on_hover)
        c.bind("<Leave>", self._on_leave)

    def _hit_edge(self, x, y):
        if not self.resizable or self.state != "normal":
            return None
        W, H = self.w, self.h
        left = x <= 4
        right = x >= W - 4
        top = y <= 3
        bot = y >= H - 4
        if bot and right:
            return "se"
        if bot and left:
            return "sw"
        if top and right:
            return "ne"
        if top and left:
            return "nw"
        if right:
            return "e"
        if left:
            return "w"
        if bot:
            return "s"
        if top:
            return "n"
        return None

    def _on_hover(self, e):
        k = None
        if e.y < self.TH - 1:
            for kind, (x0, y0, x1, y1) in self._btn_boxes().items():
                if x0 <= e.x <= x1 and y0 <= e.y <= y1:
                    k = kind
                    break
        if k != self._hover_btn:
            self._hover_btn = k
            self._draw_frame()
        if not self._drag and not self._resize:
            edge = self._hit_edge(e.x, e.y)
            cur = CURSORS.get(edge, "")
            if str(self.canvas["cursor"]) != cur:
                self.canvas.config(cursor=cur)

    def _on_leave(self, e):
        if self._hover_btn is not None:
            self._hover_btn = None
            self._draw_frame()

    def _on_press(self, e):
        x, y = e.x, e.y
        if y < self.TH - 1:
            for kind, (x0, y0, x1, y1) in self._btn_boxes().items():
                if x0 <= x <= x1 and y0 <= y <= y1:
                    if kind == "close":
                        self.close()
                    elif kind == "min":
                        self.minimize()
                    elif kind == "max":
                        self.toggle_max()
                    return
            if self.state == "normal":
                self._drag = (e.x_root - self.geo[0], e.y_root - self.geo[1])
            return
        edge = self._hit_edge(x, y)
        if edge:
            self._resize = [edge, e.x_root, e.y_root, list(self.geo)]

    def _on_motion(self, e):
        if self._drag is not None and self.state == "normal":
            nx = e.x_root - self._drag[0]
            ny = e.y_root - self._drag[1]
            nx = max(-self.w + 90, min(nx, self.app.W - 90))
            ny = max(0, min(ny, self.app.H - TASKBAR_H - 16))
            self.geo[0], self.geo[1] = nx, ny
            self.normal_geo[0], self.normal_geo[1] = nx, ny
            self.canvas.place_configure(x=nx, y=ny)
        elif self._resize:
            edge, sx, sy, g0 = self._resize
            dx = e.x_root - sx
            dy = e.y_root - sy
            x, y, w, h = g0
            if "e" in edge:
                w = max(self.min_w, w + dx)
            if "s" in edge:
                h = max(self.min_h, h + dy)
            if "w" in edge:
                nw = max(self.min_w, w - dx)
                x = x + (w - nw)
                w = nw
            if "n" in edge:
                nh = max(self.min_h, h - dy)
                y = y + (h - nh)
                h = nh
            if x < -w + 90:
                x = -w + 90
            if y < 0:
                y = 0
            self._set_geo(x, y, w, h)

    def _on_release(self, e):
        self._drag = None
        self._resize = None

    def _on_double(self, e):
        if e.y < self.TH - 1 and self.resizable:
            hit_btn = self._hover_btn is not None
            if not hit_btn:
                self.toggle_max()

    # ---- geometry / state
    def _set_geo(self, x, y, w, h):
        w = max(self.min_w, int(w))
        h = max(self.min_h, int(h))
        self.w, self.h = w, h
        self.geo = [int(x), int(y), w, h]
        if self.state == "normal":
            self.normal_geo = [int(x), int(y), w, h]
        self.canvas.config(width=w, height=h)
        self.canvas.place(x=int(x), y=int(y), width=w, height=h)
        self.canvas.itemconfigure(self._citem, width=w - 6, height=h - self.TH - 3)
        self._hover_btn = None
        self._draw_frame()

    def _apply_max(self):
        self._set_geo(0, 0, self.app.W, self.app.H - TASKBAR_H)

    def on_app_resize(self):
        if not self.alive:
            return
        if self.state == "max":
            self._apply_max()
            return
        if self.state == "min":
            return
        x, y, w, h = self.geo
        nx = max(-w + 90, min(x, self.app.W - 90))
        ny = max(0, min(y, self.app.H - TASKBAR_H - 40))
        if nx != x or ny != y:
            self.geo[0], self.geo[1] = nx, ny
            self.normal_geo[0], self.normal_geo[1] = nx, ny
            self.canvas.place_configure(x=nx, y=ny)

    def toggle_max(self):
        if not self.resizable:
            return
        if self.state == "normal":
            self.normal_geo = list(self.geo)
            self.state = "max"
            self._apply_max()
        elif self.state == "max":
            self.state = "normal"
            x, y, w, h = self.normal_geo
            self._set_geo(x, y, w, h)
        self.mgr.on_state_change(self)

    def minimize(self):
        if self.state == "min":
            return
        self._pre_min = self.state
        self.state = "min"
        self.canvas.place_forget()
        self.mgr.on_state_change(self)

    def restore(self):
        if self.state != "min":
            return
        prev = self._pre_min
        self.state = prev
        if prev == "max":
            self._apply_max()
        else:
            x, y, w, h = self.normal_geo
            self._set_geo(x, y, w, h)
        self.mgr.on_state_change(self)

    def set_title(self, title):
        self.title = title
        if self.state != "min":
            self._draw_frame()
        self.app.taskbar.sync()

    def after(self, ms, fn):
        if not self.alive:
            return None
        holder = {}

        def run():
            self._afters.discard(holder.get("id"))
            if self.alive:
                fn()

        aid = self.app.root.after(ms, run)
        holder["id"] = aid
        self._afters.add(aid)
        return aid

    def close(self):
        if not self.alive:
            return True
        bc = getattr(self, "before_close", None)
        if bc is not None:
            try:
                if not bc():
                    return False
            except Exception:
                pass
        self.alive = False
        for aid in list(self._afters):
            try:
                self.app.root.after_cancel(aid)
            except Exception:
                pass
        self._afters.clear()
        if self.on_close:
            try:
                self.on_close()
            except Exception:
                pass
        self.canvas.destroy()
        self.mgr.remove(self)
        return True


class WinManager:
    def __init__(self, app):
        self.app = app
        self.wins = []

    def next_pos(self, w, h):
        n = len(self.wins)
        W, H = self.app.W, self.app.H
        x = 60 + (n * 28) % max(40, min(240, W - w - 80 if W - w - 80 > 40 else 40))
        y = 26 + (n * 28) % max(30, min(150, H - TASKBAR_H - h - 40 if H - TASKBAR_H - h - 40 > 30 else 30))
        return x, y

    def create(self, app_id, title, w, h, icon="txt", resizable=True, x=None, y=None, on_close=None):
        win = XPWindow(self.app, self, app_id, title, w, h, icon=icon, resizable=resizable, x=x, y=y)
        win.on_close = on_close
        self.wins.append(win)
        self.activate(win)
        return win

    def active_win(self):
        for w in reversed(self.wins):
            if w.active and w.alive:
                return w
        return None

    def activate(self, win):
        if not win.alive or win not in self.wins:
            return
        if win.state == "min":
            win.restore()
        old = self.active_win()
        if old is not win:
            if old is not None:
                old.active = False
                old._draw_frame()
            win.active = True
            win._draw_frame()
        self.wins.remove(win)
        self.wins.append(win)
        top_widget(win.canvas)
        self.app.raise_chrome()
        self.app.taskbar.sync()
        try:
            self.app.root.after_idle(lambda w=win: self._reassert_top(w))
            self.app.root.after(60, lambda w=win: self._reassert_top(w))
        except Exception:
            pass

    def _reassert_top(self, win):
        try:
            if win.alive and self.active_win() is win:
                top_widget(win.canvas)
                self.app.raise_chrome()
        except Exception:
            pass

    def remove(self, win):
        if win in self.wins:
            self.wins.remove(win)
        if self.app._sd_saved and win in self.app._sd_saved:
            self.app._sd_saved.remove(win)
        for w in reversed(self.wins):
            if w.state != "min" and w.alive:
                self.activate(w)
                break
        self.app.taskbar.sync()

    def on_state_change(self, win):
        self.app.taskbar.sync()

    def close_all(self):
        for w in list(self.wins):
            if w.alive and not w.close():
                return False
        return True


# ---------------------------------------------------------------- taskbar
class Taskbar:
    def __init__(self, app):
        self.app = app
        self.c = tk.Canvas(app.root, height=TASKBAR_H, highlightthickness=0, bd=0, bg="#245EDC")
        self.c.place(x=0, y=app.H - TASKBAR_H, width=app.W, height=TASKBAR_H)
        self.btn_rects = []
        self.start_hover = False
        self._clock_txt = ""
        self.clock_id = None
        self._tick_id = None
        self.c.bind("<Button-1>", self._click)
        self.c.bind("<Button-3>", self._right)
        self.c.bind("<Motion>", self._motion)
        self.c.bind("<Leave>", self._leave)
        self.draw_static()
        self.sync()
        self._tick()

    def _draw_static_win7(self):
        c = self.c
        W, H = self.app.W, TASKBAR_H
        bg = [(0.0, "#3E8BDB"), (0.10, "#1E5FAE"), (0.32, "#164A8A"), (0.70, "#123A6E"), (1.0, "#0C294F")]
        for y in range(H):
            c.create_line(0, y, W, y, fill=grad_color(bg, y / float(H - 1)), tags=("stat",))
        c.create_line(0, 0, W, 0, fill="#BFE1FF", tags=("stat",))
        c.create_line(0, 1, W, 1, fill="#5FA5E8", tags=("stat",))
        c.create_line(0, H - 1, W, H - 1, fill="#071C36", tags=("stat",))
        for yy in range(2, 11):
            c.create_line(0, yy, W, yy, fill="#FFFFFF", stipple="gray12", tags=("stat",))
        cx, cy, r = 23, H // 2, 13
        orb = asset_photo(c, "win7/start_hover.png" if self.start_hover else "win7/start.png", 34, 34)
        if orb is not None:
            c.create_image(cx, cy, image=orb, tags=("stat", "start"))
        else:
            if self.start_hover:
                c.create_oval(cx - r - 3, cy - r - 3, cx + r + 3, cy + r + 3, fill="#55A7F2", outline="#CFE8FF", tags=("stat", "start"))
            else:
                c.create_oval(cx - r - 2, cy - r - 2, cx + r + 2, cy + r + 2, fill="#0B2E5C", outline="#6FB4F5", tags=("stat", "start"))
            for k, col in enumerate(("#D7ECFF", "#8CC6FF", "#3A8BE0", "#1D5DAE")):
                rr = r - k * 2.6
                c.create_oval(cx - rr, cy - rr, cx + rr, cy + rr, fill=col, outline="", tags=("stat", "start"))
            draw_win7_logo(c, cx, cy, 12, tags=("stat", "start"))
        c.create_line(47, 3, 47, H - 3, fill="#5A9BDD", tags=("stat",))
        c.create_line(48, 3, 48, H - 3, fill="#0B2C54", tags=("stat",))
        tx = W - 112
        c.create_polygon(tx + 8, 12, tx + 14, 17, tx + 2, 17, fill="#D6EAFF", outline="", tags=("stat",))
        c.create_oval(tx + 24, 11, tx + 30, 17, fill="#7FC4FF", outline="#E4F3FF", tags=("stat",))
        c.create_arc(tx + 20, 7, tx + 34, 21, start=200, extent=140, style="arc", outline="#BFE3FF", width=1, tags=("stat",))
        draw_icon(c, tx + 38, 5, 20, "volume", tags=("stat",))
        self.clock_id = c.create_text(W - 9, 15, text="", anchor="e", fill="#FFFFFF", font=F(9), tags=("stat", "clock"))
        c.tag_raise("clock")

    def draw_static(self):
        c = self.c
        c.delete("stat")
        if self.app.win7:
            self._draw_static_win7()
            return
        W, H = self.app.W, TASKBAR_H
        bg = [(0.0, "#4A9AF7"), (0.08, "#2F7FF0"), (0.25, "#245EDC"), (0.8, "#1F55CE"), (1.0, "#1943AE")]
        for y in range(H):
            c.create_line(0, y, W, y, fill=grad_color(bg, y / float(H - 1)), tags=("stat",))
        c.tag_lower("stat")
        # start button
        sbw = 104
        st_img = asset_photo(c, "img/start_hover.png" if self.start_hover else "img/start.png", 98, H)
        if st_img is not None:
            c.create_image(0, 0, image=st_img, anchor="nw", tags=("stat", "start"))
        else:
            if self.start_hover:
                stops = [(0.0, "#93DB84"), (0.12, "#6CC55C"), (0.32, "#4FAE3F"), (0.75, "#3E9930"), (1.0, "#2E8123")]
            else:
                stops = [(0.0, "#7CCB6C"), (0.12, "#57B548"), (0.3, "#3E9A2E"), (0.75, "#2F8522"), (1.0, "#226B18")]
            for y in range(H):
                if y < 9:
                    dx = 9 - math.sqrt(max(0.0, 81 - (9 - y - 0.5) ** 2))
                elif y > H - 10:
                    j = H - 1 - y
                    dx = 9 - math.sqrt(max(0.0, 81 - (9 - j - 0.5) ** 2))
                else:
                    dx = 0.0
                c.create_line(0, y, sbw - dx, y, fill=grad_color(stops, y / float(H - 1)), tags=("stat", "start"))
            c.create_line(sbw, 0, sbw, H, fill="#143E8E", tags=("stat", "start"))
            draw_flag(c, 10, 8, 21, tags=("stat", "start"))
            c.create_text(37, 16, text="开始", fill="#1C4F12", font=(UI_FONT, 12, "bold italic"), anchor="w", tags=("stat", "start"))
            c.create_text(36, 15, text="开始", fill="#FFFFFF", font=(UI_FONT, 12, "bold italic"), anchor="w", tags=("stat", "start"))
        # quick launch
        draw_icon(c, 110, 7, 17, "ie", tags=("stat",))
        draw_icon(c, 134, 7, 17, "wmp", tags=("stat",))
        draw_icon(c, 158, 7, 17, "display", tags=("stat",))
        c.create_line(184, 5, 184, H - 5, fill="#1941A5", tags=("stat",))
        c.create_line(185, 5, 185, H - 5, fill="#4A8EF0", tags=("stat",))
        # tray
        tx = W - 112
        tstops = [(0.0, "#30AEF8"), (0.15, "#1596EC"), (0.6, "#0D86E0"), (1.0, "#0A6FC6")]
        grad_round(c, tx - 3, 1, W + 14, H - 1, 10, tstops, tags=("stat",), outline="#0A4FA8")
        c.create_oval(tx + 6, 7, tx + 23, 24, fill="#1E90E8", outline="#0B5FB8")
        c.create_polygon(tx + 18, 11, tx + 11, 15.5, tx + 18, 20, fill="#FFFFFF", outline="")
        draw_icon(c, tx + 28, 6, 18, "volume", tags=("stat",))
        self.clock_id = c.create_text(W - 9, 15, text="", anchor="e", fill="#FFFFFF", font=F(9), tags=("stat", "clock"))
        c.tag_raise("clock")

    def _sync_win7(self):
        c = self.c
        c.delete("taskbtn")
        self.btn_rects = []
        wins = [w for w in self.app.mgr.wins if w.alive]
        tx = self.app.W - 112
        x0, x1 = 200, tx - 6
        n = len(wins)
        if n == 0:
            return
        bw = min(168, (x1 - x0 - (n - 1) * 3) // n)
        if bw < 44:
            bw = 44
        y0, y1 = 3, 27
        for i, w in enumerate(wins):
            bx = x0 + i * (bw + 3)
            if bx + bw > x1:
                break
            self.btn_rects.append((bx, bx + bw, w))
            is_act = w.active and w.state != "min"
            if is_act:
                stops = [(0.0, "#8FC9FF"), (0.18, "#4C9BF0"), (0.55, "#2B78D6"), (1.0, "#1C5DB4")]
                border = "#CFE8FF"
            else:
                stops = [(0.0, "#4B8ED6"), (0.2, "#2A6AB2"), (0.85, "#1B4F8C"), (1.0, "#15406F")]
                border = "#5E9CD8"
            grad_round(c, bx, y0, bx + bw, y1, 4, stops, tags=("taskbtn",), outline=border)
            draw_icon(c, bx + 7, y0 + 3, 17, w.icon, tags=("taskbtn",))
            tf = F(9, is_act)
            label = truncate(w.title, tf, bw - 34)
            c.create_text(bx + 29, (y0 + y1) // 2, text=label, anchor="w", fill="#FFFFFF", font=tf, tags=("taskbtn",))
            if is_act:
                c.create_line(bx + 6, y1 - 1, bx + bw - 6, y1 - 1, fill="#BFE3FF", tags=("taskbtn",))

    def sync(self):
        if self.app.win7:
            self._sync_win7()
            return
        c = self.c
        c.delete("taskbtn")
        self.btn_rects = []
        wins = [w for w in self.app.mgr.wins if w.alive]
        tx = self.app.W - 112
        x0, x1 = 190, tx - 6
        n = len(wins)
        if n == 0:
            return
        bw = min(160, (x1 - x0 - (n - 1) * 3) // n)
        if bw < 44:
            bw = 44
        y0, y1 = 3, 27
        for i, w in enumerate(wins):
            bx = x0 + i * (bw + 3)
            if bx + bw > x1:
                break
            self.btn_rects.append((bx, bx + bw, w))
            is_act = w.active and w.state != "min"
            if is_act:
                stops = [(0.0, "#2459D0"), (0.15, "#1B4BB8"), (0.85, "#1C4FC4"), (1.0, "#2A62D8")]
                border = "#123892"
            else:
                stops = [(0.0, "#5C9DF9"), (0.2, "#3E82F2"), (0.8, "#2F6EE6"), (1.0, "#2A62D6")]
                border = "#1B4FC0"
            grad_round(c, bx, y0, bx + bw, y1, 3, stops, tags=("taskbtn",), outline=border)
            draw_icon(c, bx + 6, y0 + 3, 17, w.icon, tags=("taskbtn",))
            tf = F(9, is_act)
            label = truncate(w.title, tf, bw - 32)
            c.create_text(bx + 27, (y0 + y1) // 2, text=label, anchor="w", fill="#FFFFFF", font=tf,
                          tags=("taskbtn",))

    def _right(self, e):
        app = self.app
        rx = e.x_root - app.root.winfo_rootx()
        ry = e.y_root - app.root.winfo_rooty()
        app.close_all_menus()
        app.hide_popup()
        app.show_menu([
            dict(label="层叠窗口", cmd=app.cascade_windows),
            dict(label="最小化所有窗口", cmd=app.minimize_all_windows),
            dict(label="显示桌面", cmd=app.show_desktop),
            dict(sep=True),
            dict(label="任务管理器", icon="cmd", cmd=lambda: app.open_app("cmd")),
            dict(label="属性", icon="display", cmd=lambda: app.open_app("display")),
        ], rx, ry)

    def _click(self, e):
        x, y = e.x, e.y
        if x < 104:
            self.app.toggle_start()
            return
        if (not self.app.win7) and 106 <= x < 186:
            if x < 132:
                self.app.open_app("ie")
            elif x < 156:
                self.app.open_app("wmp")
            else:
                self.app.show_desktop()
            return
        for bx0, bx1, w in self.btn_rects:
            if bx0 <= x < bx1 and 2 <= y <= 28 and w.alive:
                if w.active and w.state != "min":
                    w.minimize()
                    play_sound("minimize")
                elif w.state == "min":
                    self.app.mgr.activate(w)
                    play_sound("restore")
                else:
                    self.app.mgr.activate(w)
                return
        tx = self.app.W - 112
        if x >= tx + 24:
            if x >= tx + 52:
                self.app.show_clock_popup()
            else:
                self.app.show_volume_popup()

    def _motion(self, e):
        hov = e.x < 104
        if hov != self.start_hover:
            self.start_hover = hov
            self.draw_static()
            self.c.tag_raise("taskbtn")

    def _leave(self, e):
        if self.start_hover:
            self.start_hover = False
            self.draw_static()
            self.c.tag_raise("taskbtn")

    def _tick(self):
        if not self.app.running:
            return
        t = time.strftime("%H:%M")
        if t != self._clock_txt:
            self._clock_txt = t
            if self.clock_id is not None:
                try:
                    self.c.itemconfigure(self.clock_id, text=t)
                except Exception:
                    pass
        self._tick_id = self.app.root.after(1000, self._tick)


# ---------------------------------------------------------------- start menu
class StartMenu:
    W = 384
    H = 488
    HEADER_H = 58
    FOOTER_H = 40
    LEFT_W = 204

    def __init__(self, app):
        self.app = app
        self.visible = False
        self.c = None
        self.hits = []
        self.hover = None
        self._sub = None
        self._sub_after = None
        self._build_items()

    def _all_programs(self):
        app = self.app
        return [
            dict(label="附件", icon="folder", sub=[
                dict(label="记事本", icon="notepad", cmd=lambda: app.open_app("notepad")),
                dict(label="画图", icon="paint", cmd=lambda: app.open_app("paint")),
                dict(label="计算器", icon="calc", cmd=lambda: app.open_app("calc")),
                dict(label="命令提示符", icon="cmd", cmd=lambda: app.open_app("cmd")),
                dict(label="WINXP-X86 真内核", icon="cmd", cmd=lambda: app.open_app("x86kernel")),
            ]),
            dict(label="游戏", icon="folder", sub=[
                dict(label="扫雷", icon="mine", cmd=lambda: app.open_app("minesweeper")),
                dict(label="纸牌", icon="solitaire", cmd=lambda: app.open_app("solitaire")),
            ]),
            dict(sep=True),
            dict(label="Internet Explorer", icon="ie", cmd=lambda: app.open_app("ie")),
            dict(label="Windows Media Player", icon="wmp", cmd=lambda: app.open_app("wmp")),
            dict(sep=True),
            dict(label="系统属性", icon="sysprops", cmd=lambda: app.open_app("sysprops")),
            dict(label="显示属性", icon="display", cmd=lambda: app.open_app("display")),
        ]

    def _build_items(self):
        app = self.app
        it = []

        def add(col, kind, label, icon, cb=None, sub=None):
            it.append(dict(col=col, kind=kind, label=label, icon=icon, cb=cb, sub=sub))

        add("L", "big", "Internet Explorer", "ie", lambda: app.open_app("ie"))
        add("L", "big", "Windows Media Player", "wmp", lambda: app.open_app("wmp"))
        add("L", "sep", "", "")
        add("L", "small", "记事本", "notepad", lambda: app.open_app("notepad"))
        add("L", "small", "画图", "paint", lambda: app.open_app("paint"))
        add("L", "small", "计算器", "calc", lambda: app.open_app("calc"))
        add("L", "small", "扫雷", "mine", lambda: app.open_app("minesweeper"))
        add("L", "small", "纸牌", "solitaire", lambda: app.open_app("solitaire"))
        add("L", "small", "命令提示符", "cmd", lambda: app.open_app("cmd"))
        add("L", "allprog", "所有程序", "run", sub=self._all_programs)
        add("R", "right", "我的文档", "docs", lambda: app.open_app("mydocs"))
        add("R", "right", "我的电脑", "computer", lambda: app.open_app("mycomputer"))
        add("R", "right", "我的图片", "pics", lambda: app.open_app("mypics"))
        add("R", "right", "我的音乐", "media", lambda: app.open_app("mymusic"))
        add("R", "sep", "", "")
        add("R", "right", "运行...", "run", app.show_run_dialog)
        add("R", "right", "Windows Update", "ie", lambda: app.check_update(False))
        if not app.win7:
            add("R", "right", "升级到 Windows 7", "win7", lambda: app.show_upgrade_assistant(True))
        add("R", "right", "帮助和支持", "help", lambda: app.msgbox(
            "帮助和支持中心",
            "欢迎使用 Windows XP 帮助和支持中心。\n\n提示：\n· 双击桌面图标可以打开程序\n· 右键单击桌面可以更改壁纸\n· 开始菜单中的“关闭计算机”可以关机或重启\n· Ctrl+Esc 可以打开开始菜单",
            "info"))
        add("R", "sep", "", "")
        add("R", "right", "系统属性", "sysprops", lambda: app.open_app("sysprops"))
        add("R", "right", "显示属性", "display", lambda: app.open_app("display"))
        self.items = it
        self.footer = [
            dict(kind="footer", label="注销", icon="logoff", cb=app.logoff),
            dict(kind="footer", label="关闭计算机", icon="shutdown", cb=app.show_shutdown_dialog),
        ]

    def toggle(self):
        if self.visible:
            self.hide()
        else:
            self.show()

    def show(self):
        if self.visible:
            return
        self.visible = True
        app = self.app
        W, H = self.W, self.H
        self.x = 0
        self.y = app.H - TASKBAR_H - H
        self.c = tk.Canvas(app.root, width=W, height=H, highlightthickness=0, bd=0, bg="#FFFFFF")
        self.c._is_startmenu = True
        self.c.place(x=self.x, y=self.y, width=W, height=H)
        self.c.bind("<Motion>", self._motion)
        self.c.bind("<Button-1>", self._click)
        self.c.bind("<Leave>", self._leave)
        self.hover = None
        self._draw()
        app.raise_chrome()
        play_sound("start")

    def hide(self):
        if not self.visible:
            return
        self.visible = False
        self._close_sub()
        if self._sub_after:
            try:
                self.app.root.after_cancel(self._sub_after)
            except Exception:
                pass
            self._sub_after = None
        try:
            self.c.destroy()
        except Exception:
            pass
        self.c = None

    def _close_sub(self):
        if self._sub is not None:
            self._sub.close()
            self._sub = None

    def _layout(self):
        W, H = self.W, self.H
        hits = []
        y = self.HEADER_H + 6
        for it in self.items:
            if it["col"] != "L":
                continue
            if it["kind"] == "sep":
                y += 8
                continue
            if it["kind"] == "big":
                h = 44
            elif it["kind"] == "small":
                h = 31
            else:
                continue
            hits.append((6, y, self.LEFT_W - 4, y + h, it))
            y += h
        # all programs pinned to the bottom
        ap = [i for i in self.items if i["kind"] == "allprog"][0]
        ay = H - self.FOOTER_H - 36
        hits.append((6, ay, self.LEFT_W - 4, ay + 32, ap))
        y = self.HEADER_H + 8
        for it in self.items:
            if it["col"] != "R":
                continue
            if it["kind"] == "sep":
                y += 9
                continue
            hits.append((self.LEFT_W + 2, y, W - 4, y + 29, it))
            y += 29
        fy = H - self.FOOTER_H
        hits.append((self.LEFT_W + 2, fy + 3, self.LEFT_W + 66, H - 4, self.footer[0]))
        hits.append((self.LEFT_W + 66, fy + 3, W - 2, H - 4, self.footer[1]))
        return hits

    def _draw(self):
        c = self.c
        if c is None:
            return
        c.delete("all")
        W, H, HH, FH, LW = self.W, self.H, self.HEADER_H, self.FOOTER_H, self.LEFT_W
        c.create_rectangle(0, 0, W, H, fill="#1A5AD4", outline="")
        # header
        hstops = [(0.0, "#4F9CF9"), (0.25, "#317EEF"), (0.7, "#2065E0"), (1.0, "#1B5BD4")]
        for yy in range(HH):
            if yy < 8:
                dx = 8 - math.sqrt(max(0.0, 64 - (8 - yy - 0.5) ** 2))
            else:
                dx = 0.0
            c.create_line(1 + dx, yy + 1, W - 2 - dx, yy + 1, fill=grad_color(hstops, yy / float(HH - 1)))
        c.create_line(2, 2, W - 3, 2, fill="#9CC6FF")
        # panels
        c.create_rectangle(1, HH, LW, H - FH, fill="#FFFFFF", outline="")
        c.create_rectangle(LW, HH, W - 1, H - FH, fill="#D3E5FA", outline="")
        c.create_line(LW, HH, LW, H - FH, fill="#9DBFEA")
        # footer
        fy = H - FH
        fstops = [(0.0, "#3E8BF5"), (0.3, "#2A70E8"), (1.0, "#1C5BD4")]
        for yy in range(fy, H):
            if yy > H - 9:
                j = H - 1 - yy
                dx = 8 - math.sqrt(max(0.0, 64 - (8 - j - 0.5) ** 2))
            else:
                dx = 0.0
            c.create_line(1 + dx, yy, W - 1 - dx, yy, fill=grad_color(fstops, (yy - fy) / float(FH - 1)))
        c.create_line(LW, fy, LW, fy + 1, fill="#1A5AD4")
        # header content
        draw_user(c, 10, 8, 42)
        c.create_text(61, HH // 2 + 1, text="Administrator", anchor="w", fill="#0E3A96", font=(UI_FONT, 13, "bold"))
        c.create_text(60, HH // 2, text="Administrator", anchor="w", fill="#FFFFFF", font=(UI_FONT, 13, "bold"))
        # items
        self.hits = self._layout()
        for x0, y0, x1, y1, it in self.hits:
            hov = self.hover is it
            kind = it["kind"]
            mid = (y0 + y1) // 2
            if kind in ("big", "small", "allprog", "right", "footer"):
                if hov:
                    c.create_rectangle(x0, y0, x1, y1, fill="#2F71CD" if kind != "footer" else "#4C97F8", outline="")
            tcol = "#FFFFFF" if hov else ("#00136B" if kind != "footer" else "#FFFFFF")
            if kind == "big":
                draw_icon(c, x0 + 6, y0 + 5, 34, it["icon"])
                c.create_text(x0 + 48, mid, text=it["label"], anchor="w", fill=tcol, font=F(9, True))
            elif kind == "small":
                draw_icon(c, x0 + 8, y0 + 4, 23, it["icon"])
                c.create_text(x0 + 40, mid, text=it["label"], anchor="w", fill=tcol, font=F(9))
            elif kind == "allprog":
                c.create_oval(x0 + 8, mid - 10, x0 + 28, mid + 10, fill="#3FA83A", outline="#1C6E24")
                c.create_polygon(x0 + 14, mid - 5, x0 + 23, mid, x0 + 14, mid + 5, fill="#FFFFFF", outline="")
                c.create_text(x0 + 40, mid, text=it["label"], anchor="w", fill=tcol, font=F(9, True))
            elif kind == "right":
                draw_icon(c, x0 + 6, y0 + 3, 23, it["icon"])
                c.create_text(x0 + 38, mid, text=it["label"], anchor="w", fill=tcol, font=F(9))
            elif kind == "footer":
                f = F(8, True)
                fx = x0 + 3
                draw_icon(c, fx, mid - 9, 18, it["icon"])
                c.create_text(fx + 21, mid, text=it["label"], anchor="w", fill="#FFFFFF", font=f)
        # separator above all programs
        ap_top = [h for h in self.hits if h[4]["kind"] == "allprog"][0][1]
        c.create_line(10, ap_top - 4, LW - 8, ap_top - 4, fill="#D6D3CE")
        # outer border
        c.create_rectangle(0, 0, W - 1, H - 1, outline="#0A3AA0")

    def _find(self, x, y):
        for x0, y0, x1, y1, it in self.hits:
            if x0 <= x <= x1 and y0 <= y <= y1:
                return it
        return None

    def _motion(self, e):
        it = self._find(e.x, e.y)
        if it is not self.hover:
            self.hover = it
            self._draw()
            if self._sub_after:
                try:
                    self.app.root.after_cancel(self._sub_after)
                except Exception:
                    pass
                self._sub_after = None
            if it is not None and it.get("sub"):
                self._sub_after = self.app.root.after(120, lambda it=it: self._open_sub(it))
            elif self._sub is not None and it is None:
                self._close_sub()

    def _leave(self, e):
        pass

    def _open_sub(self, it):
        self._sub_after = None
        if not self.visible or self._sub is not None:
            return
        items = it["sub"]() if callable(it["sub"]) else it["sub"]
        rect = None
        for x0, y0, x1, y1, r in self.hits:
            if r is it:
                rect = (x0, y0, x1, y1)
        sub = XPMenu(self.app, items, self.W + 2, 0)
        bottom = self.y + self.H - 6
        sub.y = max(4, bottom - sub.h)
        sub.holder.place_configure(x=self.x + self.W + 2, y=sub.y)
        self._sub = sub

    def _click(self, e):
        it = self._find(e.x, e.y)
        if it is None:
            return
        if it.get("sub"):
            if self._sub is None:
                self._open_sub(it)
            return
        cb = it.get("cb")
        self.hide()
        if cb:
            self.app.root.after(10, cb)


# ---------------------------------------------------------------- windows 7 start menu
class Win7StartMenu:
    W = 420
    H = 504
    L = 258

    def __init__(self, app):
        self.app = app
        self.visible = False
        self.c = None
        self.hits = []
        self.hover = None
        self._sub = None
        self._sub_after = None
        self._left = []
        self._right = []

    def _all_programs(self):
        app = self.app
        return [
            dict(label="附件", icon="folder", sub=[
                dict(label="记事本", icon="notepad", cmd=lambda: app.open_app("notepad")),
                dict(label="画图", icon="paint", cmd=lambda: app.open_app("paint")),
                dict(label="计算器", icon="calc", cmd=lambda: app.open_app("calc")),
                dict(label="命令提示符", icon="cmd", cmd=lambda: app.open_app("cmd")),
                dict(label="WINXP-X86 真内核", icon="cmd", cmd=lambda: app.open_app("x86kernel")),
            ]),
            dict(label="游戏", icon="folder", sub=[
                dict(label="扫雷", icon="mine", cmd=lambda: app.open_app("minesweeper")),
                dict(label="纸牌", icon="solitaire", cmd=lambda: app.open_app("solitaire")),
            ]),
            dict(sep=True),
            dict(label="Internet Explorer", icon="ie", cmd=lambda: app.open_app("ie")),
            dict(label="Windows Media Player", icon="wmp", cmd=lambda: app.open_app("wmp")),
            dict(sep=True),
            dict(label="Windows 7 升级助手", icon="win7", cmd=lambda: app.show_win7_assistant_info()),
            dict(label="系统属性", icon="sysprops", cmd=lambda: app.open_app("sysprops")),
            dict(label="显示属性", icon="display", cmd=lambda: app.open_app("display")),
        ]

    def _entries(self):
        app = self.app
        left = [
            ("big", "Internet Explorer", "ie", lambda: app.open_app("ie")),
            ("big", "Windows Media Player", "wmp", lambda: app.open_app("wmp")),
            ("sep", "", "", None),
            ("small", "记事本", "notepad", lambda: app.open_app("notepad")),
            ("small", "画图", "paint", lambda: app.open_app("paint")),
            ("small", "计算器", "calc", lambda: app.open_app("calc")),
            ("small", "扫雷", "mine", lambda: app.open_app("minesweeper")),
            ("small", "纸牌", "solitaire", lambda: app.open_app("solitaire")),
            ("small", "命令提示符", "cmd", lambda: app.open_app("cmd")),
        ]
        right = [
            ("right", "我的文档", "docs", lambda: app.open_app("mydocs")),
            ("right", "我的图片", "pics", lambda: app.open_app("mypics")),
            ("right", "我的音乐", "media", lambda: app.open_app("mymusic")),
            ("right", "计算机", "computer", lambda: app.open_app("mycomputer")),
            ("right", "控制面板", "display", lambda: app.open_app("display")),
            ("right", "运行...", "run", app.show_run_dialog),
            ("right", "Windows Update", "ie", lambda: app.check_update(False)),
            ("right", "Windows 7 升级助手", "win7", lambda: app.show_win7_assistant_info()),
            ("right", "系统属性", "sysprops", lambda: app.open_app("sysprops")),
            ("right", "帮助和支持", "help", lambda: app.msgbox(
                "帮助和支持", "Windows 7 帮助和支持\n\n· 双击桌面图标打开程序\n· 右键桌面更改壁纸\n· 单击开始圆球打开开始菜单\n· 开始菜单可进入 Windows 7 升级助手", "info")),
        ]
        return left, right

    def _layout(self):
        H, L = self.H, self.L
        W = self.W
        hits = []
        y = 12
        for kind, label, icon, cb in self._left:
            if kind == "sep":
                y += 10
                continue
            h = 44 if kind == "big" else 31
            hits.append((8, y, L - 6, y + h, dict(kind=kind, label=label, icon=icon, cb=cb)))
            y += h
        hits.append((10, H - 54, L - 10, H - 18, dict(kind="allprog", label="所有程序", icon="run", sub=self._all_programs)))
        hits.append((10, H - 96, L - 10, H - 62, dict(kind="search", label="搜索程序和文件", icon="ie", cb=lambda: self.app.msgbox(
            "Windows 搜索", "当前为纯 tkinter 复刻版，搜索索引需在后续更新中提供。\n可使用“运行...”或程序列表启动应用。", "info"))))
        y = 80
        for kind, label, icon, cb in self._right:
            hits.append((L + 4, y, W - 8, y + 32, dict(kind=kind, label=label, icon=icon, cb=cb)))
            y += 32
        fy = H - 48
        hits.append((L + 4, fy, L + 56, H - 6, dict(kind="footer", label="注销", icon="logoff", cb=self.app.logoff)))
        hits.append((L + 58, fy, W - 8, H - 6, dict(kind="shutdown", label="关机", icon="shutdown", cb=self.app.show_shutdown_dialog)))
        return hits

    def show(self):
        if self.visible:
            return
        app = self.app
        self.visible = True
        self._left, self._right = self._entries()
        self.c = tk.Canvas(app.root, width=self.W, height=self.H, highlightthickness=0, bd=0, bg="#FFFFFF")
        self.c._is_startmenu = True
        self.x = 0
        self.y = app.H - TASKBAR_H - self.H
        self.c.place(x=self.x, y=self.y, width=self.W, height=self.H)
        self.c.bind("<Motion>", self._motion)
        self.c.bind("<Button-1>", self._click)
        self.c.bind("<Leave>", self._leave)
        self.hover = None
        self.hits = self._layout()
        self._draw()
        app.raise_chrome()
        play_sound("start")

    def hide(self):
        if not self.visible:
            return
        self.visible = False
        self._close_sub()
        if self._sub_after:
            try:
                self.app.root.after_cancel(self._sub_after)
            except Exception:
                pass
            self._sub_after = None
        try:
            if self.c is not None:
                self.c.destroy()
        except Exception:
            pass
        self.c = None

    def toggle(self):
        if self.visible:
            self.hide()
        else:
            self.show()

    def _draw(self):
        c = self.c
        if c is None:
            return
        c.delete("all")
        W, H, L = self.W, self.H, self.L
        c.create_rectangle(0, 0, W - 1, H - 1, fill="#0C2C55", outline="#6FAFE8")
        c.create_line(0, 0, W, 0, fill="#CFE8FF")
        c.create_rectangle(2, 2, L, H - 2, fill="#F7FAFF", outline="")
        rg = [(0.0, "#2E6FB5"), (0.35, "#1C4E8C"), (1.0, "#0D2C55")]
        for yy in range(2, H - 2):
            c.create_line(L + 1, yy, W - 2, yy, fill=grad_color(rg, (yy - 2) / float(H - 5)))
        for k in range(4):
            c.create_line(L + 1, 3 + k * 2, W - 2, 3 + k * 2, fill="#BFE1FF", stipple="gray25")
        c.create_line(L, 2, L, H - 2, fill="#0A2446")
        ux, uy = L + 18, 16
        c.create_oval(ux, uy, ux + 42, uy + 42, fill="#DCEBFA", outline="#FFFFFF", width=2)
        draw_icon(c, ux + 4, uy + 4, 34, "user")
        c.create_text(L + 66, 38, text="Administrator", anchor="w", fill="#FFFFFF", font=F(9, True))
        c.create_text(L + 66, 55, text="Windows 7 Ultimate", anchor="w", fill="#BFE0FF", font=F(7))
        c.create_line(L + 10, 70, W - 12, 70, fill="#5E9BD8")
        self.hits = self._layout()
        for x0, y0, x1, y1, it in self.hits:
            hov = self.hover is it
            kind = it.get("kind")
            mid = (y0 + y1) // 2
            if kind in ("big", "small"):
                if hov:
                    c.create_rectangle(x0, y0, x1, y1, fill="#D9ECFC", outline="#8FBBEA")
                    c.create_line(x0 + 1, y0 + 1, x0 + 1, y1 - 1, fill="#4C9BF0", width=2)
                tcol = "#0B2A52"
                if kind == "big":
                    draw_icon(c, x0 + 6, y0 + 5, 34, it["icon"])
                    c.create_text(x0 + 48, mid, text=it["label"], anchor="w", fill=tcol, font=F(9, True))
                else:
                    draw_icon(c, x0 + 8, y0 + 4, 23, it["icon"])
                    c.create_text(x0 + 40, mid, text=it["label"], anchor="w", fill=tcol, font=F(9))
            elif kind == "allprog":
                if hov:
                    c.create_rectangle(x0, y0, x1, y1, fill="#D9ECFC", outline="#8FBBEA")
                c.create_oval(x0 + 4, mid - 10, x0 + 24, mid + 10, fill="#3F8BD6", outline="#1C5A9E")
                c.create_polygon(x0 + 10, mid - 5, x0 + 19, mid, x0 + 10, mid + 5, fill="#FFFFFF", outline="")
                c.create_text(x0 + 34, mid, text=it["label"], anchor="w", fill="#0B2A52", font=F(9, True))
            elif kind == "search":
                grad_round(c, x0, y0, x1, y1, 12, [(0.0, "#FFFFFF"), (1.0, "#E9F2FC")], outline="#6FA6DC", tags=())
                c.create_oval(x0 + 10, mid - 8, x0 + 24, mid + 5, outline="#5C87B5", width=2)
                c.create_line(x0 + 22, mid + 3, x0 + 29, mid + 10, fill="#5C87B5", width=2)
                c.create_text(x0 + 36, mid, text=it["label"], anchor="w", fill="#7A98B8", font=F(9))
            elif kind == "right":
                if hov:
                    grad_round(c, x0, y0, x1, y1, 3, [(0.0, "#7FC0F8"), (0.5, "#4A92E0"), (1.0, "#2E6FBE")], outline="#CFE8FF")
                draw_icon(c, x0 + 5, y0 + 5, 21, it["icon"])
                c.create_text(x0 + 34, mid, text=it["label"], anchor="w", fill="#FFFFFF", font=F(9))
            elif kind == "footer":
                if hov:
                    c.create_rectangle(x0, y0, x1, y1, fill="#3F7EC4", outline="")
                draw_icon(c, x0 + 4, mid - 9, 18, it["icon"])
                c.create_text(x0 + 25, mid, text=it["label"], anchor="w", fill="#FFFFFF", font=F(8, True))
            elif kind == "shutdown":
                stops = [(0.0, "#8FC9FF"), (0.2, "#3F8BD6"), (0.75, "#1E5FA8"), (1.0, "#123E75")] if hov else \
                        [(0.0, "#5E9BD8"), (0.2, "#2C6FB8"), (0.75, "#184C86"), (1.0, "#0E315C")]
                grad_round(c, x0, y0, x1, y1, 4, stops, outline="#A9D3FF")
                draw_icon(c, x0 + 5, mid - 8, 17, it["icon"])
                c.create_text(x0 + 26, mid, text=it["label"], anchor="w", fill="#FFFFFF", font=F(8, True))
        c.create_rectangle(0, 0, W - 1, H - 1, outline="#5E9BD8")

    def _find(self, x, y):
        for x0, y0, x1, y1, it in self.hits:
            if x0 <= x <= x1 and y0 <= y <= y1:
                return it
        return None

    def _motion(self, e):
        it = self._find(e.x, e.y)
        if it is not self.hover:
            self.hover = it
            self._draw()
            if self._sub_after:
                try:
                    self.app.root.after_cancel(self._sub_after)
                except Exception:
                    pass
                self._sub_after = None
            if it is not None and it.get("sub"):
                self._sub_after = self.app.root.after(130, lambda it=it: self._open_sub(it))

    def _leave(self, e):
        pass

    def _open_sub(self, it):
        self._sub_after = None
        if self._sub is not None:
            try:
                if self._sub in self.app.menus and self._sub.holder.winfo_exists():
                    return
            except Exception:
                pass
            self._sub = None
        if not self.visible:
            return
        items = it["sub"]() if callable(it["sub"]) else it["sub"]
        sub = XPMenu(self.app, items, self.W + 2, 0)
        bottom = self.y + self.H - 6
        sub.y = max(4, bottom - sub.h)
        sub.holder.place_configure(x=self.x + self.W + 2, y=sub.y)
        self._sub = sub

    def _close_sub(self):
        if self._sub is not None:
            self._sub.close()
            self._sub = None

    def _click(self, e):
        it = self._find(e.x, e.y)
        if it is None:
            return
        if it.get("kind") == "sep":
            return
        if it.get("sub"):
            if self._sub is None:
                self._open_sub(it)
            return
        cb = it.get("cb")
        self.hide()
        if cb:
            self.app.root.after(10, cb)


# ---------------------------------------------------------------- wallpaper
def draw_cloud(c, cx, cy, s, top, bottom, tags="wall"):
    blobs = [(-0.9, 0.15, 0.75, 0.45), (-0.35, -0.22, 0.8, 0.6), (0.35, -0.08, 0.85, 0.55),
             (0.95, 0.2, 0.7, 0.4), (0.05, 0.22, 1.1, 0.45), (-0.6, 0.3, 0.7, 0.35), (0.7, 0.3, 0.65, 0.35)]
    for dx, dy, rx, ry in blobs:
        c.create_oval(cx + (dx - 0.05) * s - rx * s, cy + (dy + 0.13) * s - ry * s,
                      cx + (dx - 0.05) * s + rx * s, cy + (dy + 0.13) * s + ry * s,
                      fill=bottom, outline="", tags=tags)
    for dx, dy, rx, ry in blobs:
        c.create_oval(cx + dx * s - rx * s, cy + dy * s - ry * s,
                      cx + dx * s + rx * s, cy + dy * s + ry * s,
                      fill=top, outline="", tags=tags)


def fill_hill(c, W, H, ridge, stops, tags="wall", step=3):
    xs = list(range(0, W + step, step))
    ys = [ridge(x / float(W)) * H for x in xs]
    ymin = int(min(ys))
    for y in range(ymin, H, 2):
        i0 = None
        i1 = None
        for i, v in enumerate(ys):
            if v <= y:
                if i0 is None:
                    i0 = i
                i1 = i
        if i0 is None:
            continue
        col = grad_color(stops, (y - ymin) / float(max(1, H - ymin)))
        c.create_line(xs[i0], y, xs[i1] + step, y, fill=col, width=2, tags=tags)


def draw_asset_wallpaper(c, W, H, kind):
    if FORCE_DRAWN:
        return False
    p = os.path.join(assets_root(), "wallpaper", "%s.jpg" % kind)
    if not os.path.isfile(p):
        return False
    _asset_reset(c)
    key = (kind, int(W), int(H))
    img = _ASSET["walls"].get(key)
    if img is None:
        try:
            from PIL import Image, ImageTk
            im = Image.open(p).convert("RGB")
            sc = max(W / float(im.width), H / float(im.height))
            nw = max(W, int(round(im.width * sc)))
            nh = max(H, int(round(im.height * sc)))
            im = im.resize((nw, nh), Image.LANCZOS)
            ox, oy = (nw - W) // 2, (nh - H) // 2
            im = im.crop((ox, oy, ox + W, oy + H))
            img = ImageTk.PhotoImage(im, master=c)
        except Exception:
            try:
                tmp = tk.PhotoImage(master=c, file=p)
            except Exception:
                return False
            if W < tmp.width() * 0.5:
                return False
            img = tmp
        if len(_ASSET["walls"]) > 12:
            _ASSET["walls"].clear()
        _ASSET["walls"][key] = img
    c.create_image(W // 2, H // 2, image=img, tags="wall")
    return True


def draw_wallpaper(c, W, H, kind="bliss"):
    if draw_asset_wallpaper(c, W, H, kind):
        return
    if kind == "win7":
        sky = [(0.0, "#041A3C"), (0.18, "#0A4388"), (0.45, "#1A73CC"), (0.72, "#62AEEA"), (1.0, "#C2E6FF")]
        for y in range(H):
            c.create_line(0, y, W, y, fill=grad_color(sky, y / float(H)), tags="wall")
        cx, cy = W * 0.52, H * 0.56
        maxr = min(W, H) * 0.78
        steps = 44
        for k in range(steps):
            t = k / float(steps - 1)
            r = maxr * (1.0 - t * 0.88)
            col = lerp("#0C4487", "#D6F0FF", t)
            c.create_oval(cx - r, cy - r * 0.62, cx + r, cy + r * 0.62, fill=col, outline="", tags="wall")
        for k in range(9):
            r = maxr * (0.58 + 0.045 * k)
            col = lerp("#2F7FCC", "#F2FBFF", k / 8.0)
            c.create_arc(cx - r, cy - r * 0.62, cx + r, cy + r * 0.62, start=196 + k * 2, extent=68,
                         style="arc", outline=col, width=max(1, int(H * 0.004)), tags="wall")
        c.create_polygon(W * 0.0, H, W * 0.0, H * 0.74, W * 0.10, H * 0.70, W * 0.24, H * 0.71, W * 0.38, H * 0.78,
                         W * 0.55, H * 0.88, W * 0.78, H * 0.95, W * 1.0, H * 0.97, W, H,
                         fill="#2C7C3A", outline="", smooth=True, tags="wall")
        c.create_polygon(W * 0.0, H, W * 0.0, H * 0.86, W * 0.14, H * 0.80, W * 0.30, H * 0.84, W * 0.46, H * 0.92,
                         W * 0.66, H * 0.98, W, H, fill="#1C5A2A", outline="", smooth=True, tags="wall")
        c.create_rectangle(0, 0, W, 2, fill="#9ACBF5", outline="", tags="wall")
        c.tag_raise("wall")
        return
    if kind == "dawn":
        stops = [(0.0, "#1B3B70"), (0.28, "#5A6DA8"), (0.55, "#E38B7A"), (0.78, "#FFC987"), (1.0, "#FFE6B0")]
        for y in range(H):
            c.create_line(0, y, W, y, fill=grad_color(stops, y / float(H)), tags="wall")
        sx, sy = W * 0.72, H * 0.58
        for rr, col in ((160, "#FFD9A0"), (112, "#FFE9BE"), (76, "#FFF7DC")):
            c.create_oval(sx - rr, sy - rr * 0.55, sx + rr, sy + rr * 0.55, fill=col, outline="", tags="wall")
        for layer, (base, amp, col) in enumerate(((0.70, 22, "#6E6FA0"), (0.80, 16, "#4A4E7C"), (0.90, 10, "#2C3055"))):
            pts = []
            for xi in range(0, W + 1, 8):
                t = xi / float(W)
                yy = H * base + math.sin(t * 4.5 + layer * 1.7) * amp + math.cos(t * 9 + layer) * amp * 0.25
                pts += [xi, yy]
            pts += [W, H, 0, H]
            c.create_polygon(pts, fill=col, outline="", tags="wall")
        return
    if kind == "azul":
        for y in range(H):
            c.create_line(0, y, W, y, fill=lerp("#4478B0", "#2F5C8F", y / float(H)), tags="wall")
        return
    if kind == "sunset":
        stops = [(0.0, "#222F6E"), (0.3, "#7A427E"), (0.55, "#D2606A"), (0.72, "#F4A35F"), (0.82, "#FFD58C"), (1.0, "#4A3340")]
        for y in range(H):
            c.create_line(0, y, W, y, fill=grad_color(stops, y / float(H)), tags="wall")
        sx, sy = W * 0.68, H * 0.6
        for rr, col in ((120, "#F9C98A"), (86, "#FFE3A8"), (60, "#FFF3CF")):
            c.create_oval(sx - rr, sy - rr * 0.72, sx + rr, sy + rr * 0.72, fill=col, outline="", tags="wall")
        for layer, (base, amp, col) in enumerate(((0.72, 26, "#5B3A52"), (0.82, 18, "#33203A"), (0.92, 10, "#1D1226"))):
            pts = []
            for xi in range(0, W + 1, 8):
                t = xi / float(W)
                yy = H * base + math.sin(t * 5 + layer * 2.1) * amp + math.sin(t * 13 + layer) * amp * 0.3
                pts += [xi, yy]
            pts += [W, H, 0, H]
            c.create_polygon(pts, fill=col, outline="", tags="wall")
        return
    if kind == "meadow":
        for y in range(H):
            c.create_line(0, y, W, y, fill=lerp("#5FB0F2", "#D8EEFF", y / float(H)), tags="wall")
        draw_cloud(c, W * 0.25, H * 0.18, W * 0.07, "#FFFFFF", "#D5E6F6")
        draw_cloud(c, W * 0.75, H * 0.12, W * 0.055, "#FFFFFF", "#D5E6F6")
        fill_hill(c, W, H, lambda t: 0.58 + 0.03 * math.sin(t * 7), [(0, "#B5E06A"), (0.3, "#79C24A"), (1, "#3E8F2A")])
        fill_hill(c, W, H, lambda t: 0.74 + 0.05 * math.sin(t * 4 + 1.2) * math.sin(t * 2.2), [(0, "#93D452"), (0.3, "#5DB03A"), (1, "#2F7E22")])
        return
    # bliss
    horizon = 0.62
    sky = [(0.0, "#1B5AC2"), (0.25, "#3480E0"), (0.55, "#74B4EE"), (0.8, "#BCDEF7"), (1.0, "#DCEFFC")]
    for y in range(H):
        c.create_line(0, y, W, y, fill=grad_color(sky, y / float(H)), tags="wall")
    cs = W * 0.085
    draw_cloud(c, W * 0.72, H * 0.2, cs * 1.35, "#FFFFFF", "#D2E3F5")
    draw_cloud(c, W * 0.88, H * 0.33, cs * 0.8, "#FBFDFF", "#D9E8F7")
    draw_cloud(c, W * 0.3, H * 0.12, cs * 0.7, "#F4F9FF", "#CFE0F3")
    draw_cloud(c, W * 0.08, H * 0.34, cs * 0.55, "#EEF6FF", "#C9DCF0")
    fill_hill(c, W, H,
              lambda t: horizon - 0.02 - 0.085 * math.exp(-((t - 0.30) / 0.17) ** 2) - 0.055 * math.exp(-((t - 0.9) / 0.15) ** 2),
              [(0.0, "#B4E270"), (0.25, "#82C84C"), (0.6, "#5AA836"), (1.0, "#3F8A29")])
    fill_hill(c, W, H,
              lambda t: horizon + 0.012 - 0.115 * math.exp(-((t - 0.45) / 0.21) ** 2) - 0.05 * math.exp(-((t - 1.04) / 0.18) ** 2),
              [(0.0, "#9BDA5A"), (0.2, "#67BA3E"), (0.5, "#47992E"), (1.0, "#2C7420")])


# ---------------------------------------------------------------- desktop
class Desktop:
    def __init__(self, app):
        self.app = app
        self.c = tk.Canvas(app.root, highlightthickness=0, bd=0, bg="#3A6EA5")
        self.c.place(x=0, y=0, width=app.W, height=app.H)
        self.c.bind("<Button-1>", self._click)
        self.c.bind("<Double-Button-1>", self._dbl)
        self.c.bind("<B1-Motion>", self._drag)
        self.c.bind("<ButtonRelease-1>", self._release)
        self.c.bind("<Button-3>", self._right)
        self.wallpaper = app.save.get("wallpaper", "bliss")
        try:
            if self.wallpaper not in [w[1] for w in wallpaper_list()]:
                self.wallpaper = "win7" if app.win7 else "bliss"
        except Exception:
            self.wallpaper = "win7" if app.win7 else "bliss"
        self.icons = []
        self.selected = None
        self._press = None
        self.drag_icon = None
        self.draw_wallpaper()
        self.reload_icons()

    def draw_wallpaper(self):
        self.c.delete("wall")
        draw_wallpaper(self.c, self.app.W, self.app.H, self.wallpaper)
        self.c.tag_lower("wall")

    def _defs(self):
        app = self.app
        return [
            dict(id="mycomputer", label="我的电脑", icon="computer", cb=lambda: app.open_app("mycomputer")),
            dict(id="mydocs", label="我的文档", icon="docs", cb=lambda: app.open_app("mydocs")),
            dict(id="recycle", label="回收站", icon="recyclefull" if app.recycle_bin else "recycle",
                 cb=lambda: app.open_app("recycle")),
            dict(id="ie", label="Internet Explorer", icon="ie", cb=lambda: app.open_app("ie")),
            dict(id="notepad", label="记事本", icon="notepad", cb=lambda: app.open_app("notepad")),
            dict(id="calc", label="计算器", icon="calc", cb=lambda: app.open_app("calc")),
            dict(id="mine", label="扫雷", icon="mine", cb=lambda: app.open_app("minesweeper")),
            dict(id="paint", label="画图", icon="paint", cb=lambda: app.open_app("paint")),
            dict(id="cmd", label="命令提示符", icon="cmd", cb=lambda: app.open_app("cmd")),
            dict(id="wmp", label="Windows Media Player", icon="wmp", cb=lambda: app.open_app("wmp")),
            dict(id="solitaire", label="纸牌", icon="solitaire", cb=lambda: app.open_app("solitaire")),
            dict(id="sysprops", label="系统属性", icon="sysprops", cb=lambda: app.open_app("sysprops")),
        ] + ([] if app.win7 else [
            dict(id="win7upgrade", label="升级到 Windows 7", icon="win7",
                 cb=lambda: app.show_upgrade_assistant(True)),
        ])


    def reload_icons(self):
        rows = max(1, (self.app.H - TASKBAR_H - 16) // 88)
        icons = self._defs()
        ddir = self.app.desk_dir()
        try:
            names = sorted(n for n in os.listdir(ddir) if n.lower().endswith(".txt"))
        except Exception:
            names = []
        for n in names:
            label = n[:-4] if n.lower().endswith(".txt") else n
            icons.append(dict(id="file:" + n, label=label, icon="txt", file=os.path.join(ddir, n),
                              cb=lambda p=os.path.join(ddir, n): self.app.open_app("notepad", path=p)))
        for i, ic in enumerate(icons):
            col = i // rows
            row = i % rows
            ic["x"] = 6 + col * 82
            ic["y"] = 8 + row * 88
        self.icons = icons
        self.redraw_icons()

    def redraw_icons(self):
        c = self.c
        c.delete("icon")
        f = F(9)
        lh = _font_obj(f).metrics("linespace")
        for ic in self.icons:
            tag = ("icon", "ic_" + ic["id"])
            x, y = ic["x"], ic["y"]
            sel = self.selected == ic["id"]
            if sel:
                c.create_rectangle(x + 1, y - 2, x + 79, y + 58, fill="#2F60CF", outline="#A6C4F2", width=1, tags=tag)
            draw_icon(c, x + 16, y + 3, 48, ic["icon"], tags=tag)
            txt = wrap_label(ic["label"], f, 80, 2)
            lines = txt.split("\n")
            tw = max([_font_obj(f).measure(l) for l in lines] + [10])
            th = len(lines) * lh
            cx = x + 40
            ty = y + 55
            if sel:
                c.create_rectangle(cx - tw / 2.0 - 3, ty - 1, cx + tw / 2.0 + 3, ty + th + 2,
                                   fill="#2F6FD8", outline="", tags=tag)
            c.create_text(cx + 1, ty + 1, text=txt, font=f, fill="#000000", anchor="n", justify="center", tags=tag)
            c.create_text(cx, ty, text=txt, font=f, fill="#FFFFFF", anchor="n", justify="center", tags=tag)

    def _hit(self, x, y):
        for ic in reversed(self.icons):
            if ic["x"] <= x <= ic["x"] + 80 and ic["y"] <= y <= ic["y"] + 84:
                return ic
        return None

    def open_icon(self, ic):
        cb = ic.get("cb")
        if cb:
            cb()

    def _click(self, e):
        ic = self._hit(e.x, e.y)
        sel = ic["id"] if ic else None
        if sel != self.selected:
            self.selected = sel
            self.redraw_icons()
        self._press = (ic, e.x_root, e.y_root) if ic else None
        self.drag_icon = None

    def _dbl(self, e):
        ic = self._hit(e.x, e.y)
        if ic:
            self.drag_icon = None
            self._press = None
            self.open_icon(ic)

    def _drag(self, e):
        if not self._press:
            return
        ic, sx, sy = self._press
        if self.drag_icon is None:
            if abs(e.x_root - sx) + abs(e.y_root - sy) > 7:
                self.drag_icon = [ic, e.x - ic["x"], e.y - ic["y"]]
        if self.drag_icon and self.drag_icon[0] is ic:
            nx = e.x - self.drag_icon[1]
            ny = e.y - self.drag_icon[2]
            nx = max(0, min(self.app.W - 74, nx))
            ny = max(0, min(self.app.H - TASKBAR_H - 86, ny))
            dx = nx - ic["x"]
            dy = ny - ic["y"]
            if dx or dy:
                self.c.move("ic_" + ic["id"], dx, dy)
                ic["x"], ic["y"] = nx, ny

    def _release(self, e):
        if self.drag_icon:
            ic = self.drag_icon[0]
            rows = max(1, (self.app.H - TASKBAR_H - 16) // 88)
            cols = max(1, (self.app.W - 20) // 82)
            col = max(0, min(cols - 1, int(round((ic["x"] - 6) / 82.0))))
            row = max(0, min(rows - 1, int(round((ic["y"] - 8) / 88.0))))
            ic["x"] = 6 + col * 82
            ic["y"] = 8 + row * 88
            self.drag_icon = None
            self.redraw_icons()
        self._press = None
        self.drag_icon = None

    def _right(self, e):
        ic = self._hit(e.x, e.y)
        rx = e.x_root - self.app.root.winfo_rootx()
        ry = e.y_root - self.app.root.winfo_rooty()
        if ic:
            self.selected = ic["id"]
            self.redraw_icons()
            items = [
                dict(label="打开", cmd=lambda: self.open_icon(ic)),
                dict(sep=True),
                dict(label="删除", cmd=lambda: self.delete_icon(ic)),
                dict(sep=True),
                dict(label="属性", cmd=lambda: self.props_icon(ic)),
            ]
        else:
            self.selected = None
            self.redraw_icons()
            items = [
                dict(label="排列图标", sub=[
                    dict(label="名称", cmd=self.rearrange),
                    dict(label="自动排列", checked=True, cmd=self.rearrange),
                ]),
                dict(label="刷新", cmd=self.refresh),
                dict(sep=True),
                dict(label="新建", sub=[
                    dict(label="文本文档", icon="txt", cmd=self.new_textfile),
                ]),
                dict(sep=True),
                dict(label="属性", icon="display", cmd=lambda: self.app.open_app("display")),
            ]
        self.app.show_menu(items, rx, ry)

    def delete_icon(self, ic):
        if not ic["id"].startswith("file:"):
            self.app.msgbox("删除文件", "无法删除此项目。\n\n该项目是系统项目，不能删除。", "error")
            return
        p = ic.get("file")
        try:
            if p and os.path.exists(p):
                os.remove(p)
                self.app.recycle_bin.append(os.path.basename(p))
        except Exception:
            pass
        self.selected = None
        self.reload_icons()

    def props_icon(self, ic):
        kind = "文件" if ic["id"].startswith("file:") else "系统项目"
        extra = "\n位置: " + ic.get("file", "") if ic.get("file") else ""
        self.app.msgbox(ic["label"] + " 属性", "名称: %s\n类型: %s%s" % (ic["label"], kind, extra), "info")

    def new_textfile(self):
        ddir = self.app.desk_dir()
        try:
            os.makedirs(ddir, exist_ok=True)
        except Exception:
            pass
        base = "新建文本文档"
        name = base + ".txt"
        k = 1
        while os.path.exists(os.path.join(ddir, name)):
            k += 1
            name = "%s (%d).txt" % (base, k)
        try:
            with open(os.path.join(ddir, name), "w", encoding="utf-8") as fh:
                fh.write("")
        except Exception:
            return
        self.reload_icons()

    def rearrange(self):
        self.reload_icons()

    def refresh(self):
        self.draw_wallpaper()
        self.reload_icons()

    def set_wallpaper(self, kind):
        self.wallpaper = kind
        self.draw_wallpaper()
        self.redraw_icons()
        self.app.persist()

# ---------------------------------------------------------------- shared helpers
def read_text_file(path):
    for enc in ("utf-8", "gbk", "latin-1"):
        try:
            with open(path, "r", encoding=enc) as fh:
                return fh.read()
        except UnicodeDecodeError:
            continue
        except Exception:
            return None
    return None


def write_text_file(path, text):
    try:
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        return True
    except Exception:
        return False


class XPTabs(tk.Frame):
    def __init__(self, parent, bg="#ECE9D8"):
        super().__init__(parent, bg=bg)
        self.bg = bg
        self.head = tk.Frame(self, bg=bg)
        self.body = tk.Frame(self, bg="#FFFFFF", highlightbackground="#9A9A9A", highlightthickness=1)
        self.head.pack(side="top", anchor="w", padx=5, pady=(5, 0))
        self.body.pack(side="top", fill="both", expand=True, padx=5, pady=(0, 5))
        self.tabs = []
        self.pages = []
        self.cur = -1

    def add(self, title, page):
        idx = len(self.tabs)
        lb = tk.Label(self.head, text=title, font=F(9), padx=12, pady=3, bd=1, relief="raised")
        lb.pack(side="left", padx=(0, 2))
        lb.bind("<Button-1>", lambda e, i=idx: self.select(i))
        page.place(in_=self.body, x=0, y=0, relwidth=1.0, relheight=1.0)
        self.tabs.append(lb)
        self.pages.append(page)
        if idx == 0:
            self.select(0)

    def select(self, i):
        if i == self.cur:
            return
        self.cur = i
        for j, lb in enumerate(self.tabs):
            if j == i:
                lb.configure(bg="#FFFFFF", relief="flat")
            else:
                lb.configure(bg="#DDD9C9", relief="raised")
        for j, pg in enumerate(self.pages):
            if j == i:
                pg.lift()
                pg.place_configure(x=0, y=0, relwidth=1.0, relheight=1.0)
            else:
                pg.place_forget()
        self.pages[i].lift()


class TaskPanel(tk.Canvas):
    """XP explorer left task pane."""

    def __init__(self, parent, width=180):
        super().__init__(parent, width=width, highlightthickness=0, bd=0, bg="#6F9BE0")
        self.pw = width
        self.sections = []
        self.hits = []
        self.bind("<Button-1>", self._click)
        self.bind("<Motion>", self._motion)
        self.hover = None

    def set_sections(self, sections):
        self.sections = sections
        self.hits = []
        self.hover = None
        self.draw()

    def draw(self):
        c = self
        c.delete("all")
        W = self.pw
        # background gradient
        for y in range(0, 700, 2):
            c.create_line(0, y, W, y, fill=lerp("#8FB4EC", "#5E8FDC", min(1.0, y / 600.0)), width=2)
        y = 8
        self.hits = []
        for title, style, links in self.sections:
            # header bar
            if style == "sys":
                stops = [(0.0, "#5AA0F5"), (0.4, "#3479E6"), (1.0, "#2158C6")]
                tcol = "#FFFFFF"
            else:
                stops = [(0.0, "#FCD98A"), (0.4, "#F3B858"), (1.0, "#DD9A32")]
                tcol = "#3A2A00"
            hh = 24
            for i in range(hh):
                c.create_line(8, y + i, W - 8, y + i, fill=grad_color(stops, i / float(hh - 1)))
            c.create_text(16, y + hh // 2, text=title, anchor="w", fill=tcol, font=F(9, True))
            y += hh
            # white card
            card_top = y
            lines = []
            for text, cb in links:
                lines.append((text, cb))
            ch = 10 + len(lines) * 19 + 6
            c.create_rectangle(8, card_top, W - 8, card_top + ch, fill="#FFFFFF", outline="#A8C0E4")
            yy = card_top + 6
            for text, cb in lines:
                item = dict(y0=yy, y1=yy + 18, x0=10, x1=W - 10, cb=cb, text=text)
                self.hits.append(item)
                hov = self.hover is item
                bc = "#2F71CD" if hov else "#1A50B0"
                c.create_text(16, yy + 9, text=text, anchor="w", fill=bc, font=F(9))
                if cb:
                    f = _font_obj(F(9))
                    tw = f.measure(text)
                    c.create_line(16, yy + 15, 16 + tw, yy + 15, fill=bc)
                yy += 19
            y = card_top + ch + 10
        self.configure(scrollregion=(0, 0, W, max(y + 10, 600)))

    def _hit(self, x, y):
        for h in self.hits:
            if h["x0"] <= x <= h["x1"] and h["y0"] <= y <= h["y1"]:
                return h
        return None

    def _motion(self, e):
        h = self._hit(e.x, e.y)
        if h is not self.hover:
            self.hover = h
            self.configure(cursor="hand2" if (h and h.get("cb")) else "")
            self.draw()

    def _click(self, e):
        h = self._hit(e.x, e.y)
        if h and h.get("cb"):
            h["cb"]()


# ---------------------------------------------------------------- notepad
def build_notepad(win, opts):
    app = win.app
    st = {"path": opts.get("path"), "dirty": False, "name": opts.get("name") or "无标题"}
    wrap_mode = [opts.get("wrap", "none")]
    show_stat = [True]

    def update_title():
        name = os.path.basename(st["path"]) if st["path"] else st["name"]
        win.set_title(name + " - 记事本")

    body = tk.Frame(win.content, bg="#ECE9D8")
    holder = tk.Frame(body, bg="#7F9DB9")
    text = tk.Text(holder, bg="#FFFFFF", fg="#000000", font=F(11), relief="flat", bd=0, undo=True,
                   wrap=wrap_mode[0], insertbackground="#000000", selectbackground="#316AC5",
                   selectforeground="#FFFFFF", padx=3, pady=2, highlightthickness=0)
    ys = tk.Scrollbar(holder, command=text.yview, width=15)
    xs = tk.Scrollbar(body, command=text.xview, orient="horizontal", width=15)
    text.configure(yscrollcommand=ys.set, xscrollcommand=xs.set)
    ys.pack(side="right", fill="y", padx=(1, 0), pady=1)
    text.pack(side="left", fill="both", expand=True, padx=1, pady=1)

    status = tk.Frame(win.content, bg="#ECE9D8", height=22)
    stat_lbl = tk.Label(status, text="第 1 行，第 1 列", bg="#ECE9D8", fg="#333333", font=F(8), anchor="e")
    stat_lbl.pack(side="right", padx=10, pady=2)

    def insert_time():
        text.insert("insert", time.strftime("%H:%M %Y/%m/%d"))

    def cursor_pos(e=None):
        ln, col = text.index("insert").split(".")
        stat_lbl.configure(text="第 %d 行，第 %d 列" % (int(ln), int(col) + 1))

    def on_mod(e=None):
        if text.edit_modified():
            st["dirty"] = True
            text.edit_modified(False)

    def text_right(e):
        rx = e.x_root - app.root.winfo_rootx()
        ry = e.y_root - app.root.winfo_rooty()

        def cut():
            try:
                text.event_generate("<<Cut>>")
            except Exception:
                pass

        def copy():
            try:
                text.event_generate("<<Copy>>")
            except Exception:
                pass

        def paste():
            try:
                text.event_generate("<<Paste>>")
            except Exception:
                pass

        app.show_menu([
            dict(label="剪切", shortcut="Ctrl+X", cmd=cut),
            dict(label="复制", shortcut="Ctrl+C", cmd=copy),
            dict(label="粘贴", shortcut="Ctrl+V", cmd=paste),
            dict(sep=True),
            dict(label="全选", shortcut="Ctrl+A", cmd=lambda: text.tag_add("sel", "1.0", "end")),
            dict(label="删除", shortcut="Del", cmd=lambda: text.delete("insert", "insert +1c")),
        ], rx, ry)

    text.bind("<<Modified>>", on_mod)
    text.bind("<KeyRelease>", cursor_pos)
    text.bind("<ButtonRelease-1>", cursor_pos)
    text.bind("<Button-3>", text_right)

    def load_into(t, path):
        text.delete("1.0", "end")
        if t:
            text.insert("1.0", t)
        st["path"] = path
        st["dirty"] = False
        text.edit_modified(False)
        text.edit_reset()
        update_title()
        cursor_pos()

    def save_to(path):
        if write_text_file(path, text.get("1.0", "end-1c")):
            st["path"] = path
            st["dirty"] = False
            update_title()
            return True
        msgbox(app, "记事本", "无法保存文件：\n" + path, "error")
        return False

    def save_as(after=None):
        d = os.path.dirname(st["path"]) if st["path"] else app.doc_dir()

        def ok(p):
            if save_to(p) and after:
                after()

        file_dialog(app, "另存为", init_dir=d, init_file=os.path.basename(st["path"] or "无标题.txt"),
                    on_ok=ok, mode="save")

    def save(after=None):
        if st["path"]:
            if save_to(st["path"]) and after:
                after()
        else:
            save_as(after)

    def confirm_discard(then):
        if not st["dirty"]:
            then()
            return
        name = os.path.basename(st["path"]) if st["path"] else st["name"]

        def done(r):
            if r == "yes":
                save(then)
            elif r == "no":
                then()

        msgbox(app, "记事本", "是否保存对“%s”的更改？" % name, "warn",
               buttons=[("是", "yes", True), ("否", "no", False), ("取消", "cancel", False)], on_result=done)

    def new():
        def go():
            text.delete("1.0", "end")
            st["path"] = None
            st["dirty"] = False
            text.edit_modified(False)
            update_title()

        confirm_discard(go)

    def open_():
        def go():
            d = os.path.dirname(st["path"]) if st["path"] else app.doc_dir()

            def ok(p):
                t = read_text_file(p)
                if t is None:
                    msgbox(app, "记事本", "无法读取文件：\n" + p, "error")
                    return
                load_into(t, p)

            file_dialog(app, "打开", init_dir=d, on_ok=ok, mode="open")

        confirm_discard(go)

    def toggle_wrap():
        wrap_mode[0] = "word" if wrap_mode[0] == "none" else "none"
        text.configure(wrap=wrap_mode[0])
        if wrap_mode[0] == "word":
            xs.pack_forget()
        else:
            xs.pack(side="bottom", fill="x", padx=1, pady=1)

    def cycle_font():
        cur = text.cget("font")
        opts_list = [F(11), F(13), F(16), F(9)]
        try:
            idx = opts_list.index(cur) if isinstance(cur, tuple) else -1
        except Exception:
            idx = -1
        nxt = opts_list[(idx + 1) % len(opts_list)]
        text.configure(font=nxt)

    def toggle_status():
        show_stat[0] = not show_stat[0]
        if show_stat[0]:
            status.pack(side="bottom", fill="x")
        else:
            status.pack_forget()

    def before_close():
        if not st["dirty"]:
            return True
        name = os.path.basename(st["path"]) if st["path"] else st["name"]

        def done(r):
            if r == "yes":
                def go():
                    st["dirty"] = False
                    win.close()
                save(go)
            elif r == "no":
                st["dirty"] = False
                win.close()

        msgbox(app, "记事本", "是否保存对“%s”的更改？" % name, "warn",
               buttons=[("是", "yes", True), ("否", "no", False), ("取消", "cancel", False)], on_result=done)
        return False

    win.before_close = before_close

    def menus_files():
        return [
            dict(label="新建(N)", shortcut="Ctrl+N", cmd=new),
            dict(label="打开(O)...", shortcut="Ctrl+O", cmd=open_),
            dict(label="保存(S)", shortcut="Ctrl+S", cmd=save),
            dict(label="另存为(A)...", shortcut="Ctrl+Shift+S", cmd=save_as),
            dict(sep=True),
            dict(label="退出(X)", shortcut="Alt+F4", cmd=win.close),
        ]

    def menus_edit():
        return [
            dict(label="撤销(U)", shortcut="Ctrl+Z", cmd=lambda: text.event_generate("<<Undo>>")),
            dict(sep=True),
            dict(label="剪切(T)", shortcut="Ctrl+X", cmd=lambda: text.event_generate("<<Cut>>")),
            dict(label="复制(C)", shortcut="Ctrl+C", cmd=lambda: text.event_generate("<<Copy>>")),
            dict(label="粘贴(P)", shortcut="Ctrl+V", cmd=lambda: text.event_generate("<<Paste>>")),
            dict(label="删除(L)", shortcut="Del", cmd=lambda: text.delete("sel.first", "sel.last") if text.tag_ranges("sel") else None),
            dict(sep=True),
            dict(label="全选(A)", shortcut="Ctrl+A", cmd=lambda: text.tag_add("sel", "1.0", "end")),
            dict(label="时间/日期(D)", shortcut="F5", cmd=insert_time),
        ]

    def menus_format():
        return [
            dict(label="自动换行(W)", checked=wrap_mode[0] == "word", cmd=toggle_wrap),
            dict(label="切换字号(F)", shortcut="Ctrl+滚轮", cmd=cycle_font),
        ]

    def menus_view():
        return [dict(label="状态栏(S)", checked=show_stat[0], cmd=toggle_status)]

    MenuBar(win.content, win, [
        ("文件(F)", menus_files),
        ("编辑(E)", menus_edit),
        ("格式(O)", menus_format),
        ("查看(V)", menus_view),
        ("帮助(H)", [dict(label="关于记事本", cmd=lambda: msgbox(
            app, "关于记事本",
            "Windows XP 记事本（Python 复刻版）\n\n版本 5.1 (Build 2600)\n单文件 tkinter 实现：支持新建、打开、保存、\n撤销、查找替换之外的常用编辑功能。", "info"))]),
    ])
    status.pack(side="bottom", fill="x")
    body.pack(side="top", fill="both", expand=True)
    holder.pack(side="top", fill="both", expand=True)
    if wrap_mode[0] == "none":
        xs.pack(side="bottom", fill="x", padx=1, pady=(1, 1))

    text.bind("<Control-n>", lambda e: (new(), "break")[1])
    text.bind("<Control-o>", lambda e: (open_(), "break")[1])
    text.bind("<Control-s>", lambda e: (save(), "break")[1])
    text.bind("<Control-Shift-KeyPress-S>", lambda e: (save_as(), "break")[1])
    text.bind("<Control-Shift-KeyPress-s>", lambda e: (save_as(), "break")[1])
    text.bind("<F5>", lambda e: (insert_time(), "break")[1])
    text.bind("<Control-MouseWheel>", lambda e: (cycle_font(), "break")[1])

    if opts.get("text"):
        load_into(opts["text"], opts.get("path"))
        st["dirty"] = False
    elif st["path"]:
        t = read_text_file(st["path"])
        if t is not None:
            load_into(t, st["path"])
        else:
            st["path"] = None
            update_title()
    else:
        update_title()
        st["dirty"] = False
    text.edit_modified(False)
    text.after(60, text.focus_set)


# ---------------------------------------------------------------- calculator
def build_calc(win, opts):
    app = win.app
    st = {"acc": None, "op": None, "disp": "0", "fresh": True, "mem": 0.0, "err": False}
    dframe = tk.Frame(win.content, bg="#7F9DB9")
    disp = tk.Label(dframe, text="0", bg="#FFFFFF", fg="#000000", font=F(14, True),
                    anchor="e", padx=6, relief="flat")

    def show():
        disp.configure(text=st["disp"])

    def fmt(v):
        if v != v or v in (float("inf"), float("-inf")):
            return None
        if abs(v) < 1e16 and abs(v - round(v)) < 1e-9:
            return str(int(round(v)))
        return "%.12g" % v

    def cur():
        try:
            return float(st["disp"])
        except Exception:
            return 0.0

    def error(msg="除数不能为零。"):
        st["err"] = True
        st["disp"] = msg
        st["acc"] = None
        st["op"] = None
        st["fresh"] = True
        show()

    def compute(a, op, b):
        if op == "+":
            return a + b
        if op == "-":
            return a - b
        if op == "*":
            return a * b
        if op == "/":
            if b == 0:
                return None
            return a / b
        return b

    def digit(d):
        if st["err"]:
            return
        if st["fresh"]:
            st["disp"] = d
            st["fresh"] = False
        else:
            if len(st["disp"].replace("-", "").replace(".", "")) >= 16:
                return
            st["disp"] = d if st["disp"] == "0" else st["disp"] + d
        show()

    def dot():
        if st["err"]:
            return
        if st["fresh"]:
            st["disp"] = "0."
            st["fresh"] = False
        elif "." not in st["disp"]:
            st["disp"] += "."
        show()

    def set_op(op):
        if st["err"]:
            return
        v = cur()
        if st["op"] is not None and not st["fresh"]:
            r = compute(st["acc"], st["op"], v)
            if r is None:
                error()
                return
            st["acc"] = r
            st["disp"] = fmt(r)
        else:
            st["acc"] = v
        st["op"] = op
        st["fresh"] = True
        show()

    def equals():
        if st["err"] or st["op"] is None:
            return
        r = compute(st["acc"], st["op"], cur())
        if r is None:
            error()
            return
        st["disp"] = fmt(r)
        st["acc"] = None
        st["op"] = None
        st["fresh"] = True
        show()

    def do_clear():
        st.update(acc=None, op=None, disp="0", fresh=True, err=False)
        show()

    def do_ce():
        if st["err"]:
            do_clear()
            return
        st["disp"] = "0"
        st["fresh"] = True
        show()

    def back():
        if st["err"] or st["fresh"]:
            return
        d = st["disp"][:-1]
        if d in ("", "-"):
            d = "0"
        st["disp"] = d
        show()

    def negate():
        if st["err"] or st["disp"] == "0":
            return
        st["disp"] = st["disp"][1:] if st["disp"].startswith("-") else "-" + st["disp"]
        show()

    def sqrt_():
        if st["err"]:
            return
        v = cur()
        if v < 0:
            error("函数输入无效。")
            return
        st["disp"] = fmt(math.sqrt(v))
        st["fresh"] = True
        show()

    def inv():
        if st["err"]:
            return
        v = cur()
        if v == 0:
            error()
            return
        st["disp"] = fmt(1.0 / v)
        st["fresh"] = True
        show()

    def percent():
        if st["err"]:
            return
        v = cur()
        if st["op"] in ("+", "-") and st["acc"] is not None:
            r = st["acc"] * v / 100.0
        elif st["op"] in ("*", "/"):
            r = v / 100.0
        else:
            r = 0.0
            st["acc"] = 0.0
        st["disp"] = fmt(r)
        st["fresh"] = True
        show()

    def mem(kind):
        if st["err"] and kind in ("MS", "M+"):
            return
        if kind == "MC":
            st["mem"] = 0.0
        elif kind == "MR":
            st["disp"] = fmt(st["mem"])
            st["fresh"] = True
            show()
        elif kind == "MS":
            st["mem"] = cur()
        elif kind == "M+":
            st["mem"] += cur()

    # display box with sunken border
    dframe.pack(fill="x", padx=8, pady=(8, 2))
    disp.pack(fill="x", padx=1, pady=1)

    grid = tk.Frame(win.content, bg="#ECE9D8")
    grid.pack(padx=8, pady=(2, 8))
    BW, BH = 47, 28
    DCOL = "#00008B"
    OCOL = "#B22222"

    def wrap_cmd(fn):
        def g():
            fn()
            try:
                win.canvas.focus_set()
            except Exception:
                pass
        return g

    def mk(lab):
        if lab.isdigit():
            return XPButton(grid, lab, command=wrap_cmd(lambda: digit(lab)), width=BW, height=BH,
                            font=F(10, True), fg=DCOL)
        if lab == ".":
            return XPButton(grid, lab, command=wrap_cmd(dot), width=BW, height=BH, font=F(10, True), fg=DCOL)
        table = {
            "+": lambda: set_op("+"), "-": lambda: set_op("-"), "*": lambda: set_op("*"), "/": lambda: set_op("/"),
            "=": equals, "√": sqrt_, "%": percent, "1/x": inv, "±": negate, "C": do_clear, "CE": do_ce,
            "←": back, "MC": lambda: mem("MC"), "MR": lambda: mem("MR"), "MS": lambda: mem("MS"), "M+": lambda: mem("M+"),
        }
        fg = DCOL if lab in ("±", "MC", "MR", "MS", "M+") or len(lab) > 2 else OCOL
        font = F(8, True) if len(lab) > 2 else F(10, True)
        return XPButton(grid, lab, command=wrap_cmd(table[lab]), width=BW, height=BH, font=font, fg=fg)

    rows = [["MC", "MR", "MS", "M+"],
            ["←", "CE", "C", "±", "√"],
            ["7", "8", "9", "/", "%"],
            ["4", "5", "6", "*", "1/x"],
            ["1", "2", "3", "-"],
            ["0", ".", "=", "+"]]
    for r, row in enumerate(rows):
        for c, lab in enumerate(row):
            if r == 5 and lab == "0":
                b = mk("0")
                b.configure(width=BW * 2 + 2)
                b.cw = BW * 2 + 2
                b._redraw()
                b.grid(row=r + 1, column=0, columnspan=2, padx=1, pady=1)
                continue
            if r == 5 and lab == ".":
                mk(lab).grid(row=r + 1, column=2, padx=1, pady=1)
            elif r == 5 and lab == "=":
                mk(lab).grid(row=r + 1, column=3, padx=1, pady=1)
            elif r == 5 and lab == "+":
                mk(lab).grid(row=r + 1, column=4, padx=1, pady=1)
            else:
                mk(lab).grid(row=r + 1, column=c, padx=1, pady=1)

    def on_key(e):
        ch = e.char
        if ch.isdigit():
            digit(ch)
        elif ch == ".":
            dot()
        elif ch in "+-*/":
            set_op(ch)
        elif ch in "=\r":
            equals()
        elif e.keysym == "Escape":
            do_clear()
        elif e.keysym == "BackSpace":
            back()
        elif ch == "%":
            percent()

    win.canvas.bind("<Key>", on_key)
    win.content.bind("<Key>", on_key)
    win.canvas.focus_set()
    show()


# ---------------------------------------------------------------- minesweeper
def build_minesweeper(win, opts):
    app = win.app
    CELL = 20
    PAD = 8
    PANEL_Y = 8
    PANEL_H = 36
    FIELD_Y = PANEL_Y + PANEL_H + 6
    NUMCOL = {1: "#0000FF", 2: "#008000", 3: "#FF0000", 4: "#000080", 5: "#800000",
              6: "#008080", 7: "#000000", 8: "#808080"}
    LEVELS = {"初级": (9, 9, 10), "中级": (16, 16, 40), "高级": (30, 16, 99)}
    st = dict(level="初级", rows=9, cols=9, mines=10, cells=None, started=False, over=False,
              won=False, flags=0, opened=0, time=0, gen=0, counter_id=None, timer_id=None, board_w=0, newrec=False)

    def upd_title():
        b = app.ms_best.get(st["level"])
        win.set_title("扫雷 - %s（最佳: %s）" % (st["level"], ("%d 秒" % b) if b else "暂无"))

    def clear_best():
        if st["level"] in app.ms_best:
            del app.ms_best[st["level"]]
            app.persist(force=True)
        upd_title()
    board = tk.Canvas(win.content, bg="#C0C0C0", highlightthickness=0, bd=0)
    board.pack()
    win.content.configure(bg="#C0C0C0")

    def neighbors(r, c):
        out = []
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                if dr == 0 and dc == 0:
                    continue
                nr, nc = r + dr, c + dc
                if 0 <= nr < st["rows"] and 0 <= nc < st["cols"]:
                    out.append((nr, nc))
        return out

    def ledger(v):
        if v < 0:
            return "-" + "%02d" % min(99, -v)
        return "%03d" % min(999, v)

    def update_panel():
        if st["counter_id"] is not None:
            board.itemconfigure(st["counter_id"], text=ledger(st["mines"] - st["flags"]))
        if st["timer_id"] is not None:
            board.itemconfigure(st["timer_id"], text="%03d" % min(999, st["time"]))

    def draw_mine(x0, y0, tag):
        cx, cy = x0 + CELL / 2.0, y0 + CELL / 2.0
        for a in range(8):
            ang = a * math.pi / 4
            board.create_line(cx + 3.5 * math.cos(ang), cy + 3.5 * math.sin(ang),
                              cx + 7.5 * math.cos(ang), cy + 7.5 * math.sin(ang), fill="#000000", width=2, tags=tag)
        board.create_oval(cx - 4.5, cy - 4.5, cx + 4.5, cy + 4.5, fill="#000000", outline="", tags=tag)
        board.create_oval(cx - 3, cy - 3, cx - 1, cy - 1, fill="#FFFFFF", outline="", tags=tag)

    def draw_flag(x0, y0, tag, wrong=False):
        cx = x0 + CELL / 2.0
        board.create_line(cx, y0 + 4, cx, y0 + 15, fill="#000000", width=2, tags=tag)
        board.create_polygon(cx, y0 + 4, cx + 7, y0 + 7.5, cx, y0 + 11, fill="#E01010", outline="#800000", tags=tag)
        board.create_rectangle(cx - 5, y0 + 14, cx + 4, y0 + 17, fill="#000000", outline="", tags=tag)
        board.create_line(cx - 4, y0 + 15, cx + 4, y0 + 15, fill="#C0C0C0", tags=tag)
        if wrong:
            board.create_line(x0 + 3, y0 + 3, x0 + 17, y0 + 17, fill="#FF0000", width=2, tags=tag)
            board.create_line(x0 + 17, y0 + 3, x0 + 3, y0 + 17, fill="#FF0000", width=2, tags=tag)

    def draw_cell(r, c):
        tag = "c_%d_%d" % (r, c)
        board.delete(tag)
        x0 = PAD + c * CELL
        y0 = FIELD_Y + r * CELL
        x1 = x0 + CELL
        y1 = y0 + CELL
        cell = st["cells"][r][c]
        if not cell["open"]:
            board.create_rectangle(x0, y0, x1, y1, fill="#C0C0C0", outline="", tags=tag)
            board.create_line(x0 + 1, y0 + 1, x1 - 1, y0 + 1, fill="#FFFFFF", width=2, tags=tag)
            board.create_line(x0 + 1, y0 + 1, x0 + 1, y1 - 1, fill="#FFFFFF", width=2, tags=tag)
            board.create_line(x0 + 1, y1 - 1, x1 - 1, y1 - 1, fill="#808080", width=2, tags=tag)
            board.create_line(x1 - 1, y0 + 1, x1 - 1, y1 - 1, fill="#808080", width=2, tags=tag)
            if cell["flag"] == 1:
                if st["over"] and not cell["mine"] and not st["won"]:
                    draw_flag(x0, y0, tag, wrong=True)
                else:
                    draw_flag(x0, y0, tag)
            elif cell["flag"] == 2:
                board.create_text(x0 + CELL / 2, y0 + CELL / 2, text="?", fill="#000000",
                                  font=F(10, True), tags=tag)
            return
        if cell["exploded"]:
            board.create_rectangle(x0, y0, x1, y1, fill="#FF0000", outline="", tags=tag)
        else:
            board.create_rectangle(x0, y0, x1, y1, fill="#C0C0C0", outline="", tags=tag)
            board.create_line(x0, y1 - 1, x1 - 1, y1 - 1, fill="#A8A8A8", tags=tag)
            board.create_line(x1 - 1, y0, x1 - 1, y1 - 1, fill="#A8A8A8", tags=tag)
        if cell["mine"]:
            draw_mine(x0, y0, tag)
        elif cell["adj"] > 0:
            board.create_text(x0 + CELL / 2, y0 + CELL / 2, text=str(cell["adj"]),
                              fill=NUMCOL[cell["adj"]], font=F(9, True), tags=tag)

    def draw_face():
        board.delete("face")
        bw = st["board_w"]
        fx = bw // 2 - 15
        fy = 10
        s = 30
        board.create_rectangle(fx, fy, fx + s, fy + s, fill="#C0C0C0", outline="", tags="face")
        board.create_line(fx + 1, fy + 1, fx + s - 1, fy + 1, fill="#FFFFFF", width=2, tags="face")
        board.create_line(fx + 1, fy + 1, fx + 1, fy + s - 1, fill="#FFFFFF", width=2, tags="face")
        board.create_line(fx + 1, fy + s - 1, fx + s - 1, fy + s - 1, fill="#808080", width=2, tags="face")
        board.create_line(fx + s - 1, fy + 1, fx + s - 1, fy + s - 1, fill="#808080", width=2, tags="face")
        cx, cy = fx + s / 2.0, fy + s / 2.0
        board.create_oval(cx - 10, cy - 10, cx + 10, cy + 10, fill="#FFFF00", outline="#000000", width=1, tags="face")
        if st["won"]:
            board.create_rectangle(cx - 8, cy - 5, cx - 1, cy - 1, fill="#000000", outline="", tags="face")
            board.create_rectangle(cx + 1, cy - 5, cx + 8, cy - 1, fill="#000000", outline="", tags="face")
            board.create_line(cx - 1, cy - 3, cx + 1, cy - 3, fill="#000000", tags="face")
            board.create_arc(cx - 6, cy - 2, cx + 6, cy + 8, start=200, extent=140, style="arc", outline="#000000", tags="face")
        elif st["over"]:
            for dx in (-5, 5):
                board.create_line(cx + dx - 2, cy - 5, cx + dx + 2, cy - 1, fill="#000000", width=1, tags="face")
                board.create_line(cx + dx + 2, cy - 5, cx + dx - 2, cy - 1, fill="#000000", width=1, tags="face")
            board.create_arc(cx - 6, cy + 2, cx + 6, cy + 10, start=20, extent=140, style="arc", outline="#000000", tags="face")
        else:
            board.create_oval(cx - 5, cy - 4, cx - 3, cy - 2, fill="#000000", outline="", tags="face")
            board.create_oval(cx + 3, cy - 4, cx + 5, cy - 2, fill="#000000", outline="", tags="face")
            board.create_arc(cx - 6, cy - 4, cx + 6, cy + 7, start=200, extent=140, style="arc", outline="#000000", tags="face")

    def draw_all():
        board.delete("all")
        W = st["board_w"]
        H = FIELD_Y + st["rows"] * CELL + PAD
        bw = W
        # outer raised frame
        board.create_rectangle(0, 0, W, H, fill="#C0C0C0", outline="")
        board.create_line(1, H - 1, 1, 1, W - 1, 1, fill="#FFFFFF", width=2)
        board.create_line(W - 1, 1, W - 1, H - 1, 1, H - 1, fill="#808080", width=2)
        # panel
        px0, py0, px1, py1 = 6, 6, W - 6, 6 + PANEL_H - 6
        board.create_rectangle(px0, py0, px1, py1, fill="#C0C0C0", outline="")
        board.create_line(px0, py0, px1, py0, fill="#7B7B7B", width=2)
        board.create_line(px0, py0, px0, py1, fill="#7B7B7B", width=2)
        board.create_line(px0, py1, px1, py1, fill="#FFFFFF", width=2)
        board.create_line(px1, py0, px1, py1, fill="#FFFFFF", width=2)
        lx = 12
        board.create_rectangle(lx, 12, lx + 42, 34, fill="#000000", outline="#7B7B7B")
        st["counter_id"] = board.create_text(lx + 21, 23, text="000", fill="#FF1F1F", font=Fm(15, True))
        rx = bw - 12 - 42
        board.create_rectangle(rx, 12, rx + 42, 34, fill="#000000", outline="#7B7B7B")
        st["timer_id"] = board.create_text(rx + 21, 23, text="000", fill="#FF1F1F", font=Fm(15, True))
        draw_face()
        # sunken field frame
        board.create_line(PAD - 3, FIELD_Y - 3, W - PAD + 3, FIELD_Y - 3, fill="#7B7B7B", width=2)
        board.create_line(PAD - 3, FIELD_Y - 3, PAD - 3, H - PAD + 3, fill="#7B7B7B", width=2)
        board.create_line(PAD - 3, H - PAD + 3, W - PAD + 3, H - PAD + 3, fill="#FFFFFF", width=2)
        board.create_line(W - PAD + 3, FIELD_Y - 3, W - PAD + 3, H - PAD + 3, fill="#FFFFFF", width=2)
        for r in range(st["rows"]):
            for c in range(st["cols"]):
                draw_cell(r, c)
        update_panel()

    def place_mines(sr, sc):
        rows, cols, mines = st["rows"], st["cols"], st["mines"]
        spots = [(r, c) for r in range(rows) for c in range(cols) if abs(r - sr) > 1 or abs(c - sc) > 1]
        random.shuffle(spots)
        for r, c in spots[:mines]:
            st["cells"][r][c]["mine"] = True
        for r in range(rows):
            for c in range(cols):
                st["cells"][r][c]["adj"] = sum(1 for nr, nc in neighbors(r, c) if st["cells"][nr][nc]["mine"])

    def start_timer():
        g = st["gen"]

        def tick():
            if g != st["gen"] or st["over"] or not st["started"]:
                return
            st["time"] += 1
            update_panel()
            win.after(1000, tick)

        win.after(1000, tick)

    def open_cell(r, c):
        changed = []
        stack = [(r, c)]
        while stack:
            rr, cc = stack.pop()
            cell = st["cells"][rr][cc]
            if cell["open"] or cell["flag"] == 1:
                continue
            cell["open"] = True
            st["opened"] += 1
            changed.append((rr, cc))
            if cell["adj"] == 0 and not cell["mine"]:
                for nr, nc in neighbors(rr, cc):
                    ncell = st["cells"][nr][nc]
                    if not ncell["open"] and ncell["flag"] != 1:
                        stack.append((nr, nc))
        for rr, cc in changed:
            draw_cell(rr, cc)

    def lose(r, c):
        st["over"] = True
        st["gen"] += 1
        st["cells"][r][c]["exploded"] = True
        for rr in range(st["rows"]):
            for cc in range(st["cols"]):
                cell = st["cells"][rr][cc]
                if cell["mine"] and cell["flag"] != 1:
                    cell["open"] = True
        draw_all()

    def win_game():
        st["over"] = True
        st["won"] = True
        st["gen"] += 1
        for rr in range(st["rows"]):
            for cc in range(st["cols"]):
                cell = st["cells"][rr][cc]
                if cell["mine"]:
                    cell["flag"] = 1
                    cell["open"] = False
        st["flags"] = st["mines"]
        prev = app.ms_best.get(st["level"])
        st["newrec"] = bool(st["time"] > 0 and (prev is None or st["time"] < prev))
        if st["newrec"]:
            app.ms_best[st["level"]] = st["time"]
        app.persist(force=True)
        draw_all()
        upd_title()
        best = app.ms_best.get(st["level"])
        msgbox(app, "扫雷", "恭喜你获胜！\n\n难度: %s\n用时: %d 秒\n最佳纪录: %s%s" % (
            st["level"], st["time"], ("%d 秒" % best) if best else "暂无",
            "\n\n新纪录！" if st["newrec"] else ""), "info")

    def new_game(level=None):
        if level:
            st["level"] = level
        rows, cols, mines = LEVELS[st["level"]]
        st.update(rows=rows, cols=cols, mines=mines, started=False, over=False, won=False,
                  flags=0, opened=0, time=0)
        st["gen"] += 1
        st["cells"] = [[dict(mine=False, adj=0, open=False, flag=0, exploded=False) for _ in range(cols)]
                       for _ in range(rows)]
        bw = cols * CELL + 2 * PAD
        bh = FIELD_Y + rows * CELL + PAD
        st["board_w"] = bw
        board.configure(width=bw, height=bh)
        win._set_geo(win.geo[0], win.geo[1], bw + 6, bh + 22 + 33)
        st["newrec"] = False
        draw_all()
        upd_title()

    def on_left(e):
        bw = st["board_w"]
        if e.y < FIELD_Y:
            if bw // 2 - 20 <= e.x <= bw // 2 + 20 and 6 <= e.y <= 44:
                new_game()
            return
        if st["over"]:
            return
        r = (e.y - FIELD_Y) // CELL
        c = (e.x - PAD) // CELL
        if not (0 <= r < st["rows"] and 0 <= c < st["cols"]):
            return
        if not st["started"]:
            place_mines(r, c)
            st["started"] = True
            start_timer()
        cell = st["cells"][r][c]
        if cell["open"] or cell["flag"] == 1:
            return
        if cell["mine"]:
            lose(r, c)
            return
        open_cell(r, c)
        if st["opened"] >= st["rows"] * st["cols"] - st["mines"]:
            win_game()

    def on_right(e):
        if st["over"] or e.y < FIELD_Y:
            return
        r = (e.y - FIELD_Y) // CELL
        c = (e.x - PAD) // CELL
        if not (0 <= r < st["rows"] and 0 <= c < st["cols"]):
            return
        cell = st["cells"][r][c]
        if cell["open"]:
            return
        cell["flag"] = (cell["flag"] + 1) % 3
        st["flags"] = sum(1 for row in st["cells"] for cc in row if cc["flag"] == 1)
        draw_cell(r, c)
        update_panel()

    board.bind("<Button-1>", on_left)
    board.bind("<Button-3>", on_right)

    def level_items():
        return [dict(label="新游戏", shortcut="F2", cmd=lambda: new_game())] + [dict(sep=True)] + [
            dict(label=lv, checked=(st["level"] == lv), cmd=lambda l=lv: new_game(l)) for lv in ("初级", "中级", "高级")
        ] + [dict(sep=True), dict(label="清除最佳成绩", cmd=lambda: clear_best()), dict(label="退出", cmd=win.close)]

    MenuBar(win.content, win, [
        ("游戏", level_items),
        ("帮助", [dict(label="关于扫雷", cmd=lambda: msgbox(
            app, "关于扫雷", "扫雷（Python 复刻版）\n\n左键翻开方块，右键插旗/问号。\n翻开所有非雷方块即可获胜。\n\n最佳成绩："
            + "   ".join("%s %s" % (k, ("%d 秒" % app.ms_best[k]) if k in app.ms_best else "--") for k in ("初级", "中级", "高级"))
            + "\n（成绩随存档 winxp_save.json 保存）", "info"))]),
    ])
    win.canvas.bind("<F2>", lambda e: new_game())
    new_game()


# ---------------------------------------------------------------- paint
class ToolBtn(tk.Canvas):
    def __init__(self, parent, tool, cb, size=30):
        super().__init__(parent, width=size, height=size, bg="#ECE9D8", highlightthickness=0, bd=0)
        self.tool = tool
        self.cb = cb
        self.sel = False
        self.sz = size
        self.bind("<Button-1>", lambda e: cb(tool))
        self.draw()

    def draw(self):
        c = self
        s = self.sz
        c.delete("all")
        if self.sel:
            c.create_rectangle(0, 0, s - 1, s - 1, fill="#D8D4C4", outline="#8A8A8A")
            c.create_line(1, s - 2, s - 2, s - 2, fill="#FFFFFF")
        else:
            c.create_rectangle(1, 1, s - 2, s - 2, fill="#ECE9D8", outline="#FFFFFF")
            c.create_line(s - 1, 1, s - 1, s - 1, 0, s - 1, fill="#808080")
        t = self.tool
        if t == "pencil":
            c.create_line(9, 21, 20, 10, fill="#E8A020", width=4)
            c.create_polygon(21, 7, 24, 6, 23, 9, fill="#555555", outline="")
            c.create_polygon(5, 25, 8, 18, 12, 22, fill="#333333", outline="")
        elif t == "brush":
            c.create_line(11, 19, 21, 9, fill="#9A6A2E", width=5)
            c.create_oval(5, 19, 13, 26, fill="#222222", outline="")
        elif t == "eraser":
            c.create_polygon(7, 20, 15, 11, 23, 17, 15, 25, fill="#F4A6B8", outline="#8A4A5A")
            c.create_line(11, 15, 19, 21, fill="#8A4A5A")
        elif t == "line":
            c.create_line(7, 22, 22, 8, fill="#000000", width=2)
        elif t == "rect":
            c.create_rectangle(7, 10, 22, 22, outline="#000000", width=2)
        elif t == "ellipse":
            c.create_oval(6, 11, 23, 22, outline="#000000", width=2)


PAINT_PALETTE = ["#000000", "#808080", "#800000", "#808000", "#008000", "#008080", "#000080", "#800080",
                 "#808040", "#004040", "#0080FF", "#004080", "#8000FF", "#804000",
                 "#FFFFFF", "#C0C0C0", "#FF0000", "#FFFF00", "#00FF00", "#00FFFF", "#0000FF", "#FF00FF",
                 "#FFFF80", "#00FF80", "#80FFFF", "#8080FF", "#FF0080", "#FF8040"]


def build_paint(win, opts):
    app = win.app
    CW, CH = 620, 440
    st = dict(tool="pencil", fg="#000000", bg="#FFFFFF", width=1, ops=[], start=None, pts=None, preview=None)
    tool_btns = {}

    # palette bar
    pal = tk.Canvas(win.content, height=46, bg="#ECE9D8", highlightthickness=0, bd=0)

    left = tk.Frame(win.content, bg="#ECE9D8", width=66)
    body = tk.Frame(win.content, bg="#ECE9D8")
    holder = tk.Frame(body, bg="#808080")
    cv = tk.Canvas(holder, bg="#FFFFFF", width=CW, height=CH, highlightthickness=0, bd=0)
    cv.pack(padx=1, pady=1)

    status = tk.Frame(win.content, bg="#ECE9D8", height=22)
    stat_lbl = tk.Label(status, text="对于帮助，请按 F1 键", bg="#ECE9D8", fg="#333333", font=F(8), anchor="w")
    stat_lbl.pack(side="left", padx=8, pady=2)

    def set_tool(t):
        st["tool"] = t
        for k, b in tool_btns.items():
            b.sel = (k == t)
            b.draw()

    tools = [("pencil", "铅笔"), ("brush", "刷子"), ("eraser", "橡皮"), ("line", "直线"),
             ("rect", "矩形"), ("ellipse", "椭圆")]
    tg = tk.Frame(left, bg="#ECE9D8")
    tg.pack(side="top", padx=4, pady=(2, 2))
    for i, (t, _name) in enumerate(tools):
        b = ToolBtn(tg, t, set_tool)
        b.grid(row=i // 2, column=i % 2, padx=1, pady=1)
        tool_btns[t] = b
    tool_btns["pencil"].sel = True

    wf = tk.Frame(left, bg="#ECE9D8")
    wf.pack(side="top", padx=4, pady=4)
    tk.Label(wf, text="线宽", bg="#ECE9D8", font=F(8)).pack(side="top")
    wrow = tk.Frame(wf, bg="#ECE9D8")
    wrow.pack(side="top")
    wbtns = []

    def set_width(w):
        st["width"] = w
        for i, b in enumerate(wbtns):
            b.default = (i + 1 == w)
            b._redraw()

    for i in range(1, 6):
        b = XPButton(wrow, str(i), command=lambda w=i: set_width(w), width=22, height=20,
                     font=F(8), pad=2, default=(i == 1))
        b.grid(row=(i - 1) // 3, column=(i - 1) % 3, padx=1, pady=1)
        wbtns.append(b)

    left.pack(side="left", fill="y", padx=(4, 2), pady=4)
    status.pack(side="bottom", fill="x")
    pal.pack(side="bottom", fill="x", padx=4, pady=(0, 2))
    body.pack(side="left", fill="both", expand=True, padx=(0, 6), pady=4)
    holder.pack(side="top", anchor="nw")

    # --- ops
    def style(tool):
        if tool == "pencil":
            return st["fg"], 1, False
        if tool == "brush":
            return st["fg"], st["width"] * 3, False
        if tool == "eraser":
            return "#FFFFFF", 8 + st["width"], True
        return st["fg"], st["width"], False

    def render_op(op):
        t = op["t"]
        if t == "free":
            pts = op["pts"]
            if len(pts) == 1:
                r = op["w"] / 2.0
                cv.create_oval(pts[0][0] - r, pts[0][1] - r, pts[0][0] + r, pts[0][1] + r,
                               fill=op["col"], outline=op["col"], tags=("draw",))
            for i in range(1, len(pts)):
                cv.create_line(pts[i - 1][0], pts[i - 1][1], pts[i][0], pts[i][1], fill=op["col"],
                               width=op["w"], capstyle="round", tags=("draw",))
        elif t == "line":
            cv.create_line(op["a"][0], op["a"][1], op["b"][0], op["b"][1], fill=op["col"],
                           width=op["w"], tags=("draw",))
        elif t == "rect":
            cv.create_rectangle(op["a"][0], op["a"][1], op["b"][0], op["b"][1], outline=op["col"],
                                width=op["w"], tags=("draw",))
        elif t == "oval":
            cv.create_oval(op["a"][0], op["a"][1], op["b"][0], op["b"][1], outline=op["col"],
                           width=op["w"], tags=("draw",))

    def redraw_all():
        cv.delete("draw")
        for op in st["ops"]:
            render_op(op)

    def cpos(e):
        return max(0, min(CW - 1, e.x)), max(0, min(CH - 1, e.y))

    def on_press(e):
        x, y = cpos(e)
        st["start"] = (x, y)
        st["pts"] = [(x, y)]

    def on_drag(e):
        if st["start"] is None:
            return
        x, y = cpos(e)
        tool = st["tool"]
        col, w, _erase = style(tool)
        stat_lbl.configure(text="%d, %d" % (x, y))
        if tool in ("pencil", "brush", "eraser"):
            px, py = st["pts"][-1]
            if (px, py) != (x, y):
                cv.create_line(px, py, x, y, fill=col, width=w, capstyle="round", tags=("draw",))
                st["pts"].append((x, y))
        else:
            x0, y0 = st["start"]
            if st["preview"] is not None:
                cv.delete(st["preview"])
            if tool == "line":
                it = cv.create_line(x0, y0, x, y, fill=col, width=w, tags=("preview",))
            elif tool == "rect":
                it = cv.create_rectangle(min(x0, x), min(y0, y), max(x0, x), max(y0, y), outline=col, width=w,
                                         tags=("preview",))
            else:
                it = cv.create_oval(min(x0, x), min(y0, y), max(x0, x), max(y0, y), outline=col, width=w,
                                    tags=("preview",))
            st["preview"] = it

    def on_release(e):
        if st["start"] is None:
            return
        x, y = cpos(e)
        tool = st["tool"]
        x0, y0 = st["start"]
        col, w, _erase = style(tool)
        if tool in ("pencil", "brush", "eraser"):
            pts = st["pts"] if st["pts"] else [(x0, y0)]
            op = dict(t="free", pts=pts, col=col, w=w)
            # live items already drawn; if single click draw dot
            if len(pts) == 1 and (x0, y0) == (x, y):
                render_op(op)
            st["ops"].append(op)
        else:
            cv.delete("preview")
            st["preview"] = None
            if tool == "line":
                if (x0, y0) == (x, y):
                    st["start"] = None
                    return
                op = dict(t="line", a=(x0, y0), b=(x, y), col=col, w=w)
            else:
                pa = (min(x0, x), min(y0, y))
                pb = (max(x0, x), max(y0, y))
                if pa == pb:
                    st["start"] = None
                    return
                op = dict(t="rect" if tool == "rect" else "oval", a=pa, b=pb, col=col, w=w)
            st["ops"].append(op)
            render_op(op)
        st["start"] = None
        st["pts"] = None

    cv.bind("<Button-1>", on_press)
    cv.bind("<B1-Motion>", on_drag)
    cv.bind("<ButtonRelease-1>", on_release)
    cv.bind("<Motion>", lambda e: stat_lbl.configure(text="%d, %d" % (e.x, e.y)) if e.x < CW else None)

    # --- palette
    def draw_pal():
        pal.delete("all")
        for i, col in enumerate(PAINT_PALETTE):
            r = i // 14
            c = i % 14
            x0 = 8 + c * 18
            y0 = 5 + r * 18
            pal.create_rectangle(x0, y0, x0 + 16, y0 + 16, fill=col, outline="#8A8A8A")
            if col == st["fg"]:
                pal.create_rectangle(x0 - 1, y0 - 1, x0 + 17, y0 + 17, outline="#FF0000", width=2)
        # fg / bg indicator
        ix = 8 + 14 * 18 + 40
        pal.create_rectangle(ix + 12, 14, ix + 34, 36, fill=st["bg"], outline="#555555")
        pal.create_rectangle(ix, 6, ix + 22, 28, fill=st["fg"], outline="#555555")
        pal.create_text(ix + 60, 21, text="前景/背景", anchor="w", fill="#444444", font=F(8))

    def pal_click(e):
        idx = None
        if e.x >= 8 and e.x < 8 + 14 * 18 and e.y >= 5 and e.y < 5 + 36:
            c = (e.x - 8) // 18
            r = (e.y - 5) // 18
            idx = r * 14 + c
        if idx is not None and 0 <= idx < len(PAINT_PALETTE):
            st["fg"] = PAINT_PALETTE[idx]
            draw_pal()

    def pal_rclick(e):
        if e.x >= 8 and e.x < 8 + 14 * 18 and e.y >= 5 and e.y < 5 + 36:
            c = (e.x - 8) // 18
            r = (e.y - 5) // 18
            idx = r * 14 + c
            if 0 <= idx < len(PAINT_PALETTE):
                st["bg"] = PAINT_PALETTE[idx]
                draw_pal()

    pal.bind("<Button-1>", pal_click)
    pal.bind("<Button-3>", pal_rclick)

    def clear_all():
        st["ops"] = []
        cv.delete("draw")
        cv.delete("preview")

    def undo():
        if st["ops"]:
            st["ops"].pop()
            redraw_all()

    def do_save():
        try:
            from PIL import Image, ImageDraw
        except Exception:
            msgbox(app, "画图", "当前环境未安装 Pillow，无法导出 PNG。\n（.py 文件本身不依赖 Pillow，其余功能正常）", "error")
            return

        def ok(path):
            img = Image.new("RGB", (CW, CH), "white")
            d = ImageDraw.Draw(img)
            for op in st["ops"]:
                t = op["t"]
                if t == "free":
                    pts = op["pts"]
                    if len(pts) == 1:
                        r = max(1, op["w"] / 2.0)
                        d.ellipse([pts[0][0] - r, pts[0][1] - r, pts[0][0] + r, pts[0][1] + r], fill=op["col"])
                    else:
                        d.line([tuple(p) for p in pts], fill=op["col"], width=op["w"], joint="curve")
                elif t == "line":
                    d.line([op["a"], op["b"]], fill=op["col"], width=op["w"])
                elif t == "rect":
                    d.rectangle([op["a"], op["b"]], outline=op["col"], width=op["w"])
                elif t == "oval":
                    d.ellipse([op["a"], op["b"]], outline=op["col"], width=op["w"])
            try:
                img.save(path)
            except Exception as ex:
                msgbox(app, "画图", "保存失败：%s" % ex, "error")
                return
            msgbox(app, "画图", "图片已保存到：\n" + path, "info")

        file_dialog(app, "另存为", init_dir=app.pics_dir(), init_file="未命名.png", on_ok=ok, mode="save",
                    filter_ext=".png")

    MenuBar(win.content, win, [
        ("文件", lambda: [
            dict(label="新建", shortcut="Ctrl+N", cmd=clear_all),
            dict(label="另存为 PNG...", shortcut="Ctrl+S", cmd=do_save),
            dict(sep=True),
            dict(label="退出", cmd=win.close),
        ]),
        ("编辑", lambda: [
            dict(label="撤销", shortcut="Ctrl+Z", cmd=undo),
            dict(label="清除图像", cmd=clear_all),
        ]),
        ("帮助", [dict(label="关于画图", cmd=lambda: msgbox(
            app, "关于画图",
            "画图（Python 复刻版）\n\n铅笔、刷子、橡皮、直线、矩形、椭圆；\n28 色调色板、5 档线宽、撤销、导出 PNG。", "info"))]),
    ])
    win.canvas.bind("<Control-z>", lambda e: undo())
    win.content.bind("<Control-z>", lambda e: undo())
    draw_pal()

# ---------------------------------------------------------------- virtual fs
def make_vfs():
    return {
        "C:": {
            "Documents and Settings": {
                "Administrator": {
                    "桌面": {},
                    "我的文档": {
                        "我的简历.txt": "姓名：Administrator\n职业：Windows XP 体验者\n爱好：写 Python、玩游戏、逛 Internet",
                        "日记.txt": "2026 年 12 月 27 日  晴\n\n今天在 Python 里装了一个 Windows XP。\n扫雷初级 23 秒通关，画图保存了一张 PNG。",
                    },
                    "收藏夹": {"Windows XP 主页.url": "[InternetShortcut]\nURL=http://www.microsoft.com/windowsxp"},
                },
                "All Users": {"共享文档": {}, "开始菜单": {}},
            },
            "WINDOWS": {
                "system32": {"cmd.exe": "...", "notepad.exe": "...", "calc.exe": "...", "winmine.exe": "...",
                             "mspaint.exe": "...", "sol.exe": "...", "taskmgr.exe": "..."},
                "explorer.exe": "...",
                "win.ini": "; for 16-bit app support\n[fonts]\n[extensions]\n[mci extensions]\n",
                "system.ini": "; for 16-bit app support\n[drivers]\nwave=mmdrv.dll\ntimer=timer.drv\n",
            },
            "下载": {},
            "Program Files": {
                "Internet Explorer": {"iexplore.exe": "..."},
                "Windows Media Player": {"wmplayer.exe": "..."},
                "Windows NT": {"Accessories": {"wordpad.exe": "..."}, "Pinball": {"pinball.exe": "..."}},
            },
            "AUTOEXEC.BAT": "@echo off\n",
            "boot.ini": "[boot loader]\ntimeout=30\ndefault=multi(0)disk(0)rdisk(0)partition(1)\\WINDOWS\n"
                        "[operating systems]\nmulti(0)disk(0)rdisk(0)partition(1)\\WINDOWS=\"Microsoft Windows XP Professional\" /noexecute=optin /fastdetect",
            "MSDOS.SYS": "IO.SYS\nMSDOS.SYS\nWINBOOT.SYS",
        },
        "D:": {
            "游戏": {"扫雷通关记录.txt": "初级：23 秒\n高级：99 秒"},
            "备份": {"说明.txt": "这是 D 盘的备份文件夹。"},
        },
    }


# ---------------------------------------------------------------- command prompt
def build_cmd(win, opts):
    app = win.app
    vfs = app.vfs
    cwd = ["C:", "Documents and Settings", "Administrator"]
    hist = []
    hist_pos = [0]
    text = tk.Text(win.content, bg="#000000", fg="#CCCCCC", font=Fm(11), insertbackground="#CCCCCC",
                   relief="flat", bd=0, wrap="word", padx=6, pady=4, highlightthickness=0,
                   selectbackground="#316AC5", selectforeground="#FFFFFF")
    text.pack(fill="both", expand=True)

    def out(s=""):
        text.insert("end", str(s) + "\n")

    def prompt_str():
        if len(cwd) > 1:
            return cwd[0] + "\\" + "\\".join(cwd[1:]) + ">"
        return cwd[0] + "\\>"

    def resolve(path):
        p = path.strip().strip('"')
        if not p:
            return None, None
        if len(p) >= 2 and p[1] == ":":
            comps = [p[0].upper() + ":"] + [x for x in p[2:].replace("/", "\\").split("\\") if x]
        elif p.startswith("\\"):
            comps = [cwd[0]] + [x for x in p.replace("/", "\\").split("\\") if x]
        else:
            comps = list(cwd) + [x for x in p.replace("/", "\\").split("\\") if x]
        nc = []
        for c in comps:
            if c == ".":
                continue
            if c == "..":
                if len(nc) > 1:
                    nc.pop()
                continue
            nc.append(c)
        node = vfs
        real = []
        for c in nc:
            if not isinstance(node, dict):
                return None, None
            hit = None
            for k in node:
                if k.lower() == c.lower():
                    hit = k
                    break
            if hit is None:
                return None, None
            real.append(hit)
            node = node[hit]
        return real, node

    def disp_path(comps):
        return comps[0] + "\\" + "\\".join(comps[1:])

    def do_dir(arg):
        if arg:
            comps, node = resolve(arg)
        else:
            comps, node = list(cwd), None
            nd = vfs
            for c in cwd:
                nd = nd[c]
            node = nd
        if node is None:
            out("系统找不到指定的路径。")
            return
        if not isinstance(node, dict):
            out("文件名、目录名或卷标语法不正确。")
            return
        out(" 驱动器 %s 中的卷没有标签。" % comps[0][:1])
        out(" 卷的序列号是 3C4F-1A2B")
        out("")
        out(" %s 的目录" % disp_path(comps))
        out("")
        now = time.strftime("%Y-%m-%d  %H:%M")
        nd = nf = 0
        sz = 0
        for k in sorted(node.keys()):
            v = node[k]
            if isinstance(v, dict):
                out("%s    <DIR>          %s" % (now, k))
                nd += 1
            else:
                b = len(str(v).encode("utf-8"))
                out("%s    %14d %s" % (now, b, k))
                nf += 1
                sz += b
        out("%16d 个文件 %13d 字节" % (nf, sz))
        out("%16d 个目录 %13d 可用字节" % (nd, 40 * 1024 * 1024 * 1024))

    def do_tree(node=None, prefix="", depth=0):
        if depth > 3:
            return
        for k in sorted(node.keys()):
            v = node[k]
            if isinstance(v, dict):
                out(prefix + "+---" + k)
                do_tree(v, prefix + "    ", depth + 1)
            else:
                out(prefix + "|   " + k)

    def truncate_cmd(s, limit=200):
        return s

    def run_line(line):
        parts = line.strip().split(None, 1)
        if not parts:
            return None
        cmd = parts[0].lower()
        arg = parts[1].strip() if len(parts) > 1 else ""
        app_open = {
            "notepad": "notepad", "notepad.exe": "notepad", "calc": "calc", "calc.exe": "calc",
            "mspaint": "paint", "mspaint.exe": "paint", "winmine": "minesweeper", "winmine.exe": "minesweeper",
            "explorer": "mycomputer", "explorer.exe": "mycomputer", "iexplore": "ie", "iexplore.exe": "ie",
            "wmplayer": "wmp", "wmplayer.exe": "wmp", "sol": "solitaire", "sol.exe": "solitaire",
            "control": "display", "sysdm.cpl": "sysprops", "desk.cpl": "display", "taskmgr": "sysprops",
        }
        if cmd == "cls":
            text.delete("1.0", "end")
            return "clear"
        if cmd == "exit":
            return "exit"
        if cmd == "help":
            out("有关某个命令的详细信息，请键入 HELP 命令名")
            out("CD             显示当前目录的名称或将其更改。")
            out("CLS            清除屏幕。")
            out("DATE           显示或设置日期。")
            out("DIR            显示目录中的文件和子目录列表。")
            out("ECHO           显示消息。")
            out("EXIT           退出 CMD.EXE 程序。")
            out("IPCONFIG       显示 IP 配置信息。")
            out("PING           测试到目标主机的连接。")
            out("START          启动程序或打开文档。")
            out("SYSTEMINFO     显示计算机的系统信息。")
            out("TASKLIST       显示当前正在运行的进程。")
            out("TIME           显示或设置系统时间。")
            out("TITLE          设置命令提示窗口的窗口标题。")
            out("TREE           以图形显示驱动器或路径的目录结构。")
            out("TYPE           显示文本文件的内容。")
            out("VER            显示 Windows 版本。")
            out("WHOAMI         显示当前用户名。")
            return None
        if cmd == "dir":
            do_dir(arg)
            return None
        if cmd == "cd" or cmd == "chdir":
            if not arg:
                out(disp_path(cwd))
                return None
            comps, node = resolve(arg)
            if comps is None:
                out("系统找不到指定的路径。")
            elif not isinstance(node, dict):
                out("目录名无效。")
            else:
                cwd[:] = comps
            return None
        if cmd == "echo":
            out(arg if arg else "ECHO 处于打开状态。")
            return None
        if cmd == "ver":
            out("")
            out("Microsoft Windows XP [版本 5.1.2600]")
            out("")
            return None
        if cmd == "winver":
            app.msgbox("关于 Windows", "Microsoft (R) Windows\n版本 5.1 (Build 2600.xpsp_sp3_qfe.130704-0421 : Service Pack 3)\n"
                       "版权所有 (C) 1985-2001 Microsoft Corp.\n\n此产品已授权给：\n  Administrator\n  52273-640-0000356-23914", "info")
            return None
        if cmd == "date":
            out("当前日期: %s" % time.strftime("%Y-%m-%d %A"))
            return None
        if cmd == "time":
            out("当前时间: %s" % time.strftime("%H:%M:%S.%f")[:11])
            return None
        if cmd == "whoami":
            out("danjie-pc\\administrator")
            return None
        if cmd == "hostname":
            out("DANJIE-PC")
            return None
        if cmd == "ipconfig":
            out("")
            out("Windows IP Configuration")
            out("")
            out("Ethernet adapter 本地连接:")
            out("")
            out("        Connection-specific DNS Suffix  . : localdomain")
            out("        IP Address. . . . . . . . . . . . : 192.168.1.101")
            out("        Subnet Mask . . . . . . . . . . . : 255.255.255.0")
            out("        Default Gateway . . . . . . . . . : 192.168.1.1")
            out("")
            return None
        if cmd == "ping":
            host = arg.split()[0] if arg else "127.0.0.1"
            out("")
            out("正在 Ping %s [192.168.1.1] 具有 32 字节的数据:" % host)
            for i in range(4):
                ms = random.randint(1, 24)
                out("来自 192.168.1.1 的回复: 字节=32 时间=%dms TTL=64" % ms)
            out("")
            out("192.168.1.1 的 Ping 统计信息:")
            out("    数据包: 已发送 = 4，已接收 = 4，丢失 = 0 (0%% 丢失)，")
            out("")
            return None
        if cmd == "type":
            if not arg:
                out("命令语法不正确。")
                return None
            comps, node = resolve(arg)
            if node is None:
                out("系统找不到指定的文件。")
            elif isinstance(node, dict):
                out("拒绝访问。")
            else:
                for ln in str(node).split("\n"):
                    out(ln)
            return None
        if cmd == "tree":
            out("文件夹 PATH 列表")
            out("卷序列号为 3C4F-1A2B")
            out(disp_path(cwd))
            nd = vfs
            for c in cwd:
                nd = nd[c]
            do_tree(nd)
            return None
        if cmd == "tasklist":
            out("")
            out("映像名称                       PID 会话名              会话#       内存使用")
            out("========================= ======== ================ =========== ============")
            procs = [("System Idle Process", 0, 28), ("System", 4, 236), ("smss.exe", 548, 388),
                     ("csrss.exe", 608, 4096), ("winlogon.exe", 632, 5248), ("services.exe", 676, 3320),
                     ("svchost.exe", 852, 4820), ("explorer.exe", 1236, 14320)]
            for i, w in enumerate(app.mgr.wins):
                procs.append(("%s.exe" % w.app_id[:14], 2000 + i * 4, 8000 + i * 1230))
            for name, pid, mem in procs:
                out("%-25s %6d Console                    0 %10s K" % (name, pid, "{:,}".format(mem)))
            out("")
            return None
        if cmd == "systeminfo":
            out("")
            out("主机名:           DANJIE-PC")
            out("OS 名称:          Microsoft Windows XP Professional")
            out("OS 版本:          5.1.2600 Service Pack 3 Build 2600")
            out("OS 制造商:        Microsoft Corporation")
            out("系统制造商:       丹劫电脑")
            out("系统型号:         Python Virtual Machine")
            out("系统类型:         X86-based PC")
            out("处理器:           1 个处理器已安装。")
            out("                  [01]: x86 Family 15 Model 2 Stepping 9 GenuineIntel ~2400 Mhz")
            out("BIOS 版本:        tkinter BIOS 1.0")
            out("物理内存总量:     512 MB")
            out("可用的物理内存:   %d MB" % random.randint(280, 380))
            out("")
            return None
        if cmd == "title":
            win.set_title((arg or "C:\\WINDOWS\\system32\\cmd.exe") + " - 命令提示符")
            return None
        if cmd == "start":
            if not arg:
                app.open_app("cmd")
                return None
            low = arg.lower()
            for k, v in app_open.items():
                if low == k or low.startswith(k + " "):
                    app.open_app(v)
                    return None
            out("系统找不到指定的文件。")
            return None
        if cmd == "shutdown":
            app.show_shutdown_dialog()
            return None
        if cmd == "color":
            out("")
            return None
        if cmd in app_open:
            app.open_app(app_open[cmd])
            return None
        out("'%s' 不是内部或外部命令，也不是可运行的程序" % parts[0])
        out("或批处理文件。")
        return None

    def set_prompt():
        text.insert("end", prompt_str())
        text.mark_set("pstart", "end-1c")
        text.mark_gravity("pstart", "left")
        text.see("end")

    def on_return(e):
        line = text.get("pstart", "end-1c")
        hist.append(line)
        hist_pos[0] = len(hist)
        text.insert("end", "\n")
        res = run_line(line)
        if res == "exit":
            win.close()
            return "break"
        if res == "clear":
            text.delete("1.0", "end")
        set_prompt()
        return "break"

    def on_key(e):
        if e.keysym == "BackSpace":
            if text.compare("insert", "<=", "pstart"):
                return "break"
        return None

    def on_up(e):
        if not hist:
            return "break"
        if hist_pos[0] > 0:
            hist_pos[0] -= 1
        text.delete("pstart", "end")
        text.insert("end", hist[hist_pos[0]])
        return "break"

    def on_down(e):
        if not hist:
            return "break"
        if hist_pos[0] < len(hist) - 1:
            hist_pos[0] += 1
            text.delete("pstart", "end")
            text.insert("end", hist[hist_pos[0]])
        elif hist_pos[0] == len(hist) - 1:
            hist_pos[0] = len(hist)
            text.delete("pstart", "end")
        return "break"

    text.bind("<Return>", on_return)
    text.bind("<Key>", on_key, add="+")
    text.bind("<Up>", on_up)
    text.bind("<Down>", on_down)

    out("Microsoft Windows XP [版本 5.1.2600]")
    out("(C) 版权所有 1985-2001 Microsoft Corp.")
    out("")
    set_prompt()
    win.after(60, text.focus_set)


# ---------------------------------------------------------------- explorer
def build_explorer(win, opts):
    app = win.app
    vfs = app.vfs
    _v0 = opts.get("view", "mycomputer")
    st = dict(view=(_v0 if isinstance(_v0, dict) else dict(kind=_v0)), hist=[], hidx=-1, sel=None, hits=[], items=[])
    addr_var = tk.StringVar()

    def vfs_get(path):
        node = vfs
        for c in path:
            if not isinstance(node, dict):
                return None
            if c in node:
                node = node[c]
                continue
            hit = None
            for k in node:
                if k.lower() == c.lower():
                    hit = k
                    break
            if hit is None:
                return None
            node = node[hit]
        return node

    def view_display(view):
        k = view["kind"]
        if k == "mycomputer":
            return "我的电脑"
        if k == "drive":
            p = view["path"]
            if len(p) == 1:
                return "本地磁盘 (%s)" % p[0]
            return p[0] + "\\" + "\\".join(p[1:])
        return {"mydocs": "我的文档", "mypics": "我的图片", "mymusic": "我的音乐", "recycle": "回收站"}.get(k, k)

    def view_title(view):
        k = view["kind"]
        if k == "mycomputer":
            return "我的电脑"
        if k == "drive":
            p = view["path"]
            if len(p) == 1:
                return "本地磁盘 (%s)" % p[0]
            return p[-1]
        return {"mydocs": "我的文档", "mypics": "我的图片", "mymusic": "我的音乐", "recycle": "回收站"}.get(k, k)

    def view_items(view):
        k = view["kind"]
        items = []
        if k == "mycomputer":
            items = [
                dict(type="header", label="在这台计算机上存储的文件"),
                dict(type="item", label="共享文档", icon="folder", detail="共享文档",
                     open_view=dict(kind="drive", path=["C:", "Documents and Settings", "All Users", "共享文档"])),
                dict(type="item", label="Administrator 的文档", icon="docs", detail="Administrator 的文档",
                     open_view=dict(kind="mydocs")),
                dict(type="item", label="我的文档", icon="docs", detail="我的文档", open_view=dict(kind="mydocs")),
                dict(type="header", label="硬盘"),
                dict(type="item", label="本地磁盘 (C:)", icon="hd",
                     detail="本地磁盘\n文件系统: NTFS\n可用空间: 38.2 GB\n总大小: 40.0 GB", open_view=dict(kind="drive", path=["C:"])),
                dict(type="item", label="本地磁盘 (D:)", icon="hd",
                     detail="本地磁盘\n文件系统: FAT32\n可用空间: 19.5 GB\n总大小: 20.0 GB", open_view=dict(kind="drive", path=["D:"])),
                dict(type="header", label="有可移动存储的设备"),
                dict(type="item", label="3.5 软盘 (A:)", icon="floppy", detail="3.5 英寸软盘",
                     action=lambda: app.msgbox("3.5 软盘 (A:)", "请将磁盘插入驱动器 A:。", "error")),
                dict(type="item", label="CD 驱动器 (E:)", icon="cd", detail="CD 驱动器",
                     action=lambda: app.msgbox("CD 驱动器 (E:)", "请将磁盘插入驱动器 E:。", "error")),
            ]
        elif k == "drive":
            node = vfs_get(view["path"])
            if isinstance(node, dict):
                for key in sorted(node.keys(), key=lambda s: (not isinstance(node[s], dict), s.lower())):
                    v = node[key]
                    if isinstance(v, dict):
                        items.append(dict(type="item", label=key, icon="folder", detail="文件夹",
                                          open_view=dict(kind="drive", path=view["path"] + [key])))
                    else:
                        items.append(dict(type="item", label=key, icon="txt", detail="文本文档  %d 字节" % len(str(v).encode("utf-8")),
                                          action=lambda kk=key, vv=v: app.open_app("notepad", text=vv, name=kk)))
            try:
                cur = [str(x).lower() for x in view["path"]]
                for f in app.dl_files:
                    if [str(x).lower() for x in (f.get("path") or [])] == cur:
                        fsz = int(f.get("size") or 0)
                        items.append(dict(type="item", label=f["name"], icon="dl",
                                          detail="%s  %.2f MB" % (f["name"], fsz / 1048576.0),
                                          dl=f, action=lambda ff=f: app.open_dl_file(ff)))
            except Exception:
                pass
            if not items:
                items = [dict(type="empty", label="此文件夹为空。")]
        elif k == "mydocs":
            try:
                for n in sorted(os.listdir(app.doc_dir())):
                    p = os.path.join(app.doc_dir(), n)
                    if os.path.isfile(p):
                        items.append(dict(type="item", label=n, icon="txt", detail=p,
                                          action=lambda pp=p: app.open_app("notepad", path=pp)))
            except Exception:
                pass
        elif k == "mypics":
            try:
                for n in sorted(os.listdir(app.pics_dir())):
                    p = os.path.join(app.pics_dir(), n)
                    if os.path.isfile(p):
                        items.append(dict(type="item", label=n, icon="pics", detail=p,
                                          action=lambda pp=p: app.msgbox(os.path.basename(pp), "图片文件：\n" + pp, "info")))
            except Exception:
                pass
        elif k == "mymusic":
            try:
                for n in sorted(os.listdir(app.music_dir())):
                    p = os.path.join(app.music_dir(), n)
                    if os.path.isfile(p):
                        items.append(dict(type="item", label=n, icon="media", detail=p))
            except Exception:
                pass
        elif k == "recycle":
            for n in app.recycle_bin:
                items.append(dict(type="item", label=n, icon="txt", detail="已删除的文件（模拟）"))
        if not items:
            items = [dict(type="empty", label="此文件夹为空。")]
        return items

    # ---- UI
    tb = tk.Canvas(win.content, height=40, bg="#ECE9D8", highlightthickness=0, bd=0)
    abar = tk.Frame(win.content, bg="#ECE9D8")
    tk.Label(abar, text="地址(D)", bg="#ECE9D8", font=F(9)).pack(side="left", padx=(8, 4))
    addr_entry = tk.Entry(abar, textvariable=addr_var, font=F(9), bg="#FFFFFF", relief="flat",
                          highlightthickness=1, highlightbackground="#7F9DB9", highlightcolor="#316AC5")
    addr_entry.pack(side="left", fill="x", expand=True, ipady=2)
    go_btn = XPButton(abar, "转到", command=lambda: on_go(), width=52, height=21)
    go_btn.pack(side="left", padx=(4, 8))

    status = tk.Frame(win.content, bg="#ECE9D8", height=22)
    stat_lbl = tk.Label(status, text="就绪", bg="#ECE9D8", fg="#333333", font=F(8), anchor="w")
    stat_lbl.pack(side="left", padx=8, pady=2)

    main = tk.Frame(win.content, bg="#ECE9D8")
    panel = TaskPanel(main, width=188)
    panel.app = app
    right = tk.Frame(main, bg="#FFFFFF", highlightbackground="#7F9DB9", highlightthickness=1)
    lc = tk.Canvas(right, bg="#FFFFFF", highlightthickness=0, bd=0)
    lc.pack(fill="both", expand=True)

    MenuBar(win.content, win, [
        ("文件(F)", [dict(label="关闭", cmd=win.close)]),
        ("编辑(E)", [dict(label="全选", cmd=lambda: None)]),
        ("查看(V)", [dict(label="刷新", cmd=lambda: navigate(st["view"], push=False)),
                     dict(label="大图标", checked=True, cmd=lambda: None), dict(label="列表", cmd=lambda: None)]),
        ("收藏(A)", [dict(label="我的文档", icon="docs", cmd=lambda: navigate(dict(kind="mydocs"))),
                     dict(label="我的电脑", icon="computer", cmd=lambda: navigate(dict(kind="mycomputer")))]),
        ("帮助(H)", [dict(label="关于 Windows", cmd=lambda: app.open_app("sysprops"))]),
    ])
    tb.pack(side="top", fill="x")
    abar.pack(side="top", fill="x", pady=(0, 3))
    status.pack(side="bottom", fill="x")
    main.pack(side="top", fill="both", expand=True)
    panel.pack(side="left", fill="y")
    right.pack(side="left", fill="both", expand=True, padx=(0, 4), pady=(0, 4))

    TB_HITS = []

    def draw_toolbar():
        c = tb
        c.delete("all")
        W = max(600, win.w)
        c.create_line(0, 38, W, 38, fill="#C5C2B8")
        items = [("back", "后退", "◀", "#3FA83A"), ("forward", "前进", "▶", "#3FA83A"),
                 ("up", "向上", "▲", "#E8A020"), ("search", "搜索", "🔍", "#3C7FE0"),
                 ("folders", "文件夹", "▤", "#E8A020"), ("views", "视图", "▦", "#3C7FE0")]
        TB_HITS.clear()
        x = 10
        for key, label, glyph, col in items:
            if key == "search":
                x += 8
                c.create_line(x - 4, 5, x - 4, 34, fill="#C5C2B8")
            if glyph in ("🔍", "▤", "▦"):
                if key == "search":
                    draw_icon(c, x + 6, 4, 22, "search")
                elif key == "folders":
                    draw_icon(c, x + 6, 4, 22, "folder")
                else:
                    c.create_rectangle(x + 6, 6, x + 28, 24, outline="#3C7FE0", width=2)
                    c.create_line(x + 6, 12, x + 28, 12, fill="#3C7FE0")
                    c.create_line(x + 17, 6, x + 17, 24, fill="#3C7FE0")
            else:
                c.create_oval(x + 6, 4, x + 24, 22, fill=col, outline=lerp(col, "#000000", 0.35))
                c.create_text(x + 15, 13, text=glyph, fill="#FFFFFF", font=("DejaVu Sans", 8, "bold"))
            c.create_text(x + 16, 31, text=label, fill="#000000", font=F(8))
            TB_HITS.append((x + 2, 2, x + 44, 38, key))
            x += 52
        # update enabled state hint via color not needed

    def on_tb_click(e):
        for x0, y0, x1, y1, key in TB_HITS:
            if x0 <= e.x <= x1 and y0 <= e.y <= y1:
                if key == "back":
                    if st["hidx"] > 0:
                        st["hidx"] -= 1
                        navigate(st["hist"][st["hidx"]], push=False)
                elif key == "forward":
                    if st["hidx"] < len(st["hist"]) - 1:
                        st["hidx"] += 1
                        navigate(st["hist"][st["hidx"]], push=False)
                elif key == "up":
                    go_up()
                elif key == "search":
                    app.msgbox("搜索", "搜索助理：在此版本中请输入地址栏路径，例如 C:\\WINDOWS。", "info")
                return

    tb.bind("<Button-1>", on_tb_click)

    def go_up():
        v = st["view"]
        if v["kind"] == "drive" and len(v["path"]) > 1:
            navigate(dict(kind="drive", path=v["path"][:-1]))
        elif v["kind"] in ("mydocs", "mypics", "mymusic", "recycle"):
            navigate(dict(kind="mycomputer"))

    def on_go():
        t = addr_var.get().strip()
        if not t:
            return
        if t in ("我的电脑", "我的文档", "我的图片", "我的音乐", "回收站"):
            navigate(dict(kind={"我的电脑": "mycomputer", "我的文档": "mydocs", "我的图片": "mypics",
                                "我的音乐": "mymusic", "回收站": "recycle"}[t]))
            return
        if len(t) >= 2 and t[1] == ":":
            comps = [t[0].upper() + ":"] + [x for x in t[2:].split("\\") if x]
            node = vfs_get(comps)
            if isinstance(node, dict):
                navigate(dict(kind="drive", path=comps))
                return
        app.msgbox("我的电脑", "Windows 找不到“%s”。\n请检查拼写并重试。" % t, "error")

    addr_entry.bind("<Return>", lambda e: on_go())

    def draw_list():
        lc.update_idletasks()
        W = lc.winfo_width()
        if W < 50:
            W = 520
        lc.delete("all")
        st["hits"] = []
        x = 14
        y = 10
        CELLW = 92
        ROWH = 86
        items = st["items"]
        in_row = False
        for it in items:
            if it["type"] == "header":
                if in_row:
                    y += ROWH
                    x = 14
                    in_row = False
                lc.create_text(14, y + 4, text=it["label"], anchor="nw", fill="#1A4DB0", font=F(9, True))
                y += 26
                continue
            if it["type"] == "empty":
                lc.create_text(20, y + 6, text=it["label"], anchor="nw", fill="#666666", font=F(9))
                y += 22
                continue
            if x + CELLW > W:
                x = 14
                y += ROWH
            sel = st["sel"] is it
            if sel:
                lc.create_rectangle(x + 2, y - 2, x + CELLW - 2, y + 74, fill="#316AC5", outline="")
            draw_icon(lc, x + (CELLW - 44) // 2, y, 44, it["icon"])
            f = F(9)
            txt = wrap_label(it["label"], f, CELLW - 6, 2)
            lc.create_text(x + CELLW / 2, y + 48, text=txt, anchor="n", justify="center",
                           fill="#FFFFFF" if sel else "#000000", font=f)
            st["hits"].append((x, y - 2, x + CELLW, y + 74, it))
            x += CELLW
            in_row = True
        n_show = sum(1 for it in items if it["type"] == "item")
        stat_lbl.configure(text="%d 个对象" % n_show if st["sel"] is None else (st["sel"].get("detail") or st["sel"]["label"]))

    def hit_item(x, y):
        for x0, y0, x1, y1, it in reversed(st["hits"]):
            if x0 <= x <= x1 and y0 <= y <= y1:
                return it
        return None

    def open_item(it):
        if it.get("open_view"):
            navigate(it["open_view"])
        elif it.get("action"):
            it["action"]()

    def on_lc_click(e):
        it = hit_item(e.x, e.y)
        if it is not st["sel"]:
            st["sel"] = it
            draw_list()

    def on_lc_dbl(e):
        it = hit_item(e.x, e.y)
        if it:
            st["sel"] = it
            open_item(it)

    def on_lc_motion(e):
        it = hit_item(e.x, e.y)
        lc.configure(cursor="hand2" if it else "")

    def on_lc_right(e):
        it = hit_item(e.x, e.y)
        rx = e.x_root - app.root.winfo_rootx()
        ry = e.y_root - app.root.winfo_rooty()
        if it:
            st["sel"] = it
            draw_list()
            its = []
            if it.get("open_view") or it.get("action"):
                its.append(dict(label="打开", cmd=lambda: open_item(it)))
            ff = it.get("dl")
            if ff is not None:
                if its:
                    its.append(dict(sep=True))
                its.append(dict(label="在模拟系统内运行", icon="dl", cmd=lambda: app.open_dl_file(ff)))

                def del_dl():
                    try:
                        app.dl_files.remove(ff)
                    except Exception:
                        pass
                    app.persist(force=True)
                    st["sel"] = None
                    navigate(st["view"], push=False)

                its.append(dict(label="删除", cmd=del_dl))
            if its:
                its.append(dict(sep=True))
            its.append(dict(label="属性", cmd=lambda: app.msgbox(it["label"] + " 属性", it.get("detail") or it["label"], "info")))
            app.show_menu(its, rx, ry)
        else:
            st["sel"] = None
            draw_list()
            app.show_menu([
                dict(label="刷新", cmd=lambda: navigate(st["view"], push=False)),
                dict(label="查看", sub=[dict(label="大图标", checked=True, cmd=lambda: None)]),
                dict(sep=True),
                dict(label="属性", icon="display", cmd=lambda: app.open_app("display")),
            ], rx, ry)

    lc.bind("<Button-1>", on_lc_click)
    lc.bind("<Double-Button-1>", on_lc_dbl)
    lc.bind("<Button-3>", on_lc_right)
    lc.bind("<Motion>", on_lc_motion)
    lc.bind("<Configure>", lambda e: draw_list())

    def update_panel():
        v = st["view"]
        k = v["kind"]
        if k == "mycomputer":
            panel.set_sections([
                ("系统任务", "sys", [("查看系统信息", lambda: app.open_app("sysprops")),
                                    ("添加或删除程序", lambda: app.msgbox("添加或删除程序", "当前安装的程序：\n· Windows XP Professional\n· Internet Explorer 8\n· Windows Media Player 11\n· 扫雷 / 纸牌 / 画图", "info")),
                                    ("更改一个设置", lambda: app.open_app("display"))]),
                ("其它位置", "sys", [("我的文档", lambda: navigate(dict(kind="mydocs"))),
                                    ("我的图片", lambda: navigate(dict(kind="mypics"))),
                                    ("我的音乐", lambda: navigate(dict(kind="mymusic")))]),
                ("详细信息", "sys", [("我的电脑", None), ("系统文件夹", None)]),
            ])
        elif k == "recycle":
            panel.set_sections([
                ("回收站任务", "sys", [("清空回收站", empty_recycle),
                                    ("还原所有项目", lambda: restore_recycle())]),
                ("其它位置", "sys", [("我的电脑", lambda: navigate(dict(kind="mycomputer")))]),
            ])
        else:
            panel.set_sections([
                ("文件和文件夹任务", "file", [("创建一个新文件夹", lambda: None),
                                          ("发布此文件夹", lambda: None),
                                          ("共享此文件夹", lambda: None)]),
                ("其它位置", "sys", [("我的文档", lambda: navigate(dict(kind="mydocs"))),
                                    ("我的电脑", lambda: navigate(dict(kind="mycomputer"))),
                                    ("我的图片", lambda: navigate(dict(kind="mypics")))]),
                ("详细信息", "sys", [(view_title(v), None)]),
            ])

    def empty_recycle():
        if not app.recycle_bin:
            app.msgbox("回收站", "回收站已经是空的。", "info")
            return
        app.recycle_bin = []
        st["sel"] = None
        navigate(st["view"], push=False)
        play_sound("recycle")
        app.desktop.reload_icons()

    def restore_recycle():
        app.recycle_bin = []
        st["sel"] = None
        navigate(st["view"], push=False)
        app.desktop.reload_icons()

    def navigate(view, push=True):
        if push:
            st["hist"] = st["hist"][:st["hidx"] + 1]
            st["hist"].append(view)
            st["hidx"] = len(st["hist"]) - 1
        st["view"] = view
        st["sel"] = None
        win.set_title(view_title(view))
        addr_var.set(view_display(view))
        st["items"] = view_items(view)
        update_panel()
        draw_list()

    draw_toolbar()
    navigate(st["view"], push=True)


# ---------------------------------------------------------------- internet explorer
IE_SEARCH_URL = "https://cn.bing.com/search?q="
IE_UA = ("Mozilla/5.0 (Windows NT 5.1) AppleWebKit/537.36 (KHTML, like Gecko) "
         "Chrome/120.0.0.0 Safari/537.36")
_IE_SKIP = {"script", "style", "noscript", "svg", "template", "iframe", "object", "canvas", "select",
            "option", "textarea", "button", "audio", "video", "map", "math"}
_IE_BLOCK = {"p", "div", "section", "article", "main", "header", "footer", "aside", "nav", "figure",
             "figcaption", "table", "thead", "tbody", "tfoot", "tr", "dl", "dt", "dd", "form",
             "fieldset", "center", "address", "caption", "details", "summary"}
_IE_INLINE = {"b": "b", "strong": "b", "i": "i", "em": "i", "cite": "i", "var": "i", "u": "", "s": "",
              "strike": "", "code": "c", "kbd": "c", "samp": "c", "tt": "c", "small": "", "big": "",
              "sub": "", "sup": "", "span": "", "font": "", "label": "", "abbr": "", "q": "", "mark": "b",
              "ins": "", "del": "", "time": "", "bdi": "", "bdo": ""}
_IE_H = ("h1", "h2", "h3", "h4", "h5", "h6")


def ie_norm_url(text):
    t = (text or "").strip()
    if not t:
        return ""
    low = t.lower()
    if low.startswith(("http://", "https://", "ftp://", "file://", "about:")):
        return t
    host = t.split("/")[0]
    if low.startswith("www.") or ("." in host and " " not in host and not host.startswith(".") and not host.endswith(".")):
        return "http://" + t
    return IE_SEARCH_URL + urllib.parse.quote_plus(t)


def ie_decompress(data, enc):
    enc = (enc or "").lower()
    if not data:
        return data
    if "gzip" in enc:
        try:
            return gzip.GzipFile(fileobj=io.BytesIO(data)).read(4 * 1024 * 1024)
        except Exception:
            return data
    if "deflate" in enc:
        try:
            return zlib_decompress(data)
        except Exception:
            return data
    return data


_QT_PY = [False]


def _py_has_qtweb(exe):
    try:
        if os.path.normcase(os.path.abspath(exe)) == os.path.normcase(os.path.abspath(sys.executable)):
            import importlib.util
            return bool(importlib.util.find_spec("PyQt6.QtWebEngineWidgets")) and bool(importlib.util.find_spec("PyQt6.QtWebEngineCore"))
        code = "import importlib.util as u,sys;sys.stdout.write('1' if u.find_spec('PyQt6.QtWebEngineWidgets') and u.find_spec('PyQt6.QtWebEngineCore') else '0')"
        kw = {}
        if sys.platform.startswith("win"):
            kw["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        r = subprocess.run([exe, "-c", code], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=20, **kw)
        return (r.stdout or b"").strip() == b"1"
    except Exception:
        return False


def _candidate_pythons():
    out = []
    keys = []

    def add(p):
        try:
            p = (p or "").strip().strip('"')
            if not p or not os.path.isfile(p):
                return
            k = os.path.normcase(os.path.abspath(p))
            if k not in keys:
                keys.append(k)
                out.append(p)
        except Exception:
            pass

    add(sys.executable)
    if sys.platform.startswith("win"):
        kw = {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0)}
        try:
            r = subprocess.run(["py", "-0p"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=10, **kw)
            for line in (r.stdout or b"").decode("utf-8", "replace").splitlines():
                m = re.search(r"[A-Za-z]:\\[^\s]*?python(?:w)?\.exe", line)
                if m:
                    add(m.group(0))
        except Exception:
            pass
        try:
            import winreg
            for root in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
                try:
                    core = winreg.OpenKey(root, "Software\\Python\\PythonCore")
                except Exception:
                    continue
                i = 0
                while True:
                    try:
                        name = winreg.EnumKey(core, i)
                        i += 1
                    except Exception:
                        break
                    try:
                        ip = winreg.OpenKey(core, name + "\\InstallPath")
                    except Exception:
                        continue
                    for vn in ("ExecutablePath", ""):
                        try:
                            v = winreg.QueryValueEx(ip, vn)[0]
                            if vn == "" and v and not str(v).lower().endswith(".exe"):
                                v = os.path.join(str(v), "python.exe")
                            add(v)
                        except Exception:
                            pass
        except Exception:
            pass
        try:
            import shutil
            for nm in ("python", "python3", "python3.12", "python3.13"):
                add(shutil.which(nm))
        except Exception:
            pass
    return out


def qtweb_python():
    if _QT_PY[0] is not False:
        return _QT_PY[0]
    _QT_PY[0] = ""
    for exe in _candidate_pythons():
        if _py_has_qtweb(exe):
            _QT_PY[0] = exe
            break
    return _QT_PY[0]


def qtweb_available():
    return bool(qtweb_python())


_WX_PY = [False]


def _py_has_wx(exe):
    try:
        code = "import sys\ntry:\n import wx, wx.html2 as h\n sys.stdout.write('1' if hasattr(h,'WebViewBackendEdge') else '0')\nexcept Exception:\n sys.stdout.write('0')"
        kw = {}
        if sys.platform.startswith("win"):
            kw["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        r = subprocess.run([exe, "-c", code], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=25, **kw)
        return (r.stdout or b"").strip() == b"1"
    except Exception:
        return False


def wxie_python():
    if not sys.platform.startswith("win"):
        return ""
    if _WX_PY[0] is not False:
        return _WX_PY[0]
    _WX_PY[0] = ""
    try:
        import importlib.util
        if importlib.util.find_spec("wx") and importlib.util.find_spec("wx.html2") and _py_has_wx(sys.executable):
            _WX_PY[0] = sys.executable
            return _WX_PY[0]
    except Exception:
        pass
    me = os.path.normcase(os.path.abspath(sys.executable))
    cands = [e for e in _candidate_pythons() if os.path.normcase(os.path.abspath(e)) != me]
    cands.sort(key=lambda x: 0 if "py312" in x.lower() else 1)
    for exe in cands:
        if _py_has_wx(exe):
            _WX_PY[0] = exe
            break
    return _WX_PY[0]


def wxie_available():
    return bool(wxie_python())


def ie_kernel_available():
    return bool(wxie_available() or qtweb_available())


def _spawn_ie(args_tail):
    wx = wxie_python()
    if not wx:
        return _spawn_qtweb(args_tail)
    env = dict(os.environ)
    flags = 0
    if sys.platform.startswith("win"):
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    return subprocess.Popen([wx, os.path.abspath(__file__)] + args_tail, env=env,
                            creationflags=flags, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _spawn_qtweb(args_tail):
    py = qtweb_python() or sys.executable
    env = dict(os.environ)
    env["QTWEBENGINE_CHROMIUM_FLAGS"] = (env.get("QTWEBENGINE_CHROMIUM_FLAGS", "") + " --autoplay-policy=no-user-gesture-required").strip()
    flags = 0
    if sys.platform.startswith("win"):
        flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NO_WINDOW", 0)
    return subprocess.Popen([py, os.path.abspath(__file__)] + args_tail, env=env,
                            creationflags=flags, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def launch_qtweb(url):
    try:
        _spawn_qtweb(["--qtweb", url])
        return True
    except Exception:
        return False


def launch_qtweb_embed(url, hwnd, cmd_file, state_file):
    if not sys.platform.startswith("win"):
        return None
    try:
        if wxie_python():
            return _spawn_ie(["--wxie", url, "--embed", str(int(hwnd)),
                              "--embed-cmd", cmd_file, "--embed-state", state_file])
        return _spawn_qtweb(["--qtweb", url, "--embed", str(int(hwnd)),
                             "--embed-cmd", cmd_file, "--embed-state", state_file])
    except Exception:
        return None


def qtweb_wheels_dir():
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "wheels")


def qtweb_wheels_present():
    try:
        d = qtweb_wheels_dir()
        return os.path.isdir(d) and any(f.lower().endswith(".whl") for f in os.listdir(d))
    except Exception:
        return False


EXTRA_LIB_NAMES = ("PyQt6 / PyQt6-WebEngine", "wxPython", "unicorn")


def _extra_mod_ok(name):
    try:
        import importlib.util
        return importlib.util.find_spec(name) is not None
    except Exception:
        return False


def extra_libs_missing():
    out = []
    if not (_extra_mod_ok("PyQt6") and _extra_mod_ok("PyQt6.QtWebEngineWidgets")):
        out.append("PyQt6 / PyQt6-WebEngine")
    if not (_extra_mod_ok("wx") and _extra_mod_ok("wx.html2")):
        out.append("wxPython")
    if not _extra_mod_ok("unicorn"):
        out.append("unicorn")
    return out


def extra_libs_install(missing=None, status=None):
    if not sys.platform.startswith("win"):
        return False, "仅 Windows 自动安装", []
    wheels = qtweb_wheels_dir()
    if not qtweb_wheels_present():
        return False, "缺少 wheels 文件夹或离线安装包", []
    missing = list(extra_libs_missing() if missing is None else missing)
    if not missing:
        return True, "", []
    base = [sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "--no-input"]
    groups = []
    if any(x.startswith("PyQt6") for x in missing):
        groups.append(("PyQt6 / PyQt6-WebEngine", ["PyQt6", "PyQt6-WebEngine"], []))
    if any(x == "wxPython" for x in missing):
        groups.append(("wxPython", ["wxPython"], ["--no-deps"]))
    if any(x == "unicorn" for x in missing):
        groups.append(("unicorn", ["unicorn"], []))
    installed = []
    errors = []
    for label, pkgs, extra in groups:
        if status:
            try:
                status(label)
            except Exception:
                pass
        cmds = [base + extra + ["--no-index", "--find-links", wheels] + pkgs,
                base + extra + pkgs,
                base + extra + ["-i", "https://pypi.tuna.tsinghua.edu.cn/simple"] + pkgs,
                base + extra + ["-i", "https://mirrors.aliyun.com/pypi/simple/"] + pkgs]
        ok = False
        msg = ""
        for cmd in cmds:
            try:
                r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=1800)
                out = (r.stdout or b"").decode("utf-8", "replace").strip()
                if r.returncode == 0:
                    ok = True
                    break
                msg = out.splitlines()[-1] if out else ("pip exit %s" % r.returncode)
            except Exception as exc:
                msg = str(exc) or exc.__class__.__name__
        if ok:
            installed.append(label)
        else:
            errors.append("%s: %s" % (label, msg))
    try:
        _WX_PY[0] = False
        _QT_PY[0] = False
    except Exception:
        pass
    return (len(errors) == 0), "; ".join(errors), installed


def qtweb_install():
    ok, msg, _installed = extra_libs_install()
    return ok, msg

DL_EXTS = (".exe", ".msi", ".msix", ".zip", ".rar", ".7z", ".apk", ".dmg", ".pkg", ".iso")


def ie_is_download(url):
    try:
        pu = urllib.parse.urlparse(url or "")
        return os.path.splitext(urllib.parse.unquote(pu.path))[1].lower() in DL_EXTS
    except Exception:
        return False


def ie_dl_name(url, cd=""):
    name = ""
    if cd:
        m = re.search(r"filename\*=(?:UTF-8'')?([^;]+)", cd, re.I)
        if not m:
            m = re.search(r"filename=([^;]+)", cd, re.I)
        if m:
            name = urllib.parse.unquote(m.group(1).strip().strip('"'))
    if not name:
        try:
            name = os.path.basename(urllib.parse.unquote(urllib.parse.urlparse(url).path))
        except Exception:
            name = ""
    name = re.sub(r'[\\/:*?"<>|]+', "_", name).strip() or "download.bin"
    return name


def run_wxie(url, embed=0, cmd_file="", state_file=""):
    if not sys.platform.startswith("win") or not embed:
        return 2
    try:
        import ctypes
        import wx
        import wx.html2
        backend = getattr(wx.html2, "WebViewBackendEdge", 1)
    except Exception:
        return 2
    try:
        u = win32_u32()
        u.GetWindowLongW.argtypes = [ctypes.c_void_p, ctypes.c_int]
        u.GetWindowLongW.restype = ctypes.c_long
        u.SetWindowLongW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_long]
        u.SetWindowLongW.restype = ctypes.c_long
    except Exception:
        return 2
    app = wx.App(False)
    app.SetAppName("Internet Explorer")
    frame = wx.Frame(None, title="Internet Explorer", style=wx.BORDER_NONE, size=(900, 640))
    panel = wx.Panel(frame)
    try:
        wv = wx.html2.WebView.New(panel, backend=backend)
    except Exception:
        try:
            wv = wx.html2.WebView.New(panel)
        except Exception:
            return 2
    try:
        sz = wx.BoxSizer(wx.VERTICAL)
        sz.Add(wv, 1, wx.EXPAND)
        panel.SetSizer(sz)
    except Exception:
        pass
    dl_file = (state_file + ".dl") if state_file else ""

    def put_dl(du):
        if not dl_file or not du.startswith(("http://", "https://")):
            return
        try:
            tmp = dl_file + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                fh.write(du)
            os.replace(tmp, dl_file)
        except Exception:
            pass

    def on_wxmsg(evt):
        try:
            s = evt.GetString() or ""
            if s.startswith("DL:"):
                put_dl(s[3:].strip())
        except Exception:
            pass

    def on_newwin(evt):
        try:
            nu = evt.GetURL() or ""
            if nu.startswith(("http://", "https://")):
                if ie_is_download(nu):
                    put_dl(nu)
                else:
                    wv.LoadURL(nu)
        except Exception:
            pass

    try:
        wv.AddScriptMessageHandler("wxdl")
        wv.Bind(wx.html2.EVT_WEBVIEW_SCRIPT_MESSAGE_RECEIVED, on_wxmsg)
        wv.Bind(wx.html2.EVT_WEBVIEW_NEWWINDOW, on_newwin)
        wv.AddUserScript("(function(){document.addEventListener('click',function(e){var a=e.target&&e.target.closest?e.target.closest('a[href]'):null;if(!a)return;var h=a.getAttribute('href')||'';if(a.hasAttribute('download')||/\\.(exe|msi|msix|zip|rar|7z|apk|dmg|pkg|iso)(\\?|#|$)/i.test(h)){e.preventDefault();e.stopPropagation();try{window.wxdl.postMessage('DL:'+a.href)}catch(x){}}},true);})();", 0)
    except Exception:
        pass
    frame.Show()
    try:
        hwnd = int(frame.GetHandle())
        GWL_STYLE = -16
        stv = u.GetWindowLongW(hwnd, GWL_STYLE)
        stv &= ~0x00C00000
        stv &= ~0x00CF0000
        stv &= ~0x00040000
        stv &= ~0x00010000
        stv &= ~0x00000080
        stv |= 0x40000000 | 0x10000000 | 0x02000000 | 0x04000000
        u.SetWindowLongW(hwnd, GWL_STYLE, stv)
        u.SetParent(hwnd, int(embed))
        rc = (ctypes.c_long * 4)()
        u.GetClientRect(int(embed), ctypes.byref(rc))
        u.SetWindowPos(hwnd, 0, 0, 0, max(50, rc[2]), max(50, rc[3]), 0x0004 | 0x0020 | 0x0040)
    except Exception:
        pass
    box = dict(w=0, h=0, cmd="", dead=False)

    def write_state():
        if not state_file:
            return
        try:
            txt = "url\t%s\ntitle\t%s\n" % (wv.GetCurrentURL() or "",
                                               (wv.GetCurrentTitle() or url).replace("\n", " ").replace("\t", " "))
            tmp = state_file + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                fh.write(txt)
            os.replace(tmp, state_file)
        except Exception:
            pass

    def tick(evt):
        if box["dead"]:
            return
        try:
            if not u.IsWindow(int(embed)):
                box["dead"] = True
                try:
                    frame.Destroy()
                except Exception:
                    pass
                app.ExitMainLoop()
                return
            rc = (ctypes.c_long * 4)()
            u.GetClientRect(int(embed), ctypes.byref(rc))
            w, h = max(50, rc[2]), max(50, rc[3])
            if (w, h) != (box["w"], box["h"]):
                box["w"], box["h"] = w, h
                u.SetWindowPos(hwnd, 0, 0, 0, w, h, 0x0004 | 0x0020 | 0x0040)
        except Exception:
            pass
        if cmd_file:
            try:
                cmd = ""
                if os.path.isfile(cmd_file):
                    with open(cmd_file, "r", encoding="utf-8") as fh:
                        raw = fh.read().strip()
                    if raw:
                        cmd = raw.split("|", 1)[1] if "|" in raw else raw
                if not cmd:
                    box["cmd"] = ""
                elif cmd != box["cmd"]:
                    box["cmd"] = cmd
                    low = cmd.lower()
                    if low.startswith("url:"):
                        wv.LoadURL(ie_norm_url(cmd[4:].strip()))
                    elif low == "back":
                        if wv.CanGoBack():
                            wv.GoBack()
                    elif low == "forward":
                        if wv.CanGoForward():
                            wv.GoForward()
                    elif low == "refresh":
                        wv.Reload()
                    elif low == "stop":
                        wv.Stop()
                    with open(cmd_file, "w", encoding="utf-8") as fh:
                        fh.write("")
            except Exception:
                pass
        write_state()

    wv.LoadURL(url)
    tm = wx.Timer(frame)
    frame.Bind(wx.EVT_TIMER, tick, tm)
    tm.Start(120)
    write_state()
    app.MainLoop()
    return 0


def run_qtweb(url, embed=0, cmd_file="", state_file=""):
    os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--autoplay-policy=no-user-gesture-required")
    try:
        from PyQt6.QtCore import Qt, QTimer, QUrl
        import ctypes
        from PyQt6.QtGui import QAction
        from PyQt6.QtWebEngineCore import QWebEngineSettings
        from PyQt6.QtWebEngineWidgets import QWebEngineView
        from PyQt6.QtWidgets import QApplication, QLineEdit, QMainWindow, QToolBar
    except Exception as exc:
        sys.stderr.write("QtWebEngine unavailable: %s\n" % exc)
        return 2
    app = QApplication(sys.argv[:1])
    app.setApplicationName("Internet Explorer")

    class _View(QWebEngineView):
        def createWindow(self, mode):
            return self

    win = QMainWindow()
    if embed:
        try:
            win.setWindowFlags(win.windowFlags() | Qt.WindowType.FramelessWindowHint)
        except Exception:
            pass
    view = _View(win)
    try:
        win.setCentralWidget(view)
    except Exception:
        pass
    try:
        prof = view.page().profile()
        ua = re.sub(r"\s*QtWebEngine/\S+", "", prof.userAgent() or "")
        if ua:
            prof.setUserAgent(ua)
        s = view.settings()
        for attr in ("PlaybackRequiresUserGesture", "JavascriptEnabled", "FullScreenSupportEnabled",
                     "JavascriptCanOpenWindows", "LocalContentCanAccessRemoteUrls"):
            try:
                s.setAttribute(getattr(QWebEngineSettings.WebAttribute, attr), attr != "PlaybackRequiresUserGesture")
            except Exception:
                pass
        try:
            view.page().fullScreenRequested.connect(lambda req: req.accept())
        except Exception:
            pass
    except Exception:
        pass
    bar = QToolBar("导航")
    bar.setMovable(False)
    if not embed:
        win.addToolBar(bar)
    act = QAction("后退", win)
    act.triggered.connect(view.back)
    bar.addAction(act)
    act = QAction("前进", win)
    act.triggered.connect(view.forward)
    bar.addAction(act)
    act = QAction("刷新", win)
    act.triggered.connect(view.reload)
    bar.addAction(act)
    act = QAction("停止", win)
    act.triggered.connect(view.stop)
    bar.addAction(act)
    addr = QLineEdit(win)
    addr.setMinimumWidth(520)
    bar.addWidget(addr)

    def go_addr():
        t = addr.text().strip()
        if t:
            view.setUrl(QUrl.fromUserInput(ie_norm_url(t)))

    addr.returnPressed.connect(go_addr)
    act = QAction("转到", win)
    act.triggered.connect(go_addr)
    bar.addAction(act)
    act = QAction("主页", win)
    act.triggered.connect(lambda: view.setUrl(QUrl("https://cn.bing.com/")))
    bar.addAction(act)
    view.urlChanged.connect(lambda u: addr.setText(u.toString()))
    view.titleChanged.connect(lambda t: win.setWindowTitle(((t or url) + " - Microsoft Internet Explorer")[:110]))
    if embed:
        view.setUrl(QUrl(url))
        win.resize(800, 600)
        win.show()
        uh = dict(hwnd=0, u=None)
        try:
            import ctypes
            u = win32_u32()
            hwnd = int(win.winId())
            GWL_STYLE = -16
            style = u.GetWindowLongW(hwnd, GWL_STYLE)
            style &= ~0x00C00000
            style &= ~0x00CF0000
            style &= ~0x00040000
            style &= ~0x00010000
            style &= ~0x00000080
            style |= 0x40000000 | 0x10000000 | 0x02000000
            u.SetWindowLongW(hwnd, GWL_STYLE, style)
            u.SetParent(hwnd, int(embed))
            rc = (ctypes.c_long * 4)()
            u.GetClientRect(int(embed), ctypes.byref(rc))
            u.SetWindowPos(hwnd, 0, 0, 0, max(50, rc[2]), max(50, rc[3]), 0x0004 | 0x0020 | 0x0040)
            uh["hwnd"] = hwnd
            uh["u"] = u
        except Exception:
            pass

        def write_state():
            if not state_file:
                return
            try:
                txt = "url\t%s\ntitle\t%s\n" % (view.url().toString(),
                                                (view.title() or url).replace("\n", " ").replace("\t", " "))
                tmp = state_file + ".tmp"
                with open(tmp, "w", encoding="utf-8") as fh:
                    fh.write(txt)
                os.replace(tmp, state_file)
            except Exception:
                pass

        view.urlChanged.connect(lambda _u: write_state())
        view.titleChanged.connect(lambda _t: write_state())
        write_state()
        box = dict(last_cmd="", w=0, h=0)

        def tick_embed():
            u = uh["u"]
            hwnd = uh["hwnd"]
            if u is not None and hwnd:
                try:
                    if not u.IsWindow(int(embed)):
                        app.quit()
                        return
                    rc = (ctypes.c_long * 4)()
                    u.GetClientRect(int(embed), ctypes.byref(rc))
                    w, h = max(50, rc[2]), max(50, rc[3])
                    if (w, h) != (box["w"], box["h"]):
                        box["w"], box["h"] = w, h
                        u.SetWindowPos(hwnd, 0, 0, 0, w, h, 0x0004 | 0x0010 | 0x0020 | 0x0002)
                except Exception:
                    pass
            if cmd_file:
                try:
                    cmd = ""
                    if os.path.isfile(cmd_file):
                        with open(cmd_file, "r", encoding="utf-8") as fh:
                            raw = fh.read().strip()
                        if raw:
                            cmd = raw.split("|", 1)[1] if "|" in raw else raw
                    if not cmd:
                        box["last_cmd"] = ""
                    elif cmd != box["last_cmd"]:
                        box["last_cmd"] = cmd
                        low = cmd.lower()
                        if low.startswith("url:"):
                            view.setUrl(QUrl(ie_norm_url(cmd[4:].strip())))
                        elif low == "back":
                            view.back()
                        elif low == "forward":
                            view.forward()
                        elif low == "refresh":
                            view.reload()
                        elif low == "stop":
                            view.stop()
                        with open(cmd_file, "w", encoding="utf-8") as fh:
                            fh.write("")
                except Exception:
                    pass

        tm = QTimer()
        tm.timeout.connect(tick_embed)
        tm.start(120)

        def _embed_focus():
            try:
                win.activateWindow()
                win.raise_()
            except Exception:
                pass
        QTimer.singleShot(200, _embed_focus)
        return app.exec()

    view.setUrl(QUrl(url))
    win.setWindowTitle((url + " - Microsoft Internet Explorer")[:110])
    win.resize(1100, 760)
    win.show()
    def _front():
        try:
            win.raise_()
            win.activateWindow()
        except Exception:
            pass
        if sys.platform.startswith("win"):
            try:
                h = int(win.winId())
                u = win32_u32()
                u.ShowWindow(h, 9)
                u.BringWindowToTop(h)
                u.SetForegroundWindow(h)
                u.SetWindowPos(h, -1, 0, 0, 0, 0, 3)
                u.SetWindowPos(h, -2, 0, 0, 0, 0, 3)
            except Exception:
                pass
    _front()
    QTimer.singleShot(350, _front)
    return app.exec()


def ie_fetch(url, timeout=15, maxbytes=2 * 1024 * 1024):
    """Fetch a URL with the stdlib. Returns dict(ok, status, url, ctype, data, err)."""
    res = dict(ok=False, status=0, url=url, ctype="", data=b"", err="")
    if url.startswith("file://"):
        try:
            p = urllib.parse.unquote(url[7:])
            if p.startswith("/") and len(p) > 2 and p[2] == ":":
                p = p[1:]
            with open(p, "rb") as fh:
                res.update(ok=True, status=200, ctype="text/html", data=fh.read(maxbytes))
        except Exception as exc:
            res["err"] = str(exc) or exc.__class__.__name__
        return res
    req = urllib.request.Request(url, headers={
        "User-Agent": IE_UA,
        "Accept": "text/html,application/xhtml+xml,image/avif,image/webp,image/*,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.6",
        "Accept-Encoding": "gzip, deflate"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = ie_decompress(resp.read(maxbytes), resp.info().get("Content-Encoding"))
            res.update(ok=True, status=getattr(resp, "status", 200), url=resp.geturl(),
                       ctype=(resp.info().get("Content-Type") or "").lower(), data=data)
    except urllib.error.HTTPError as exc:
        res.update(status=exc.code, url=url, err="HTTP %s" % exc.code)
        try:
            body = exc.read(maxbytes) or b""
            ct = (exc.headers.get("Content-Type") or "").lower() if exc.headers else ""
            body = ie_decompress(body, exc.headers.get("Content-Encoding") if exc.headers else "")
            if body and ("text/html" in ct or not ct):
                res.update(ok=True, ctype=ct or "text/html", data=body)
        except Exception:
            pass
    except Exception as exc:
        res["err"] = str(exc) or exc.__class__.__name__
    return res


def zlib_decompress(data):
    import zlib
    try:
        return zlib.decompress(data, -15)
    except Exception:
        return zlib.decompress(data)


def ie_decode(data, ctype=""):
    charset = ""
    m = re.search(r"charset=([\w\-]+)", ctype or "", re.I)
    if m:
        charset = m.group(1)
    if not charset:
        head = data[:4096].decode("ascii", "ignore")
        m = re.search(r"""charset\s*=\s*["']?([\w\-]+)""", head, re.I)
        if m:
            charset = m.group(1)
    cands = ([charset] if charset else []) + ["utf-8", "gb18030", "latin-1"]
    for enc in cands:
        try:
            return data.decode(enc)
        except Exception:
            continue
    return data.decode("utf-8", errors="replace")


class _IEHtmlParser(HTMLParser):
    """Very small HTML -> block list converter: headings, paragraphs, lists, links, images, pre."""

    def __init__(self):
        HTMLParser.__init__(self, convert_charrefs=True)
        self.title = ""
        self.blocks = []
        self._runs = []
        self._kind = "p"
        self._level = 0
        self._skip = 0
        self._in_title = False
        self._a = []
        self._flags = []
        self._pre = 0
        self._lists = []
        self._bullet = None

    def _cur_flags(self):
        f = ""
        for ch, _ in self._flags:
            if ch and ch not in f:
                f += ch
        return f

    def _href(self):
        for h, _ in reversed(self._a):
            if h:
                return h
        return None

    def _flush(self, kind=None):
        kind = kind or self._kind
        runs = self._runs
        self._runs = []
        if not runs or len(self.blocks) > 900:
            return
        if kind == "pre":
            text = "".join(t for t, f, h in runs).strip("\n")
            if text.strip():
                self.blocks.append(("pre", 0, [(text[:8000], "", None)]))
            return
        out = []
        prev_sp = True
        for t, f, h in runs:
            t2 = ""
            for ch in t:
                if ch in " \t\r\n\u00a0\u3000":
                    if not prev_sp:
                        t2 += " "
                        prev_sp = True
                else:
                    t2 += ch
                    prev_sp = False
            if t2:
                out.append([t2, f, h])
        while out and out[-1][0].endswith(" "):
            out[-1][0] = out[-1][0][:-1]
            if not out[-1][0]:
                out.pop()
        if not out or not any(t.strip() for t, f, h in out):
            return
        if kind == "li" and self._bullet:
            out.insert(0, [self._bullet, "", None])
            self._bullet = None
        self.blocks.append((kind, self._level, [(t[:4000], f, h) for t, f, h in out]))

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if tag == "title":
            self._in_title = True
            return
        if self._skip:
            if tag in _IE_SKIP:
                self._skip += 1
            return
        if tag in _IE_SKIP:
            self._skip = 1
        elif tag in _IE_H:
            self._flush()
            self._kind = tag
            self._level = 0
        elif tag in _IE_BLOCK:
            self._flush()
            self._kind = "p"
            self._level = 0
        elif tag in ("ul", "ol"):
            self._flush()
            self._lists.append([tag, 0])
        elif tag == "li":
            self._flush()
            self._kind = "li"
            self._level = len(self._lists)
            if self._lists and self._lists[-1][0] == "ol":
                self._lists[-1][1] += 1
                self._bullet = "%d. " % self._lists[-1][1]
            else:
                self._bullet = "\u2022 "
        elif tag == "br":
            self._runs.append(("\n", self._cur_flags(), self._href()))
        elif tag == "hr":
            self._flush()
            self.blocks.append(("hr", 0, []))
        elif tag == "img":
            src = d.get("src") or d.get("data-src") or d.get("data-original") or ""
            alt = re.sub(r"\s+", " ", d.get("alt") or "").strip()
            if src or alt:
                self._flush()
                self.blocks.append(("img", 0, [(src, alt, self._href())]))
        elif tag == "a":
            self._a.append((d.get("href") or "", len(self._a)))
        elif tag in ("td", "th"):
            if self._runs:
                self._runs.append(("  |  ", "", None))
        elif tag in _IE_INLINE:
            self._flags.append((_IE_INLINE[tag], tag))
        elif tag == "pre":
            self._flush()
            self._pre += 1
            self._kind = "pre"

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
            return
        if self._skip:
            if tag in _IE_SKIP and self._skip > 0:
                self._skip -= 1
            return
        if tag in _IE_H:
            self._flush()
            self._kind = "p"
        elif tag in _IE_BLOCK:
            self._flush()
        elif tag in ("ul", "ol"):
            self._flush()
            if self._lists:
                self._lists.pop()
            self._kind = "p"
        elif tag == "li":
            self._flush()
            self._kind = "p"
        elif tag == "a":
            if self._a:
                self._a.pop()
        elif tag in _IE_INLINE:
            for i in range(len(self._flags) - 1, -1, -1):
                if self._flags[i][1] == tag:
                    del self._flags[i]
                    break
        elif tag == "pre":
            self._flush()
            self._pre = max(0, self._pre - 1)
            self._kind = "p"

    def handle_data(self, data):
        if self._in_title:
            self.title += data
            return
        if self._skip or not data:
            return
        self._runs.append((data, self._cur_flags(), self._href()))


def ie_parse_html(text):
    p = _IEHtmlParser()
    try:
        p.feed(text)
        p.close()
    except Exception:
        pass
    try:
        p._flush()
    except Exception:
        pass
    title = re.sub(r"\s+", " ", p.title or "").strip()
    return title, p.blocks


def _ie_make_photo(c, data, maxw):
    """Decode image bytes into (PhotoImage, w, h) scaled to fit maxw x 420, or None."""
    if not data:
        return None
    try:
        from PIL import Image, ImageTk
        im = Image.open(io.BytesIO(data))
        im.load()
        if im.mode not in ("RGB", "RGBA"):
            im = im.convert("RGBA")
        w, h = im.size
        sc = min(1.0, maxw / float(max(1, w)), 420.0 / float(max(1, h)))
        if sc < 0.999:
            im = im.resize((max(1, int(w * sc)), max(1, int(h * sc))), Image.LANCZOS)
        photo = ImageTk.PhotoImage(im, master=c)
        return (photo, photo.width(), photo.height())
    except Exception:
        pass
    try:
        photo = tk.PhotoImage(master=c, data=base64.b64encode(data).decode("ascii"))
        if photo.width() > maxw or photo.height() > 420:
            return None
        return (photo, photo.width(), photo.height())
    except Exception:
        return None


def _ie_word_units(text):
    out = []
    buf = ""
    cjk_punct = "\u3001\u3002\uff0c\uff1b\uff1a\uff01\uff1f\uff08\uff09\u300a\u300b\u201c\u201d\u2018\u2019\u2014\u2026\u00b7"
    for ch in text:
        if ch == "\u00a0":
            ch = " "
        if ch == "\n":
            if buf:
                out.append(buf)
                buf = ""
            out.append("\n")
        elif ch == " ":
            if buf:
                out.append(buf)
                buf = ""
            out.append(" ")
        elif ord(ch) > 0x2E7F or ch in cjk_punct:
            if buf:
                out.append(buf)
                buf = ""
            out.append(ch)
        else:
            buf += ch
    if buf:
        out.append(buf)
    return out


def build_ie(win, opts):
    app = win.app
    st = dict(hist=[], hidx=-1, page=dict(kind="home"), links=[], W=700, todo=[], job=0, imgcache={},
              img_n=0, widgets=[], installing=False,
              emb=dict(proc=None, holder=None, cmd_file="", state_file="", last_url="", last_title="", seq=0))
    addr_var = tk.StringVar()

    tb = tk.Canvas(win.content, height=48, bg="#ECE9D8", highlightthickness=0, bd=0)
    abar = tk.Frame(win.content, bg="#ECE9D8")
    tk.Label(abar, text="地址(D)", bg="#ECE9D8", font=F(9)).pack(side="left", padx=(8, 4))
    addr_entry = tk.Entry(abar, textvariable=addr_var, font=F(9), bg="#FFFFFF", relief="flat",
                          highlightthickness=1, highlightbackground="#7F9DB9", highlightcolor="#316AC5")
    addr_entry.pack(side="left", fill="x", expand=True, ipady=2)
    XPButton(abar, "转到", command=lambda: on_go(), width=52, height=21).pack(side="left", padx=(4, 8))
    status = tk.Frame(win.content, bg="#ECE9D8", height=22)
    stat_lbl = tk.Label(status, text="完成", bg="#ECE9D8", fg="#333333", font=F(8), anchor="w")
    stat_lbl.pack(side="left", padx=8, pady=2)
    page_frame = tk.Frame(win.content, bg="#FFFFFF")
    vsb = tk.Scrollbar(page_frame, orient="vertical")
    vsb.pack(side="right", fill="y")
    page = tk.Canvas(page_frame, bg="#FFFFFF", highlightthickness=0, bd=0, yscrollcommand=vsb.set,
                     yscrollincrement=24)
    page.pack(side="left", fill="both", expand=True)
    vsb.configure(command=page.yview)
    page.bind("<MouseWheel>", lambda e: page.yview_scroll(-3 if e.delta > 0 else 3, "units"))
    page.bind("<Button-4>", lambda e: page.yview_scroll(-3, "units"))
    page.bind("<Button-5>", lambda e: page.yview_scroll(3, "units"))

    MenuBar(win.content, win, [
        ("文件(F)", [dict(label="关闭", cmd=win.close)]),
        ("编辑(E)", [dict(label="全选", cmd=lambda: None)]),
        ("查看(V)", [dict(label="刷新", shortcut="F5", cmd=lambda: refresh())]),
        ("收藏夹(A)", [dict(label="欢迎页", icon="ie", cmd=lambda: navigate(dict(kind="home"))),
                     dict(label="必应搜索", icon="search", cmd=lambda: navigate(dict(kind="search")))]),
        ("工具(T)", [dict(label="用真 IE 内核打开当前网页", icon="ie", cmd=lambda: open_with_qt()),
                     dict(label="用系统浏览器打开当前网页", icon="ie", cmd=lambda: open_external()),
                     dict(label="安装真 IE 内核（PyQt6-WebEngine）", cmd=lambda: start_qt_install()),
                     dict(label="Internet 选项", cmd=lambda: app.msgbox(
            "Internet 选项", "主页: about:home\n\n地址栏可输入网址（http:// 或 https://）访问真实网页，\n输入关键词回车会用必应搜索；也可输入 file:// 路径查看本地文件。\n\n装了真 IE 内核（PyQt6 + PyQt6-WebEngine，Chromium）时，\n网址会用真内核窗口打开，可执行 JavaScript、播放视频（如抖音）；\n未安装时用内置阅读器显示静态网页。", "info"))]),
        ("帮助(H)", [dict(label="关于 Internet Explorer", cmd=lambda: navigate(dict(kind="about")))]),
    ])
    tb.pack(side="top", fill="x")
    abar.pack(side="top", fill="x", pady=(0, 3))
    status.pack(side="bottom", fill="x")
    page_frame.pack(side="top", fill="both", expand=True)

    TB_HITS = []

    def draw_toolbar():
        c = tb
        c.delete("all")
        W = max(700, win.w)
        c.create_line(0, 46, W, 46, fill="#C5C2B8")
        items = [("back", "后退", "back"), ("forward", "前进", "forward"), ("stop", "停止", "stop"),
                 ("refresh", "刷新", "refresh"), ("home", "主页", "home"), ("search", "搜索", "search"),
                 ("favs", "收藏夹", "favs")]
        TB_HITS.clear()
        x = 10
        for key, label, kind in items:
            if key == "search":
                x += 8
                c.create_line(x - 4, 4, x - 4, 40, fill="#C5C2B8")
            cx, cy = x + 18, 16
            if kind in ("back", "forward"):
                c.create_oval(cx - 11, cy - 11, cx + 11, cy + 11, fill="#3FA83A" if kind == "back" else "#8FC98A",
                              outline="#1C6E24", width=2)
                if kind == "back":
                    c.create_line(cx + 4, cy, cx - 5, cy, fill="#FFFFFF", width=2)
                    c.create_line(cx - 5, cy, cx - 1, cy - 4, fill="#FFFFFF", width=2)
                    c.create_line(cx - 5, cy, cx - 1, cy + 4, fill="#FFFFFF", width=2)
                else:
                    c.create_line(cx - 4, cy, cx + 5, cy, fill="#FFFFFF", width=2)
                    c.create_line(cx + 5, cy, cx + 1, cy - 4, fill="#FFFFFF", width=2)
                    c.create_line(cx + 5, cy, cx + 1, cy + 4, fill="#FFFFFF", width=2)
            elif kind == "stop":
                c.create_oval(cx - 11, cy - 11, cx + 11, cy + 11, fill="#E04A38", outline="#8A1A0E", width=2)
                c.create_line(cx - 5, cy - 5, cx + 5, cy + 5, fill="#FFFFFF", width=2)
                c.create_line(cx + 5, cy - 5, cx - 5, cy + 5, fill="#FFFFFF", width=2)
            elif kind == "refresh":
                c.create_oval(cx - 11, cy - 11, cx + 11, cy + 11, fill="#3F86E8", outline="#1A4FA8", width=2)
                c.create_arc(cx - 6, cy - 6, cx + 6, cy + 6, start=40, extent=270, style="arc", outline="#FFFFFF", width=2)
                c.create_polygon(cx + 3, cy - 8, cx + 8, cy - 3, cx + 2, cy - 2, fill="#FFFFFF")
            elif kind == "home":
                c.create_oval(cx - 11, cy - 11, cx + 11, cy + 11, fill="#E8A020", outline="#8A5A00", width=2)
                c.create_polygon(cx - 7, cy, cx, cy - 7, cx + 7, cy, fill="#FFFFFF")
                c.create_rectangle(cx - 4, cy, cx + 4, cy + 6, fill="#FFFFFF")
            elif kind == "search":
                draw_icon(c, cx - 11, cy - 11, 22, "search")
            else:
                draw_icon(c, cx - 11, cy - 11, 22, "folder")
            c.create_text(cx, 37, text=label, fill="#000000", font=F(8))
            TB_HITS.append((x, 0, x + 44, 46, key))
            x += 48

    tb.bind("<Button-1>", lambda e: on_tb(e))

    def on_tb(e):
        for x0, y0, x1, y1, key in TB_HITS:
            if x0 <= e.x <= x1 and y0 <= e.y <= y1:
                if key == "back":
                    if embed_alive():
                        embed_cmd("back")
                    elif st["hidx"] > 0:
                        st["hidx"] -= 1
                        show(st["hist"][st["hidx"]], push=False)
                elif key == "forward":
                    if embed_alive():
                        embed_cmd("forward")
                    elif st["hidx"] < len(st["hist"]) - 1:
                        st["hidx"] += 1
                        show(st["hist"][st["hidx"]], push=False)
                elif key == "refresh":
                    refresh()
                elif key == "home":
                    navigate(dict(kind="home"))
                elif key == "search":
                    navigate(dict(kind="search"))
                elif key == "favs":
                    app.msgbox("收藏夹", "收藏夹中的链接：\n· 欢迎页（本地）\n· 必应搜索（联网）\n· 示例网站 http://example.com/", "info")
                elif key == "stop":
                    if embed_alive():
                        embed_cmd("stop")
                    else:
                        st["job"] += 1
                        stat_lbl.configure(text="已停止")
                return

    # ---- text layout on the page canvas
    def _font(size, flags, bold_all=False, italic_all=False):
        stl = ""
        if bold_all or "b" in flags:
            stl += "bold "
        if italic_all or "i" in flags:
            stl += "italic "
        stl = stl.strip() or "normal"
        if "c" in flags:
            return (MONO_FONT, max(7, size - 1), stl)
        return (UI_FONT, size, stl)

    def flow_runs(runs, y, size, color, bold_all=False, italic_all=False, indent=0):
        c = page
        W = st["W"]
        left = 24 + indent
        right = W - 24
        base_font = _font(size, "", bold_all, italic_all)
        lh = int(_font_obj(base_font).metrics("linespace")) + 3
        cur = []
        x = [left]
        cy = [y]

        def flush():
            while cur and cur[-1][0] == " ":
                cur.pop()
            if not cur:
                return
            for text, flags, href, x0, w in cur:
                f = _font(size, flags, bold_all, italic_all)
                fill = "#1A4FD0" if href else ("#7A1FA0" if "c" in flags else color)
                c.create_text(x0, cy[0], text=text, anchor="nw", font=f, fill=fill)
                if href:
                    asc = int(_font_obj(f).metrics("ascent"))
                    by = cy[0] + asc + 2
                    c.create_line(x0, by, x0 + w, by, fill=fill)
                    st["links"].append((x0 - 2, cy[0] - 1, x0 + w + 2, cy[0] + lh, (lambda h: (lambda: follow(h)))(href)))
            cur[:] = []
            x[0] = left
            cy[0] += lh

        for text, flags, href in runs:
            f = _font(size, flags, bold_all, italic_all)
            fo = _font_obj(f)
            for unit in _ie_word_units(text):
                if unit == "\n":
                    flush()
                    continue
                if unit == " ":
                    if cur:
                        sw = fo.measure(" ")
                        cur.append((" ", flags, href, x[0], sw))
                        x[0] += sw
                    continue
                w = fo.measure(unit)
                if x[0] + w > right and cur:
                    flush()
                cur.append((unit, flags, href, x[0], w))
                x[0] += w
        flush()
        return cy[0]

    def draw_img(src, alt, href, y, base):
        c = page
        W = st["W"]
        maxw = max(160, W - 60)
        photo = None
        if src.startswith("data:"):
            try:
                head, b64 = src.split(",", 1)
                data = base64.b64decode(b64) if ";base64" in head else urllib.parse.unquote_to_bytes(b64)
                photo = _ie_make_photo(c, data, maxw)
            except Exception:
                photo = None
        elif src and st["img_n"] < 12:
            full = urllib.parse.urljoin(base, src)
            if full.lower().startswith(("http://", "https://")):
                key = (full, maxw)
                if key not in st["imgcache"]:
                    st["img_n"] += 1
                    try:
                        res = ie_fetch(full, timeout=5, maxbytes=3 * 1024 * 1024)
                        st["imgcache"][key] = _ie_make_photo(c, res["data"], maxw) if (res["ok"] and res["data"]) else None
                    except Exception:
                        st["imgcache"][key] = None
                photo = st["imgcache"].get(key)
        if photo is None:
            if alt:
                return flow_runs([("[\u56fe\u7247] " + alt, "i", href)], y, 9, "#666666") + 2
            return y
        pw, ph = photo[1], photo[2]
        c.create_image(24, y, image=photo[0], anchor="nw")
        if href:
            st["links"].append((22, y - 2, 26 + pw, y + ph + 2, (lambda h: (lambda: follow(h)))(href)))
        return y + ph + 10

    _IE_H_SIZE = {"h1": 17, "h2": 15, "h3": 13, "h4": 12, "h5": 11, "h6": 11}

    def draw_blocks(pg, y):
        c = page
        W = st["W"]
        base = pg.get("url", "")
        for kind, level, runs in pg.get("blocks", []):
            if kind == "hr":
                c.create_line(24, y + 4, W - 24, y + 4, fill="#BBBBBB")
                y += 14
            elif kind == "img":
                src, alt, href = runs[0]
                y = draw_img(src or "", alt or "", href, y, base)
            elif kind == "pre":
                item = c.create_text(24, y, text=runs[0][0], anchor="nw", fill="#222222", font=Fm(9),
                                     width=max(200, W - 48), justify="left")
                bb = c.bbox(item)
                y = (bb[3] if bb else y + 20) + 10
            elif kind in _IE_H_SIZE:
                y = flow_runs(runs, y, _IE_H_SIZE[kind], "#111111", bold_all=True) + 3
            elif kind == "li":
                y = flow_runs(runs, y, 10, "#1A1A1A", indent=16 + max(0, level - 1) * 20) + 1
            else:
                y = flow_runs(runs, y, 10, "#1A1A1A") + 6
            if y > 40000:
                c.create_text(24, y, text="\u2026\u2026\uff08\u9875\u9762\u8fc7\u957f\uff0c\u5df2\u622a\u65ad\u663e\u793a\uff09",
                              anchor="nw", fill="#888888", font=F(9))
                break
        return y

    def follow(href):
        h = (href or "").strip()
        if not h:
            return
        low = h.lower()
        if low.startswith(("javascript:", "#", "data:")):
            return
        if low.startswith("mailto:"):
            app.msgbox("Internet Explorer", "\u90ae\u4ef6\u94fe\u63a5: " + h[7:], "info")
            return
        base = st["page"].get("url", "")
        full = urllib.parse.urljoin(base, h) if base.startswith(("http://", "https://", "file://")) else h
        go(full)

    # ---- embedded real IE kernel (Windows: Chromium HWND parented into this window)
    def embed_alive():
        e = st["emb"]
        try:
            return bool(e.get("holder") is not None and e.get("proc") is not None and e["proc"].poll() is None)
        except Exception:
            return False

    def embed_cmd(cmd):
        e = st["emb"]
        if not embed_alive():
            return False
        try:
            e["seq"] += 1
            tmp = e["cmd_file"] + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                fh.write("%d|%s\n" % (e["seq"], cmd))
            os.replace(tmp, e["cmd_file"])
            return True
        except Exception:
            return False

    def stop_embed():
        e = st["emb"]
        h = e.get("holder")
        e["holder"] = None
        if h is not None:
            try:
                h.destroy()
            except Exception:
                pass
        p = e.get("proc")
        e["proc"] = None
        if p is not None:
            try:
                if p.poll() is None:
                    p.terminate()
            except Exception:
                pass
        for k in ("cmd_file", "state_file"):
            fp = e.get(k)
            if fp:
                for x in (fp, fp + ".tmp", fp + ".dl", fp + ".dl.tmp"):
                    try:
                        os.remove(x)
                    except Exception:
                        pass
        e["cmd_file"] = ""
        e["state_file"] = ""
        e["last_url"] = ""
        e["last_title"] = ""

    def start_embed(url, push=True):
        stop_embed()
        if not sys.platform.startswith("win") or not ie_kernel_available():
            return False
        holder = None
        try:
            import tempfile
            holder = tk.Frame(page_frame, bg="#FFFFFF")
            holder.place(x=0, y=0, relwidth=1, relheight=1)
            holder.lift()
            holder.update_idletasks()
            app.root.update_idletasks()
            base = os.path.join(tempfile.gettempdir(), "winxp_emb_%d_%d" % (os.getpid(), int(time.time() * 1000) % 1000000))
            cmd_file = base + ".cmd"
            state_file = base + ".state"
            with open(cmd_file, "w", encoding="utf-8") as fh:
                fh.write("")
            proc = launch_qtweb_embed(url, holder.winfo_id(), cmd_file, state_file)
            if proc is None:
                raise RuntimeError("spawn failed")
            st["emb"].update(proc=proc, holder=holder, cmd_file=cmd_file, state_file=state_file, last_url=url)
            show(dict(kind="qtembed", url=url, title="真 IE 内核"), push=push)
            stat_lbl.configure(text="正在用真 IE 内核加载网页...")
            return True
        except Exception:
            stop_embed()
            return False

    def poll_embed():
        e = st["emb"]
        if e.get("holder") is None:
            return
        try:
            df = (e.get("state_file") or "") + ".dl"
            if e.get("state_file") and os.path.isfile(df):
                with open(df, "r", encoding="utf-8") as fh:
                    du = fh.read().strip()
                try:
                    os.remove(df)
                except Exception:
                    pass
                if du.startswith(("http://", "https://")):
                    start_download(du)
        except Exception:
            pass
        if e.get("proc") is not None and e["proc"].poll() is not None:
            old = st["page"] if st["page"].get("kind") == "qtembed" else {}
            stop_embed()
            if win.alive and st["page"].get("kind") == "qtembed":
                show(dict(kind="qt", url=old.get("url", ""), title="真 IE 内核已退出"), push=False)
            return
        try:
            sf = e.get("state_file") or ""
            if sf and os.path.isfile(sf):
                with open(sf, "r", encoding="utf-8", errors="replace") as fh:
                    lines = fh.read().splitlines()
                d = {}
                for ln in lines:
                    if "\t" in ln:
                        k, val = ln.split("\t", 1)
                        d[k] = val
                u = d.get("url", "")
                if u and u.startswith(("http://", "https://", "file://")) and u != e.get("last_url"):
                    e["last_url"] = u
                    if st["page"].get("kind") == "qtembed":
                        st["page"]["url"] = u
                    try:
                        if win.focus_get() is not addr_entry:
                            addr_var.set(u)
                    except Exception:
                        pass
                t = d.get("title", "")
                if t and t != e.get("last_title"):
                    e["last_title"] = t
                    if st["page"].get("kind") == "qtembed":
                        st["page"]["title"] = t
                    try:
                        win.set_title((t or "Microsoft Internet Explorer")[:90] + " - Microsoft Internet Explorer")
                    except Exception:
                        pass
        except Exception:
            pass

    def start_download(url, name=""):
        state = dict(pct=0, msg="正在连接下载源...", err=None, done=False, path="", name=name or "", total=0)
        dwin = None
        parent = None
        lbls = {}
        try:
            dwin = app.mgr.create("dl_%d" % int(time.time() * 1000), "文件下载", 420, 156, icon="ie", resizable=False)
            parent = dwin.content
        except Exception:
            dwin = None
            parent = None
        if parent is not None:
            try:
                fr = tk.Frame(parent, bg="#ECE9D8")
                fr.pack(fill="both", expand=True)
                tk.Label(fr, text="正在下载文件（保存到模拟系统 C:\\下载）", bg="#ECE9D8", fg="#003399", font=F(10, True), anchor="w").place(x=16, y=12)
                lbls["name"] = tk.Label(fr, text=(name or os.path.basename(urllib.parse.urlparse(url).path) or "文件")[:48], bg="#ECE9D8", fg="#222222", font=F(8), anchor="w")
                lbls["name"].place(x=16, y=42)
                lbls["msg"] = tk.Label(fr, text=state["msg"], bg="#ECE9D8", fg="#222222", font=F(8), anchor="w")
                lbls["msg"].place(x=16, y=68)
                lbls["bar"] = tk.Canvas(fr, width=380, height=18, bg="#FFFFFF", highlightthickness=1, highlightbackground="#7F9DB9", bd=0)
                lbls["bar"].place(x=16, y=94)
                lbls["pct"] = tk.Label(fr, text="0%", bg="#ECE9D8", fg="#222222", font=F(8))
                lbls["pct"].place(x=16, y=118)
            except Exception:
                pass

        def work():
            try:
                req = urllib.request.Request(url, headers={"User-Agent": IE_UA, "Accept": "*/*"})
                buf = bytearray()
                with urllib.request.urlopen(req, timeout=25) as r:
                    total = int(r.headers.get("Content-Length") or 0)
                    nm = name or ie_dl_name(r.geturl() or url, r.headers.get("Content-Disposition") or "")
                    state["name"] = nm
                    state["total"] = total
                    while True:
                        chunk = r.read(262144)
                        if not chunk:
                            break
                        buf.extend(chunk)
                        got = len(buf)
                        if total:
                            state["pct"] = min(99, int(got * 100 / total))
                            state["msg"] = "%.2f / %.2f MB" % (got / 1048576.0, total / 1048576.0)
                        else:
                            state["msg"] = "已下载 %.2f MB" % (got / 1048576.0)
                nm = app.add_dl_file(["C:", "下载"], nm, bytes(buf))
                state["name"] = nm
                state["path"] = "C:\\下载\\" + nm
                state["pct"] = 100
                state["done"] = True
            except Exception as exc:
                state["err"] = str(exc) or exc.__class__.__name__
                state["done"] = True

        threading.Thread(target=work, daemon=True).start()

        def poll():
            try:
                if parent is not None and dwin is not None and getattr(dwin, "alive", False):
                    lbls["name"].configure(text=(state.get("name") or "文件")[:48])
                    lbls["msg"].configure(text=state.get("msg") or "")
                    pc = max(0, min(100, int(state.get("pct") or 0)))
                    lbls["pct"].configure(text="%d%%" % pc)
                    bar = lbls["bar"]
                    bar.delete("all")
                    wpx = int(380 * pc / 100.0)
                    x = 2
                    while x < wpx:
                        bar.create_rectangle(x, 2, min(wpx, x + 7), 16, fill="#2F7BE0", outline="")
                        x += 9
            except Exception:
                pass
            if not state.get("done"):
                if dwin is not None and getattr(dwin, "alive", False):
                    try:
                        dwin.after(150, poll)
                    except Exception:
                        pass
                return
            try:
                if dwin is not None and dwin.alive:
                    dwin.close()
            except Exception:
                pass
            if state.get("err"):
                app.msgbox("文件下载", "下载失败：\n" + str(state["err"])[:300], "error")
                return
            pth = state.get("path") or ""
            nm = state.get("name") or ""

            def act(res, nm=nm):
                if res == "run":
                    for ff in list(app.dl_files):
                        if ff.get("name") == nm and (ff.get("path") or [])[-1:] == ["下载"]:
                            app.open_dl_file(ff)
                            break
                elif res == "open":
                    try:
                        app.open_app("mycomputer", view=dict(kind="drive", path=["C:", "下载"]))
                    except Exception:
                        pass
            app.msgbox("文件下载", "下载完成：%s\n\n已保存到模拟系统：%s\n（保存在存档 winxp_save.json 里，重启后仍在）\n\n是否立即运行该文件？（会在真实 Windows 上安装/打开）" % (nm, pth), "info",
                       buttons=[("立即运行", "run", True), ("打开所在文件夹", "open", False), ("关闭", "close", False)], on_result=act)

        poll()

    # ---- network loading (background thread -> polled on the Tk thread)
    def open_url(url, push=True, force_reader=False):
        if not force_reader and url.startswith(("http://", "https://")) and ie_is_download(url):
            start_download(url)
            return
        if not force_reader and url.startswith(("http://", "https://")):
            if embed_alive():
                embed_cmd("url:" + url)
                stat_lbl.configure(text="正在用真 IE 内核打开网页...")
                return
            if ie_kernel_available():
                if start_embed(url, push):
                    return
                if launch_qtweb(url):
                    show(dict(kind="qt", url=url, title="真 IE 内核"), push=push)
                    return
        st["job"] += 1
        myjob = st["job"]
        stat_lbl.configure(text="\u6b63\u5728\u6253\u5f00\u7f51\u9875 " + truncate(url, F(8), 260) + " ...")
        win.set_title("\u6b63\u5728\u6253\u5f00\u7f51\u9875... - Microsoft Internet Explorer")

        def work():
            res = ie_fetch(url)

            def done():
                if myjob != st["job"] or not win.alive:
                    return
                on_fetched(url, res, push)

            st["todo"].append(done)

        threading.Thread(target=work, daemon=True).start()

    def on_fetched(url, res, push):
        if not res["ok"]:
            show(dict(kind="error", url=url, why=res.get("err") or ("HTTP %s" % res.get("status", ""))), push=push)
            return
        ctype = res["ctype"]
        data = res["data"]
        final = res["url"] or url
        if ctype.startswith("image/"):
            maxw = max(200, st["W"] - 60)
            photo = _ie_make_photo(page, data, maxw)
            show(dict(kind="webimg", url=final, title=os.path.basename(final.split("?")[0]) or "\u56fe\u7247", photo=photo), push=push)
            return
        if "pdf" in ctype or "application/octet-stream" in ctype:
            show(dict(kind="page", url=final, title=os.path.basename(final.split("?")[0]) or final,
                      text="\u6b64\u5730\u5740\u8fd4\u56de\u7684\u662f\u4e0b\u8f7d\u6587\u4ef6\uff08%s\uff0c%d \u5b57\u8282\uff09\uff0c\n\u590d\u523b\u7248 Internet Explorer \u4ec5\u80fd\u6d4f\u89c8\u7f51\u9875\u6587\u672c\u4e0e\u56fe\u7247\uff0c\u4e0d\u652f\u6301\u4e0b\u8f7d\u4e0e PDF\u3002" % (ctype, len(data))), push=push)
            return
        text = ie_decode(data, ctype)
        title, blocks = ie_parse_html(text)
        if not title:
            title = urllib.parse.urlparse(final).netloc or final
        low = text.lower()
        vlen = sum(len("".join(t for t, f, h in b[2]).strip()) for b in blocks if b[0] != "img")
        if vlen < 40 and ("<script" in low or "byted_acrawler" in low or "__ac_nonce" in low) and len(text) > 800:
            show(dict(kind="needsjs", url=final, title=title[:80],
                      host=urllib.parse.urlparse(final).netloc or final), push=push)
            return
        if not blocks:
            blocks = [("p", 0, [("\uff08\u6b64\u9875\u9762\u6ca1\u6709\u53ef\u663e\u793a\u7684\u6587\u672c\u5185\u5bb9\uff09", "i", None)])]
        show(dict(kind="web", url=final, title=title[:120], blocks=blocks, status=res["status"]), push=push)

    def poll_jobs():
        while st["todo"]:
            fn = st["todo"].pop(0)
            try:
                fn()
            except Exception:
                pass
        poll_embed()
        if win.alive:
            win.after(60, poll_jobs)

    def on_go():
        go(addr_var.get())

    def go(text):
        t = (text or "").strip()
        if not t:
            return
        low = t.lower()
        if low == "about:blank":
            navigate(dict(kind="blank"))
            return
        if low in ("about:home", "home"):
            navigate(dict(kind="home"))
            return
        if low.startswith("file://"):
            p = urllib.parse.unquote(t[7:])
            if p.startswith("/") and len(p) > 2 and p[2] == ":":
                p = p[1:]
            if os.path.isfile(p):
                navigate(dict(kind="local", path=p))
            else:
                show(dict(kind="error", url=t, why="\u627e\u4e0d\u5230\u6587\u4ef6"), push=True)
            return
        u = ie_norm_url(t)
        if u.startswith(("http://", "https://", "ftp://")):
            open_url(u)
        else:
            navigate(dict(kind="error", url=t, why="\u65e0\u6cd5\u8bc6\u522b\u7684\u5730\u5740"))

    def start_qt_install():
        if st.get("installing"):
            stat_lbl.configure(text="正在安装真 IE 内核，请稍候...")
            return
        st["installing"] = True
        stat_lbl.configure(text="正在安装真 IE 内核（PyQt6 + PyQt6-WebEngine）...")
        show(dict(kind="installing", url="", title="正在安装真 IE 内核"), push=False)

        def work():
            ok, msg = qtweb_install()

            def done():
                st["installing"] = False
                if ok and ie_kernel_available():
                    app.msgbox("真 IE 内核", "真 IE 内核安装完成！\n\n现在在地址栏输入网址（如 www.douyin.com）\n会用 Chromium 内核窗口打开，可显示视频与脚本网页。", "info")
                    draw_page()
                else:
                    show(dict(kind="needsjs", url="", title="安装失败", host=""), push=False)
                    app.msgbox("真 IE 内核", "安装失败。\n" + (msg or "")[:400] + "\n\n也可以手动在命令行执行：\npython -m pip install --no-index --find-links wheels PyQt6 PyQt6-WebEngine", "error")

            st["todo"].append(done)

        threading.Thread(target=work, daemon=True).start()

    def open_with_qt(u=None):
        u = (u or st["page"].get("url") or "").strip()
        if not u.startswith(("http://", "https://")):
            stat_lbl.configure(text="当前页面没有可以用真内核打开的网址")
            return
        if not ie_kernel_available():
            start_qt_install()
            return
        if embed_alive():
            embed_cmd("url:" + u)
            return
        if start_embed(u, False):
            return
        if launch_qtweb(u):
            show(dict(kind="qt", url=u, title="真 IE 内核"), push=False)
        else:
            stat_lbl.configure(text="无法启动真 IE 内核窗口")

    def open_external(u=None):
        u = (u or st["page"].get("url") or "").strip()
        if not u.startswith(("http://", "https://")):
            stat_lbl.configure(text="\u5f53\u524d\u9875\u9762\u6ca1\u6709\u53ef\u6253\u5f00\u7684\u7f51\u5740")
            return
        try:
            import webbrowser
            ok = webbrowser.open(u, new=2)
            stat_lbl.configure(text="\u5df2\u8c03\u7528\u7cfb\u7edf\u6d4f\u89c8\u5668\u6253\u5f00\u6b64\u7f51\u5740" if ok else "\u672a\u80fd\u627e\u5230\u7cfb\u7edf\u6d4f\u89c8\u5668")
        except Exception:
            stat_lbl.configure(text="\u672a\u80fd\u8c03\u7528\u7cfb\u7edf\u6d4f\u89c8\u5668")

    def refresh():
        if embed_alive():
            embed_cmd("refresh")
            return
        pg = st["page"]
        if pg.get("kind") in ("web", "webimg", "needsjs") and pg.get("url", "").startswith(("http://", "https://")):
            open_url(pg["url"], push=False)
        else:
            draw_page()

    addr_entry.bind("<Return>", lambda e: on_go())

    def link(x, y, text, cb, size=10, anchor="w"):
        f = F(size)
        item = page.create_text(x, y, text=text, anchor=anchor, fill="#1A4FD0", font=f)
        bb = page.bbox(item)
        page.create_line(bb[0], bb[3] - 1, bb[2], bb[3] - 1, fill="#1A4FD0")
        st["links"].append((bb[0] - 3, bb[1] - 3, bb[2] + 3, bb[3] + 3, cb))
        return bb[3] - bb[1]

    def draw_page():
        c = page
        for wd in st["widgets"]:
            try:
                wd.destroy()
            except Exception:
                pass
        st["widgets"] = []
        c.delete("all")
        st["links"] = []
        c.update_idletasks()
        W = c.winfo_width()
        if W < 100:
            W = max(640, win.w - 32)
        st["W"] = W
        pg = st["page"]
        kind = pg["kind"]
        url = pg.get("url", "")
        title = "Microsoft Internet Explorer"
        if kind == "home":
            title = "\u6b22\u8fce\u4f7f\u7528 Internet Explorer"
            url = "about:home"
            hgrad(c, 0, 0, W, 84, [(0.0, "#1B59C4"), (0.5, "#3F88E4"), (1.0, "#A9D3F7")])
            c.create_text(28, 30, text="\u6b22\u8fce\u4f7f\u7528 Internet Explorer", anchor="w", fill="#FFFFFF", font=(UI_FONT, 19, "bold"))
            c.create_text(28, 60, text="\u66f4\u5feb\u901f\u3001\u66f4\u5b89\u5168\u3001\u66f4\u7b80\u5355", anchor="w", fill="#DCEBFF", font=F(10))
            c.create_text(W - 22, 46, text="Microsoft", anchor="e", fill="#FFFFFF", font=("DejaVu Sans", 16, "bold"))
            y = 108
            home_lines = ["\u5728\u4e0b\u65b9\u5730\u5740\u680f\u8f93\u5165\u7f51\u5740\uff08\u5982 example.com\uff09\u6216\u5173\u952e\u8bcd\u56de\u8f66\uff1a",
                          "\u00b7 \u8f93\u5165\u7f51\u5740\u53ef\u4ee5\u6253\u5f00\u771f\u5b9e\u7f51\u9875\uff08\u7eaf\u6587\u672c\u3001\u94fe\u63a5\u3001\u56fe\u7247\uff09",
                          "\u00b7 \u8f93\u5165\u5173\u952e\u8bcd\u56de\u8f66\u4f1a\u7528\u5fc5\u5e94\u641c\u7d22\u771f\u5b9e\u7ed3\u679c",
                          "\u00b7 \u5185\u7f6e\u9605\u8bfb\u5668\u4e0d\u6267\u884c JavaScript\uff0c\u4e0d\u652f\u6301\u89c6\u9891\u4e0e\u590d\u6742 CSS \u6392\u7248"]
            if ie_kernel_available():
                home_lines.append("\u00b7 \u5df2\u88c5\u771f IE \u5185\u6838\uff08Chromium\uff09\uff1a\u8f93\u5165\u7f51\u5740\u4f1a\u7528\u771f\u5185\u6838\u7a97\u53e3\u6253\u5f00\uff0c\u53ef\u663e\u793a\u6296\u97f3\u3001\u89c6\u9891\u7b49\u811a\u672c\u7f51\u9875")
            else:
                home_lines.append("\u00b7 \u672a\u88c5\u771f IE \u5185\u6838\uff1a\u83dc\u5355 \u5de5\u5177 \u2192 \u5b89\u88c5\u771f IE \u5185\u6838 \u540e\u53ef\u6253\u5f00\u6296\u97f3\u7b49\u811a\u672c\u7f51\u9875")
            for ln in home_lines:
                c.create_text(30, y, text=ln, anchor="w", fill="#222222", font=F(10))
                y += 24
            y += 14
            c.create_text(30, y, text="\u5e38\u7528\u94fe\u63a5", anchor="w", fill="#1A4DB0", font=F(10, True))
            y += 26
            y += link(44, y, "\u793a\u4f8b\u7f51\u7ad9 example.com\uff08\u8054\u7f51\uff09", lambda: go("https://example.com/")) + 12
            y += link(44, y, "Python \u5b98\u7f51 python.org\uff08\u8054\u7f51\uff09", lambda: go("https://www.python.org/")) + 12
            y += link(44, y, "\u5fc5\u5e94\u641c\u7d22\uff08\u8054\u7f51\uff09", lambda: navigate(dict(kind="search"))) + 12
            y += link(44, y, "Microsoft Windows XP \u4e3b\u9875\uff08\u672c\u5730\u6f14\u793a\uff09", lambda: navigate(dict(kind="xp"))) + 12
            y += link(44, y, "\u5173\u4e8e Internet Explorer", lambda: navigate(dict(kind="about"))) + 12
        elif kind == "xp":
            title = "Microsoft Windows XP \u4e3b\u9875"
            hgrad(c, 0, 0, W, 70, [(0.0, "#2E8B2A"), (0.6, "#5FBF4A"), (1.0, "#C8ECB0")])
            c.create_text(28, 36, text="Windows XP Professional", anchor="w", fill="#FFFFFF", font=("DejaVu Sans", 19, "bold"))
            y = 100
            for ln in ("Windows XP \u662f Microsoft \u4e8e 2001 \u5e74\u53d1\u5e03\u7684\u7ecf\u5178\u64cd\u4f5c\u7cfb\u7edf\uff0c",
                       "\u4ee5 Luna \u84dd\u8272\u4e3b\u9898\u3001\u84dd\u5929\u767d\u4e91\u7eff\u8349\u5730\u58c1\u7eb8\u548c\u5f00\u59cb\u83dc\u5355\u95fb\u540d\u3002",
                       "\u672c\u9875\u9762\u662f\u590d\u523b\u7248\u5185\u7f6e\u7684\u672c\u5730\u6f14\u793a\u9875\u3002"):
                c.create_text(30, y, text=ln, anchor="w", fill="#222222", font=F(10))
                y += 26
            y += 10
            link(30, y, "\u2190 \u8fd4\u56de\u6b22\u8fce\u9875", lambda: navigate(dict(kind="home")))
        elif kind == "about":
            title = "\u5173\u4e8e Internet Explorer"
            url = "about:blank"
            y = 40
            for ln in ("\u5173\u4e8e Internet Explorer\uff08Python \u590d\u523b\u7248\uff09", "",
                       "\u7248\u672c: 8.0.6001.18702\uff08\u590d\u523b\uff09",
                       "\u5f15\u64ce: Python \u6807\u51c6\u5e93 urllib + html.parser\uff0ctkinter Canvas \u6392\u7248",
                       "\u652f\u6301: \u771f\u5b9e\u7f51\u9875\u6587\u672c\u3001\u94fe\u63a5\u3001\u56fe\u7247\uff08\u8fde\u63a5\u4e92\u8054\u7f51\u65f6\uff09",
                       "\u4e0d\u652f\u6301: JavaScript\u3001CSS \u5e03\u5c40\u3001\u89c6\u9891\u3001Cookie \u4e0e\u767b\u5f55",
                       "\u9700\u8981 JavaScript \u7684\u7f51\u9875\u4f1a\u63d0\u793a\uff0c\u53ef\u70b9\u51fb\u6309\u94ae\u7528\u7cfb\u7edf\u6d4f\u89c8\u5668\u6253\u5f00"):
                c.create_text(30, y, text=ln, anchor="w", fill="#222222", font=F(10, True if y == 40 else False))
                y += 28
            link(30, y + 10, "\u2190 \u8fd4\u56de\u6b22\u8fce\u9875", lambda: navigate(dict(kind="home")))
        elif kind == "search":
            title = "\u5fc5\u5e94\u641c\u7d22"
            url = IE_SEARCH_URL
            hgrad(c, 0, 0, W, 76, [(0.0, "#1B59C4"), (0.6, "#3F88E4"), (1.0, "#9CCCF5")])
            c.create_text(28, 38, text="\u5fc5\u5e94\u641c\u7d22\uff08\u8054\u7f51\u771f\u5b9e\u641c\u7d22\uff09", anchor="w", fill="#FFFFFF", font=(UI_FONT, 18, "bold"))
            ent = tk.Entry(c, font=F(10), bg="#FFFFFF", relief="flat", highlightthickness=1,
                           highlightbackground="#7F9DB9", highlightcolor="#316AC5")
            c.create_window(28, 102, window=ent, width=336, height=26, anchor="nw")
            btn = XPButton(c, "\u641c\u7d22", command=lambda: (ent.get().strip() and go(ent.get().strip())), width=62, height=24)
            c.create_window(370, 102, window=btn, anchor="nw")
            ent.bind("<Return>", lambda e: (ent.get().strip() and go(ent.get().strip())))
            st["widgets"] += [ent, btn]
            c.create_text(30, 150, text="\u8f93\u5165\u5173\u952e\u8bcd\u540e\u56de\u8f66\uff0c\u5c06\u7528\u5fc5\u5e94\u641c\u7d22\u771f\u5b9e\u7f51\u9875\uff08\u9700\u8981\u8054\u7f51\uff09\uff1a", anchor="w", fill="#222222", font=F(10))
            y = 180
            for q in ("Windows XP", "Python tkinter \u6559\u7a0b", "\u626b\u96f7 \u73a9\u6cd5", "\u7eb8\u724c \u63a5\u9f99"):
                y += link(44, y, q, (lambda qq: (lambda: go(qq)))(q)) + 10
            link(30, y + 16, "\u2190 \u8fd4\u56de\u6b22\u8fce\u9875", lambda: navigate(dict(kind="home")))
        elif kind == "local":
            path = pg.get("path", "")
            title = os.path.basename(path)
            url = "file://" + path
            t = read_text_file(path) or ""
            c.create_text(24, 24, text=title, anchor="nw", fill="#111111", font=F(11, True))
            c.create_text(24, 54, text=t, anchor="nw", fill="#222222", font=F(10), width=max(200, W - 48), justify="left")
        elif kind == "error":
            title = "\u65e0\u6cd5\u663e\u793a\u7f51\u9875"
            shown = url or "http://www.example.com/"
            c.create_text(28, 36, text="\u65e0\u6cd5\u663e\u793a\u7f51\u9875", anchor="w", fill="#000000", font=(UI_FONT, 19, "bold"))
            c.create_line(28, 62, W - 28, 62, fill="#CCCCCC")
            c.create_text(28, 88, text="Internet Explorer \u65e0\u6cd5\u663e\u793a\u8be5\u7f51\u9875", anchor="w", fill="#000000", font=F(11, True))
            c.create_text(28, 118, text="\u60a8\u6b63\u5728\u67e5\u627e\u7684\u7f51\u9875\u53ef\u80fd\u6682\u65f6\u4e0d\u53ef\u7528\uff0c\u6216\u8005\u7f51\u7ad9\u7684\u6280\u672f\u95ee\u9898\u5bfc\u81f4\u3002", anchor="w", fill="#222222", font=F(10))
            y = 150
            c.create_text(28, y, text="\u60a8\u53ef\u4ee5\u5c1d\u8bd5\u4ee5\u4e0b\u64cd\u4f5c:", anchor="w", fill="#222222", font=F(10))
            for ln in ("\u00b7 \u68c0\u67e5\u5730\u5740\u680f\u4e2d\u952e\u5165\u7684\u7f51\u5740\u662f\u5426\u6b63\u786e",
                       "\u00b7 \u5355\u51fb\u201c\u5237\u65b0\u201d\u6309\u94ae\u91cd\u8bd5\uff08\u6309 F5\uff09",
                       "\u00b7 \u68c0\u67e5\u60a8\u7684\u7f51\u7edc\u8fde\u63a5\u662f\u5426\u6b63\u5e38",
                       "\u00b7 \u90e8\u5206\u7f51\u7ad9\u4f1a\u62d2\u7edd\u975e\u6d4f\u89c8\u5668\u5ba2\u6237\u7aef\u8bbf\u95ee"):
                y += 24
                c.create_text(40, y, text=ln, anchor="w", fill="#222222", font=F(10))
            y += 36
            c.create_text(28, y, text="\u627e\u4e0d\u5230\u670d\u52a1\u5668\u6216 DNS \u9519\u8bef  (%s)%s" % (
                shown, ("  " + str(pg.get("why"))) if pg.get("why") else ""), anchor="w", fill="#555555", font=F(9))
            link(28, y + 36, "\u2190 \u8fd4\u56de\u6b22\u8fce\u9875", lambda: navigate(dict(kind="home")))
        elif kind == "needsjs":
            title = pg.get("title") or "\u6b64\u7f51\u9875\u9700\u8981 JavaScript"
            c.create_text(28, 34, text="\u6b64\u7f51\u9875\u9700\u8981 JavaScript", anchor="w", fill="#000000", font=(UI_FONT, 19, "bold"))
            c.create_line(28, 62, W - 28, 62, fill="#CCCCCC")
            c.create_text(28, 92, text="Internet Explorer\uff08Python \u590d\u523b\u7248\uff09\u4e0d\u6267\u884c JavaScript\uff0c\u65e0\u6cd5\u663e\u793a\u8fd9\u4e2a\u7f51\u9875\u3002", anchor="w", fill="#222222", font=F(10))
            c.create_text(28, 122, text="\u7ad9\u70b9 %s \u7684\u9875\u9762\u7531\u811a\u672c\u52a8\u6001\u751f\u6210\uff08\u5982\u6296\u97f3\u3001B \u7ad9\u3001\u5fae\u535a\u7b49\uff09\uff0c\u9700\u8981\u5b8c\u6574\u6d4f\u89c8\u5668\u624d\u80fd\u663e\u793a\u4e0e\u64ad\u653e\u89c6\u9891\u3002" % (pg.get("host") or ""), anchor="w", fill="#222222", font=F(10))
            c.create_text(28, 154, text="\u53ef\u9009\uff1a\u7528\u771f IE \u5185\u6838\uff08Chromium\uff0c\u53ef\u6267\u884c JavaScript \u4e0e\u64ad\u653e\u89c6\u9891\uff09\u6216\u7535\u8111\u81ea\u5e26\u7684\u6d4f\u89c8\u5668\u6253\u5f00\uff1a", anchor="w", fill="#222222", font=F(10))
            btn = XPButton(c, "用真 IE 内核打开" if ie_kernel_available() else "安装真 IE 内核(离线)", command=(lambda u=pg.get("url", ""): open_with_qt(u)), width=150, height=26)
            c.create_window(28, 180, window=btn, anchor="nw")
            st["widgets"].append(btn)
            btn2 = XPButton(c, "用系统浏览器打开", command=lambda u=pg.get("url", ""): open_external(u), width=132, height=26)
            c.create_window(202, 180, window=btn2, anchor="nw")
            st["widgets"].append(btn2)
            c.create_text(28, 228, text=pg.get("url", ""), anchor="w", fill="#1A4FD0", font=F(9))
            link(28, 262, "\u2190 \u8fd4\u56de\u6b22\u8fce\u9875", lambda: navigate(dict(kind="home")))
        elif kind == "qtembed":
            title = pg.get("title") or "\u771f IE \u5185\u6838"
            c.create_text(24, 30, text="\u6b63\u5728\u7528\u771f IE \u5185\u6838\uff08Chromium\uff09\u663e\u793a\u7f51\u9875...", anchor="w", fill="#555555", font=F(10))
        elif kind == "qt":
            title = "真 IE 内核 - Microsoft Internet Explorer"
            c.create_text(28, 34, text="已用真 IE 内核（Chromium）打开此网址", anchor="w", fill="#000000", font=(UI_FONT, 17, "bold"))
            c.create_line(28, 62, W - 28, 62, fill="#CCCCCC")
            c.create_text(28, 92, text="网页已用真 IE 内核（Chromium）显示，支持 JavaScript、视频播放与登录；Windows 下内嵌在当前窗口内显示，其他系统为独立窗口。", anchor="w", fill="#222222", font=F(10))
            c.create_text(28, 122, text=pg.get("url", ""), anchor="w", fill="#1A4FD0", font=F(9))
            b1 = XPButton(c, "再次用真内核打开", command=lambda u=pg.get("url", ""): open_with_qt(u), width=124, height=26)
            c.create_window(28, 152, window=b1, anchor="nw")
            st["widgets"].append(b1)
            link(28, 206, "改用内置阅读器打开（不执行 JavaScript）", lambda u=pg.get("url", ""): open_url(u, push=False, force_reader=True))
            link(28, 232, "用系统浏览器打开", lambda u=pg.get("url", ""): open_external(u))
            link(28, 268, "\u2190 \u8fd4\u56de\u6b22\u8fce\u9875", lambda: navigate(dict(kind="home")))
        elif kind == "installing":
            title = "正在安装真 IE 内核"
            c.create_text(28, 34, text="正在安装真 IE 内核（PyQt6 + PyQt6-WebEngine）", anchor="w", fill="#000000", font=(UI_FONT, 17, "bold"))
            c.create_line(28, 62, W - 28, 62, fill="#CCCCCC")
            c.create_text(28, 92, text="优先从程序自带的 wheels 文件夹离线安装（约 152 MB，1~3 分钟）；没有自带安装包时才联网下载（约 220 MB）。", anchor="w", fill="#222222", font=F(10))
            c.create_text(28, 122, text="安装期间请保持本窗口打开，完成后会自动提示；安装完成后在地址栏输入网址即用 Chromium 内核打开。", anchor="w", fill="#222222", font=F(10))
        elif kind == "blank":
            title = "about:blank"
            url = "about:blank"
        elif kind == "web":
            title = pg.get("title") or url
            url = pg.get("url", "")
            ti = c.create_text(24, 18, text=title, anchor="nw", fill="#111111", font=F(15, True),
                               width=max(240, W - 48), justify="left")
            bb = c.bbox(ti)
            y = (bb[3] if bb else 44) + 6
            c.create_text(24, y, text=url, anchor="nw", fill="#2E7D32", font=F(8))
            y += 18
            c.create_line(24, y, W - 24, y, fill="#CCCCCC")
            y += 12
            draw_blocks(pg, y)
        elif kind == "webimg":
            title = pg.get("title", "\u56fe\u7247")
            url = pg.get("url", "")
            ph = pg.get("photo")
            if ph is not None:
                c.create_image(max(20, (W - ph[1]) // 2), 20, image=ph[0], anchor="nw")
            else:
                c.create_text(24, 24, text="\uff08\u65e0\u6cd5\u663e\u793a\u6b64\u56fe\u7247\uff09", anchor="nw", fill="#666666", font=F(10))
        elif kind == "page":
            title = pg.get("title", "")
            url = pg.get("url", "")
            c.create_text(28, 36, text=title, anchor="w", fill="#000000", font=(UI_FONT, 18, "bold"))
            c.create_line(28, 60, W - 28, 60, fill="#CCCCCC")
            c.create_text(28, 84, text=pg.get("text", ""), anchor="nw", fill="#222222", font=F(10), width=max(200, W - 56), justify="left")
            items = c.find_all()
            bottom = c.bbox(items[-1])[3] if items else 200
            link(28, bottom + 30, "\u2190 \u8fd4\u56de\u6b22\u8fce\u9875", lambda: navigate(dict(kind="home")))
        addr_var.set(url)
        win.set_title((title or "Microsoft Internet Explorer") + " - Microsoft Internet Explorer")
        stat_lbl.configure(text="\u65e0\u6cd5\u663e\u793a\u7f51\u9875" if kind == "error" else ("\u9700\u8981 JavaScript" if kind == "needsjs" else "\u5b8c\u6210"))
        c.update_idletasks()
        bb = c.bbox("all")
        total = (bb[3] + 30) if bb else 0
        c.configure(scrollregion=(0, 0, W, max(total, page.winfo_height())))
        c.yview_moveto(0)

    def show(pg, push=True):
        if pg.get("kind") != "qtembed" and st["emb"].get("holder") is not None:
            stop_embed()
        if push:
            st["hist"] = st["hist"][:st["hidx"] + 1]
            st["hist"].append(pg)
            st["hidx"] = len(st["hist"]) - 1
        elif 0 <= st["hidx"] < len(st["hist"]):
            st["hist"][st["hidx"]] = pg
        st["page"] = pg
        draw_page()

    def navigate(pg):
        show(pg, push=True)

    def on_page_click(e):
        for x0, y0, x1, y1, cb in reversed(st["links"]):
            if x0 <= e.x <= x1 and y0 <= e.y <= y1:
                cb()
                return

    def on_page_motion(e):
        over = any(x0 <= e.x <= x1 and y0 <= e.y <= y1 for x0, y0, x1, y1, cb in st["links"])
        cur = "hand2" if over else ""
        if str(page["cursor"]) != cur:
            page.configure(cursor=cur)

    page.bind("<Button-1>", on_page_click)
    page.bind("<Motion>", on_page_motion)
    def _ie_cleanup():
        stop_embed()
        return True

    win.before_close = _ie_cleanup
    win.ie_nav = lambda url: go(url)
    win.ie_go = go
    win.ie_st = st
    draw_toolbar()
    navigate(dict(kind="home"))
    win.after(60, poll_jobs)


# ---------------------------------------------------------------- media player
def build_wmp(win, opts):
    app = win.app
    tracks = [("Night Drive", "3:01"), ("Skyline", "2:48"), ("Rainy Window", "3:22"),
              ("Pixel Dream", "2:56"), ("Old Times", "3:12"), ("Bliss", "3:05")]
    st = dict(playing=False, idx=0, t=0.0, dur=181.0, gen=0, W=526)
    win.content.configure(bg="#1B1B1B")
    W = 526

    top = tk.Frame(win.content, bg="#2A2A2A", height=26)
    tk.Label(top, text="现在播放", bg="#2A2A2A", fg="#CCCCCC", font=F(8)).pack(side="left", padx=10)
    tk.Label(top, text="Windows Media Player", bg="#2A2A2A", fg="#888888", font=F(8)).pack(side="right", padx=10)
    viz = tk.Canvas(win.content, width=W, height=158, bg="#000000", highlightthickness=0, bd=0)
    ctrl = tk.Canvas(win.content, width=W, height=58, bg="#2A2A2A", highlightthickness=0, bd=0)
    pl_frame = tk.Frame(win.content, bg="#111111")
    lb = tk.Listbox(pl_frame, bg="#101010", fg="#DDDDDD", font=F(9), selectbackground="#2F6FD8",
                    selectforeground="#FFFFFF", highlightthickness=0, bd=0, activestyle="none", height=6)
    lb.pack(fill="both", expand=True, padx=6, pady=4)
    top.pack(side="top", fill="x")
    viz.pack(side="top", padx=6, pady=(4, 0))
    ctrl.pack(side="top", padx=6, pady=(2, 0))
    pl_frame.pack(side="top", fill="both", expand=True, padx=6, pady=4)

    for i, (name, dur) in enumerate(tracks):
        lb.insert("end", "  %02d. %s%s" % (i + 1, name, " " * max(1, 26 - len(name)) + dur))
    lb.selection_set(0)

    def cur_name():
        return tracks[st["idx"]][0]

    def draw_viz():
        c = viz
        c.delete("v")
        ph = st["t"] * 3.2 + st["idx"] * 1.7
        n = 26
        bw = (W - 24) / float(n)
        for i in range(n):
            if st["playing"]:
                v = 0.12 + 0.88 * abs(math.sin(ph * 1.9 + i * 0.62) * math.sin(ph * 0.73 + i * 0.27) * math.sin(ph + i))
            else:
                v = 0.08 + 0.10 * abs(math.sin(i * 0.9))
            h = max(2, int(v * 118))
            x0 = 12 + i * bw + 2
            x1 = 12 + (i + 1) * bw - 1
            c.create_rectangle(x0, 150 - h, x1, 150, fill=lerp("#1D55C8", "#FF9A2E", min(1.0, v * 1.25)),
                               outline="", tags="v")
        c.create_text(14, 16, text=cur_name(), anchor="w", fill="#FFFFFF", font=(UI_FONT, 12, "bold"), tags="v")
        c.create_text(14, 36, text=("正在播放" if st["playing"] else "已暂停") + "  ·  Windows Media Player", anchor="w",
                      fill="#9FB6D8", font=F(8), tags="v")

    def draw_ctrl():
        c = ctrl
        c.delete("all")
        cy = 26
        for key, x in (("prev", 28), ("play", 64), ("stop", 100), ("next", 136)):
            c.create_oval(x - 14, cy - 14, x + 14, cy + 14, fill="#3A3A3A", outline="#666666")
        # prev
        c.create_polygon(20, cy, 28, cy - 6, 28, cy + 6, fill="#DDDDDD")
        c.create_rectangle(17, cy - 6, 19, cy + 6, fill="#DDDDDD", outline="")
        # play / pause
        if st["playing"]:
            c.create_rectangle(57, cy - 7, 61, cy + 7, fill="#F28C1E", outline="")
            c.create_rectangle(67, cy - 7, 71, cy + 7, fill="#F28C1E", outline="")
        else:
            c.create_polygon(57, cy - 8, 74, cy, 57, cy + 8, fill="#F28C1E")
        # stop
        c.create_rectangle(93, cy - 6, 107, cy + 8 - 2, fill="#DDDDDD", outline="")
        # next
        c.create_polygon(144, cy, 136, cy - 6, 136, cy + 6, fill="#DDDDDD")
        c.create_rectangle(145, cy - 6, 147, cy + 6, fill="#DDDDDD", outline="")
        # seek bar
        sx0, sx1, sy = 172, W - 104, cy + 4
        c.create_line(sx0, sy, sx1, sy, fill="#555555", width=3)
        frac = min(1.0, st["t"] / st["dur"])
        kx = sx0 + (sx1 - sx0) * frac
        c.create_line(sx0, sy, kx, sy, fill="#2F8BE8", width=3)
        c.create_rectangle(kx - 3, sy - 5, kx + 3, sy + 5, fill="#E8E8E8", outline="#333333")
        c.create_text(sx0, 10, text="%d:%02d" % (int(st["t"]) // 60, int(st["t"]) % 60), anchor="w",
                      fill="#AAAAAA", font=F(8))
        c.create_text(sx1, 10, text="%d:%02d" % (int(st["dur"]) // 60, int(st["dur"]) % 60), anchor="e",
                      fill="#AAAAAA", font=F(8))
        c.create_text(W - 10, cy, text="🔊", anchor="e", fill="#CCCCCC", font=("DejaVu Sans", 11))

    def ctrl_click(e):
        x, y = e.x, e.y
        if y < 46 and y > 6:
            if 14 <= x < 44:
                prev_track()
                return
            if 50 <= x < 80:
                toggle_play()
                return
            if 86 <= x < 116:
                stop()
                return
            if 122 <= x < 152:
                next_track()
                return
        sx0, sx1 = 172, W - 104
        if sx0 - 4 <= x <= sx1 + 4 and 8 <= y <= 46:
            st["t"] = max(0.0, min(st["dur"] - 0.5, (x - sx0) / float(sx1 - sx0) * st["dur"]))
            draw_ctrl()

    ctrl.bind("<Button-1>", ctrl_click)

    def toggle_play():
        st["playing"] = not st["playing"]

    def stop():
        st["playing"] = False
        st["t"] = 0.0

    def next_track():
        st["idx"] = (st["idx"] + 1) % len(tracks)
        st["t"] = 0.0
        lb.selection_clear(0, "end")
        lb.selection_set(st["idx"])
        st["playing"] = True

    def prev_track():
        st["idx"] = (st["idx"] - 1) % len(tracks)
        st["t"] = 0.0
        lb.selection_clear(0, "end")
        lb.selection_set(st["idx"])
        st["playing"] = True

    def on_pick(e=None):
        sel = lb.curselection()
        if sel:
            st["idx"] = sel[0]
            st["t"] = 0.0
            st["playing"] = True

    lb.bind("<<ListboxSelect>>", on_pick)

    g = st["gen"]

    def tick():
        if g != st["gen"] or not win.alive:
            return
        if st["playing"]:
            st["t"] += 0.1
            if st["t"] >= st["dur"]:
                next_track()
        draw_viz()
        draw_ctrl()
        win.after(100, tick)

    win.wmp_toggle = toggle_play
    draw_viz()
    draw_ctrl()
    tick()

# ---------------------------------------------------------------- system properties
def build_sysprops(win, opts):
    app = win.app
    bf = tk.Frame(win.content, bg="#ECE9D8")
    bf.pack(side="bottom", fill="x", padx=10, pady=8)
    tabs = XPTabs(win.content)
    tabs.pack(side="top", fill="both", expand=True)
    p1 = tk.Frame(tabs.body, bg="#FFFFFF")
    p2 = tk.Frame(tabs.body, bg="#FFFFFF")
    tabs.add("常规", p1)
    tabs.add("计算机名", p2)

    c1 = tk.Canvas(p1, bg="#FFFFFF", highlightthickness=0, bd=0)
    c1.place(x=0, y=0, relwidth=1.0, relheight=1.0)
    is7 = bool(app.win7)
    if is7:
        draw_win7_logo(c1, 46, 34, 42)
    else:
        fl = asset_photo(c1, "img/flag.png", 52, 46)
        if fl is not None:
            c1.create_image(22, 12, image=fl, anchor="nw")
        else:
            draw_flag(c1, 24, 20, 46)
    c1.create_text(84, 34, text="Microsoft® Windows 7" if is7 else "Microsoft® Windows XP", anchor="w",
                   fill="#1A4F9E" if is7 else "#1A3F8F", font=("DejaVu Sans", 13, "bold"))
    c1.create_text(84, 58, text="Ultimate" if is7 else "Professional", anchor="w", fill="#444444", font=("DejaVu Sans", 10, "italic"))
    c1.create_line(24, 84, 370, 84, fill="#C8C8C8")
    if is7:
        used = max(int(app.save.get("win7_size_mb") or 800), 800)
        lines = [("系统:", True), ("    Microsoft Windows 7", False), ("    Ultimate 版本 (Build 7601: Service Pack 1)", False),
                 ("注册到:", True), ("    Administrator", False), ("    00330-80000-00000-AA123", False),
                 ("计算机:", True), ("    Intel(R) Core(TM) i3 CPU 2.93GHz", False),
                 ("    1024 MB 的内存", False), ("    硬盘空间: 最低 800 MB（已用 %d MB）" % used, False)]
        if app.save.get("win7_keep") is False:
            lines.append(("安装方式: 全新安装（不保留数据）", False))
        elif app.save.get("win7_keep") is True:
            lines.append(("安装方式: 升级（已保留数据）", False))
    else:
        lines = [("系统:", True), ("    Microsoft Windows XP", False), ("    Professional 版本 2002", False),
                 ("    Service Pack 3", False), ("注册到:", True), ("    Administrator", False),
                 ("    52273-640-0000356-23914", False), ("计算机:", True),
                 ("    Intel(R) Pentium(R) 4 CPU 2.40GHz", False), ("    512 MB 的内存", False)]
        if app.save.get("xp_small"):
            lines.append(("XP 小更新: 已安装（%s）" % app.save.get("xp_small"), False))
    y = 102
    for t, bold in lines:
        c1.create_text(26, y, text=t, anchor="w", fill="#000000", font=F(9, bold))
        y += 21

    c2 = tk.Canvas(p2, bg="#FFFFFF", highlightthickness=0, bd=0)
    c2.place(x=0, y=0, relwidth=1.0, relheight=1.0)
    c2.create_text(24, 24, text="Windows 使用以下信息在网络上标识您的计算机。", anchor="w", fill="#000000", font=F(9))
    y = 64
    for t, bold in [("计算机名:", True), ("    DANJIE-PC", False), ("", False),
                    ("完整计算机名:", True), ("    danjie-pc", False), ("", False),
                    ("工作组:", True), ("    WORKGROUP", False)]:
        c2.create_text(24, y, text=t, anchor="w", fill="#000000", font=F(9, bold))
        y += 22
    XPButton(p2, "更改...", command=lambda: app.msgbox(
        "计算机名称更改", "更改计算机名需要重新启动计算机。\n（此复刻版中计算机名固定为 DANJIE-PC）", "info"),
             width=78).place(x=24, y=y + 8)

    def _go_upgrade():
        win.close()
        app.show_upgrade_assistant(True)

    if not is7:
        XPButton(bf, "升级到 Windows 7", command=_go_upgrade, width=126).pack(side="left")
    else:
        XPButton(bf, "升级助手", command=app.show_win7_assistant_info, width=86).pack(side="left")
    XPButton(bf, "确定", command=win.close, width=76, default=True).pack(side="right", padx=(8, 0))
    XPButton(bf, "取消", command=win.close, width=76).pack(side="right", padx=(8, 0))
    XPButton(bf, "应用(A)", width=76, disabled=True).pack(side="right", padx=(8, 0))


# ---------------------------------------------------------------- display properties
WALLPAPERS = [("Ascent", "ascent"), ("Autumn", "autumn"), ("Azul", "azul"), ("Bliss", "bliss"),
              ("Follow", "follow"), ("Friend", "friend"), ("Moonflower", "moonflower"),
              ("Radiance", "radiance"), ("Red Moon Desert", "redmoondesert"),
              ("Tulips", "tulips"), ("Wind", "wind"),
              ("Windows 7", "win7"), ("Windows 7 · 雪湖日出", "win7_lake"),
              ("Windows 7 · 山涧瀑布", "win7_fall"), ("Windows 7 · 繁花", "win7_flower"),
              ("晨曦（XP 小更新）", "dawn")]


def wallpaper_list():
    if FORCE_DRAWN:
        return [("Bliss（蓝天白云绿草地）", "bliss"), ("蓝天（经典）", "azul"), ("晚霞", "sunset"), ("草地", "meadow")]
    return WALLPAPERS


def build_display(win, opts):
    app = win.app
    walls = wallpaper_list()
    bf = tk.Frame(win.content, bg="#ECE9D8")
    bf.pack(side="bottom", fill="x", padx=10, pady=8)
    tabs = XPTabs(win.content)
    tabs.pack(side="top", fill="both", expand=True)
    p1 = tk.Frame(tabs.body, bg="#FFFFFF")
    p2 = tk.Frame(tabs.body, bg="#FFFFFF")
    tabs.add("桌面", p1)
    tabs.add("设置", p2)

    prev_frame = tk.Frame(p1, bg="#808080")
    prev_frame.place(x=16, y=16)
    prev = tk.Canvas(prev_frame, width=176, height=124, bg="#3A6EA5", highlightthickness=0, bd=0)
    prev.pack(padx=2, pady=2)
    tk.Label(p1, text="背景(K):", bg="#FFFFFF", font=F(9)).place(x=218, y=14)
    lb = tk.Listbox(p1, font=F(9), bd=0, highlightthickness=1, highlightbackground="#A0A0A0",
                    selectbackground="#316AC5", selectforeground="#FFFFFF", activestyle="none")
    lb.place(x=218, y=36, width=164, height=152)
    sbw = tk.Scrollbar(p1, orient="vertical", command=lb.yview)
    lb.configure(yscrollcommand=sbw.set)
    sbw.place(x=382, y=36, width=16, height=152)

    cur_key = app.desktop.wallpaper

    def draw_preview(kind):
        prev.delete("all")
        draw_wallpaper(prev, 176, 124, kind)
        prev.create_rectangle(0, 0, 175, 123, outline="#555555")

    def on_sel(e=None):
        sel = lb.curselection()
        if sel:
            draw_preview(walls[sel[0]][1])

    for name, key in walls:
        lb.insert("end", "  " + name)
    for i, (name, key) in enumerate(walls):
        if key == cur_key:
            lb.selection_set(i)
    lb.bind("<<ListboxSelect>>", on_sel)
    draw_preview(cur_key)
    tk.Label(p1, text="选择一个背景图片，或单击“浏览”查找其他图片。", bg="#FFFFFF", fg="#666666", font=F(8)).place(x=16, y=200)
    XPButton(p1, "应用壁纸", command=lambda: apply(), width=80).place(x=316, y=196)

    def apply():
        sel = lb.curselection()
        if sel:
            app.desktop.set_wallpaper(walls[sel[0]][1])

    c2 = tk.Canvas(p2, bg="#FFFFFF", highlightthickness=0, bd=0)
    c2.place(x=0, y=0, relwidth=1.0, relheight=1.0)
    c2.create_text(24, 28, text="显示:", anchor="w", font=F(9), fill="#000000")
    c2.create_text(84, 28, text="即插即用监视器 (Python 虚拟显示器)", anchor="w", font=F(9), fill="#000000")
    c2.create_text(24, 60, text="屏幕分辨率", anchor="w", font=F(9, True), fill="#000000")
    c2.create_text(84, 84, text="%d x %d 像素" % (app.W, app.H), anchor="w", font=F(9), fill="#000000")
    c2.create_text(24, 120, text="颜色质量", anchor="w", font=F(9, True), fill="#000000")
    c2.create_text(84, 144, text="最高 (32 位)", anchor="w", font=F(9), fill="#000000")
    c2.create_text(24, 190, text="提示：默认全屏运行，按 F10 可随时切换全屏/窗口模式；\n也可用 --windowed --size 1024x768 以窗口方式启动。", anchor="w",
                   font=F(8), fill="#666666", justify="left")

    def ok():
        apply()
        win.close()

    XPButton(bf, "确定", command=ok, width=76, default=True).pack(side="right", padx=(8, 0))
    XPButton(bf, "取消", command=win.close, width=76).pack(side="right", padx=(8, 0))
    XPButton(bf, "应用(A)", command=apply, width=76).pack(side="right", padx=(8, 0))


# ---------------------------------------------------------------- solitaire
def build_solitaire(win, opts):
    app = win.app
    CW, CH = 64, 88
    W, H = 584, 440
    TX = [14 + i * 82 for i in range(7)]
    CY_TOP = 14
    TY = 116
    RANKS = ["", "A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K"]
    SUITS = ["♠", "♥", "♦", "♣"]
    RED = (1, 2)
    st = dict(stock=[], waste=[], found=[[], [], [], []], tab=[[] for _ in range(7)], sel=None, hits=[])
    cv = tk.Canvas(win.content, width=W, height=H, bg="#0A7A3C", highlightthickness=0, bd=0)
    cv.pack(padx=3, pady=3)
    win.content.configure(bg="#0A7A3C")

    def is_red(card):
        return card[1] in RED

    def is_run(cards):
        for i in range(len(cards) - 1):
            a, b = cards[i], cards[i + 1]
            if a[0] != b[0] + 1 or is_red(a) == is_red(b):
                return False
        return True

    def can_put_tab(card, col_cards):
        if not col_cards:
            return card[0] == 13
        top = col_cards[-1]
        return top[2] and is_red(top) != is_red(card) and top[0] == card[0] + 1

    def can_put_found(card, k):
        pile = st["found"][k]
        if not pile:
            return card[0] == 1
        top = pile[-1]
        return top[1] == card[1] and top[0] == card[0] - 1

    def draw_back(x, y):
        cv.create_polygon(rr_points(x + 3, y + 3, x + CW + 3, y + CH + 3, 6), fill="#052B15", outline="")
        cv.create_polygon(rr_points(x, y, x + CW, y + CH, 6), fill="#2F62C4", outline="#DCE6F5", width=2)
        cv.create_polygon(rr_points(x + 8, y + 8, x + CW - 8, y + CH - 8, 4), fill="#3D74D8", outline="#9FC0F0", width=1)
        cv.create_text(x + CW / 2, y + CH / 2, text="✦", fill="#CFE0FA", font=("DejaVu Sans", 14))

    def draw_face(x, y, card, hi=False):
        r, s = card[0], card[1]
        col = "#C8232C" if s in RED else "#111111"
        cv.create_polygon(rr_points(x + 3, y + 3, x + CW + 3, y + CH + 3, 6), fill="#052B15", outline="")
        cv.create_polygon(rr_points(x, y, x + CW, y + CH, 6), fill="#FFFFFF",
                          outline="#FFD23C" if hi else "#24487F", width=3 if hi else 1)
        cv.create_text(x + 7, y + 3, text=RANKS[r], anchor="nw", fill=col, font=("DejaVu Sans", 10, "bold"))
        cv.create_text(x + 7, y + 19, text=SUITS[s], anchor="nw", fill=col, font=("DejaVu Sans", 9))
        cv.create_text(x + CW / 2, y + CH / 2 + 6, text=SUITS[s], fill=col, font=("DejaVu Sans", 20))

    def draw_slot(x, y):
        cv.create_polygon(rr_points(x, y, x + CW, y + CH, 6), fill="#0B5F30", outline="#2E8F58", width=1)

    def draw():
        cv.delete("all")
        hits = []
        st["hits"] = hits
        if st["stock"]:
            draw_back(TX[0], CY_TOP)
        else:
            draw_slot(TX[0], CY_TOP)
            cv.create_text(TX[0] + CW / 2, CY_TOP + CH / 2, text="↻", fill="#2E8F58", font=("DejaVu Sans", 24))
        hits.append((TX[0], CY_TOP, TX[0] + CW, CY_TOP + CH, "stock", 0, 0))
        wx = TX[1]
        if not st["waste"]:
            draw_slot(wx, CY_TOP)
            hits.append((wx, CY_TOP, wx + CW, CY_TOP + CH, "waste_empty", 0, 0))
        else:
            show = st["waste"][-3:]
            for i, card in enumerate(show):
                draw_face(wx + i * 16, CY_TOP, card, hi=(st["sel"] == ("waste",) and i == len(show) - 1))
            lx = wx + (len(show) - 1) * 16
            hits.append((lx, CY_TOP, lx + CW, CY_TOP + CH, "waste", 0, 0))
        for k in range(4):
            fx = TX[3 + k]
            pile = st["found"][k]
            if not pile:
                draw_slot(fx, CY_TOP)
                hits.append((fx, CY_TOP, fx + CW, CY_TOP + CH, "found_empty", k, 0))
            else:
                draw_face(fx, CY_TOP, pile[-1], hi=(st["sel"] == ("found", k)))
                hits.append((fx, CY_TOP, fx + CW, CY_TOP + CH, "found", k, 0))
        for cidx in range(7):
            col = st["tab"][cidx]
            if not col:
                draw_slot(TX[cidx], TY)
                hits.append((TX[cidx], TY, TX[cidx] + CW, TY + CH, "tab_empty", cidx, 0))
                continue
            y = TY
            for i, card in enumerate(col):
                hi = bool(st["sel"] and st["sel"][0] == "tab" and st["sel"][1] == cidx and i >= st["sel"][2])
                if card[2]:
                    draw_face(TX[cidx], y, card, hi=hi)
                else:
                    draw_back(TX[cidx], y)
                hits.append((TX[cidx], y, TX[cidx] + CW, y + CH, "tab", cidx, i))
                y += 21 if card[2] else 13

    def sel_cards():
        s = st["sel"]
        if not s:
            return None
        if s[0] == "waste":
            return [st["waste"][-1]] if st["waste"] else None
        if s[0] == "found":
            k = s[1]
            return [st["found"][k][-1]] if st["found"][k] else None
        _, c, i = s
        return list(st["tab"][c][i:])

    def pop_selected():
        s = st["sel"]
        if s[0] == "waste":
            return [st["waste"].pop()]
        if s[0] == "found":
            return [st["found"][s[1]].pop()]
        _, c, i = s
        cards = st["tab"][c][i:]
        del st["tab"][c][i:]
        if st["tab"][c] and not st["tab"][c][-1][2]:
            st["tab"][c][-1][2] = True
        return cards

    def try_move(zone, a):
        cards = sel_cards()
        if not cards:
            return False
        ok = False
        if zone in ("found", "found_empty"):
            ok = len(cards) == 1 and can_put_found(cards[0], a)
        elif zone in ("tab", "tab_empty"):
            if zone == "tab" and st["sel"][0] == "tab" and st["sel"][1] == a:
                return False
            ok = can_put_tab(cards[0], st["tab"][a])
        if ok:
            moved = pop_selected()
            if zone in ("found", "found_empty"):
                st["found"][a].append(moved[0])
            else:
                st["tab"][a].extend(moved)
            st["sel"] = None
            return True
        return False

    def check_win():
        if all(len(f) == 13 for f in st["found"]):
            st["sel"] = None
            app.sol_wins += 1
            app.persist(force=True)
            msgbox(app, "纸牌", "恭喜你赢了！\n\n所有 52 张牌都已移入右上角的牌墩。\n这是本机累计赢下的第 %d 局（记录随存档保存）。" % app.sol_wins, "info",
                   buttons=[("再来一局", True, True), ("关闭", False, False)],
                   on_result=lambda r: new_game() if r else None)

    def hit_at(x, y):
        for r in reversed(st["hits"]):
            if r[0] <= x <= r[2] and r[1] <= y <= r[3]:
                return r
        return None

    def on_click(e):
        hit = hit_at(e.x, e.y)
        if hit is None:
            if st["sel"] is not None:
                st["sel"] = None
                draw()
            return
        zone, a, b = hit[4], hit[5], hit[6]
        if zone == "stock":
            st["sel"] = None
            if st["stock"]:
                card = st["stock"].pop()
                st["waste"].append([card[0], card[1], True])
            else:
                st["stock"] = [[c[0], c[1], False] for c in reversed(st["waste"])]
                st["waste"] = []
            draw()
            return
        if st["sel"] is not None:
            if try_move(zone, a):
                draw()
                check_win()
                return
            st["sel"] = None
        if zone == "waste":
            st["sel"] = ("waste",)
            draw()
            return
        if zone == "found":
            st["sel"] = ("found", a)
            draw()
            return
        if zone == "tab":
            col, i = a, b
            card = st["tab"][col][i]
            if not card[2]:
                if i == len(st["tab"][col]) - 1:
                    card[2] = True
                    draw()
                return
            run = st["tab"][col][i:]
            if all(c[2] for c in run) and is_run(run):
                st["sel"] = ("tab", col, i)
                draw()
            return
        st["sel"] = None
        draw()

    def on_dbl(e):
        hit = hit_at(e.x, e.y)
        if hit is None:
            return
        zone, a, b = hit[4], hit[5], hit[6]
        if zone == "waste":
            st["sel"] = ("waste",)
        elif zone == "tab":
            col = a
            col_cards = st["tab"][col]
            if b != len(col_cards) - 1 or not col_cards[b][2]:
                return
            st["sel"] = ("tab", col, b)
        else:
            return
        for k in range(4):
            if try_move("found_empty", k):
                break
        draw()
        check_win()

    def new_game():
        deck = [[r, s, False] for s in range(4) for r in range(1, 14)]
        random.shuffle(deck)
        st["stock"] = deck
        st["waste"] = []
        st["found"] = [[], [], [], []]
        st["tab"] = [[] for _ in range(7)]
        for i in range(7):
            for j in range(i, 7):
                card = st["stock"].pop()
                st["tab"][j].append([card[0], card[1], j == i])
        st["sel"] = None
        draw()

    cv.bind("<Button-1>", on_click)
    cv.bind("<Double-Button-1>", on_dbl)
    MenuBar(win.content, win, [
        ("游戏", [dict(label="发牌", shortcut="F2", cmd=new_game), dict(sep=True), dict(label="退出", cmd=win.close)]),
        ("帮助", [dict(label="关于纸牌", cmd=lambda: msgbox(
            app, "关于纸牌",
            "纸牌（Klondike 接龙 · Python 复刻版）\n\n单击牌堆发牌；单击选中一张牌或一列牌，\n再单击目标列或右上角牌墩移动；双击自动送上牌墩。", "info"))]),
    ])
    win.canvas.bind("<F2>", lambda e: new_game())
    new_game()


# ---------------------------------------------------------------- dialogs
def msgbox(app, title, message, kind="info", buttons=None, on_result=None, width=390):
    buttons = buttons or [("确定", True, True)]
    f = F(9)
    fm = _font_obj(f)
    est = 0
    for ln in message.split("\n"):
        est += max(1, int(fm.measure(ln) / float(width - 104)) + 1)
    h = max(146, 100 + est * 17)
    win = app.mgr.create("msgbox", title, width, h, icon="msg", resizable=False)
    app.center_win(win, 3)
    play_sound({"error": "error", "warn": "exclam"}.get(kind, "ding"))
    ic = tk.Canvas(win.content, width=36, height=36, bg="#ECE9D8", highlightthickness=0, bd=0)
    ic.place(x=16, y=18)
    draw_msg_icon(ic, 0, 0, 36, kind)
    lbl = tk.Label(win.content, text=message, bg="#ECE9D8", fg="#000000", font=f, justify="left", anchor="nw",
                   wraplength=width - 96)
    lbl.place(x=64, y=18, width=width - 80, height=h - 33 - 76)

    default_val = [None]
    for lab, val, is_def in buttons:
        if is_def:
            default_val[0] = val

    def pick(v):
        if not win.alive:
            return
        win.close()
        if on_result:
            on_result(v)

    x = width - 14
    for lab, val, is_def in reversed(buttons):
        b = XPButton(win.content, lab, command=lambda v=val: pick(v), width=76, default=is_def)
        x -= 76
        b.place(x=x, y=h - 33 - 12 - 23)
        x -= 8
    if default_val[0] is not None:
        win.canvas.bind("<Return>", lambda e: pick(default_val[0]))
        win.canvas.focus_set()
    return win


def file_dialog(app, title, init_dir=None, init_file="", on_ok=None, mode="open", filter_ext=".txt"):
    init_dir = init_dir or app.doc_dir()
    if not os.path.isdir(init_dir):
        init_dir = app.fs_root
    w, h = 580, 408
    win = app.mgr.create("filedlg", title, w, h, icon="folder", resizable=False)
    app.center_win(win, 4)
    st = dict(dir=init_dir, entries=[])
    dir_var = tk.StringVar(value=init_dir)
    name_var = tk.StringVar(value=init_file)

    top = tk.Frame(win.content, bg="#ECE9D8")
    top.pack(side="top", fill="x", padx=10, pady=(10, 4))
    tk.Label(top, text="查找范围(I):", bg="#ECE9D8", font=F(9)).pack(side="left")
    de = tk.Entry(top, textvariable=dir_var, font=F(9), bg="#FFFFFF", relief="flat",
                  highlightthickness=1, highlightbackground="#7F9DB9", highlightcolor="#316AC5")
    de.pack(side="left", fill="x", expand=True, padx=(6, 6), ipady=2)
    XPButton(top, "向上", command=lambda: go_up(), width=52, height=21).pack(side="left")

    mid = tk.Frame(win.content, bg="#ECE9D8")
    mid.pack(side="top", fill="both", expand=True, padx=10)
    places = tk.Listbox(mid, width=16, font=F(9), bd=0, highlightthickness=1, highlightbackground="#9AA7B8",
                        selectbackground="#316AC5", selectforeground="#FFFFFF", activestyle="none")
    places.pack(side="left", fill="y")
    for pn in ("我的文档", "桌面", "图片", "音乐"):
        places.insert("end", "  " + pn)
    rframe = tk.Frame(mid, bg="#7F9DB9")
    rframe.pack(side="left", fill="both", expand=True, padx=(6, 0))
    flb = tk.Listbox(rframe, font=F(9), bg="#FFFFFF", bd=0, highlightthickness=0, selectbackground="#316AC5",
                     selectforeground="#FFFFFF", activestyle="none")
    flb.pack(side="left", fill="both", expand=True, padx=1, pady=1)

    bot = tk.Frame(win.content, bg="#ECE9D8")
    bot.pack(side="bottom", fill="x", padx=10, pady=8)
    tk.Label(bot, text="文件名(N):", bg="#ECE9D8", font=F(9)).grid(row=0, column=0, sticky="w")
    ne = tk.Entry(bot, textvariable=name_var, font=F(9), bg="#FFFFFF", relief="flat",
                  highlightthickness=1, highlightbackground="#7F9DB9", highlightcolor="#316AC5")
    ne.grid(row=0, column=1, columnspan=2, sticky="we", padx=(6, 0), ipady=2)
    tk.Label(bot, text="文件类型(T):", bg="#ECE9D8", font=F(9)).grid(row=1, column=0, sticky="w", pady=(6, 0))
    ftype = "文本文档 (*.txt)" if filter_ext == ".txt" else ("PNG 图片 (*.png)" if filter_ext == ".png" else "所有文件 (*.*)")
    tk.Label(bot, text=ftype, bg="#FFFFFF", anchor="w", font=F(9), highlightthickness=1,
             highlightbackground="#9AA7B8").grid(row=1, column=1, sticky="we", padx=(6, 0), pady=(6, 0), ipady=2)
    bf = tk.Frame(bot, bg="#ECE9D8")
    bf.grid(row=0, column=3, rowspan=2, padx=(8, 0))
    bot.columnconfigure(1, weight=1)

    def refresh_list():
        flb.delete(0, "end")
        st["entries"] = []
        try:
            names = sorted(os.listdir(st["dir"]))
        except Exception:
            names = []
        dirs = []
        files = []
        for n in names:
            p = os.path.join(st["dir"], n)
            if os.path.isdir(p):
                dirs.append(n)
            elif filter_ext == ".*" or mode == "open" or n.lower().endswith(filter_ext.lower()):
                if mode == "save" and not n.lower().endswith(filter_ext.lower()):
                    continue
                files.append(n)
        for n in dirs:
            flb.insert("end", "  [目录] " + n)
            st["entries"].append((n, True))
        for n in files:
            flb.insert("end", "          " + n)
            st["entries"].append((n, False))
        dir_var.set(st["dir"])

    def enter_dir(d):
        if os.path.isdir(d):
            st["dir"] = d
            refresh_list()

    def go_up():
        d = os.path.dirname(st["dir"].rstrip("/"))
        if d and d != st["dir"]:
            enter_dir(d)

    def confirm(e=None):
        name = name_var.get().strip()
        if not name:
            return
        if os.path.isabs(name):
            p = name
        else:
            p = os.path.join(st["dir"], name)
        if mode == "save":
            if filter_ext and filter_ext != ".*" and not p.lower().endswith(filter_ext.lower()):
                p = p + filter_ext
            win.close()
            if on_ok:
                on_ok(p)
        else:
            if not os.path.isfile(p):
                msgbox(app, title, "找不到文件\n请确认文件名是否正确后重试。", "error")
                return
            win.close()
            if on_ok:
                on_ok(p)

    def on_place(e=None):
        sel = places.curselection()
        if not sel:
            return
        idx = sel[0]
        enter_dir([app.doc_dir(), app.desk_dir(), app.pics_dir(), app.music_dir()][idx])

    def on_list_sel(e=None):
        sel = flb.curselection()
        if sel:
            n, isdir = st["entries"][sel[0]]
            if not isdir:
                name_var.set(n)

    def on_list_dbl(e=None):
        sel = flb.curselection()
        if not sel:
            return
        n, isdir = st["entries"][sel[0]]
        if isdir:
            enter_dir(os.path.join(st["dir"], n))
        else:
            name_var.set(n)
            confirm()

    places.bind("<<ListboxSelect>>", on_place)
    flb.bind("<<ListboxSelect>>", on_list_sel)
    flb.bind("<Double-Button-1>", on_list_dbl)
    de.bind("<Return>", lambda e: enter_dir(dir_var.get().strip()))
    ne.bind("<Return>", confirm)
    XPButton(bf, "打开" if mode == "open" else "保存", command=confirm, width=76, default=True).pack(side="top", pady=(0, 4))
    XPButton(bf, "取消", command=win.close, width=76).pack(side="top")
    refresh_list()
    win.after(60, ne.focus_set)
    return win

# ---------------------------------------------------------------- application registry
# ---------------------------------------------------------------- WINXP-X86 real-mode kernel (pure-Python host + Unicorn x86 CPU)
X86_BOOT_HEX = (
    "66e98f0000009057494e585058383600020401000200020080f84000120002000000000000000000800029584e495757"
    "494e585020583836202046415431362020200000000000004b45524e454c202042494e426f6f74696e672057494e5850"
    "2d583836206b65726e656c2066726f6d204641543136206469736b2e2e2e0d0a004469736b20626f6f74206661696c75"
    "72650d0a00fa31c08ed88ec08ed0bc007cfb678815427c0000be537c66e8d7000000b800108ec031dbb8810066e8d800"
    "0000660f82b500000031ffb910005189febb487cb90b00268a043a0775064643e2f5eb0c5983c720e2e466e98e000000"
    "59268b451aa3437cb800088ec031dba1437c83f802727783f8f8736d83e802c1e00205a100a3457cb904005153a1457c"
    "66e8740000005b59725467ff05457c000081c30002e2e4a1437cd1e031d2bb0002f7f383c00152b800208ec031db5aa1"
    "437cd1e05231d2b90002f7f183c0015a5231db66e8310000005a89d3268b07a3437cb800088ec0eb86ea00000008be81"
    "7c66e802000000ebfe5056ac84c07406b40ecd10ebf55e5866c331d2b91200f7f188d1fec1a2477c678025477c000001"
    "d1e888c5678a35477c0000678a15427c0000b80102cd1366c3"
)
X86_KERNEL_HEX = (
    "b800088ed88ec08ed0bcfeffbe810266e817000000be0e0366e80e00000066e81900000066e88b000000ebe95056ac84"
    "c07406b40ecd10ebf55e5866c3bfbf0430e4cd163c0d743c3c08741c3c2072f03c7f73ecb40ecd1089fb81ebbf0483fb"
    "3c73dd880547ebd889fb81ebbf0474d04fc60500b008b40ecd10b020cd10b008cd10ebbcc60500b00db40ecd10b00acd"
    "1066c3803c20750346ebf866c38a043a05750c3c0074044647ebf231c066c3b00108c066c3bebf0466e8d5ffffff803c"
    "00660f8489010000bf9f048a043c0074143c2074103c6172063c7a77022c2088054746ebe6c6050066e8a5ffffff89f3"
    "be9f04bf530266e8a1ffffff660f8494000000be9f04bf580266e88effffff660f84a2000000be9f04bf5c0266e87bff"
    "ffff660f8499000000be9f04bf600266e868ffffff660f8491000000be9f04bf640266e855ffffff660f8489000000be"
    "9f04bf690266e842ffffff660f848e000000be9f04bf6f0266e82fffffff660f848b000000be9f04bf730266e81cffff"
    "ff660f84ba000000be130366e89bfeffff66e9ba000000be2e0366e88cfeffffbe420366e883feffffbe850366e87afe"
    "ffff66e999000000b401cd6066e98f000000b80300cd1066e984000000bed60366e856feffffeb7989da803f007406b4"
    "02cd60eb6cbe130466e83efeffffeb6189da803f007503ba7802b404cd60eb5189da803f007430b405cd60721fb80010"
    "8ed88ec09a00010010b800088ed88ec0b00db40ecd10b00acd10eb25be440466e8f7fdffffeb1abe2a0466e8ecfdffff"
    "eb0fbe550466e8e1fdffffb4ffcd60ebfe66c348454c500044495200434c530056455200545950450057524954450052"
    "554e0045584954004e4f54452e5458540057494e58502d58383620302e3120287265616c2d6d6f646520783836206b65"
    "726e656c2c20626f6f7465642066726f6d204641543136206469736b20696d616765290d0a33322d626974206469736b"
    "2066696c652073617665642061732077696e78705f7838362e696d672c206b65726e656c206c6f616465642062792062"
    "6f6f7420736563746f722e0d0a00433a5c3e0042616420636f6d6d616e64206f722066696c65206e616d650d0a004845"
    "4c5020202d20746869732068656c700d0a00444952202f20545950452066696c65202f2052554e2066696c652e434f4d"
    "202f205752495445205b66696c655d202f20434c53202f20564552202f20455849540d0a0052554e206c6f6164732061"
    "202e434f4d2070726f6772616d20696e746f203078313030303a307831303020616e642063616c6c732069743b206974"
    "2072657475726e73207769746820524554462e0d0a0057494e58502d583836206b65726e656c20302e31202020435055"
    "3a20556e69636f726e207838362020204469736b3a2046415431362031364d420d0a0055736167653a20545950452066"
    "696c656e616d650d0a0055736167653a2052554e2066696c656e616d652e434f4d0d0a0046696c65206e6f7420666f75"
    "6e640d0a005368757474696e6720646f776e2057494e58502d5838362e204469736b20696d6167652073617665642e20"
    "596f752063616e20636c6f736520746869732077696e646f772e0d0a0000000000000000000000000000000000000000"
    "000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000"
    "000000000000000000000000000000000000000000000000000000000000000000"
)
X86_HELLO_HEX = (
    "ba0f01b409cd21ba9301b409cd21cb48656c6c6f2066726f6d2061207265616c20783836206d616368696e652d636f64"
    "652070726f6772616d210d0a4c6f616465642066726f6d204641543136206469736b20627920746865206b65726e656c"
    "2c2072756e6e696e67206174203078313030303a30783130302c207072696e74696e672076696120494e54203231682e"
    "0d0a2450726f6772616d2066696e69736865642c2072657475726e696e6720746f206b65726e656c202852455446292e"
    "2e2e0d0a24"
)
X86_README = ("WINXP-X86 disk image (FAT16, 16 MB)\r\n"
              "Commands: HELP, DIR, TYPE file, RUN file.COM, WRITE [file], CLS, VER, EXIT\r\n"
              "Kernel and programs are real x86 machine code, executed on Unicorn CPU.\r\n")


def x86_has_unicorn():
    try:
        import unicorn  # noqa
        return True
    except Exception:
        return False


class X86Fat16(object):
    SEC = 512
    TOTAL_SEC = 32768
    SPC = 4
    RESERVED = 1
    NFATS = 2
    ROOTENT = 512
    SPF = 64
    ROOT_SECS = 32
    DATA_START = 161
    CLUSTER = 2048

    def __init__(self, path, boot_sector):
        self.path = path
        self.CLUSTERS = (self.TOTAL_SEC - self.DATA_START) // self.SPC
        if os.path.isfile(path) and os.path.getsize(path) == self.TOTAL_SEC * self.SEC:
            with open(path, "rb") as fh:
                self.img = bytearray(fh.read())
        else:
            self.img = bytearray(self.TOTAL_SEC * self.SEC)
            self.img[0:self.SEC] = boot_sector.ljust(self.SEC, b"\x00")[:self.SEC]
            fat = bytearray(self.SPF * self.SEC)
            struct.pack_into("<H", fat, 0, 0xFFF8)
            struct.pack_into("<H", fat, 2, 0xFFFF)
            for i in range(self.NFATS):
                off = (self.RESERVED + i * self.SPF) * self.SEC
                self.img[off:off + len(fat)] = fat
            self.flush()

    def flush(self):
        tmp = self.path + ".tmp"
        with open(tmp, "wb") as fh:
            fh.write(self.img)
        os.replace(tmp, self.path)

    def _fo(self, c):
        return self.RESERVED * self.SEC + c * 2

    def get_fat(self, c):
        return struct.unpack_from("<H", self.img, self._fo(c))[0]

    def set_fat(self, c, v):
        for i in range(self.NFATS):
            struct.pack_into("<H", self.img, (self.RESERVED + i * self.SPF) * self.SEC + c * 2, v)

    def _root(self):
        return (self.RESERVED + self.NFATS * self.SPF) * self.SEC

    def entries(self):
        out = []
        base = self._root()
        for i in range(self.ROOTENT):
            e = self.img[base + i * 32: base + i * 32 + 32]
            if e[0] == 0:
                break
            if e[0] == 0xE5 or e[11] == 0x0F or (e[11] & 0x08):
                continue
            nm = e[0:8].decode("ascii", "replace").rstrip()
            ex = e[8:11].decode("ascii", "replace").rstrip()
            out.append(dict(slot=i, raw=nm, ext=ex, full=(nm + ("." + ex if ex else "")),
                            size=struct.unpack_from("<I", e, 28)[0], cluster=struct.unpack_from("<H", e, 26)[0]))
        return out

    def find(self, fname):
        n = (fname or "").upper()
        for e in self.entries():
            if e["full"] == n:
                return e
        return None

    def _chain(self, c):
        out = []
        seen = set()
        while 2 <= c < 0xFFF8 and c not in seen:
            seen.add(c)
            out.append(c)
            c = self.get_fat(c)
        return out

    def read(self, fname):
        e = self.find(fname)
        if not e or e["cluster"] < 2:
            return None
        data = bytearray()
        for c in self._chain(e["cluster"]):
            off = (self.DATA_START + (c - 2) * self.SPC) * self.SEC
            data += self.img[off:off + self.CLUSTER]
        return bytes(data[:e["size"]])

    def _alloc(self, n):
        need = (n + self.CLUSTER - 1) // self.CLUSTER
        free = []
        c = 2
        while c < 2 + self.CLUSTERS and len(free) < need:
            if self.get_fat(c) == 0:
                free.append(c)
            c += 1
        if len(free) < need:
            raise RuntimeError("disk full")
        for i, c in enumerate(free):
            self.set_fat(c, free[i + 1] if i + 1 < len(free) else 0xFFFF)
        return free

    def write(self, fname, data):
        fs = fname.upper()
        base_n, ext = (fs.rsplit(".", 1) + [""])[:2] if "." in fs else (fs, "")
        clean = lambda t: "".join(ch for ch in t if ch.isalnum() or ch in "_~$!#%&'-@^`{}()")
        n83 = (clean(base_n)[:8].ljust(8) + clean(ext)[:3].ljust(3)).encode("ascii", "replace")
        e = self.find(fs)
        base = self._root()
        if e:
            for x in self._chain(e["cluster"]):
                self.set_fat(x, 0)
            slot = e["slot"]
            if not data:
                self.img[base + slot * 32] = 0xE5
                self.flush()
                return
        else:
            slot = None
            for i in range(self.ROOTENT):
                b = self.img[base + i * 32]
                if b == 0 or b == 0xE5:
                    slot = i
                    break
            if slot is None:
                raise RuntimeError("root dir full")
        chain = self._alloc(len(data)) if data else []
        for i, c in enumerate(chain):
            off = (self.DATA_START + (c - 2) * self.SPC) * self.SEC
            chunk = data[i * self.CLUSTER:(i + 1) * self.CLUSTER]
            self.img[off:off + self.CLUSTER] = chunk.ljust(self.CLUSTER, b"\x00")
        ent = bytearray(32)
        ent[0:11] = n83
        ent[11] = 0x20
        struct.pack_into("<H", ent, 26, chain[0] if chain else 0)
        struct.pack_into("<I", ent, 28, len(data))
        self.img[base + slot * 32: base + slot * 32 + 32] = ent
        self.flush()


class X86VM(object):
    ROWS = 25
    COLS = 80

    def __init__(self, img_path, boot):
        from unicorn import Uc, UC_ARCH_X86, UC_MODE_16, UC_HOOK_INTR, UC_PROT_ALL
        from unicorn import x86_const as X
        self.X = X
        self.fat = X86Fat16(img_path, boot)
        self.screen = [[" "] * self.COLS for _ in range(self.ROWS)]
        self.cx = 0
        self.cy = 0
        self.keys = []
        self.halted = False
        self.uc = Uc(UC_ARCH_X86, UC_MODE_16)
        self.uc.mem_map(0, 0x110000, UC_PROT_ALL)
        self.uc.mem_write(0x7C00, bytes(self.fat.img[0:self.fat.SEC]))
        self.uc.hook_add(UC_HOOK_INTR, self._intr)
        for r, v in ((X.UC_X86_REG_CS, 0), (X.UC_X86_REG_DS, 0), (X.UC_X86_REG_ES, 0), (X.UC_X86_REG_SS, 0),
                     (X.UC_X86_REG_SP, 0x7C00), (X.UC_X86_REG_DX, 0x80), (X.UC_X86_REG_IP, 0x7C00)):
            self.uc.reg_write(r, v)

    def putc(self, ch):
        if ch == 13:
            self.cx = 0
        elif ch == 10:
            self.cy += 1
        elif ch == 8:
            if self.cx > 0:
                self.cx -= 1
                self.screen[self.cy % self.ROWS][self.cx] = " "
        else:
            if ch < 32 or ch > 126:
                ch = 32
            self.screen[self.cy % self.ROWS][self.cx % self.COLS] = chr(ch)
            self.cx += 1
            if self.cx >= self.COLS:
                self.cx = 0
                self.cy += 1
        if self.cy >= self.ROWS:
            self.screen.pop(0)
            self.screen.append([" "] * self.COLS)
            self.cy = self.ROWS - 1

    def puts(self, s):
        for ch in s:
            self.putc(ord(ch))

    def lines(self):
        return ["".join(r) for r in self.screen]

    def key(self, ch):
        self.keys.append(int(ch) & 0xFF)

    def _flag(self, bit, on):
        X = self.X
        f = self.uc.reg_read(X.UC_X86_REG_EFLAGS)
        f = (f | bit) if on else (f & ~bit)
        self.uc.reg_write(X.UC_X86_REG_EFLAGS, f)

    def _str(self, seg, off):
        addr = (seg << 4) + (off & 0xFFFF)
        data = bytearray()
        for i in range(4096):
            b = self.uc.mem_read(addr + i, 1)[0]
            if b == 0:
                break
            data.append(b)
        return bytes(data)

    def _cstr(self, seg, off):
        addr = (seg << 4) + (off & 0xFFFF)
        data = bytearray()
        for i in range(256):
            b = self.uc.mem_read(addr + i, 1)[0]
            if b == 0:
                break
            data.append(b)
        return bytes(data).decode("ascii", "replace")

    def _intr(self, uc, intno, ud):
        X = self.X
        ax = uc.reg_read(X.UC_X86_REG_AX)
        ah = (ax >> 8) & 0xFF
        al = ax & 0xFF
        if intno == 0x10:
            if ah == 0x0E:
                self.putc(al)
            elif ah == 0x00 and al == 0x03:
                self.screen = [[" "] * self.COLS for _ in range(self.ROWS)]
                self.cx = 0
                self.cy = 0
            elif ah == 0x02:
                dx = uc.reg_read(X.UC_X86_REG_DX)
                self.cx = dx & 0xFF
                self.cy = (dx >> 8) & 0xFF
        elif intno == 0x16:
            if ah in (0x00, 0x01):
                if self.keys:
                    k = self.keys.pop(0)
                    uc.reg_write(X.UC_X86_REG_AX, k)
                    if ah == 0x01:
                        self._flag(0x40, False)
                elif ah == 0x01:
                    self._flag(0x40, True)
                else:
                    uc.reg_write(X.UC_X86_REG_AX, 0)
        elif intno == 0x13:
            if ah in (0x02, 0x03):
                cx = uc.reg_read(X.UC_X86_REG_CX)
                dx = uc.reg_read(X.UC_X86_REG_DX)
                sec = cx & 0x3F
                cyl = ((cx >> 8) & 0xFF) | ((cx & 0xC0) << 2)
                head = (dx >> 8) & 0xFF
                lba = (cyl * 2 + head) * 18 + (sec - 1)
                addr = (uc.reg_read(X.UC_X86_REG_ES) << 4) + uc.reg_read(X.UC_X86_REG_BX)
                if lba < 0 or lba + al > self.fat.TOTAL_SEC or sec == 0:
                    self._flag(0x01, True)
                    uc.reg_write(X.UC_X86_REG_AX, (0x01 << 8) | al)
                    return
                if ah == 0x02:
                    uc.mem_write(addr, bytes(self.fat.img[lba * 512:(lba + al) * 512]))
                else:
                    self.fat.img[lba * 512:(lba + al) * 512] = bytes(uc.mem_read(addr, al * 512))
                    self.fat.flush()
                self._flag(0x01, False)
                uc.reg_write(X.UC_X86_REG_AX, al)
            elif ah == 0x00:
                self._flag(0x01, False)
                uc.reg_write(X.UC_X86_REG_AX, 0)
        elif intno == 0x21:
            if ah == 0x09:
                s = self._str(uc.reg_read(X.UC_X86_REG_DS), uc.reg_read(X.UC_X86_REG_DX) & 0xFFFF)
                for b in s.split(b"$")[0]:
                    self.putc(b)
            elif ah == 0x02:
                self.putc(uc.reg_read(X.UC_X86_REG_DX) & 0xFF)
            elif ah == 0x4C:
                self.halted = True
                uc.emu_stop()
        elif intno == 0x60:
            self._svc60(ah)

    def _svc60(self, ah):
        X = self.X
        ds = self.uc.reg_read(X.UC_X86_REG_DS)
        dx = self.uc.reg_read(X.UC_X86_REG_DX) & 0xFFFF
        if ah == 1:
            self.puts("\r\n Name      Ext Size  (FAT16 16MB disk, cluster 2KB)\r\n")
            self.puts(" ---------------------------------------------\r\n")
            ents = self.fat.entries()
            for e in ents:
                self.puts(" %-8s %3s %8d\r\n" % (e["raw"], e["ext"], e["size"]))
            self.puts(" %d file(s)\r\n" % len(ents))
        elif ah == 2:
            nm = self._cstr(ds, dx)
            data = self.fat.read(nm) if nm else None
            if data is None:
                self.puts("File not found: " + nm + "\r\n")
            else:
                txt = data.decode("utf-8", "replace").replace("\r\n", "\n").replace("\n", "\r\n")
                self.puts(txt)
                if not txt.endswith("\n"):
                    self.puts("\r\n")
        elif ah == 4:
            nm = self._cstr(ds, dx) or "NOTE.TXT"
            txt = ("WINXP-X86 kernel note file\r\nwritten at %s\r\n" % time.strftime("%Y-%m-%d %H:%M:%S") +
                   "This content lives in real sectors of the FAT16 disk image (winxp_x86.img),\r\n" +
                   "written by the kernel through INT 13h BIOS disk writes.\r\n")
            data = txt.encode("utf-8")
            try:
                self.fat.write(nm, data)
                self.puts("Wrote %s (%d bytes) to FAT16 disk\r\n" % (nm.upper(), len(data)))
            except Exception as exc:
                self.puts("Write failed: %s\r\n" % exc)
        elif ah == 5:
            nm = self._cstr(ds, dx)
            data = self.fat.read(nm) if nm else None
            if data is None or len(data) > 0xE000:
                self._flag(0x01, True)
                return
            self._flag(0x01, False)
            self.uc.mem_write(0x10100, data + b"\x00")
        elif ah == 0xFF:
            self.halted = True
            self.uc.emu_stop()

    def step(self, count=60000):
        if self.halted:
            return
        X = self.X
        try:
            ip = self.uc.reg_read(X.UC_X86_REG_IP)
            cs = self.uc.reg_read(X.UC_X86_REG_CS)
            self.uc.emu_start(cs * 16 + ip, 0, count=count)
        except Exception as exc:
            if not self.halted:
                self.puts("\r\n[CPU fault: %s]\r\n" % str(exc)[:80])
                self.halted = True


def x86_install_unicorn():
    base = [sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "--no-input"]
    wheels = qtweb_wheels_dir()
    attempts = []
    try:
        if sys.platform.startswith("win") and os.path.isdir(wheels) and any(f.lower().startswith("unicorn") and f.lower().endswith(".whl") for f in os.listdir(wheels)):
            attempts.append(base + ["--no-index", "--find-links", wheels, "unicorn"])
    except Exception:
        pass
    attempts += [base + ["unicorn"], base + ["-i", "https://pypi.tuna.tsinghua.edu.cn/simple", "unicorn"],
                 base + ["-i", "https://mirrors.aliyun.com/pypi/simple/", "unicorn"]]
    msg = ""
    for cmd in attempts:
        try:
            r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=300,
                               creationflags=(0x08000000 if sys.platform.startswith("win") else 0))
            if r.returncode == 0:
                return True, ""
            out = (r.stdout or b"").decode("utf-8", "replace").strip()
            msg = out.splitlines()[-1] if out else ("pip exit %s" % r.returncode)
        except Exception as exc:
            msg = str(exc) or exc.__class__.__name__
    return False, msg


def build_x86kernel(win, opts):
    app = win.app
    if not x86_has_unicorn():
        def after(res):
            if res:
                def work():
                    app._x86_install_res = x86_install_unicorn()
                    app._x86_pip_done = True
                app._x86_pip_done = False
                threading.Thread(target=work, daemon=True).start()

                def poll():
                    if app._x86_pip_done:
                        ok = x86_has_unicorn()
                        emsg = (app._x86_install_res[1] if isinstance(getattr(app, "_x86_install_res", None), tuple) else "") or ""
                        app.msgbox("WINXP-X86", ("unicorn 安装成功，请重新从开始菜单打开 WINXP-X86 真内核。" if ok else
                                    "unicorn 安装失败。\n" + emsg[:200] + "\n可手动执行：python -m pip install --no-index --find-links wheels unicorn"), "info" if ok else "error")
                    else:
                        win.after(500, poll)
                win.after(500, poll)
        app.msgbox("WINXP-X86", "运行真内核需要额外库 unicorn（约 16 MB）。\n安装包已自带 wheels/unicorn 离线轮子，优先离线安装，缺失时再联网。\n现在自动安装吗？", "question",
                   buttons=[("安装", True, True), ("取消", False, False)], on_result=after)
        return
    img = os.path.join(winxp_data_dir(), "winxp_x86.img")
    boot = bytes.fromhex(X86_BOOT_HEX)
    try:
        vm = X86VM(img, boot)
    except Exception as exc:
        app.msgbox("WINXP-X86", "无法创建虚拟机：\n" + str(exc)[:200], "error")
        return
    try:
        if vm.fat.find("KERNEL.BIN") is None:
            vm.fat.write("KERNEL.BIN", bytes.fromhex(X86_KERNEL_HEX))
        if vm.fat.find("HELLO.COM") is None:
            vm.fat.write("HELLO.COM", bytes.fromhex(X86_HELLO_HEX))
        if vm.fat.find("README.TXT") is None:
            vm.fat.write("README.TXT", X86_README.encode("utf-8"))
    except Exception:
        pass
    cv = tk.Canvas(win.content, bg="#000000", highlightthickness=0, bd=0)
    cv.pack(fill="both", expand=True)
    font = Fm(10)
    st = dict(cw=8, ch=16, step=35000)
    try:
        st["cw"] = max(6, tkfont.Font(font=font).measure("M"))
    except Exception:
        pass

    def draw():
        cv.delete("all")
        for i, ln in enumerate(vm.lines()):
            if ln.strip():
                cv.create_text(8, 8 + i * st["ch"], text=ln.rstrip(), anchor="nw", fill="#C8C8C8", font=font)
        cx = min(vm.cx, vm.COLS - 1)
        cy = min(vm.cy, vm.ROWS - 1)
        x = 8 + cx * st["cw"]
        y = 8 + cy * st["ch"]
        cv.create_rectangle(x, y + 2, x + st["cw"], y + st["ch"] - 2, fill="#C8C8C8", outline="")

    def advance(n=2):
        for _ in range(n):
            vm.step(st["step"])
            if vm.halted:
                break

    def tick():
        if not getattr(win, "alive", False):
            return
        if not vm.halted:
            advance(2)
        draw()
        try:
            win.after(30, tick)
        except Exception:
            pass

    def on_key(e):
        ks = e.keysym
        if ks == "Return":
            vm.key(13)
        elif ks == "BackSpace":
            vm.key(8)
        elif ks == "space":
            vm.key(32)
        elif getattr(e, "char", "") and len(e.char) == 1 and 32 <= ord(e.char) < 127:
            vm.key(ord(e.char))
        else:
            return "break"
        advance(3)
        draw()
        return "break"

    cv.bind("<Button-1>", lambda e: (cv.focus_set(), None))
    cv.bind("<Key>", on_key)
    try:
        win.after(150, lambda: (cv.focus_set() if win.alive else None))
    except Exception:
        pass
    tick()



APP_REG = {
    "notepad": dict(title="无标题 - 记事本", icon="notepad", w=620, h=440, build=build_notepad, single=False),
    "calc": dict(title="计算器", icon="calc", w=272, h=286, build=build_calc, single=True, resizable=False),
    "minesweeper": dict(title="扫雷", icon="mine", w=202, h=293, build=build_minesweeper, single=True, resizable=False),
    "paint": dict(title="未命名 - 画图", icon="paint", w=712, h=592, build=build_paint, single=True),
    "cmd": dict(title="命令提示符", icon="cmd", w=660, h=420, build=build_cmd, single=False),
    "x86kernel": dict(title="WINXP-X86 真内核", icon="cmd", w=700, h=520, build=build_x86kernel, single=True),
    "mycomputer": dict(title="我的电脑", icon="computer", w=780, h=520, build=build_explorer, single=True,
                       opts=dict(view="mycomputer")),
    "mydocs": dict(title="我的文档", icon="docs", w=780, h=500, build=build_explorer, single=True,
                   opts=dict(view="mydocs")),
    "mypics": dict(title="我的图片", icon="pics", w=740, h=480, build=build_explorer, single=True,
                   opts=dict(view="mypics")),
    "mymusic": dict(title="我的音乐", icon="media", w=740, h=480, build=build_explorer, single=True,
                    opts=dict(view="mymusic")),
    "recycle": dict(title="回收站", icon="recycle", w=740, h=460, build=build_explorer, single=True,
                    opts=dict(view="recycle")),
    "ie": dict(title="Microsoft Internet Explorer", icon="ie", w=820, h=580, build=build_ie, single=True),
    "wmp": dict(title="Windows Media Player", icon="wmp", w=544, h=456, build=build_wmp, single=True, resizable=False),
    "sysprops": dict(title="系统属性", icon="sysprops", w=420, h=470, build=build_sysprops, single=True, resizable=False),
    "display": dict(title="显示 属性", icon="display", w=440, h=480, build=build_display, single=True, resizable=False),
    "solitaire": dict(title="纸牌", icon="solitaire", w=600, h=505, build=build_solitaire, single=True, resizable=False),
}


# ---------------------------------------------------------------- save data
WINXP_DATA_DIR = [""]


def winxp_default_data_dir():
    return os.path.dirname(os.path.abspath(__file__))


def winxp_config_path():
    return os.path.join(winxp_default_data_dir(), "winxp_config.json")


def winxp_data_dir():
    if WINXP_DATA_DIR[0]:
        return WINXP_DATA_DIR[0]
    p = (os.environ.get("WINXP_SAVE") or "").strip()
    if p:
        return os.path.dirname(os.path.abspath(p))
    return winxp_default_data_dir()


def winxp_load_config():
    try:
        with open(winxp_config_path(), "r", encoding="utf-8") as fh:
            raw = json.load(fh)
        d = raw.get("data_dir") if isinstance(raw, dict) else None
        if isinstance(d, str) and d.strip():
            d = os.path.abspath(d.strip())
            os.makedirs(d, exist_ok=True)
            WINXP_DATA_DIR[0] = d
            return True
    except Exception:
        pass
    return False


def winxp_save_config(d):
    try:
        tmp = winxp_config_path() + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump({"data_dir": d}, fh, ensure_ascii=False, indent=1)
        os.replace(tmp, winxp_config_path())
        return True
    except Exception:
        return False


WINXP_STORE_FOLDER = "WinXP存储点位"


def winxp_pick_data_dir(root):
    from tkinter import filedialog
    default = winxp_default_data_dir()
    try:
        parent = filedialog.askdirectory(parent=root, title="首次启动：请选择存储位置（将在此创建「WinXP存储点位」文件夹，存档、下载文件、虚拟磁盘、文档等都保存在其中）",
                                         initialdir=default, mustexist=False)
    except Exception:
        parent = ""
    if not parent:
        parent = default
    parent = os.path.abspath(parent)
    if os.path.basename(parent) == WINXP_STORE_FOLDER:
        chosen = parent
    else:
        chosen = os.path.join(parent, WINXP_STORE_FOLDER)
    try:
        os.makedirs(chosen, exist_ok=True)
    except Exception:
        chosen = os.path.join(default, WINXP_STORE_FOLDER)
        try:
            os.makedirs(chosen, exist_ok=True)
        except Exception:
            chosen = default
    WINXP_DATA_DIR[0] = chosen
    winxp_save_config(chosen)
    try:
        old = os.path.join(default, "winxp_save.json")
        new = os.path.join(chosen, "winxp_save.json")
        if os.path.abspath(chosen) != os.path.abspath(default) and not os.path.isfile(new) and os.path.isfile(old):
            import shutil
            shutil.copy2(old, new)
    except Exception:
        pass
    return chosen


def save_path():
    p = (os.environ.get("WINXP_SAVE") or "").strip()
    if p:
        return p
    return os.path.join(winxp_data_dir(), "winxp_save.json")


def load_save():
    d = dict(version=VERSION, wallpaper="bliss", volume=62, recycle_bin=[], minesweeper={}, solitaire_wins=0,
             wheels_prompted=False, dl_files=[], os_version="xp", win7_declined=False, xp_small="",
             win7_keep=None, win7_size_mb=0)
    try:
        with open(save_path(), "r", encoding="utf-8") as fh:
            raw = json.load(fh)
    except Exception:
        return d
    if not isinstance(raw, dict):
        return d
    if isinstance(raw.get("wallpaper"), str) and raw["wallpaper"].strip():
        d["wallpaper"] = raw["wallpaper"].strip()
    try:
        d["volume"] = max(0, min(100, int(raw.get("volume", 62))))
    except Exception:
        pass
    if isinstance(raw.get("recycle_bin"), list):
        d["recycle_bin"] = [x for x in raw["recycle_bin"] if isinstance(x, str)][:300]
    if isinstance(raw.get("minesweeper"), dict):
        for k, v in raw["minesweeper"].items():
            try:
                d["minesweeper"][str(k)] = int(v)
            except Exception:
                pass
    try:
        d["solitaire_wins"] = max(0, int(raw.get("solitaire_wins", 0)))
    except Exception:
        pass
    d["wheels_prompted"] = bool(raw.get("wheels_prompted"))
    dls = []
    for f in raw.get("dl_files") or []:
        try:
            if isinstance(f, dict) and isinstance(f.get("name"), str) and isinstance(f.get("data"), str) and isinstance(f.get("path"), list):
                dls.append({"path": [str(x) for x in f["path"]], "name": f["name"], "size": int(f.get("size") or 0),
                            "gz": bool(f.get("gz", True)), "data": f["data"]})
        except Exception:
            pass
    d["dl_files"] = dls[-40:]
    if raw.get("os_version") == "win7":
        d["os_version"] = "win7"
    d["win7_declined"] = bool(raw.get("win7_declined"))
    if isinstance(raw.get("xp_small"), str):
        d["xp_small"] = raw["xp_small"][:40]
    if isinstance(raw.get("win7_keep"), bool):
        d["win7_keep"] = raw["win7_keep"]
    try:
        d["win7_size_mb"] = max(0, int(raw.get("win7_size_mb") or 0))
    except Exception:
        pass
    return d


def save_data(**kw):
    try:
        d = os.path.dirname(save_path())
        if d and not os.path.isdir(d):
            os.makedirs(d, exist_ok=True)
        tmp = save_path() + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(kw, fh, ensure_ascii=False, indent=1)
        os.replace(tmp, save_path())
        return True
    except Exception:
        return False


# ---------------------------------------------------------------- cloud update
WINXP_REPO = "aohu20/winxp"
WINXP_MANIFESTS = [
    "https://cdn.jsdelivr.net/gh/%s@main/update.json" % WINXP_REPO,
    "https://raw.githubusercontent.com/%s/main/update.json" % WINXP_REPO,
    "https://ghfast.top/https://raw.githubusercontent.com/%s/main/update.json" % WINXP_REPO,
    "https://api.github.com/repos/%s/contents/update.json?ref=main" % WINXP_REPO,
]

XP_SUPPORT_END = datetime.date(2027, 1, 10)


def winxp_support_notice():
    today = datetime.date.today()
    days = (XP_SUPPORT_END - today).days
    if days > 1:
        return "Windows XP \u5c06\u5728 %d \u65e5\u540e\u505c\u6b62\u652f\u6301\u3002" % days
    if days == 1:
        return "Windows XP \u5c06\u5728 1 \u65e5\u540e\uff08\u660e\u65e5\uff09\u505c\u6b62\u652f\u6301\u3002"
    if days == 0:
        return "Windows XP \u5c06\u5728\u4eca\u65e5\u505c\u6b62\u652f\u6301\uff0c\u8bf7\u5c3d\u5feb\u5347\u7ea7\u5230 Windows 7\u3002"
    return "Windows XP \u5df2\u505c\u6b62\u652f\u6301\uff0c\u4e0d\u518d\u63d0\u4f9b\u66f4\u65b0\u4e0e\u7ef4\u62a4\u3002"


WINXP_BROADCASTS = [
    "https://cdn.jsdelivr.net/gh/%s@main/broadcast.txt" % WINXP_REPO,
    "https://raw.githubusercontent.com/%s/main/broadcast.txt" % WINXP_REPO,
    "https://ghfast.top/https://raw.githubusercontent.com/%s/main/broadcast.txt" % WINXP_REPO,
]


def winxp_fetch_broadcast():
    import queue
    q = queue.Queue()
    for u in WINXP_BROADCASTS:
        def work(u=u):
            try:
                uu = u
                if "cdn.jsdelivr.net" in uu:
                    uu = uu + "?v=%d" % int(time.time() // 60)
                req = urllib.request.Request(uu, headers={"User-Agent": IE_UA, "Cache-Control": "no-cache"})
                with urllib.request.urlopen(req, timeout=5) as r:
                    raw = r.read(16384).decode("utf-8", "replace").strip()
                vm = ver_tuple(re.search(r"[Vv](\d+\.\d+(?:\.\d+)?)", raw).group(1)) if (raw and re.search(r"[Vv](\d+\.\d+(?:\.\d+)?)", raw)) else (0, 0, 0, 0)
                q.put((vm, raw) if raw else None)
            except Exception:
                q.put(None)
        threading.Thread(target=work, daemon=True).start()
    cand = []
    deadline = time.time() + 6
    for _ in range(len(WINXP_BROADCASTS)):
        rem = deadline - time.time()
        if rem <= 0:
            break
        try:
            item = q.get(timeout=rem)
        except queue.Empty:
            break
        if item:
            cand.append(item)
    if cand:
        cand.sort(key=lambda x: x[0], reverse=True)
        return cand[0][1][:600]
    return None


def ver_tuple(v):
    out = []
    for p in re.findall(r"\d+", str(v or "")):
        out.append(int(p))
    out = out[:4]
    while len(out) < 4:
        out.append(0)
    return tuple(out)


def winxp_probe_fast_urls(urls, timeout=4.0):
    import queue
    urls = [u for u in urls if isinstance(u, str) and u.startswith("http")]
    if len(urls) <= 1:
        return urls
    q = queue.Queue()

    def work(i, u):
        t0 = time.time()
        try:
            rq = urllib.request.Request(u, headers={"User-Agent": IE_UA, "Accept": "*/*", "Range": "bytes=0-65535"})
            with urllib.request.urlopen(rq, timeout=timeout) as r:
                r.read(65536)
            q.put((time.time() - t0, i, True))
        except Exception:
            q.put((9e9, i, False))

    for i, u in enumerate(urls):
        threading.Thread(target=work, args=(i, u), daemon=True).start()
    ok = []
    end = time.time() + timeout + 0.4
    while time.time() < end and len(ok) < len(urls):
        left = end - time.time()
        if left <= 0:
            break
        try:
            cost, i, good = q.get(timeout=left)
        except Exception:
            break
        if good:
            ok.append((cost, i))
    if not ok:
        return urls
    ok.sort()
    seen = set(i for _, i in ok)
    return [urls[i] for _, i in ok] + [u for i, u in enumerate(urls) if i not in seen]


def winxp_check_update():
    import queue
    q = queue.Queue()
    n = len(WINXP_MANIFESTS)

    def work(u):
        t0 = time.time()
        try:
            uu = u
            if "cdn.jsdelivr.net" in uu:
                uu = uu + "?v=%d" % int(time.time() // 60)
            hdr = {"User-Agent": IE_UA, "Cache-Control": "no-cache", "Accept": "*/*"}
            if "api.github.com" in uu:
                hdr["Accept"] = "application/vnd.github.raw"
            req = urllib.request.Request(uu, headers=hdr)
            with urllib.request.urlopen(req, timeout=8) as r:
                meta = json.loads(r.read(262144).decode("utf-8", "replace"))
            if isinstance(meta, dict) and meta.get("version"):
                q.put((meta, None, time.time() - t0))
            else:
                q.put((None, "更新清单格式错误", time.time() - t0))
        except Exception as exc:
            q.put((None, str(exc) or exc.__class__.__name__, time.time() - t0))

    for u in WINXP_MANIFESTS:
        threading.Thread(target=work, args=(u,), daemon=True).start()
    best = None
    best_cost = 9e9
    last = "网络不可用"
    deadline = time.time() + 10
    for _ in range(n):
        rem = deadline - time.time()
        if rem <= 0:
            break
        try:
            meta, err, cost = q.get(timeout=rem)
        except queue.Empty:
            break
        if meta:
            if best is None:
                best, best_cost = meta, cost
            else:
                vm, vb = ver_tuple(meta.get("version")), ver_tuple(best.get("version"))
                if vm > vb or (vm == vb and cost < best_cost):
                    best, best_cost = meta, cost
        elif err:
            last = err
    if best:
        return best, None
    return None, last


def winxp_update_urls(meta):
    urls = []

    def add(u):
        if isinstance(u, str) and u.startswith("http") and u not in urls:
            urls.append(u)

    for u in (meta.get("urls") or []):
        add(u)
    urls.sort(key=lambda x: (0 if "jsdelivr" in x else (1 if "raw.githubusercontent" in x else 2)))
    asset = str(meta.get("asset") or "").strip().lstrip("/")
    ver = str(meta.get("version") or "").strip()
    if asset and "/" in asset and ver and re.match(r"^[0-9A-Za-z._-]+$", ver):
        add("https://cdn.jsdelivr.net/gh/%s@v%s/%s" % (WINXP_REPO, ver, urllib.parse.quote(asset)))
    if asset:
        if "/" in asset:
            enc = urllib.parse.quote(asset)
            add("https://cdn.jsdelivr.net/gh/%s@main/%s" % (WINXP_REPO, enc))
            add("https://raw.githubusercontent.com/%s/main/%s" % (WINXP_REPO, enc))
            add("https://ghfast.top/https://raw.githubusercontent.com/%s/main/%s" % (WINXP_REPO, enc))
        else:
            gh = "https://github.com/%s/releases/latest/download/" % WINXP_REPO
            add("https://ghfast.top/" + gh + asset)
            add(gh + asset)
            add("https://cdn.jsdelivr.net/gh/%s@main/%s" % (WINXP_REPO, asset))
    return urls


def winxp_app_dir():
    return os.path.dirname(os.path.abspath(__file__))


def winxp_stage_dir():
    return os.path.join(winxp_app_dir(), "winxp_update")


def winxp_pending_update():
    pj = os.path.join(winxp_stage_dir(), "pending.json")
    if not os.path.isfile(pj):
        return None
    try:
        meta = json.loads(open(pj, "r", encoding="utf-8").read())
        if isinstance(meta, dict) and meta.get("version"):
            return meta
    except Exception:
        pass
    return None


def winxp_apply_pending_update():
    import shutil
    sd = winxp_stage_dir()
    meta = winxp_pending_update()
    if not meta:
        shutil.rmtree(sd, ignore_errors=True)
        return False, ""
    src = os.path.join(sd, "files")
    dst = winxp_app_dir()
    if not os.path.isfile(os.path.join(src, "winxp.py")):
        shutil.rmtree(sd, ignore_errors=True)
        return False, ""
    try:
        for name in os.listdir(src):
            if name in ("winxp_save.json", "winxp_save.json.tmp", "__pycache__", "winxp_update"):
                continue
            sp = os.path.join(src, name)
            dp = os.path.join(dst, name)
            if os.path.isdir(sp):
                for r2, d2, f2 in os.walk(sp):
                    rel = os.path.relpath(r2, sp)
                    tdir = dp if rel == "." else os.path.join(dp, rel)
                    os.makedirs(tdir, exist_ok=True)
                    for fn in f2:
                        a = os.path.join(r2, fn)
                        b = os.path.join(tdir, fn)
                        try:
                            if os.path.isfile(b) and os.path.getsize(b) == os.path.getsize(a) and fn != "winxp.py":
                                continue
                        except Exception:
                            pass
                        shutil.copy2(a, b)
            else:
                shutil.copy2(sp, dp)
    except Exception:
        return False, ""
    shutil.rmtree(sd, ignore_errors=True)
    return True, str(meta.get("version") or "")


def winxp_proc_tree(root_pid):
    try:
        import ctypes
        from ctypes import wintypes

        class PE32(ctypes.Structure):
            _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("th32ProcessID", wintypes.DWORD),
                        ("th32DefaultHeapID", ctypes.c_void_p), ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD),
                        ("th32ParentProcessID", wintypes.DWORD), ("pcPriClassBase", ctypes.c_long), ("dwFlags", wintypes.DWORD),
                        ("szExeFile", wintypes.WCHAR * 260)]
        k = ctypes.windll.kernel32
        k.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
        k.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
        k.Process32FirstW.argtypes = [wintypes.HANDLE, ctypes.c_void_p]
        k.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.c_void_p]
        snap = k.CreateToolhelp32Snapshot(2, 0)
        if not snap or snap == wintypes.HANDLE(-1).value:
            return set([root_pid]), {}
        pe = PE32()
        pe.dwSize = ctypes.sizeof(PE32)
        kids = {}
        names = {}
        ok = k.Process32FirstW(snap, ctypes.byref(pe))
        while ok:
            pid = int(pe.th32ProcessID)
            ppid = int(pe.th32ParentProcessID)
            names[pid] = pe.szExeFile
            kids.setdefault(ppid, []).append(pid)
            ok = k.Process32NextW(snap, ctypes.byref(pe))
        k.CloseHandle(snap)
        out = set([root_pid])
        st = [root_pid]
        while st:
            q = st.pop()
            for c in kids.get(q, []):
                if c not in out:
                    out.add(c)
                    st.append(c)
        return out, names
    except Exception:
        return set([root_pid]), {}


def winxp_enum_win_for_pids(pids):
    try:
        import ctypes
        from ctypes import wintypes
        u = ctypes.windll.user32
        res = []
        cb_t = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

        def cb(h, lp):
            try:
                if not u.IsWindowVisible(h):
                    return True
                ln = u.GetWindowTextLengthW(h)
                if ln <= 0:
                    return True
                pid = wintypes.DWORD(0)
                u.GetWindowThreadProcessId(h, ctypes.byref(pid))
                if int(pid.value) not in pids:
                    return True
                ex = u.GetWindowLongW(h, -20) & 0xFFFFFFFF
                if ex & 0x80 or ex & 0x8:
                    return True
                buf = ctypes.create_unicode_buffer(ln + 2)
                u.GetWindowTextW(h, buf, ln + 1)
                res.append((int(h), int(pid.value), buf.value))
            except Exception:
                pass
            return True
        u.EnumWindows(cb_t(cb), 0)
        return res
    except Exception:
        return []


def winxp_is_window(hwnd):
    try:
        return bool(win32_u32().IsWindow(hwnd))
    except Exception:
        return False


def winxp_embed_child(child, parent, w, h):
    try:
        u = win32_u32()
        st = u.GetWindowLongW(child, -16) & 0xFFFFFFFF
        st = (st & ~(0x80000000 | 0x00C00000 | 0x00040000 | 0x00010000 | 0x00020000 | 0x00080000)) | 0x40000000 | 0x10000000 | 0x02000000 | 0x04000000
        u.SetWindowLongW(child, -16, st if st < 0x80000000 else st - 0x100000000)
        u.SetParent(child, parent)
        u.SetWindowPos(child, 0, 0, 0, max(10, int(w)), max(10, int(h)), 0x0004 | 0x0020)
        u.ShowWindow(child, 5)
        return True
    except Exception:
        return False


def winxp_run_elevated(exe_path, params=""):
    try:
        import ctypes
        from ctypes import wintypes

        class SHELLEXECUTEINFOW(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.DWORD), ("fMask", wintypes.DWORD), ("hwnd", wintypes.HWND),
                        ("lpVerb", wintypes.LPCWSTR), ("lpFile", wintypes.LPCWSTR), ("lpParameters", wintypes.LPCWSTR),
                        ("lpDirectory", wintypes.LPCWSTR), ("nShow", ctypes.c_int), ("hInstApp", wintypes.HINSTANCE),
                        ("lpIDList", ctypes.c_void_p), ("lpClass", wintypes.LPCWSTR), ("hkeyClass", wintypes.HANDLE),
                        ("dwHotKey", wintypes.DWORD), ("hIconOrMonitor", wintypes.HANDLE), ("hProcess", wintypes.HANDLE)]
        sei = SHELLEXECUTEINFOW()
        sei.cbSize = ctypes.sizeof(sei)
        sei.fMask = 0x00000040 | 0x00000100
        sei.hwnd = 0
        sei.lpVerb = "runas"
        sei.lpFile = exe_path
        sei.lpParameters = params or None
        sei.lpDirectory = os.path.dirname(exe_path) or None
        sei.nShow = 1
        if not ctypes.windll.shell32.ShellExecuteExW(ctypes.byref(sei)):
            return None, int(ctypes.GetLastError())
        pid = None
        if sei.hProcess:
            try:
                pid = int(ctypes.windll.kernel32.GetProcessId(sei.hProcess))
            except Exception:
                pid = None
            try:
                ctypes.windll.kernel32.CloseHandle(sei.hProcess)
            except Exception:
                pass
        return pid, 0
    except Exception as exc:
        return None, str(exc)


def winxp_win_area(hwnd):
    try:
        import ctypes
        from ctypes import wintypes
        rc = wintypes.RECT()
        ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(rc))
        return max(0, int(rc.right) - int(rc.left)) * max(0, int(rc.bottom) - int(rc.top))
    except Exception:
        return 0


class XPApp:
    def __init__(self, root, opts=None):
        opts = opts or {}
        self.root = root
        self.opts = opts
        init_fonts(root)
        try:
            w, h = [int(x) for x in str(opts.get("size") or "1024x768").lower().split("x")]
        except Exception:
            w, h = 1024, 768
        fullscreen_mode = bool(opts.get("fullscreen")) or ((not opts.get("windowed")) and not opts.get("shot"))
        if fullscreen_mode:
            self.W = root.winfo_screenwidth()
            self.H = root.winfo_screenheight()
            root.geometry("%dx%d+0+0" % (self.W, self.H))
            root.configure(bg="#000000")
            try:
                root.attributes("-fullscreen", True)
            except Exception:
                pass
        else:
            sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
            if opts.get("shot"):
                x, y = 0, 0
            else:
                w = max(640, min(w, sw - 40))
                h = max(480, min(h, sh - 90))
                x = max(0, (sw - w) // 2)
                y = max(0, (sh - h) // 2 - 24)
            root.geometry("%dx%d+%d+%d" % (w, h, x, y))
            root.configure(bg="#000000")
            try:
                root.resizable(True, True)
                root.minsize(800, 600)
            except Exception:
                pass
            root.update_idletasks()
            self.W, self.H = w, h
        self.save = load_save()
        self.win7 = (self.save.get("os_version") == "win7")
        root.title("Windows 7" if self.win7 else "Microsoft Windows XP")
        root.protocol("WM_DELETE_WINDOW", self.quit_app)
        self.running = True
        self.menus = []
        self._popup = None
        self._shutdown_c = None
        self._power_c = None
        self._boot = None
        self._welcome = None
        self._sd_saved = []
        self._upgrade_c = None
        self._win7_install_c = None
        self.persist_enabled = not bool(opts.get("shot"))
        self.volume = self.save["volume"]
        self.recycle_bin = list(self.save["recycle_bin"])
        self.ms_best = dict(self.save["minesweeper"])
        self.sol_wins = int(self.save["solitaire_wins"])
        self.wheels_prompted = bool(self.save.get("wheels_prompted"))
        self.dl_files = [dict(x) for x in self.save.get("dl_files", [])]
        self._qt_result = None
        self._upd_result = None
        self._upd_state = None
        self._upd_checking = False
        self._upd_check_win = None
        self._upd_manual = False
        self._save_sig = None
        self._autosave_id = None
        self._resize_job = None
        self._resize_to = None
        root.bind("<Configure>", self._on_root_configure, add="+")
        self._fullscreen = bool(fullscreen_mode)
        self._normal_geo = None
        if not fullscreen_mode:
            try:
                self._normal_geo = root.geometry()
            except Exception:
                pass
        self._runtime_steps = self._make_runtime_steps()
        if opts.get("shot") or opts.get("no_splash"):
            self._run_runtime_steps_sync()
            return
        style = "win7" if self.win7 else "xp"
        self.show_boot(None, dur=None, style=style, loading=True)
        self.boot_progress("正在启动 Windows...", 0.02)
        try:
            root.update_idletasks()
            root.update()
        except Exception:
            pass
        self.root.after(20, lambda: self._run_runtime_steps_async(0))

    def _make_runtime_steps(self):
        def load_fs():
            self._init_fs()
        def load_vfs():
            self.vfs = make_vfs()
            WIN7_ICON_MODE[0] = bool(self.win7)
        def load_mgr():
            self.mgr = WinManager(self)
        def load_taskbar():
            self.taskbar = Taskbar(self)
        def load_desktop():
            self.desktop = Desktop(self)
        def load_start():
            self.start = Win7StartMenu(self) if self.win7 else StartMenu(self)
        def load_ready():
            self.root.bind_all("<ButtonPress-1>", self._global_click, add="+")
            self.root.bind_all("<Escape>", self._on_escape, add="+")
            self.root.bind_all("<Control-Escape>", self._on_ctrl_esc, add="+")
            self.root.bind_all("<F10>", self._on_f10, add="+")
            self.raise_chrome()
            self._save_sig = self._save_tuple()
            if self.persist_enabled:
                self._autosave_id = self.root.after(15000, self._autosave)
            if self.persist_enabled and sys.platform.startswith("win") and not self.opts.get("shot"):
                self.root.after(900, self._start_auto_libs)
            if self.persist_enabled and not self.opts.get("no_upd"):
                self.root.after(3000, lambda: self.check_update(silent=True))
                self.root.after(30 * 60 * 1000, self._auto_update_tick)
            if not self.opts.get("shot"):
                self.root.after(1200, lambda: self.show_broadcast(winxp_support_notice()))
                if not self.opts.get("no_upd"):
                    self.root.after(1400, self.check_broadcast)
        return [
            ("正在加载系统存储...", 0.12, load_fs),
            ("正在加载文件系统...", 0.26, load_vfs),
            ("正在加载窗口管理器...", 0.40, load_mgr),
            ("正在加载任务栏...", 0.54, load_taskbar),
            ("正在加载桌面图标...", 0.70, load_desktop),
            ("正在加载开始菜单...", 0.86, load_start),
            ("正在应用主题与启动服务...", 0.96, load_ready),
        ]

    def _run_runtime_steps_sync(self):
        for label, frac, fn in self._runtime_steps:
            fn()

    def _run_runtime_steps_async(self, idx):
        if not self.running:
            return
        if idx >= len(self._runtime_steps):
            self._finish_boot_loading()
            return
        label, frac, fn = self._runtime_steps[idx]
        self.boot_progress(label, frac)
        try:
            self.root.update_idletasks()
        except Exception:
            pass
        try:
            fn()
        except Exception:
            try:
                sys.__excepthook__(*sys.exc_info())
            except Exception:
                pass
        self.boot_progress(label, frac)
        try:
            self.root.update_idletasks()
        except Exception:
            pass
        if self.running:
            self.root.after(15, lambda i=idx + 1: self._run_runtime_steps_async(i))

    def _finish_boot_loading(self):
        if not self.running:
            return
        self.boot_progress("启动完成", 1.0)
        try:
            self.root.update_idletasks()
        except Exception:
            pass
        self.cancel_boot()
        try:
            self.raise_chrome()
        except Exception:
            pass
        try:
            self.bring_self_to_front()
        except Exception:
            pass
        try:
            self.maybe_offer_win7()
        except Exception:
            try:
                sys.__excepthook__(*sys.exc_info())
            except Exception:
                pass

    # ---- save data
    def _save_tuple(self):
        return (getattr(self.desktop, "wallpaper", "bliss"), int(self.volume), tuple(self.recycle_bin),
                tuple(sorted(self.ms_best.items())), int(self.sol_wins), bool(self.wheels_prompted),
                tuple((tuple(f.get("path") or []), f.get("name"), int(f.get("size") or 0)) for f in self.dl_files),
                "win7" if self.win7 else "xp", bool(self.save.get("win7_declined")),
                str(self.save.get("xp_small") or ""), self.save.get("win7_keep"),
                int(self.save.get("win7_size_mb") or 0))

    def persist(self, force=False):
        if not getattr(self, "persist_enabled", False):
            return
        try:
            sig = self._save_tuple()
        except Exception:
            return
        if not force and sig == self._save_sig:
            return
        if save_data(version=VERSION, saved_at=time.strftime("%Y-%m-%d %H:%M:%S"),
                     wallpaper=sig[0], volume=sig[1], recycle_bin=list(sig[2]),
                     minesweeper=dict(sig[3]), solitaire_wins=sig[4], wheels_prompted=sig[5],
                     dl_files=self.dl_files, os_version=sig[7], win7_declined=sig[8],
                     xp_small=sig[9], win7_keep=sig[10], win7_size_mb=sig[11]):
            self._save_tuple_apply(sig)

    def _save_tuple_apply(self, sig):
        self._save_sig = sig
        self.save["os_version"] = sig[7]
        self.save["win7_declined"] = sig[8]
        self.save["xp_small"] = sig[9]
        self.save["win7_keep"] = sig[10]
        self.save["win7_size_mb"] = sig[11]

    # ---- main window resize
    def _on_root_configure(self, e):
        if e.widget is not self.root or not getattr(self, "running", False):
            return
        nw, nh = int(e.width), int(e.height)
        if nw < 200 or nh < 150 or (nw, nh) == (self.W, self.H):
            return
        self._resize_to = (nw, nh)
        if self._resize_job is None:
            self._resize_job = self.root.after(50, self._apply_resize)

    def _apply_resize(self):
        self._resize_job = None
        if not self._resize_to or not self.running:
            return
        w, h = self._resize_to
        if (w, h) == (self.W, self.H):
            return
        self.W, self.H = w, h
        try:
            self.hide_popup()
            self.close_all_menus()
            if getattr(self.start, "visible", False):
                self.start.hide()
        except Exception:
            pass
        try:
            self.taskbar.c.place_configure(x=0, y=h - TASKBAR_H, width=w, height=TASKBAR_H)
            self.taskbar.draw_static()
            self.taskbar.sync()
        except Exception:
            pass
        try:
            self.desktop.c.place_configure(x=0, y=0, width=w, height=h)
            self.desktop.draw_wallpaper()
            self.desktop.reload_icons()
        except Exception:
            pass
        for win in list(self.mgr.wins):
            try:
                if win.alive:
                    win.on_app_resize()
            except Exception:
                pass
        for cov in (self._shutdown_c, self._welcome, self._power_c):
            try:
                if cov is not None:
                    cov.place_configure(width=w, height=h)
            except Exception:
                pass
        try:
            if self._boot is not None and self._boot.get("c") is not None:
                self._boot["c"].place_configure(width=w, height=h)
        except Exception:
            pass

    # ---- cloud update (GitHub release + update.json)
    def _show_upd_check_win(self):
        try:
            w = getattr(self, "_upd_check_win", None)
            if w is not None and getattr(w, "alive", False):
                self.mgr.activate(w)
                return
            w = self.mgr.create("upd_chk", "Windows Update", 380, 132, icon="ie", resizable=False)
            self.center_win(w, 3)
            tk.Label(w.content, text="\u6b63\u5728\u68c0\u67e5\u4e91\u7aef\u66f4\u65b0\uff0c\u8bf7\u7a0d\u5019...", bg="#ECE9D8", fg="#003399", font=F(10, True)).pack(expand=True)
            self._upd_check_win = w
        except Exception:
            self._upd_check_win = None

    def _close_upd_check_win(self):
        w = getattr(self, "_upd_check_win", None)
        self._upd_check_win = None
        try:
            if w is not None and getattr(w, "alive", False):
                w.close()
        except Exception:
            pass

    def check_update(self, silent=False):
        if self._upd_state is not None:
            if not silent:
                self.notify("Windows Update", "\u6b63\u5728\u4e0b\u8f7d\u66f4\u65b0\uff0c\u8bf7\u7a0d\u5019...")
            return
        if not silent:
            self._upd_manual = True
            self._show_upd_check_win()
        if self._upd_checking:
            return
        self._upd_checking = True
        self._upd_result = None

        def work():
            self._upd_result = winxp_check_update()

        threading.Thread(target=work, daemon=True).start()
        self.root.after(250, lambda: self._poll_check_update(silent))

    def _poll_check_update(self, silent):
        if not self.running:
            return
        if self._upd_result is None:
            self.root.after(250, lambda: self._poll_check_update(silent))
            return
        self._upd_checking = False
        manual = (not silent) or bool(getattr(self, "_upd_manual", False))
        self._upd_manual = False
        meta, err = self._upd_result
        self._upd_result = None
        self._close_upd_check_win()
        if not meta:
            if manual:
                self.msgbox("Windows Update", "\u68c0\u67e5\u66f4\u65b0\u5931\u8d25\uff1a\n" + (err or "\u7f51\u7edc\u4e0d\u53ef\u7528") + "\n\n\u5f53\u524d\u7248\u672c " + VERSION, "error")
            return
        newv = str(meta.get("version") or "")
        if ver_tuple(newv) <= ver_tuple(VERSION):
            if manual:
                self.msgbox("Windows Update", "\u5f53\u524d\u5df2\u662f\u6700\u65b0\u7248\u672c\uff08%s\uff09\u3002" % VERSION, "info")
            return
        try:
            pend = winxp_pending_update()
            if pend and ver_tuple(str(pend.get("version") or "")) >= ver_tuple(newv):
                if manual:
                    self.msgbox("Windows Update", "\u65b0\u7248\u672c %s \u5df2\u4e0b\u8f7d\u5e76\u51c6\u5907\u5c31\u7eea\uff0c\u5c06\u5728\u5173\u673a\u6216\u91cd\u542f\u65f6\u81ea\u52a8\u5b89\u88c5\u3002" % newv, "info")
                return
        except Exception:
            pass
        if silent:
            self.root.after(500, lambda m=meta: self._start_update(m, silent=True) if self._upd_state is None else None)
            return
        try:
            mb = float(meta.get("size") or 0) / 1048576.0
        except Exception:
            mb = 0.0
        self.notify("Windows Update", "\u53d1\u73b0\u65b0\u7248\u672c %s\uff0c\u6b63\u5728\u81ea\u52a8\u4e0b\u8f7d...\n\u4e0b\u8f7d\u5b8c\u6210\u540e\u5728\u5173\u95ed\u8ba1\u7b97\u673a\u6216\u91cd\u65b0\u542f\u52a8\u65f6\u5b89\u88c5\u3002" % newv)
        self.root.after(500, lambda m=meta: self._start_update(m) if self._upd_state is None else None)

    def check_broadcast(self):
        if getattr(self, "_bc_busy", False):
            return
        self._bc_busy = True
        self._bc_result = "PENDING"

        def work():
            self._bc_result = winxp_fetch_broadcast()

        threading.Thread(target=work, daemon=True).start()
        self.root.after(250, self._poll_broadcast)

    def _poll_broadcast(self):
        if not self.running:
            return
        if getattr(self, "_bc_result", None) == "PENDING":
            self.root.after(250, self._poll_broadcast)
            return
        txt = getattr(self, "_bc_result", None)
        self._bc_busy = False
        self._bc_result = None
        if txt:
            self.show_broadcast(winxp_support_notice() + "\n" + txt)

    def show_broadcast(self, text):
        try:
            txt = str(text or "").strip()
            if not txt:
                return
            tw = 320
            f_title = F(9, True)
            f_body = F(9)
            ft = tkfont.Font(font=f_body)
            chars = max(12, int((tw - 28) / max(8, ft.measure("\u4e2d"))))
            lines = 0
            for para in txt.replace("\r", "").split("\n"):
                lines += max(1, (len(para) + chars - 1) // chars)
            lines = max(1, min(lines, 12))
            th = 34 + lines * ft.metrics("linespace") + 14
            x = self.root.winfo_rootx() + max(0, self.W - tw - 12)
            y = self.root.winfo_rooty() + max(0, self.H - TASKBAR_H - th - 12)
            for t in list(getattr(self, "_bc_tops", [])):
                self._close_notify(t)
            self._bc_tops = []
            top = tk.Toplevel(self.root)
            top.overrideredirect(True)
            try:
                top.attributes("-topmost", True)
            except Exception:
                pass
            top.geometry("%dx%d+%d+%d" % (tw, th, x, y))
            c = tk.Canvas(top, width=tw, height=th, highlightthickness=1, highlightbackground="#0055E5", bg="#FFFFE1", bd=0)
            c.pack()
            c.create_rectangle(0, 0, tw, 24, fill="#0055E5", outline="#0055E5")
            c.create_text(10, 12, text="\u7cfb\u7edf\u5e7f\u64ad", anchor="w", fill="#FFFFFF", font=f_title)
            c.create_text(tw - 10, 12, text="\u00d7", anchor="e", fill="#FFFFFF", font=F(10, True))
            c.create_text(12, 32, text=txt, anchor="nw", fill="#222222", font=f_body, width=tw - 24)
            top.bind("<Button-1>", lambda e, t=top: self._close_notify(t))
            self._bc_tops = [top]
            try:
                play_sound("balloon")
            except Exception:
                pass
            ms = max(12000, min(30000, 6000 + len(txt) * 120))
            self.root.after(ms, lambda t=top: self._close_notify(t))
        except Exception:
            pass

    def notify(self, title, text, ms=8000):
        try:
            tw, th = 300, 92
            x = self.root.winfo_rootx() + max(0, self.W - tw - 12)
            y = self.root.winfo_rooty() + max(0, self.H - TASKBAR_H - th - 12)
            top = tk.Toplevel(self.root)
            top.overrideredirect(True)
            try:
                top.attributes("-topmost", True)
            except Exception:
                pass
            top.geometry("%dx%d+%d+%d" % (tw, th, x, y))
            c = tk.Canvas(top, width=tw, height=th, highlightthickness=1, highlightbackground="#8C8F94", bg="#FFFFE1", bd=0)
            c.pack()
            c.create_text(12, 10, text=title, anchor="nw", fill="#000000", font=F(9, True))
            c.create_text(12, 32, text=text, anchor="nw", fill="#333333", font=F(8), width=tw - 24)
            top.bind("<Button-1>", lambda e, t=top: self._close_notify(t))
            play_sound("balloon")
            self.root.after(ms, lambda t=top: self._close_notify(t))
        except Exception:
            pass

    def _close_notify(self, top):
        try:
            top.destroy()
        except Exception:
            pass

    def _start_update(self, meta, silent=False):
        if self._upd_state is not None:
            return
        upd_win = None
        fr = msg_lbl = bar = pct_lbl = None
        if not silent:
            try:
                upd_win = self.mgr.create("upd", "Windows Update", 442, 176, icon="ie", resizable=False)
                parent = upd_win.content
            except Exception:
                parent = self.root
            fr = tk.Frame(parent, bg="#ECE9D8")
            fr.pack(fill="both", expand=True)
            tk.Label(fr, text="\u6b63\u5728\u4ece\u4e91\u7aef\u66f4\u65b0 Windows XP \u590d\u523b\u7248", bg="#ECE9D8", fg="#003399", font=F(10, True), anchor="w").place(x=16, y=12)
            msg_lbl = tk.Label(fr, text="\u51c6\u5907\u4e0b\u8f7d...", bg="#ECE9D8", fg="#222222", font=F(8), anchor="w")
            msg_lbl.place(x=16, y=44)
            bar = tk.Canvas(fr, width=400, height=18, bg="#FFFFFF", highlightthickness=1, highlightbackground="#7F9DB9", bd=0)
            bar.place(x=16, y=70)
            pct_lbl = tk.Label(fr, text="0%", bg="#ECE9D8", fg="#222222", font=F(8))
            pct_lbl.place(x=16, y=94)
            tk.Label(fr, text="\u66f4\u65b0\u5b8c\u6210\u540e\u4f1a\u81ea\u52a8\u91cd\u542f\u7a0b\u5e8f\uff1b\u5b58\u6863 winxp_save.json \u4f1a\u4fdd\u7559\u3002", bg="#ECE9D8", fg="#555555", font=F(8), anchor="w").place(x=16, y=122)
        state = dict(pct=0, msg="\u51c6\u5907\u4e0b\u8f7d...", err=None, done=False, newv=None, silent=bool(silent))
        self._upd_state = state

        def work():
            import hashlib
            import queue
            import shutil
            import tempfile
            import zipfile
            tmpd = tempfile.mkdtemp(prefix="winxp_upd_")
            urls = winxp_update_urls(meta)
            q = queue.Queue()
            prog = {}
            lock = threading.Lock()
            cancel = threading.Event()
            want = int(meta.get("size") or 0)
            sha_want = str(meta.get("sha256") or "").strip().lower()
            if not urls:
                shutil.rmtree(tmpd, ignore_errors=True)
                state["err"] = "没有可用下载地址"
                state["done"] = True
                return

            def attempt(idx, u):
                zp = os.path.join(tmpd, "update_%d.zip" % idx)
                try:
                    req = urllib.request.Request(u, headers={"User-Agent": IE_UA, "Accept": "*/*", "Cache-Control": "no-cache"})
                    with urllib.request.urlopen(req, timeout=12) as r:
                        total = int(r.headers.get("Content-Length") or 0) or want
                        if want and total and total != want:
                            raise RuntimeError("文件大小不符")
                        got = 0
                        with open(zp, "wb") as fh:
                            while True:
                                if cancel.is_set():
                                    fh.close()
                                    try:
                                        os.remove(zp)
                                    except Exception:
                                        pass
                                    return
                                chunk = r.read(262144)
                                if not chunk:
                                    break
                                fh.write(chunk)
                                got += len(chunk)
                                if cancel.is_set() or state.get("done"):
                                    continue
                                with lock:
                                    if cancel.is_set() or state.get("done"):
                                        continue
                                    prog[idx] = got
                                    mx = max(prog.values()) if prog else got
                                    state["pct"] = min(90, int(mx * 90 / (total or got or 1)))
                                    state["msg"] = "并行测速下载中：%s  %.2f / %.2f MB" % (
                                        os.path.basename(u.split("?")[0])[:28], mx / 1048576.0, (total or got) / 1048576.0)
                    if got < 1024:
                        raise RuntimeError("下载内容为空")
                    if want and got != want:
                        raise RuntimeError("文件大小不符")
                    if sha_want:
                        hh = hashlib.sha256()
                        with open(zp, "rb") as fh:
                            for blk in iter(lambda: fh.read(1048576), b""):
                                hh.update(blk)
                        if hh.hexdigest().lower() != sha_want:
                            raise RuntimeError("sha256 校验失败（旧缓存源）")
                    if cancel.is_set():
                        try:
                            os.remove(zp)
                        except Exception:
                            pass
                        return
                    q.put((idx, zp, None))
                except Exception as exc:
                    try:
                        if os.path.isfile(zp):
                            os.remove(zp)
                    except Exception:
                        pass
                    q.put((idx, None, str(exc) or exc.__class__.__name__))

            for idx, u in enumerate(urls):
                state["msg"] = "正在并行检测下载源：%s ..." % (urllib.parse.urlparse(u).netloc or "镜像")
                threading.Thread(target=attempt, args=(idx, u), daemon=True).start()
            zpath = None
            err = "没有可用的下载地址"
            left = len(urls)
            last_t = time.time()
            last_max = 0
            while left > 0:
                try:
                    r2 = q.get(timeout=0.25)
                except queue.Empty:
                    mx = max(prog.values()) if prog else 0
                    if mx > last_max:
                        last_max = mx
                        last_t = time.time()
                    if time.time() - last_t > 45:
                        err = "下载超时"
                        break
                    continue
                left -= 1
                _, zp, e2 = r2
                if zp:
                    zpath = zp
                    cancel.set()
                    break
                err = e2
            cancel.set()
            if zpath is None:
                shutil.rmtree(tmpd, ignore_errors=True)
                state["err"] = err
                state["done"] = True
                return
            try:
                sha = str(meta.get("sha256") or "").strip().lower()
                if sha:
                    h = hashlib.sha256()
                    with open(zpath, "rb") as fh:
                        for blk in iter(lambda: fh.read(1048576), b""):
                            h.update(blk)
                    if h.hexdigest().lower() != sha:
                        raise RuntimeError("sha256 \u6821\u9a8c\u5931\u8d25")
                state["msg"] = "\u6b63\u5728\u89e3\u538b\u5e76\u8986\u76d6\u6587\u4ef6..."
                state["pct"] = 94
                ext = os.path.join(tmpd, "ext")
                with zipfile.ZipFile(zpath) as z:
                    z.extractall(ext)
                src = None
                for root, dirs, files in os.walk(ext):
                    if "winxp.py" in files:
                        src = root
                        break
                if not src:
                    raise RuntimeError("\u66f4\u65b0\u5305\u91cc\u6ca1\u6709 winxp.py")
                sd = winxp_stage_dir()
                if os.path.isdir(sd):
                    shutil.rmtree(sd, ignore_errors=True)
                sdf = os.path.join(sd, "files")
                os.makedirs(sdf, exist_ok=True)
                for name in os.listdir(src):
                    if name in ("winxp_save.json", "winxp_save.json.tmp", "__pycache__", "winxp_update"):
                        continue
                    if os.path.isdir(os.path.join(src, name)):
                        shutil.copytree(os.path.join(src, name), os.path.join(sdf, name), dirs_exist_ok=True)
                    else:
                        shutil.copy2(os.path.join(src, name), os.path.join(sdf, name))
                with open(os.path.join(sd, "pending.json"), "w", encoding="utf-8") as fh:
                    json.dump({"version": meta.get("version"), "date": meta.get("date"), "notes": meta.get("notes")}, fh, ensure_ascii=False)
                state["newv"] = meta.get("version")
                state["pct"] = 100
                state["msg"] = "\u66f4\u65b0\u5df2\u5c31\u7eea\uff0c\u7b49\u5f85\u5173\u673a\u6216\u91cd\u542f\u5b89\u88c5"
                state["done"] = True
            except Exception as exc:
                state["err"] = str(exc) or exc.__class__.__name__
                state["done"] = True
            finally:
                shutil.rmtree(tmpd, ignore_errors=True)

        threading.Thread(target=work, daemon=True).start()

        def poll():
            if not self.running or self._upd_state is not state:
                return
            if not state.get("silent"):
                try:
                    bar.delete("all")
                    pct = max(0, min(100, int(state.get("pct") or 0)))
                    wpx = int(396 * pct / 100.0)
                    x = 2
                    while x < wpx:
                        bar.create_rectangle(x, 2, min(wpx, x + 7), 16, fill="#2F7BE0", outline="")
                        x += 9
                    msg_lbl.configure(text=state.get("msg") or "")
                    pct_lbl.configure(text="%d%%" % pct)
                except Exception:
                    pass
            if not state.get("done"):
                self.root.after(150, poll)
                return
            self._upd_state = None
            try:
                if upd_win is not None and upd_win.alive:
                    upd_win.close()
            except Exception:
                pass
            if state.get("err"):
                if not state.get("silent"):
                    self.msgbox("Windows Update", "\u66f4\u65b0\u5931\u8d25\uff1a\n" + str(state.get("err"))[:400] + "\n\n\u5f53\u524d\u7248\u672c %s \u672a\u6539\u52a8\u3002" % VERSION, "error")
            else:
                if state.get("silent"):
                    self._upd_staged = state.get("newv")
                else:
                    self.msgbox("Windows Update", "\u65b0\u7248\u672c %s \u5df2\u4e0b\u8f7d\u5e76\u51c6\u5907\u5c31\u7eea\u3002\n\n\u66f4\u65b0\u5c06\u5728\u60a8\u5173\u95ed\u8ba1\u7b97\u673a\u6216\u91cd\u65b0\u542f\u52a8 Windows \u65f6\u81ea\u52a8\u5b89\u88c5\uff0c\u73b0\u5728\u8fd0\u884c\u7684\u7a0b\u5e8f\u548c\u5b58\u6863\u4e0d\u53d7\u5f71\u54cd\u3002" % state.get("newv"), "info",
                                buttons=[("\u7acb\u5373\u91cd\u65b0\u542f\u52a8", True, True), ("\u7a0d\u540e", False, False)],
                                on_result=lambda r: self.restart_self() if r else None)

        self.root.after(150, poll)

    def restart_self(self):
        try:
            if winxp_pending_update():
                winxp_apply_pending_update()
        except Exception:
            pass
        try:
            args = [a for a in sys.argv[1:] if a != "--upd"]
            subprocess.Popen([sys.executable, os.path.abspath(__file__)] + args)
        except Exception:
            pass
        self.quit_app()

    # ---- bundled extra libraries: check every launch, auto-install missing ones offline
    def _start_auto_libs(self):
        if getattr(self, "_auto_libs_running", False):
            return
        if not sys.platform.startswith("win"):
            return
        try:
            missing = extra_libs_missing()
        except Exception:
            missing = []
        if not missing or not qtweb_wheels_present():
            return
        self._auto_libs_running = True
        self._auto_libs_result = None
        try:
            self.notify("Windows XP", "检测到缺少额外库（%s），正在从 wheels 文件夹自动安装…" % "、".join(missing), 7000)
        except Exception:
            pass

        def work():
            try:
                ok, msg, installed = extra_libs_install(missing)
            except Exception as exc:
                ok, msg, installed = False, str(exc), []
            self._auto_libs_result = (ok, msg, installed)

        threading.Thread(target=work, daemon=True).start()
        self.root.after(600, self._poll_auto_libs)

    def _poll_auto_libs(self):
        if not self.running:
            return
        r = getattr(self, "_auto_libs_result", None)
        if r is None:
            self.root.after(600, self._poll_auto_libs)
            return
        self._auto_libs_result = None
        self._auto_libs_running = False
        ok, msg, installed = r
        try:
            _WX_PY[0] = False
            _QT_PY[0] = False
        except Exception:
            pass
        try:
            if ok:
                self.notify("Windows XP", "额外库已自动安装完成：%s" % "、".join(installed), 8000)
            else:
                self.notify("Windows XP", "额外库自动安装未完成：%s" % (msg or "")[:140], 10000)
        except Exception:
            pass

    # ---- bundled QtWebEngine ("real IE kernel") installer
    def _ask_install_qt(self):
        if not self.running or ie_kernel_available() or self.wheels_prompted:
            return
        if not sys.platform.startswith("win") or not qtweb_wheels_present():
            return
        self.msgbox("Windows XP", "检测到随程序附带的“真 IE 内核”安装包（PyQt6 + Chromium，约 152 MB）。\n\n是否现在安装？安装后 IE 能打开抖音等需要 JavaScript 的网页并播放视频，离线安装、不用联网。\n\n只装到本机 Python 环境，首次约 1~3 分钟。", "question",
                    buttons=[("立即安装", True, True), ("以后再说", False, False)],
                    on_result=self._on_ask_install_qt)

    def _on_ask_install_qt(self, r):
        self.wheels_prompted = True
        self.persist(force=True)
        if not r:
            return
        self.msgbox("Windows XP", "真 IE 内核正在后台安装（离线，约 152 MB），完成后会再提示。", "info")
        self._qt_result = None

        def work():
            ok, msg = qtweb_install()
            self._qt_result = (ok, msg)

        threading.Thread(target=work, daemon=True).start()
        self.root.after(400, self._poll_qt_install)

    def _poll_qt_install(self):
        if not self.running:
            return
        r = self._qt_result
        if r is None:
            self.root.after(400, self._poll_qt_install)
            return
        self._qt_result = None
        ok, msg = r
        if ok and ie_kernel_available():
            self.msgbox("Windows XP", "真 IE 内核安装完成！\n\n现在打开 IE，在地址栏输入网址（如 www.douyin.com），\n会用 Chromium 内核窗口打开，可显示视频与脚本网页。", "info")
        else:
            self.msgbox("Windows XP", "真 IE 内核安装失败：\n" + (msg or "")[:400] + "\n\n可手动在命令行执行：\npython -m pip install --no-index --find-links wheels PyQt6 PyQt6-WebEngine", "error")

    def _autosave(self):
        if not self.running:
            return
        try:
            self.persist()
        except Exception:
            pass
        try:
            self._autosave_id = self.root.after(15000, self._autosave)
        except Exception:
            pass

    # ---- fs
    def _init_fs(self):
        base = os.path.join(winxp_data_dir(), "XP_Sim")
        self.fs_root = base
        try:
            os.makedirs(base, exist_ok=True)
        except Exception:
            pass
        for d in ("我的文档", "桌面", "图片", "音乐"):
            try:
                os.makedirs(os.path.join(base, d), exist_ok=True)
            except Exception:
                pass

    def doc_dir(self):
        return os.path.join(self.fs_root, "我的文档")

    def desk_dir(self):
        return os.path.join(self.fs_root, "桌面")

    def pics_dir(self):
        return os.path.join(self.fs_root, "图片")

    def music_dir(self):
        return os.path.join(self.fs_root, "音乐")

    def dl_bytes(self, f):
        raw = base64.b64decode(f.get("data") or "")
        if f.get("gz", True):
            raw = gzip.decompress(raw)
        return raw

    def add_dl_file(self, path, name, raw):
        base_n, ext = os.path.splitext(name)
        cur = [str(x).lower() for x in path]
        names = set(str(f.get("name", "")).lower() for f in self.dl_files if [str(x).lower() for x in (f.get("path") or [])] == cur)
        nm = name
        i = 1
        while nm.lower() in names:
            nm = "%s (%d)%s" % (base_n, i, ext)
            i += 1
        gz = base64.b64encode(gzip.compress(raw, 6)).decode("ascii")
        self.dl_files.append({"path": list(path), "name": nm, "size": len(raw), "gz": True, "data": gz})
        self.dl_files = self.dl_files[-40:]
        self.persist(force=True)
        return nm

    def release_dl_file(self, f):
        import tempfile
        nm = f.get("name") or "file.bin"
        raw = self.dl_bytes(f)
        td = os.path.join(tempfile.gettempdir(), "winxp_dl", re.sub(r"[^A-Za-z0-9_.-]", "_", nm) or "prog")
        os.makedirs(td, exist_ok=True)
        tp = os.path.join(td, nm)
        with open(tp, "wb") as fh:
            fh.write(raw)
        return tp

    def find_dl_exe(self, text):
        t = (text or "").strip().strip('"').replace("/", "\\")
        base = t
        for pre in ("c:\\下载\\", "c:\\downloads\\", "c:\\download\\", ".\\"):
            if base.lower().startswith(pre):
                base = base[len(pre):]
        base = base.strip("\\")
        if not base:
            return None
        low = base.lower()
        for f in reversed(list(getattr(self, "dl_files", []))):
            nm = str(f.get("name") or "")
            full = "\\".join(list(f.get("path") or []) + [nm]).lower()
            if nm.lower() == low or full == t.lower():
                return f
            if low.endswith(".exe") and nm.lower() == low:
                return f
        return None

    def open_dl_file(self, f):
        pth = "\\".join(list(f.get("path") or []) + [f.get("name") or ""])
        nm = f.get("name") or ""
        ext = os.path.splitext(nm)[1].lower()

        def do(res):
            if not res or res == "cancel":
                return
            try:
                tp = self.release_dl_file(f)
                if res == "embed" and ext in (".exe", ".msi"):
                    self.launch_embedded(tp, nm)
                elif sys.platform.startswith("win"):
                    os.startfile(tp)
                else:
                    self.msgbox("下载文件", "已释放到：\n%s" % tp, "info")
            except Exception as exc:
                self.msgbox("下载文件", "无法运行该文件：\n" + str(exc)[:200], "error")

        if ext in (".exe", ".msi"):
            self.msgbox("下载文件", "文件：%s\n位置：%s（模拟系统，随存档保存）\n大小：%.2f MB\n\n在模拟系统窗口内运行？（真实程序窗口会嵌入当前 XP 窗口显示；程序实际仍安装在真实 Windows 上）" % (nm, pth, int(f.get("size") or 0) / 1048576.0),
                        "question", buttons=[("在模拟系统内运行", "embed", True), ("真实窗口运行", "real", False), ("取消", "cancel", False)], on_result=do)
        else:
            self.msgbox("下载文件", "文件：%s\n位置：%s（模拟系统，随存档保存）\n大小：%.2f MB\n\n是否用真实 Windows 打开？" % (nm, pth, int(f.get("size") or 0) / 1048576.0),
                        "question", buttons=[("打开", "real", True), ("取消", "cancel", False)], on_result=do)

    def launch_embedded(self, exe_path, name=""):
        nm = name or os.path.basename(exe_path)
        if not sys.platform.startswith("win"):
            try:
                subprocess.Popen([exe_path], cwd=os.path.dirname(exe_path) or None)
            except Exception as exc:
                self.msgbox("运行程序", "无法启动：\n" + str(exc)[:200], "error")
            return
        try:
            win = self.mgr.create("run_%d" % int(time.time() * 1000), nm, 920, 640, icon="dl", resizable=True)
        except Exception:
            win = None
        if win is None:
            return
        lbl = None
        box = None
        try:
            win.content.configure(bg="#ECE9D8")
            holder = tk.Frame(win.content, bg="#ECE9D8")
            holder.pack(fill="both", expand=True)
            lbl = tk.Label(holder, text="正在启动 %s ...\n如弹出“用户账户控制”请点“是”" % nm, bg="#ECE9D8", fg="#003399", font=F(10, True))
            lbl.pack(expand=True)
            box = tk.Frame(holder, bg="#000000", bd=0, highlightthickness=0)
        except Exception:
            box = None
        state = dict(child=0, embedded=False, pid=0, err=None, pids=set())
        ext = os.path.splitext(exe_path)[1].lower()

        def cleanup():
            pids = set(state.get("pids") or set())
            pid = state.get("pid")
            if pid:
                pids.add(pid)
            for pp in list(pids):
                if not pp:
                    continue
                try:
                    subprocess.run(["taskkill", "/T", "/F", "/PID", str(pp)], creationflags=0x08000000,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=6)
                except Exception:
                    pass
            return True
        win.before_close = cleanup

        def launch():
            try:
                d = os.path.dirname(exe_path) or "."
                if ext == ".msi":
                    pid, ec = winxp_run_elevated(os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "msiexec.exe"),
                                                 '/i "%s"' % exe_path)
                    if pid:
                        state["pid"] = pid
                    else:
                        state["err"] = ("已取消管理员授权" if ec == 1223 else "无法提权启动安装程序（错误 %s）" % ec)
                    return
                try:
                    p = subprocess.Popen([exe_path], cwd=d)
                    state["pid"] = p.pid
                    return
                except Exception as exc:
                    we = getattr(exc, "winerror", None)
                    if we == 740 or isinstance(exc, PermissionError):
                        pid, ec = winxp_run_elevated(exe_path)
                        if pid:
                            state["pid"] = pid
                            state["elevated"] = True
                        else:
                            state["err"] = ("已取消管理员授权" if ec == 1223 else "无法提权启动程序（错误 %s）" % ec)
                        return
                    raise
            except Exception as exc:
                state["err"] = str(exc) or exc.__class__.__name__
        threading.Thread(target=launch, daemon=True).start()
        core = re.match(r"[A-Za-z]{4,}", os.path.splitext(nm)[0])
        core = core.group(0).lower() if core else ""

        def resize(e=None):
            ch = state.get("child")
            if ch and state.get("embedded") and box is not None:
                try:
                    win32_u32().SetWindowPos(ch, 0, 0, 0, max(10, box.winfo_width()), max(10, box.winfo_height()), 0x0004 | 0x0020)
                except Exception:
                    pass
        if box is not None:
            box.bind("<Configure>", resize)

        def collect_pids(pid):
            pids, names = winxp_proc_tree(pid)
            if core and len(core) >= 4:
                for pp, en in names.items():
                    e2 = (en or "").lower()
                    if core in e2:
                        pids.add(pp)
            pids.discard(os.getpid())
            state["pids"] = set(state.get("pids") or set()) | set(pids)
            return state["pids"]

        def find_wins():
            best = None
            for hwnd, cpid, title in winxp_enum_win_for_pids(state.get("pids") or set()):
                area = winxp_win_area(hwnd)
                if area < 10000:
                    continue
                if best is None or area > best[0]:
                    best = (area, hwnd, cpid, title)
            return best

        def embed_win(hwnd, title):
            try:
                if lbl is not None:
                    lbl.destroy()
            except Exception:
                pass
            try:
                box.place(x=0, y=0, relwidth=1, relheight=1)
                win.content.update_idletasks()
            except Exception:
                pass
            ok = winxp_embed_child(hwnd, box.winfo_id(), box.winfo_width(), box.winfo_height())
            state["child"] = hwnd
            state["embedded"] = bool(ok)
            try:
                win.set_title((title or nm)[:40])
            except Exception:
                pass

        def tick():
            if not getattr(win, "alive", False):
                cleanup()
                return
            if state.get("err"):
                if lbl is not None:
                    try:
                        lbl.configure(text="启动失败：" + str(state["err"])[:160])
                    except Exception:
                        pass
                return
            pid = state.get("pid")
            if not pid:
                try:
                    win.after(300, tick)
                except Exception:
                    pass
                return
            collect_pids(pid)
            if not state.get("embedded"):
                best = find_wins()
                if best and box is not None:
                    embed_win(best[1], best[3])
            else:
                ch = state.get("child")
                if not ch or not winxp_is_window(ch):
                    state["embedded"] = False
                    state["child"] = 0
                    best = find_wins()
                    if best and box is not None:
                        embed_win(best[1], best[3])
                    else:
                        try:
                            win.close()
                        except Exception:
                            pass
                        return
            try:
                win.after(450, tick)
            except Exception:
                pass
        tick()

    # ---- helpers
    def raise_chrome(self):
        try:
            top_widget(self.taskbar.c)
            if self.start.visible and self.start.c is not None:
                top_widget(self.start.c)
            if self._popup is not None:
                top_widget(self._popup)
        except Exception:
            pass

    def find_win_for(self, w):
        while w is not None:
            win = getattr(w, "_win", None)
            if win is not None:
                return win
            w = getattr(w, "master", None)
        return None

    @staticmethod
    def _has_attr(w, attr):
        while w is not None:
            try:
                if getattr(w, attr, False):
                    return True
            except Exception:
                return False
            w = getattr(w, "master", None)
        return False

    def _global_click(self, e):
        w = e.widget
        try:
            in_menu = self._has_attr(w, "_xpmenu")
            in_popup = self._has_attr(w, "_is_popup")
            in_start = self._has_attr(w, "_is_startmenu")
            in_btn = (w is self.taskbar.c and e.x < 104)
            in_tray = (w is self.taskbar.c and e.x >= self.W - 112)
        except Exception:
            return
        if not in_menu:
            self.close_all_menus()
        if self._popup is not None and not in_popup and not in_tray:
            self.hide_popup()
        if self.start.visible and not in_start and not in_menu and not in_btn:
            self.start.hide()
        if self._shutdown_c is not None or self._welcome is not None or self._power_c is not None or self._boot is not None:
            return
        win = self.find_win_for(w)
        if win is not None and win.alive and win is not self.mgr.active_win():
            self.mgr.activate(win)

    def _auto_update_tick(self):
        if not self.running:
            return
        try:
            self.check_update(silent=True)
        except Exception:
            pass
        try:
            self.root.after(30 * 60 * 1000, self._auto_update_tick)
        except Exception:
            pass

    def _on_f10(self, e=None):
        self.toggle_fullscreen()
        return "break"

    def toggle_fullscreen(self):
        try:
            if not self._fullscreen:
                try:
                    self._normal_geo = self.root.geometry()
                except Exception:
                    self._normal_geo = None
                sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
                self._fullscreen = True
                try:
                    self.root.attributes("-fullscreen", True)
                except Exception:
                    pass
                self.root.geometry("%dx%d+0+0" % (sw, sh))
                self._resize_to = (sw, sh)
                self._apply_resize()
            else:
                self._fullscreen = False
                try:
                    self.root.attributes("-fullscreen", False)
                except Exception:
                    pass
                geo = self._normal_geo or "%dx%d+40+40" % (min(1024, self.root.winfo_screenwidth() - 40), min(768, self.root.winfo_screenheight() - 90))
                self.root.geometry(geo)
                self.root.update_idletasks()
                w, h = self.root.winfo_width(), self.root.winfo_height()
                if w > 200 and h > 150:
                    self._resize_to = (w, h)
                    self._apply_resize()
        except Exception:
            pass
        return "break"

    def _on_escape(self, e):
        if self._upgrade_c is not None:
            if self._upgrade_page[0] == "confirm":
                self._upgrade_page[0] = "main"
                self._upgrade_hover[0] = None
                self._draw_upgrade_page()
            else:
                self.decline_win7()
            return
        if self.menus:
            self.close_all_menus()
        elif self.start.visible:
            self.start.hide()
        elif self._popup is not None:
            self.hide_popup()
        elif self._shutdown_c is not None:
            self.cancel_shutdown()

    def _on_ctrl_esc(self, e):
        if self._shutdown_c is None and self._welcome is None and self._boot is None:
            self.toggle_start()

    def toggle_start(self):
        if self.start.visible:
            self.start.hide()
        else:
            self.close_all_menus()
            self.hide_popup()
            self.start.show()

    def close_all_menus(self):
        for m in list(self.menus)[::-1]:
            try:
                m.close()
            except Exception:
                pass

    def show_menu(self, items, x, y):
        self.close_all_menus()
        return XPMenu(self, items, x, y)

    def hide_popup(self):
        if self._popup is not None:
            try:
                self._popup.destroy()
            except Exception:
                pass
            self._popup = None

    def _set_popup(self, c, x, y):
        self.hide_popup()
        self._popup = c
        c._is_popup = True
        c.place(x=x, y=y)
        top_widget(c)

    # ---- popups
    def show_clock_popup(self):
        import calendar
        c = tk.Canvas(self.root, width=252, height=234, bg="#FFFFFF", highlightthickness=1, highlightbackground="#0A4FA8")
        self._set_popup(c, self.W - 260, self.H - TASKBAR_H - 238)
        now = time.localtime()
        y, m = now.tm_year, now.tm_mon
        c.create_text(126, 20, text="%d年%d月" % (y, m), font=F(10, True), fill="#1A3F8F")
        c.create_polygon(10, 14, 18, 6, 26, 14, fill="#3F86E8", outline="")
        c.create_polygon(242, 14, 234, 6, 226, 14, fill="#3F86E8", outline="")
        c.create_text(122, 38, text=time.strftime("%Y-%m-%d  %H:%M:%S"), font=F(8), fill="#555555")
        wd = ["一", "二", "三", "四", "五", "六", "日"]
        for i, w in enumerate(wd):
            c.create_text(26 + i * 33, 62, text=w, font=F(8), fill="#1A3F8F")
        c.create_line(8, 72, 244, 72, fill="#C8D6EA")
        first_wd, ndays = calendar.monthrange(y, m)
        for d in range(1, ndays + 1):
            idx = first_wd + d - 1
            col = idx % 7
            row = idx // 7
            xx = 26 + col * 33
            yy = 84 + row * 27
            if d == now.tm_mday:
                c.create_oval(xx - 12, yy - 11, xx + 12, yy + 11, fill="#2F71CD", outline="")
                c.create_text(xx, yy, text=str(d), fill="#FFFFFF", font=F(8, True))
            else:
                c.create_text(xx, yy, text=str(d), fill="#222222", font=F(8))
        c.create_text(126, 224, text="双击托盘时钟可看日历", font=F(7), fill="#999999")

    def show_volume_popup(self):
        c = tk.Canvas(self.root, width=176, height=72, bg="#ECE9D8", highlightthickness=1, highlightbackground="#0A4FA8")
        self._set_popup(c, self.W - 184, self.H - TASKBAR_H - 76)
        c.create_text(12, 14, text="音量", anchor="w", font=F(9), fill="#000000")

        def draw():
            c.delete("vol")
            c.create_rectangle(14, 36, 158, 42, fill="#D6D3C6", outline="#8A8A8A", tags="vol")
            x = 14 + int(144 * self.volume / 100.0)
            c.create_rectangle(14, 36, x, 42, fill="#2F7BE0", outline="", tags="vol")
            c.create_rectangle(x - 5, 30, x + 5, 48, fill="#ECE9D8", outline="#555555", tags="vol")
            c.create_text(14, 60, text="%d%%" % self.volume, anchor="w", font=F(8), fill="#333333", tags="vol")

        def drag(e):
            self.volume = max(0, min(100, int(round((e.x - 14) * 100.0 / 144.0))))
            draw()

        draw()
        c.bind("<Button-1>", drag)
        c.bind("<B1-Motion>", drag)
        c.bind("<ButtonRelease-1>", lambda e: self.persist())

    # ---- windows
    def open_app(self, app_id, **opts):
        d = APP_REG[app_id]
        if d.get("single") and not opts.get("force_new"):
            for w in self.mgr.wins:
                if w.alive and w.app_id == app_id:
                    self.mgr.activate(w)
                    return w
        merged = dict(d.get("opts") or {})
        merged.update(opts)
        win = self.mgr.create(app_id, d["title"], d["w"], d["h"], icon=d["icon"],
                              resizable=d.get("resizable", True))
        d["build"](win, merged)
        return win

    def center_win(self, win, ydiv=3):
        w, h = win.w, win.h
        x = max(0, (self.W - w) // 2)
        y = max(0, (self.H - TASKBAR_H - h) // ydiv)
        win.state = "normal"
        win._set_geo(x, y, w, h)
        win.geo = [x, y, w, h]
        win.normal_geo = [x, y, w, h]

    def minimize_all_windows(self):
        for w in list(self.mgr.wins):
            if w.alive and w.state != "min":
                w.minimize()

    def cascade_windows(self):
        x, y = 8, 8
        for w in [w for w in self.mgr.wins if w.alive and w.state != "min"]:
            if w.state == "max":
                w.toggle_max()
            w.state = "normal"
            nw, nh = w.normal_geo[2], w.normal_geo[3]
            w._set_geo(x, y, nw, nh)
            self.mgr.activate(w)
            x += 26
            y += 26
            if x + nw > self.W - 20:
                x = 8
            if y + nh > self.H - TASKBAR_H - 10:
                y = 8

    def show_desktop(self):
        if self._sd_saved:
            saved = list(self._sd_saved)
            self._sd_saved = []
            for w in saved:
                if w.alive and w.state == "min":
                    w.restore()
            for w in saved:
                if w.alive:
                    self.mgr.activate(w)
        else:
            saved = [w for w in self.mgr.wins if w.alive and w.state != "min"]
            self._sd_saved = saved
            for w in saved:
                w.minimize()

    def msgbox(self, title, message, kind="info", buttons=None, on_result=None):
        return msgbox(self, title, message, kind, buttons, on_result)

    # ---- run dialog
    def show_run_dialog(self):
        w, h = 400, 184
        win = self.mgr.create("run", "运行", w, h, icon="run", resizable=False)
        self.center_win(win, 3)
        ic = tk.Canvas(win.content, width=36, height=36, bg="#ECE9D8", highlightthickness=0, bd=0)
        ic.place(x=16, y=18)
        draw_icon(ic, 0, 0, 36, "run")
        tk.Label(win.content, text="请键入程序、文件夹、文档或 Internet 资源的名称，Windows 将为您打开它。",
                 bg="#ECE9D8", fg="#000000", font=F(9), justify="left", anchor="nw", wraplength=290).place(x=64, y=16)
        ent = tk.Entry(win.content, font=F(9), bg="#FFFFFF", relief="flat", highlightthickness=1,
                       highlightbackground="#7F9DB9", highlightcolor="#316AC5")
        ent.place(x=64, y=88, width=318, height=24)

        def go(e=None):
            t = ent.get().strip()
            win.close()
            if t:
                self.run_command(t)

        x = w - 14
        for lab, fn in (("确定", go), ("取消", win.close)):
            b = XPButton(win.content, lab, command=fn, width=76, default=(lab == "确定"))
            x -= 76
            b.place(x=x, y=h - 33 - 12 - 23)
            x -= 8
        def browse():
            try:
                from tkinter import filedialog
                p = filedialog.askopenfilename(parent=self.root, title="浏览",
                                               filetypes=[("可执行文件", "*.exe *.msi *.bat *.cmd"), ("所有文件", "*.*")])
            except Exception:
                p = ""
            if p:
                ent.delete(0, "end")
                ent.insert(0, p)

        XPButton(win.content, "浏览(B)...", command=browse,
                 width=84).place(x=64, y=h - 33 - 12 - 23)
        ent.bind("<Return>", go)
        win.after(60, ent.focus_set)

    def run_command(self, text):
        t = text.strip().strip('"')
        if not t:
            return
        low = t.lower()
        aliases = {"notepad": "notepad", "notepad.exe": "notepad", "calc": "calc", "calc.exe": "calc",
                   "winmine": "minesweeper", "winmine.exe": "minesweeper", "mspaint": "paint",
                   "mspaint.exe": "paint", "cmd": "cmd", "cmd.exe": "cmd", "command": "cmd",
                   "explorer": "mycomputer", "explorer.exe": "mycomputer", "iexplore": "ie",
                   "iexplore.exe": "ie", "wmplayer": "wmp", "wmplayer.exe": "wmp", "sol": "solitaire",
                   "sol.exe": "solitaire", "control": "display", "sysdm.cpl": "sysprops", "desk.cpl": "display"}
        if low in aliases:
            self.open_app(aliases[low])
            return
        if low in ("shutdown", "shutdown -s"):
            self.show_shutdown_dialog()
            return
        if low == "regedit":
            self.msgbox("注册表编辑器", "注册表编辑器已被管理员禁用。", "error")
            return
        if low.startswith("http://") or low.startswith("https://") or low.startswith("www."):
            w = self.open_app("ie")
            if w is not None and hasattr(w, "ie_nav"):
                w.ie_nav(t if not low.startswith("www.") else "http://" + t)
            return
        p = os.path.expanduser(t)
        if os.path.isfile(p):
            ext = os.path.splitext(p)[1].lower()
            if ext in (".exe", ".msi"):
                self.launch_embedded(p, os.path.basename(p))
            elif ext in (".bat", ".cmd"):
                try:
                    subprocess.Popen(["cmd.exe", "/c", p], cwd=os.path.dirname(p) or None)
                except Exception as exc:
                    msgbox(self, "运行", "无法启动：\n" + str(exc)[:200], "error")
            else:
                self.open_app("notepad", path=p)
            return
        f = self.find_dl_exe(t)
        if f is not None:
            ext = os.path.splitext(f.get("name") or "")[1].lower()
            if ext in (".exe", ".msi"):
                try:
                    tp = self.release_dl_file(f)
                    self.launch_embedded(tp, f.get("name") or "")
                except Exception as exc:
                    msgbox(self, "运行", "无法运行该文件：\n" + str(exc)[:200], "error")
            else:
                self.open_dl_file(f)
            return
        msgbox(self, "运行", "Windows 找不到文件 '%s'。\n请确定文件名是否正确后，再试一次。" % t, "error")

    # ---- logoff / welcome
    def logoff(self):
        if self._welcome is not None:
            return
        self.start.hide()
        self.close_all_menus()
        self.hide_popup()
        if not self.mgr.close_all():
            return
        W, H = self.W, self.H
        c = tk.Canvas(self.root, width=W, height=H, highlightthickness=0, bd=0, bg="#000000")
        c.place(x=0, y=0, width=W, height=H)
        top_widget(c)
        self._welcome = c
        play_sound("logoff")
        stops = [(0.0, "#5E9BF0"), (0.35, "#3A78E0"), (1.0, "#1E52B8")]
        for y in range(H):
            c.create_line(0, y, W, y, fill=grad_color(stops, y / float(H - 1)))
        c.create_rectangle(0, 86, W, 90, fill="#F58220", outline="")
        c.create_rectangle(0, 90, W, 92, fill="#FFFFFF", outline="")
        c.create_text(60, 54, text="欢迎", anchor="w", fill="#FFFFFF", font=(UI_FONT, 26, "bold"))
        c.create_text(W - 50, 56, text="要开始，请单击您的用户名", anchor="e", fill="#E8F1FF", font=F(10))
        c.create_rectangle(0, H - 104, W, H, fill="#2A66D0", outline="")
        c.create_line(0, H - 104, W, H - 104, fill="#FFFFFF")
        c.create_text(60, H - 52, text="关闭计算机后，请单击“关闭计算机”按钮", anchor="w", fill="#CFE0FA", font=F(9))
        lg = asset_photo(c, "img/logo_h.png", 196, 39)
        if lg is not None:
            c.create_image(W - 46, H - 52, image=lg, anchor="e")
        ux, uy = 70, 220
        c.create_rectangle(ux - 14, uy - 12, ux + 330, uy + 86, outline="#FFFFFF", width=2)
        draw_user(c, ux, uy, 64)
        c.create_text(ux + 84, uy + 30, text="Administrator", anchor="w", fill="#FFFFFF", font=(UI_FONT, 17, "bold"))

        def login(e=None):
            if self._welcome is not c:
                return
            play_sound("logon")
            c.delete("all")
            for y in range(H):
                c.create_line(0, y, W, y, fill=grad_color(stops, y / float(H - 1)))
            c.create_text(W // 2, H // 2 - 10, text="正在加载个人设置...", fill="#FFFFFF", font=F(15))
            c.create_text(W // 2, H // 2 + 30, text="Administrator", fill="#DCEBFF", font=F(10))
            self.root.after(900, self._finish_login)

        c.bind("<Button-1>", login)
        c.focus_set()

    def _finish_login(self):
        if self._welcome is not None:
            try:
                self._welcome.destroy()
            except Exception:
                pass
            self._welcome = None
        self.desktop.reload_icons()
        self.raise_chrome()
        self.bring_self_to_front()
        self.persist(force=True)
        play_sound("startup")

    def bring_self_to_front(self):
        if not getattr(self, "running", False):
            return
        force_foreground(self.root, 240)

    # ---- shutdown
    def show_shutdown_dialog(self):
        if self._shutdown_c is not None or self._welcome is not None or self._boot is not None:
            return
        self.start.hide()
        self.close_all_menus()
        self.hide_popup()
        W, H = self.W, self.H
        c = tk.Canvas(self.root, width=W, height=H, highlightthickness=0, bd=0, bg="#000000")
        c.place(x=0, y=0, width=W, height=H)
        top_widget(c)
        self._shutdown_c = c
        c.create_rectangle(0, 0, W, H, fill="#000000", outline="", stipple="gray50")
        pw, ph = 446, 306
        px = (W - pw) // 2
        py = (H - ph) // 2 - 10
        grad_round(c, px, py, px + pw, py + 48, 9, [(0.0, "#5A9EF9"), (0.4, "#2E74EA"), (1.0, "#1B58D2")],
                   outline="#7FB2FF")
        grad_round(c, px, py + 40, px + pw, py + ph, 7, [(0.0, "#3F80DE"), (0.25, "#2F69CC"), (1.0, "#153D8A")],
                   outline="#0E2F6E")
        c.create_text(px + 18, py + 24, text="关闭 Windows", anchor="w", fill="#FFFFFF", font=F(13, True))
        ys = py + 138
        opts = [("standby", "待机(S)", "#E8A31E", "#FFD36A", px + 86),
                ("off", "关闭计算机(U)", "#D94436", "#FF8A78", px + 223),
                ("restart", "重新启动(R)", "#3FA83A", "#8FE07F", px + 360)]
        c._hits = []
        r = 29
        for key, label, col, light, cx in opts:
            c.create_oval(cx - r - 3, ys - r - 3, cx + r + 3, ys + r + 3, fill="#C8C8C8", outline="#6E6E6E")
            c.create_oval(cx - r, ys - r, cx + r, ys + r, fill=col, outline="")
            c.create_oval(cx - r + 4, ys - r + 3, cx + r - 8, ys - 2, fill=light, outline="")
            if key == "standby":
                c.create_oval(cx - 12, ys - 12, cx + 10, ys + 10, fill="#FFFFFF", outline="")
                c.create_oval(cx - 4, ys - 15, cx + 16, ys + 5, fill=col, outline="")
            elif key == "off":
                c.create_arc(cx - 12, ys - 10, cx + 12, ys + 12, start=-60, extent=300, style="arc",
                             outline="#FFFFFF", width=3)
                c.create_line(cx, ys - 14, cx, ys - 1, fill="#FFFFFF", width=3)
            else:
                c.create_arc(cx - 12, ys - 12, cx + 12, ys + 12, start=40, extent=270, style="arc",
                             outline="#FFFFFF", width=3)
                c.create_polygon(cx + 1, ys - 15, cx + 11, ys - 12, cx + 2, ys - 5, fill="#FFFFFF")
            c.create_text(cx, ys + r + 22, text=label, fill="#FFFFFF", font=F(9))
            c._hits.append((cx - r - 4, ys - r - 4, cx + r + 4, ys + r + 30, key))
        cb = XPButton(c, "取消", command=self.cancel_shutdown, width=76)
        c.create_window(px + pw - 96, py + ph - 38, window=cb, anchor="nw")
        try:
            pm = winxp_pending_update()
        except Exception:
            pm = None
        if pm:
            c.create_text(px + 18, py + ph - 26, text="\u5173\u95ed\u6216\u91cd\u65b0\u542f\u52a8\u65f6\u5c06\u5b89\u88c5\u5df2\u4e0b\u8f7d\u7684\u66f4\u65b0 %s" % pm.get("version"),
                          anchor="w", fill="#D6E6FF", font=F(8))
        c._hits.append((px + pw - 98, py + ph - 40, px + pw - 18, py + ph - 12, "cancel"))

        def on_click(e):
            for x0, y0, x1, y1, key in reversed(c._hits):
                if x0 <= e.x <= x1 and y0 <= e.y <= y1:
                    if key == "cancel":
                        self.cancel_shutdown()
                    elif key == "standby":
                        self.do_standby()
                    elif key == "off":
                        self.power_off(False)
                    elif key == "restart":
                        self.power_off(True)
                    return

        c.bind("<Button-1>", on_click)
        c.bind("<Escape>", lambda e: self.cancel_shutdown())

    def cancel_shutdown(self):
        if self._shutdown_c is not None:
            try:
                self._shutdown_c.destroy()
            except Exception:
                pass
            self._shutdown_c = None

    def do_standby(self):
        W, H = self.W, self.H
        c = self._shutdown_c
        if c is None:
            return
        c.delete("all")
        c.create_rectangle(0, 0, W, H, fill="#000000", outline="")
        c.create_text(W // 2, H // 2 - 10, text="正在待机...", fill="#FFFFFF", font=F(15))
        c.create_text(W // 2, H // 2 + 30, text="单击或按任意键恢复", fill="#888888", font=F(9))
        c.unbind("<Button-1>")
        c.unbind("<Escape>")

        def wake(e=None):
            self.cancel_shutdown()

        c.bind("<Button-1>", wake)
        c.bind("<Key>", wake)
        c.focus_set()

    def power_off(self, restart=False):
        self.cancel_shutdown()
        self.start.hide()
        self.close_all_menus()
        self.hide_popup()
        # 若有未保存文档，先等待用户确认；用户取消时中止关机/重启
        if not self.mgr.close_all():
            return
        W, H = self.W, self.H
        c = tk.Canvas(self.root, width=W, height=H, highlightthickness=0, bd=0, bg="#000000")
        c.place(x=0, y=0, width=W, height=H)
        top_widget(c)
        self._power_c = c
        play_sound("shutdown")
        stops = [(0.0, "#4A86E8"), (0.4, "#2A63C8"), (1.0, "#123A8C")]
        for y in range(H):
            c.create_line(0, y, W, y, fill=grad_color(stops, y / float(H - 1)))
        cx = W // 2
        lg = asset_photo(c, "img/logo_h.png", 320, 63)
        if lg is not None:
            c.create_image(cx, H // 2 - 64, image=lg)
        else:
            draw_flag(c, cx - 92, H // 2 - 86, 42)
            c.create_text(cx - 40, H // 2 - 70, text="Windows", anchor="w", fill="#FFFFFF", font=("DejaVu Sans", 24, "bold italic"))
            c.create_text(cx - 40, H // 2 - 42, text="XP", anchor="w", fill="#F28C1E", font=("DejaVu Sans", 15, "bold italic"))
        pending = None
        try:
            pending = winxp_pending_update()
        except Exception:
            pending = None
        if pending:
            c.create_text(cx, H // 2 + 46, text="\u6b63\u5728\u5b89\u88c5\u66f4\u65b0\uff0c\u8bf7\u52ff\u5173\u95ed\u8ba1\u7b97\u673a...",
                          fill="#FFFFFF", font=F(13))
        else:
            c.create_text(cx, H // 2 + 46, text="Windows 正在关机..." if not restart else "Windows 正在重新启动...",
                          fill="#FFFFFF", font=F(13))

        def later():
            if not self.running:
                return
            applied = False
            if pending:
                try:
                    applied, _v = winxp_apply_pending_update()
                except Exception:
                    applied = False
            if restart and applied:
                try:
                    c.destroy()
                except Exception:
                    pass
                self._power_c = None
                self.restart_self()
                return
            try:
                c.destroy()
            except Exception:
                pass
            self._power_c = None
            if restart:
                self.show_boot(None)
            else:
                self.quit_app()

        self.root.after(1800, later)

    # ---- windows 7 upgrade assistant
    WIN7_MIN_MB = 800

    def _free_mb(self):
        try:
            return int(shutil.disk_usage(winxp_data_dir()).free // (1024 * 1024))
        except Exception:
            return 99999

    def maybe_offer_win7(self):
        if self.win7 or self.opts.get("shot") or not self.persist_enabled:
            return
        if self.save.get("win7_declined"):
            return
        if self._upgrade_c is not None or self._welcome is not None or self._boot is not None:
            return
        self.show_upgrade_assistant(False)

    WIN7_STANDALONE_URL = "https://github.com/aohu20/win7/releases/latest"
    WIN7_STANDALONE_ZIPS = [
        "https://codeload.github.com/aohu20/win7/zip/refs/heads/main",
        "https://github.com/aohu20/win7/archive/refs/heads/main.zip",
        "https://ghfast.top/https://github.com/aohu20/win7/archive/refs/heads/main.zip",
    ]

    def open_win7_standalone_download(self):
        import webbrowser
        try:
            webbrowser.open(self.WIN7_STANDALONE_URL, new=2)
        except Exception:
            pass

    def show_win7_standalone_hint(self, title="Windows 7 升级助手", extra=""):
        msg = (extra + "\n\n" if extra else "") + (
            "当前为旧版内置的 Windows 7 桌面，不包含独立版应用商店。\n\n"
            "点击“直升独立版”会直接启动或自动下载 Windows 7 独立版（含应用商店、应用与 AI 模型），"
            "并把 XP 中的桌面文件、文档、图片、音乐、下载和设置迁移过去。")
        self.msgbox(title, msg, "info",
                    buttons=[("直升独立版", "go", True), ("继续使用", "ok", False)],
                    on_result=lambda v: self.start_win7_upgrade(True) if v == "go" else None)

    def show_win7_assistant_info(self):
        if self.win7:
            if self.save.get("win7_keep") is False:
                how = "全新安装（不保留数据）"
            elif self.save.get("win7_keep") is True:
                how = "升级并保留数据"
            else:
                how = "升级安装"
            info = ("当前系统：Windows 7 Ultimate（Build 7601: Service Pack 1）\n安装方式：%s\n占用空间：至少 800 MB" % how)
            self.show_win7_standalone_hint(extra=info)
        else:
            self.show_upgrade_assistant(True)

    def _destroy_upgrade_overlay(self):
        if self._upgrade_c is not None:
            try:
                self._upgrade_c.destroy()
            except Exception:
                pass
            self._upgrade_c = None

    def _upg_draw_button(self, x0, y0, x1, y1, text, hover, kind="normal"):
        c = self._upgrade_c
        if kind == "primary":
            stops = [(0.0, "#8FCBFF"), (0.22, "#4E9BF0"), (0.62, "#2470CE"), (1.0, "#1756A8")] if hover else \
                    [(0.0, "#6FB4F5"), (0.22, "#3582DE"), (0.62, "#1D5FB6"), (1.0, "#124690")]
            outline = "#CFE8FF"
            fg = "#FFFFFF"
        elif kind == "danger":
            stops = [(0.0, "#F8B4AA"), (0.25, "#E35244"), (0.7, "#BC261B"), (1.0, "#8F1810")] if hover else \
                    [(0.0, "#E6A095"), (0.25, "#C84034"), (0.7, "#A02218"), (1.0, "#7A130C")]
            outline = "#F4CFC9"
            fg = "#FFFFFF"
        else:
            stops = [(0.0, "#FFFFFF"), (0.5, "#EAF3FC"), (1.0, "#D7E7F7")] if hover else \
                    [(0.0, "#F8FBFF"), (0.5, "#E3EFFA"), (1.0, "#CCDFF2")]
            outline = "#7FA9D4"
            fg = "#103B66"
        grad_round(c, x0, y0, x1, y1, 6, stops, outline=outline, ow=2)
        c.create_text((x0 + x1) // 2, (y0 + y1) // 2, text=text, fill=fg, font=F(10, True))

    def _draw_upgrade_page(self):
        c = self._upgrade_c
        if c is None:
            return
        c.delete("all")
        W, H = self.W, self.H
        page = self._upgrade_page[0]
        bg = [(0.0, "#081B33"), (0.45, "#123E70"), (1.0, "#0A2242")]
        for y in range(H):
            c.create_line(0, y, W, y, fill=grad_color(bg, y / float(max(1, H - 1))))
        for k in range(4):
            c.create_line(0, 20 + k * 14, W, 20 + k * 14, fill="#2F6FB5", stipple="gray25")
        draw_win7_logo(c, W - 96, H - 80, 110, glow=True)
        cw = min(680, W - 60)
        ch = min(540, H - 36)
        x0 = (W - cw) // 2
        y0 = (H - ch) // 2
        grad_round(c, x0 + 8, y0 + 10, x0 + cw + 8, y0 + ch + 10, 12, [(0.0, "#04101F"), (1.0, "#04101F")], outline=None)
        grad_round(c, x0, y0, x0 + cw, y0 + ch, 12, [(0.0, "#FFFFFF"), (0.55, "#F4F9FF"), (1.0, "#E1EEFA")], outline="#7FB3E8", ow=2)
        hh = 78
        grad_round(c, x0, y0, x0 + cw, y0 + hh, 12, [(0.0, "#3F8FDB"), (0.45, "#1F60AA"), (1.0, "#113B70")], outline="#2A6FB5")
        c.create_rectangle(x0 + 1, y0 + hh - 14, x0 + cw - 1, y0 + hh - 1, fill="#113B70", outline="")
        c.create_oval(x0 + 22, y0 + 14, x0 + 72, y0 + 64, fill="#FFFFFF", outline="#CFE8FF", width=2)
        draw_win7_logo(c, x0 + 47, y0 + 39, 28)
        if page == "confirm":
            c.create_text(x0 + 86, y0 + 30, text="全新安装 Windows 7 独立版（不导入 XP 数据）", anchor="w", fill="#FFFFFF", font=(UI_FONT, 15, "bold"))
            c.create_text(x0 + 86, y0 + 54, text="请确认：使用独立版全新存储，不导入 XP 数据", anchor="w", fill="#FFD7CF", font=F(9))
        else:
            c.create_text(x0 + 86, y0 + 30, text="Windows 7 独立版 直升助手", anchor="w", fill="#FFFFFF", font=(UI_FONT, 16, "bold"))
            c.create_text(x0 + 86, y0 + 54, text="一键直升独立版 Windows 7（含应用商店），也可暂不升级继续使用 Windows XP", anchor="w", fill="#CFE6FF", font=F(9))
        free = self._free_mb()
        need = self.WIN7_MIN_MB
        bx = x0 + 34
        by = y0 + hh + 20
        hits = []
        if page == "confirm":
            c.create_text(bx, by + 8, text="即将安装全新的 Windows 7 独立版：", anchor="w", fill="#B01818", font=F(11, True))
            lines = [
                "· 不导入 XP 桌面文件、我的文档 / 图片 / 音乐",
                "· 不导入已下载的文件（C:\\下载）、回收站和存档记录",
                "· 不导入壁纸、音量、扫雷/纸牌成绩等个人设置",
                "· 原 Windows XP 存储点位不会被删除，可继续使用 XP",
            ]
            yy = by + 40
            for t in lines:
                c.create_text(bx + 4, yy, text=t, anchor="w", fill="#22364D", font=F(10))
                yy += 28
            c.create_rectangle(bx, yy + 8, x0 + cw - 34, yy + 74, fill="#FFF4F1", outline="#E0A69D")
            c.create_text(bx + 14, yy + 28, text="保留数据请返回选择“直升独立版并保留数据”。", anchor="w", fill="#7A2A20", font=F(9, True))
            c.create_text(bx + 14, yy + 52, text="Windows 7 至少需要 800 MB 可用空间；当前可用：%d MB" % free,
                          anchor="w", fill="#B01818" if free < need else "#245C2A", font=F(9))
            bw2 = (cw - 96) // 2
            r_by = y0 + ch - 74
            r_no = (x0 + 34, r_by, x0 + 34 + bw2, r_by + 44)
            r_yes = (x0 + 62 + bw2, r_by, x0 + 62 + bw2 * 2, r_by + 44)
            hits.append((r_no[0], r_no[1], r_no[2], r_no[3], "confirm_no"))
            hits.append((r_yes[0], r_yes[1], r_yes[2], r_yes[3], "confirm_yes"))
            hov = self._upgrade_hover[0]
            self._upg_draw_button(r_no[0], r_no[1], r_no[2], r_no[3], "取消，返回", hov == "confirm_no", "normal")
            self._upg_draw_button(r_yes[0], r_yes[1], r_yes[2], r_yes[3], "确定，全新安装独立版", hov == "confirm_yes", "danger")
        else:
            c.create_text(bx, by + 10, text="检测到你的电脑可以直升 Windows 7 独立版（Build 7601）。", anchor="w", fill="#0E2C50", font=F(11, True))
            if free < need:
                c.create_text(bx, by + 40, text="磁盘空间不足：Windows 7 至少需要 800 MB 可用空间，当前仅 %d MB。" % free, anchor="w", fill="#B01818", font=F(9, True))
            else:
                c.create_text(bx, by + 40, text="Windows 7 至少需要 800 MB 可用空间；当前可用：%d MB（满足要求）。" % free, anchor="w", fill="#245C2A", font=F(9))
            opts = [
                ("直升 Windows 7 独立版并保留数据（推荐）", "直接启动独立版；未安装时自动下载。保留桌面文件、文档、图片、音乐、下载文件和现有设置。", "#1B5CA8"),
                ("全新安装独立版（不导入 XP 数据）", "使用独立版全新存储，不导入 XP 文件与设置；原 XP 存储点位保留。", "#7A2A20"),
                ("暂不升级（继续使用 Windows XP）", "继续使用 Windows XP，之后可随时通过“升级到 Windows 7”图标直升独立版。", "#224D2A"),
            ]
            yy = by + 70
            for t, d, col in opts:
                c.create_text(bx + 4, yy + 8, text="· " + t, anchor="w", fill=col, font=F(10, True))
                c.create_text(bx + 18, yy + 30, text=d, anchor="w", fill="#33475E", font=F(8))
                yy += 58
            r_by = y0 + ch - 152
            full_w = cw - 68
            r_ret = (x0 + 34, r_by, x0 + 34 + full_w, r_by + 44)
            half = (full_w - 14) // 2
            r_clean = (x0 + 34, r_by + 52, x0 + 34 + half, r_by + 96)
            r_dec = (x0 + 48 + half, r_by + 52, x0 + 34 + full_w, r_by + 96)
            # shrink text rows so buttons stay inside card when ch is small
            hits += [(r_ret[0], r_ret[1], r_ret[2], r_ret[3], "retain"),
                     (r_clean[0], r_clean[1], r_clean[2], r_clean[3], "clean"),
                     (r_dec[0], r_dec[1], r_dec[2], r_dec[3], "decline")]
            hov = self._upgrade_hover[0]
            self._upg_draw_button(r_ret[0], r_ret[1], r_ret[2], r_ret[3], "直升独立版并保留数据（推荐）", hov == "retain", "primary")
            self._upg_draw_button(r_clean[0], r_clean[1], r_clean[2], r_clean[3], "全新安装独立版（不导入数据）", hov == "clean", "normal")
            self._upg_draw_button(r_dec[0], r_dec[1], r_dec[2], r_dec[3], "暂不升级，继续使用 XP", hov == "decline", "normal")
            c.create_text(x0 + cw // 2, y0 + ch - 12, text="一键直升 Windows 7 独立版 · 最低可用空间要求：800 MB", anchor="center", fill="#6A7F95", font=F(8))
        self._upgrade_hits = hits
        c.create_rectangle(0, 0, W - 1, H - 1, outline="#0A203C")

    def _upg_find(self, x, y):
        for x0, y0, x1, y1, hid in self._upgrade_hits:
            if x0 <= x <= x1 and y0 <= y <= y1:
                return hid
        return None

    def _upg_motion(self, e):
        hid = self._upg_find(e.x, e.y)
        if hid != self._upgrade_hover[0]:
            self._upgrade_hover[0] = hid
            self._draw_upgrade_page()

    def _upg_click(self, e):
        hid = self._upg_find(e.x, e.y)
        if not hid:
            return
        page = self._upgrade_page[0]
        if hid == "retain":
            self.start_win7_upgrade(True)
        elif hid == "clean":
            self._upgrade_page[0] = "confirm"
            self._upgrade_hover[0] = None
            self._draw_upgrade_page()
        elif hid == "decline":
            self.decline_win7()
        elif hid == "confirm_no":
            self._upgrade_page[0] = "main"
            self._upgrade_hover[0] = None
            self._draw_upgrade_page()
        elif hid == "confirm_yes":
            self.start_win7_upgrade(False)

    def show_upgrade_assistant(self, force=False):
        if self.win7:
            self.show_win7_assistant_info()
            return
        self._destroy_upgrade_overlay()
        self.close_all_menus()
        self.hide_popup()
        if getattr(self.start, "visible", False):
            self.start.hide()
        c = tk.Canvas(self.root, width=self.W, height=self.H, highlightthickness=0, bd=0, bg="#0B2444")
        c.place(x=0, y=0, width=self.W, height=self.H)
        c._is_upgrade = True
        top_widget(c)
        self._upgrade_c = c
        self._upgrade_page = ["main"]
        self._upgrade_hits = []
        self._upgrade_hover = [None]
        c.bind("<Motion>", self._upg_motion)
        c.bind("<Button-1>", self._upg_click)
        self._draw_upgrade_page()

    def decline_win7(self):
        self._destroy_upgrade_overlay()
        self.save["win7_declined"] = True
        first = not self.save.get("xp_small")
        self.save["xp_small"] = "2026-12"
        self.persist(force=True)
        self.desktop.reload_icons()
        if first:
            self.msgbox("Windows XP 小更新",
                        "你选择了暂不升级，继续使用 Windows XP。\n\n已自动安装 Windows XP 小更新（2026-12）：\n"
                        "· 新增壁纸「晨曦（XP 小更新）」，可在 显示属性 中选用\n"
                        "· 系统属性新增 XP 小更新状态显示\n"
                        "· 桌面与开始菜单保留“升级到 Windows 7”入口，可随时升级\n\n"
                        "升级 Windows 7 独立版至少需要 800 MB 可用空间，升级时可选保留或不导入数据。",
                        "info")
        else:
            self.msgbox("Windows XP 小更新",
                        "已暂不升级，继续使用 Windows XP。\nXP 小更新（2026-12）已是最新。\n"
                        "可随时通过桌面“升级到 Windows 7”图标重新打开升级助手。", "info")

    def _find_win7_standalone(self):
        if os.path.isfile(os.path.join(winxp_data_dir(), "win7_standalone.txt")):
            try:
                with open(os.path.join(winxp_data_dir(), "win7_standalone.txt"), "r", encoding="utf-8") as fh:
                    p = fh.read().strip()
                if p and os.path.isfile(p):
                    return p
            except Exception:
                pass
        env = (os.environ.get("WIN7_STANDALONE") or "").strip()
        app_dir = os.path.dirname(os.path.abspath(__file__))
        data = winxp_data_dir()
        parent = os.path.dirname(data) or data
        cands = []
        if env:
            cands.append(env if env.lower().endswith(".py") else os.path.join(env, "win7.py"))
        cands += [
            os.path.join(app_dir, "Win7", "win7.py"),
            os.path.join(app_dir, "Win7独立版", "win7.py"),
            os.path.join(parent, "Win7", "win7.py"),
            os.path.join(parent, "Win7独立版", "win7.py"),
            os.path.join(os.getcwd(), "Win7", "win7.py"),
            os.path.join(os.getcwd(), "win7.py"),
        ]
        for p in cands:
            try:
                ap = os.path.abspath(p)
                if ap.lower().endswith("win7.py") and os.path.isfile(ap):
                    return ap
            except Exception:
                pass
        return ""

    def _spawn_win7_standalone(self, win7_py, retain):
        win7_py = os.path.abspath(win7_py)
        base = os.path.dirname(win7_py)
        store = os.path.join(base, "Win7存储点位")
        try:
            os.makedirs(store, exist_ok=True)
            with open(os.path.join(winxp_data_dir(), "win7_standalone.txt"), "w", encoding="utf-8") as fh:
                fh.write(win7_py)
        except Exception:
            pass
        save = os.path.join(store, "win7_save.json")
        try:
            with open(win7_py, "r", encoding="utf-8", errors="ignore") as fh:
                src_head = fh.read()
        except Exception:
            src_head = ""
        if "--from-xp" not in src_head:
            self._win7_install_c = None
            self.msgbox("Windows 7 独立版版本过旧",
                        "检测到的 Windows 7 独立版不支持“从 Windows XP 直升”参数（--from-xp）。\n"
                        "请更新到 V2.32 或更高版本后重试；也可以点击“确定”后手动下载最新独立版：\n"
                        + self.WIN7_STANDALONE_URL, "error")
            self.show_upgrade_assistant(True)
            return False
        args = [sys.executable, win7_py, "--from-xp", winxp_data_dir(), "--xp-save", save_path(), "--xp-mode", ("retain" if retain else "clean"), "--save", save, "--no-splash"]
        kw = {"cwd": base}
        try:
            if os.name == "nt":
                kw["creationflags"] = 0x00000008
            subprocess.Popen(args, **kw)
        except Exception as exc:
            self._win7_install_c = None
            self.msgbox("启动 Windows 7 独立版失败", "无法启动 Windows 7 独立版：\n%s\n\nWindows XP 未做改动，可稍后重试。" % (str(exc) or exc.__class__.__name__), "error")
            self.show_upgrade_assistant(True)
            return False
        try:
            self.persist(force=True)
        except Exception:
            pass
        self.root.after(300, self.quit_app)
        return True

    def _install_win7_standalone(self, retain):
        data = winxp_data_dir()
        parent = os.path.dirname(data) or data
        if not os.access(parent, os.W_OK):
            parent = data
        dest = os.path.join(parent, "Win7独立版")
        try:
            os.makedirs(dest, exist_ok=True)
        except Exception:
            dest = os.path.join(data, "Win7独立版")
            try:
                os.makedirs(dest, exist_ok=True)
            except Exception:
                pass
        self.close_all_menus()
        self.hide_popup()
        if getattr(self.start, "visible", False):
            self.start.hide()
        if self._win7_install_c is not None:
            return
        W, H = self.W, self.H
        c = tk.Canvas(self.root, width=W, height=H, highlightthickness=0, bd=0, bg="#0B1E38")
        c.place(x=0, y=0, width=W, height=H)
        c._is_win7_install = True
        top_widget(c)
        self._win7_install_c = c
        q = queue.Queue()
        st = {"got": 0, "total": 0, "status": "正在连接 Windows 7 独立版下载源…", "error": ""}
        zip_path = os.path.join(parent, "Win7独立版-main.zip.part")
        final_zip = os.path.join(parent, "Win7独立版-main.zip")

        def draw():
            if self._win7_install_c is not c:
                return
            c.delete("all")
            bg = [(0.0, "#061426"), (0.5, "#0F3560"), (1.0, "#071A33")]
            for y in range(H):
                c.create_line(0, y, W, y, fill=grad_color(bg, y / float(max(1, H - 1))))
            draw_win7_logo(c, W // 2, int(H * 0.32), 76, glow=True)
            c.create_text(W // 2, int(H * 0.47), text="正在直升 Windows 7 独立版", fill="#FFFFFF", font=("DejaVu Sans", 20))
            mode = "保留数据（迁移 XP 桌面、文档、图片、音乐、下载和设置）" if retain else "全新安装（不导入 XP 数据）"
            c.create_text(W // 2, int(H * 0.47) + 30, text=mode, fill="#A9CBEA", font=F(9))
            c.create_text(W // 2, int(H * 0.56), text=st["status"], fill="#E6F2FF", font=F(10))
            bw = int(min(540, W * 0.55))
            bx = W // 2 - bw // 2
            by = int(H * 0.62)
            grad_round(c, bx, by, bx + bw, by + 22, 8, [(0.0, "#0B2038"), (1.0, "#163C64")], outline="#5C9AD6")
            if st["status"].startswith("正在解压"):
                frac = 0.96
            elif st["total"] > 0:
                frac = min(0.95, max(0.02, st["got"] / float(st["total"])))
            elif st["got"] > 0:
                frac = min(0.8, 0.08 + st["got"] / float(90 * 1024 * 1024))
            else:
                frac = 0.02
            fw = max(8, int((bw - 6) * frac))
            grad_round(c, bx + 3, by + 3, bx + 3 + fw, by + 19, 6, [(0.0, "#7FC4FF"), (0.5, "#2F86DC"), (1.0, "#1A5FB0")], outline=None)
            if st["total"] > 0:
                pct = "%.0f%%  %.1f / %.1f MB" % (frac * 100.0, st["got"] / 1048576.0, st["total"] / 1048576.0)
            else:
                pct = "%.1f MB" % (st["got"] / 1048576.0)
            c.create_text(W // 2, by + 40, text=pct, fill="#FFFFFF", font=F(10, True))
            c.create_text(W // 2, H - 54, text="首次直升会自动下载完整独立版（约 116 MB），下载源为 GitHub aohu20/win7", fill="#8FA9C4", font=F(8))
            c.create_text(W // 2, H - 34, text="下载完成后自动迁移数据并启动独立版，Windows XP 数据不会被删除", fill="#5C7A99", font=F(8))

        def extract_zip():
            import zipfile
            z = zipfile.ZipFile(final_zip)
            want = ("win7.py", "README.md", "使用说明.txt")
            n = 0
            for info in z.infolist():
                name = info.filename
                if "/" not in name:
                    continue
                rel = name.split("/", 1)[1]
                if not rel:
                    continue
                keep = rel in want or rel == "assets" or rel.startswith("assets/") or rel in ("broadcast.txt",)
                if not keep:
                    continue
                tgt = os.path.normpath(os.path.join(dest, rel))
                if not (tgt == dest or tgt.startswith(dest + os.sep)):
                    continue
                if info.is_dir() or name.endswith("/"):
                    os.makedirs(tgt, exist_ok=True)
                    continue
                os.makedirs(os.path.dirname(tgt), exist_ok=True)
                with z.open(info) as srcf, open(tgt, "wb") as outf:
                    shutil.copyfileobj(srcf, outf)
                n += 1
            z.close()
            return n

        def worker():
            ok = False
            last = "未知错误"
            for i, u in enumerate(winxp_probe_fast_urls(self.WIN7_STANDALONE_ZIPS, 4.0)):
                try:
                    req = urllib.request.Request(u, headers={"User-Agent": IE_UA, "Accept": "*/*"})
                    with urllib.request.urlopen(req, timeout=30) as r, open(zip_path, "wb") as f:
                        total = int(r.headers.get("Content-Length") or 0)
                        q.put(("meta", total, "正在下载 Windows 7 独立版（源 %d/%d）…" % (i + 1, len(self.WIN7_STANDALONE_ZIPS))))
                        while True:
                            b = r.read(1024 * 1024)
                            if not b:
                                break
                            f.write(b)
                            q.put(("p", len(b), None))
                    if os.path.getsize(zip_path) < 1024 * 1024:
                        raise RuntimeError("下载文件不完整")
                    os.replace(zip_path, final_zip)
                    ok = True
                    break
                except Exception as exc:
                    last = str(exc) or exc.__class__.__name__
                    try:
                        if os.path.isfile(zip_path):
                            os.remove(zip_path)
                    except Exception:
                        pass
            if not ok:
                q.put(("err", "下载 Windows 7 独立版失败：\n%s\n\n请检查网络后重试，或手动下载完整版：\n%s" % (last, self.WIN7_STANDALONE_URL)))
                return
            try:
                q.put(("meta", 0, "正在解压 Windows 7 独立版…"))
                extract_zip()
                wp = os.path.join(dest, "win7.py")
                if not os.path.isfile(wp):
                    raise RuntimeError("解压后未找到 win7.py")
                q.put(("done", wp))
            except Exception as exc:
                q.put(("err", "解压 Windows 7 独立版失败：\n%s" % (str(exc) or exc.__class__.__name__)))

        threading.Thread(target=worker, daemon=True).start()

        def poll():
            if self._win7_install_c is not c:
                return
            try:
                while True:
                    item = q.get_nowait()
                    kind = item[0]
                    if kind == "meta":
                        st["total"] = int(item[1] or 0)
                        st["got"] = 0
                        st["status"] = item[2]
                    elif kind == "p":
                        st["got"] += int(item[1])
                    elif kind == "err":
                        try:
                            c.destroy()
                        except Exception:
                            pass
                        self._win7_install_c = None
                        self.msgbox("Windows 7 独立版 直升失败", item[1], "error")
                        self.show_upgrade_assistant(True)
                        return
                    elif kind == "done":
                        try:
                            c.destroy()
                        except Exception:
                            pass
                        self._win7_install_c = None
                        try:
                            if os.path.isfile(final_zip):
                                os.remove(final_zip)
                        except Exception:
                            pass
                        self._spawn_win7_standalone(item[1], retain)
                        return
            except queue.Empty:
                pass
            draw()
            self.root.after(120, poll)

        draw()
        self.root.after(120, poll)

    def start_win7_upgrade(self, retain=True):
        free = self._free_mb()
        if free < self.WIN7_MIN_MB:
            self.msgbox("磁盘空间不足",
                        "安装 Windows 7 独立版至少需要 800 MB 可用空间。\n当前存储位置可用空间：%d MB。\n"
                        "请清理磁盘空间后再试，你的 XP 数据未被改动。" % free, "error")
            return
        self._destroy_upgrade_overlay()
        found = self._find_win7_standalone()
        if found:
            self._spawn_win7_standalone(found, bool(retain))
        else:
            self._install_win7_standalone(bool(retain))

    def _begin_win7_install(self, retain):
        self.close_all_menus()
        self.hide_popup()
        if getattr(self.start, "visible", False):
            self.start.hide()
        if self._win7_install_c is not None:
            return
        try:
            self.mgr.close_all()
        except Exception:
            pass
        if not retain:
            try:
                sp = save_path()
                if os.path.isfile(sp):
                    os.remove(sp)
            except Exception:
                pass
            try:
                sim = os.path.join(winxp_data_dir(), "XP_Sim")
                if os.path.isdir(sim):
                    shutil.rmtree(sim, ignore_errors=True)
            except Exception:
                pass
            self.recycle_bin = []
            self.dl_files = []
            self.ms_best = {}
            self.sol_wins = 0
            self.volume = 62
            self.wheels_prompted = False
            try:
                self._init_fs()
            except Exception:
                pass
        self.win7 = True
        self.save["os_version"] = "win7"
        self.save["win7_keep"] = bool(retain)
        self.save["win7_size_mb"] = self.WIN7_MIN_MB
        self.save["win7_declined"] = False
        W, H = self.W, self.H
        c = tk.Canvas(self.root, width=W, height=H, highlightthickness=0, bd=0, bg="#0B1E38")
        c.place(x=0, y=0, width=W, height=H)
        c._is_win7_install = True
        top_widget(c)
        self._win7_install_c = c
        t0 = [time.time()]
        dur = 2.2
        phases = [
            (0.00, "正在收集信息"),
            (0.08, "正在复制 Windows 文件（至少 800 MB）"),
            (0.38, "正在展开 Windows 文件"),
            (0.64, "正在安装功能"),
            (0.84, "正在配置更新"),
            (0.96, "正在完成安装"),
        ]

        def tick():
            if self._win7_install_c is not c:
                return
            el = time.time() - t0[0]
            frac = min(1.0, el / dur)
            c.delete("all")
            bg = [(0.0, "#061426"), (0.5, "#0F3560"), (1.0, "#071A33")]
            for y in range(H):
                c.create_line(0, y, W, y, fill=grad_color(bg, y / float(max(1, H - 1))))
            draw_win7_logo(c, W // 2, int(H * 0.32), 76, glow=True)
            c.create_text(W // 2, int(H * 0.47), text="正在安装 Windows 7", fill="#FFFFFF", font=("DejaVu Sans", 20))
            mode = "升级（保留数据）" if retain else "全新安装（不保留数据）"
            c.create_text(W // 2, int(H * 0.47) + 30, text=mode, fill="#A9CBEA", font=F(9))
            ph = phases[0][1]
            for th, name in phases:
                if frac >= th:
                    ph = name
            c.create_text(W // 2, int(H * 0.56), text=ph, fill="#E6F2FF", font=F(10))
            bw = int(min(540, W * 0.55))
            bx = W // 2 - bw // 2
            by = int(H * 0.62)
            grad_round(c, bx, by, bx + bw, by + 22, 8, [(0.0, "#0B2038"), (1.0, "#163C64")], outline="#5C9AD6")
            fw = max(8, int((bw - 6) * frac))
            grad_round(c, bx + 3, by + 3, bx + 3 + fw, by + 19, 6, [(0.0, "#7FC4FF"), (0.5, "#2F86DC"), (1.0, "#1A5FB0")], outline=None)
            c.create_text(W // 2, by + 40, text="%d%%" % int(frac * 100), fill="#FFFFFF", font=F(10, True))
            c.create_text(W // 2, H - 54, text="请不要关闭计算机，安装期间数据正在写入 WinXP存储点位", fill="#8FA9C4", font=F(8))
            c.create_text(W // 2, H - 34, text="Windows 7 最低空间要求 800 MB", fill="#5C7A99", font=F(8))
            if frac >= 1.0:
                try:
                    c.destroy()
                except Exception:
                    pass
                self._win7_install_c = None
                self._apply_win7_ui()
                self.show_boot(then=lambda: self._win7_install_done(retain), dur=2100, style="win7")
                return
            self.root.after(60, tick)

        tick()

    def _apply_win7_ui(self):
        global WIN7_ICON_MODE
        self.win7 = True
        WIN7_ICON_MODE[0] = True
        try:
            self.root.title("Windows 7")
        except Exception:
            pass
        try:
            old_tb = getattr(self, "taskbar", None)
            if old_tb is not None and getattr(old_tb, "_tick_id", None):
                self.root.after_cancel(old_tb._tick_id)
                old_tb._tick_id = None
            old_tb.c.destroy()
        except Exception:
            pass
        self.taskbar = Taskbar(self)
        try:
            if getattr(self.start, "visible", False):
                self.start.hide()
            elif getattr(self.start, "c", None) is not None:
                try:
                    self.start.c.destroy()
                except Exception:
                    pass
        except Exception:
            pass
        self.start = Win7StartMenu(self)
        self.desktop.wallpaper = "win7"
        self.desktop.selected = None
        self.desktop.draw_wallpaper()
        self.desktop.reload_icons()
        for w in list(self.mgr.wins):
            try:
                w._draw_frame()
            except Exception:
                pass
        try:
            self.raise_chrome()
        except Exception:
            pass
        self.persist(force=True)

    def _win7_install_done(self, retain):
        if retain:
            msg = ("Windows 7 安装完成！\n\n已保留原有数据：桌面文件、我的文档、图片、音乐、下载文件和设置均已保留。\n"
                   "系统最低占用空间：800 MB（已满足）。\n壁纸已切换为 Windows 7，可在显示属性中更换。")
        else:
            msg = ("Windows 7 安装完成！\n\n已按你的选择执行全新安装：原桌面文件、文档、图片、音乐、下载、回收站、存档和设置已清空，无法恢复。\n"
                   "系统最低占用空间：800 MB（已满足）。")
        self.show_win7_standalone_hint(title="Windows 7 安装完成", extra=msg)

    # ---- boot splash
    def show_boot(self, then=None, dur=2400, style=None, loading=False):
        W, H = self.W, self.H
        style = style or ("win7" if self.win7 else "xp")
        c = tk.Canvas(self.root, width=W, height=H, highlightthickness=0, bd=0, bg="#000000")
        c.place(x=0, y=0, width=W, height=H)
        top_widget(c)
        if loading:
            dur = None
        self._boot = dict(c=c, t0=time.time(), dur=dur, then=then, style=style, loading=bool(loading))
        cx, cy = W // 2, H // 2
        if style == "win7":
            c.create_text(cx, int(H * 0.36), text="正在启动 Windows", fill="#FFFFFF", font=("DejaVu Sans", 22))
            ly = int(H * 0.36) + 66
            glows = []
            for rr, stip in ((70, "gray12"), (88, "gray25"), (106, "gray12")):
                glows.append(c.create_oval(cx - rr, ly - rr * 0.7, cx + rr, ly + rr * 0.7, fill="#1A5FA8", outline="", stipple=stip))
            draw_win7_logo(c, cx, ly, 56)
            if loading:
                py = H - 98
                c.create_rectangle(cx - 150, py, cx + 150, py + 4, fill="#1A2B3D", outline="")
                fill_id = c.create_rectangle(cx - 150, py, cx - 150, py + 4, fill="#4CA3FF", outline="")
                status_id = c.create_text(cx, py - 16, text="正在启动...", fill="#9FC4E8", font=F(9))
                self._boot["prog_fill"] = fill_id
                self._boot["prog_text"] = status_id
                self._boot["prog_x"] = (cx - 150, cx + 150)
                self._boot["prog_y"] = (py, py + 4)
            c.create_text(cx, H - 62, text="版权所有 © 2010 Microsoft Corporation", fill="#8FA6BF", font=F(9))
            c.create_text(cx, H - 40, text="Windows 7 Ultimate · Python · tkinter 复刻版", fill="#59728C", font=F(8))

            def tick7():
                if self._boot is None or self._boot.get("c") is not c:
                    return
                el = time.time() - self._boot["t0"]
                phase = int(el * 3) % 3
                for i, gid in enumerate(glows):
                    try:
                        c.itemconfigure(gid, stipple="gray25" if i == phase else "gray12")
                    except Exception:
                        pass
                if self._boot["dur"] is not None and el * 1000 >= self._boot["dur"]:
                    then_fn = self._boot.get("then")
                    self.cancel_boot()
                    try:
                        self.bring_self_to_front()
                    except Exception:
                        pass
                    if then_fn:
                        then_fn()
                    return
                self.root.after(50, tick7)

            tick7()
            return c
        lw = int(min(620, max(320, W * 0.58)))
        lh = int(round(lw * 349.0 / 571.0))
        lg = asset_photo(c, "img/boot_logo.jpg", lw, lh)
        if lg is not None:
            c.create_image(cx, cy - 24, image=lg)
        else:
            draw_flag(c, cx - 132, cy - 112, 54)
            c.create_text(cx - 64, cy - 98, text="Microsoft®", anchor="w", fill="#DADADA", font=("DejaVu Sans", 11))
            c.create_text(cx - 66, cy - 70, text="Windows", anchor="w", fill="#FFFFFF", font=("DejaVu Sans", 32, "bold italic"))
            c.create_text(cx - 62, cy - 32, text="xp", anchor="w", fill="#F28C1E", font=("DejaVu Sans", 15, "bold italic"))
            c.create_text(cx - 124, cy + 2, text="Professional", anchor="w", fill="#C8C8C8", font=("DejaVu Sans", 11))
        bw, bh = 150, 12
        bx, by = cx - bw // 2, H - 100
        c.create_rectangle(bx, by, bx + bw, by + bh, outline="#8A8A8A", fill="#0A0A0A")
        blocks = [c.create_rectangle(bx + 2, by + 2, bx + 13, by + bh - 2, fill="#2E70D8", outline="") for _ in range(3)]
        if loading:
            py = H - 116
            c.create_rectangle(cx - 150, py, cx + 150, py + 4, fill="#1E1E1E", outline="")
            fill_id = c.create_rectangle(cx - 150, py, cx - 150, py + 4, fill="#3F87D8", outline="")
            status_id = c.create_text(cx, py - 15, text="正在启动...", fill="#C8D8EA", font=F(9))
            self._boot["prog_fill"] = fill_id
            self._boot["prog_text"] = status_id
            self._boot["prog_x"] = (cx - 150, cx + 150)
            self._boot["prog_y"] = (py, py + 4)
        c.create_text(cx, H - 64, text="版权所有 © Microsoft Corporation", fill="#9A9A9A", font=F(9))
        c.create_text(cx, H - 42, text="Python · tkinter 复刻版", fill="#6E6E6E", font=F(8))

        def tick():
            if self._boot is None or self._boot.get("c") is not c:
                return
            el = time.time() - self._boot["t0"]
            pos = (el * 0.14) % 1.0
            for i, bid in enumerate(blocks):
                x0 = bx + 2 + ((pos + i * 0.13) % 1.0) * (bw - 18)
                c.coords(bid, x0, by + 2, x0 + 11, by + bh - 2)
            if self._boot["dur"] is not None and el * 1000 >= self._boot["dur"]:
                then_fn = self._boot.get("then")
                self.cancel_boot()
                try:
                    self.bring_self_to_front()
                except Exception:
                    pass
                if then_fn:
                    then_fn()
                return
            self.root.after(40, tick)

        tick()
        return c

    def boot_progress(self, text=None, frac=None):
        if self._boot is None:
            return
        try:
            c = self._boot["c"]
            if text is not None and self._boot.get("prog_text") is not None:
                c.itemconfigure(self._boot["prog_text"], text=text)
            if frac is not None and self._boot.get("prog_fill") is not None:
                x0, x1 = self._boot["prog_x"]
                y0, y1 = self._boot["prog_y"]
                frac = max(0.0, min(1.0, float(frac)))
                c.coords(self._boot["prog_fill"], x0, y0, x0 + (x1 - x0) * frac, y1)
            top_widget(c)
        except Exception:
            pass

    def cancel_boot(self):
        if self._boot is not None:
            try:
                self._boot["c"].destroy()
            except Exception:
                pass
            self._boot = None

    def quit_app(self):
        try:
            self.persist(force=True)
            if self._autosave_id:
                self.root.after_cancel(self._autosave_id)
        except Exception:
            pass
        self.running = False
        try:
            if getattr(self.taskbar, "_tick_id", None):
                self.root.after_cancel(self.taskbar._tick_id)
        except Exception:
            pass
        try:
            self.root.destroy()
        except Exception:
            pass


# ---------------------------------------------------------------- scripted screenshots
def grab_screen(path):
    try:
        r = subprocess.run(["import", "-window", "root", path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if r.returncode == 0 and os.path.exists(path):
            return True
    except Exception:
        pass
    try:
        from PIL import ImageGrab
        img = ImageGrab.grab()
        img.save(path)
        return True
    except Exception:
        pass
    return False


def _walk(w):
    out = [w]
    try:
        for ch in w.winfo_children():
            out.extend(_walk(ch))
    except Exception:
        pass
    return out


def find_button(win, text):
    for w in _walk(win.content):
        if isinstance(w, XPButton) and w.text == text and not w.disabled:
            return w
    return None


def find_canvas(widget, bg=None, reqw=None, reqh=None):
    for w in _walk(widget):
        if isinstance(w, tk.Canvas) and not isinstance(w, ToolBtn):
            if bg is not None and str(w["bg"]).lower() != bg.lower():
                continue
            if reqw is not None and w.winfo_reqwidth() != reqw:
                continue
            if reqh is not None and w.winfo_reqheight() != reqh:
                continue
            return w
    return None


def run_shots(app, outdir):
    os.makedirs(outdir, exist_ok=True)
    root = app.root

    def pump(ms=140):
        end = time.time() + ms / 1000.0
        while time.time() < end:
            root.update()
            time.sleep(0.012)

    def snap(name):
        pump(180)
        p = os.path.join(outdir, name + ".png")
        ok = grab_screen(p)
        print("[shot] %s %s" % (name, "ok" if ok else "FAILED"))

    try:
        # 01 boot splash
        app.show_boot(None, dur=60000)
        pump(350)
        snap("01_boot")
        app.cancel_boot()
        pump(250)
        snap("02_desktop")

        # 03 start menu + all programs submenu
        app.toggle_start()
        pump(160)
        ap_item = None
        for x0, y0, x1, y1, it in app.start.hits:
            if it.get("kind") == "allprog":
                ap_item = it
        if ap_item is not None:
            app.start._open_sub(ap_item)
        pump(220)
        snap("03_startmenu")
        app.start.hide()
        app.close_all_menus()
        pump(100)

        # 04 notepad
        w = app.open_app("notepad", text="欢迎使用 Windows XP（Python 复刻版）\n\n这是一个用纯 tkinter、纯标准库实现的桌面环境。\n· 双击桌面图标打开程序\n· 右键桌面可以新建文本文档、更换壁纸\n· 开始菜单 → 关闭计算机 可以关机 / 重启\n\n快捷键：Ctrl+Esc 开始菜单，Ctrl+S 保存，F5 插入时间。\n")
        pump(160)
        snap("04_notepad")
        w.close()
        pump(80)

        # 05 calculator
        w = app.open_app("calc")
        pump(140)
        for lab in ("1", "2", "*", "3", "4", "="):
            b = find_button(w, lab)
            if b is not None:
                b.command()
            pump(30)
        snap("05_calc")
        w.close()
        pump(80)

        # 06 minesweeper
        w = app.open_app("minesweeper")
        pump(160)
        board = find_canvas(w.content, bg="#C0c0c0")
        if board is not None:
            for (cx, cy) in [(98, 140), (98, 120), (118, 140), (78, 140), (98, 160), (118, 120)]:
                board.event_generate("<Button-1>", x=cx, y=cy)
                pump(60)
            for (cx, cy) in [(28, 58), (60, 60)]:
                board.event_generate("<Button-3>", x=cx, y=cy)
                pump(40)
        pump(1150)
        snap("06_minesweeper")
        w.close()
        pump(80)

        # 07 paint
        w = app.open_app("paint")
        pump(180)
        cv = find_canvas(w.content, bg="#ffffff", reqw=620)
        pal = find_canvas(w.content, reqh=46)

        def stroke(pts):
            if cv is None:
                return
            cv.event_generate("<Button-1>", x=pts[0][0], y=pts[0][1])
            for px, py in pts[1:]:
                cv.event_generate("<B1-Motion>", x=px, y=py)
                pump(8)
            cv.event_generate("<ButtonRelease-1>", x=pts[-1][0], y=pts[-1][1])
            pump(30)

        if pal is not None:
            pal.event_generate("<Button-1>", x=8 + 2 * 18 + 8, y=5 + 18 + 8)
        stroke([(60 + i * 14, 210 + int(40 * math.sin(i * 0.45))) for i in range(24)])
        for c in _walk(w.content):
            if isinstance(c, ToolBtn) and c.tool == "brush":
                c.cb("brush")
        b3 = find_button(w, "3")
        if b3 is not None:
            b3.command()
        if pal is not None:
            pal.event_generate("<Button-1>", x=8 + 6 * 18 + 8, y=5 + 8)
        stroke([(80 + i * 12, 130 + int(18 * math.cos(i * 0.5))) for i in range(16)])
        for c in _walk(w.content):
            if isinstance(c, ToolBtn) and c.tool == "ellipse":
                c.cb("ellipse")
        if pal is not None:
            pal.event_generate("<Button-1>", x=8 + 3 * 18 + 8, y=5 + 8)
        stroke([(360, 60), (400, 90), (440, 120), (470, 150)])
        pump(200)
        snap("07_paint")
        w.close()
        pump(80)

        # 08 my computer
        w = app.open_app("mycomputer")
        pump(220)
        snap("08_mycomputer")
        w.close()
        pump(80)

        # 09 internet explorer
        w = app.open_app("ie")
        pump(220)
        snap("09_ie")
        w.close()
        pump(80)

        # 10 command prompt
        w = app.open_app("cmd")
        pump(160)
        t = None
        for c in _walk(w.content):
            if isinstance(c, tk.Text):
                t = c
                break
        if t is not None:
            for cmdline in ("ver", "dir", "ipconfig"):
                t.insert("end", cmdline)
                t.event_generate("<Return>")
                pump(60)
        snap("10_cmd")
        w.close()
        pump(80)

        # 11 media player
        w = app.open_app("wmp")
        pump(160)
        if hasattr(w, "wmp_toggle"):
            w.wmp_toggle()
        pump(900)
        snap("11_wmp")
        w.close()
        pump(80)

        # 12 system properties
        w = app.open_app("sysprops")
        pump(220)
        snap("12_sysprops")
        w.close()
        pump(80)

        # 13 solitaire
        w = app.open_app("solitaire")
        pump(220)
        snap("13_solitaire")
        w.close()
        pump(80)

        # 14 display properties
        w = app.open_app("display")
        pump(220)
        snap("14_display")
        w.close()
        pump(80)

        # 15 shutdown dialog
        app.show_shutdown_dialog()
        pump(260)
        snap("15_shutdown")
        app.cancel_shutdown()
        pump(100)

        # 16 file dialog
        app.open_app("notepad")
        pump(120)
        file_dialog(app, "打开", init_dir=app.doc_dir(), on_ok=lambda p: None, mode="open")
        pump(260)
        snap("16_filedialog")
        app.close_all_menus()
        for x in list(app.mgr.wins):
            if x.alive:
                x.close()
        pump(100)

        # 17 multi windows
        app.open_app("mycomputer")
        pump(120)
        app.open_app("minesweeper")
        pump(80)
        app.open_app("calc")
        pump(80)
        app.open_app("notepad", text="多窗口演示：\n记事本、计算器、扫雷、我的电脑同时运行。\n")
        pump(320)
        snap("17_multi")
        print("[shot] done")
    except Exception:
        import traceback
        traceback.print_exc()
    try:
        app.quit_app()
    except Exception:
        pass


def main():
    import argparse
    global FORCE_DRAWN
    ap = argparse.ArgumentParser(description="Windows XP Desktop Simulator (pure tkinter, standard library only)")
    ap.add_argument("--fullscreen", action="store_true", help="run fullscreen (default)")
    ap.add_argument("--windowed", action="store_true", help="run in a normal window instead of fullscreen")
    ap.add_argument("--size", default="1024x768", help="window size, e.g. 1024x768 or 1280x800")
    ap.add_argument("--classic", action="store_true", help="original hand-drawn art style instead of the real XP artwork")
    ap.add_argument("--no-splash", action="store_true", help="skip the boot splash screen")
    ap.add_argument("--shot", default="", metavar="DIR", help="run scripted demos, save screenshots into DIR and exit")
    ap.add_argument("--save", default="", metavar="FILE", help="save data file (default: winxp_save.json next to winxp.py)")
    ap.add_argument("--qtweb", default="", metavar="URL", help="open URL in the PyQt6 QtWebEngine kernel window (used by the IE app)")
    ap.add_argument("--wxie", default="", metavar="URL", help="open URL in the Edge WebView2 kernel window (used by the IE app)")
    ap.add_argument("--embed", type=int, default=0, help="(internal) parent window handle to embed the browser view into")
    ap.add_argument("--embed-cmd", default="", help="(internal) command file for the embedded view")
    ap.add_argument("--embed-state", default="", help="(internal) state file written by the embedded view")
    ap.add_argument("--upd", action="store_true", help="check for cloud updates right after startup")
    ap.add_argument("--no-upd", action="store_true", help="skip the automatic cloud update check at startup")
    args = ap.parse_args()
    if args.wxie:
        sys.exit(run_wxie(args.wxie, args.embed, args.embed_cmd, args.embed_state))
    if args.qtweb:
        sys.exit(run_qtweb(args.qtweb, args.embed, args.embed_cmd, args.embed_state))
    if args.save:
        os.environ["WINXP_SAVE"] = args.save
    if args.classic:
        FORCE_DRAWN = True
    if not args.shot:
        try:
            if winxp_pending_update():
                ok_p, _v = winxp_apply_pending_update()
                if ok_p:
                    os.execv(sys.executable, [sys.executable, os.path.abspath(__file__)] + sys.argv[1:])
        except Exception:
            pass
    root = tk.Tk()
    if not args.shot and not (os.environ.get("WINXP_SAVE") or "").strip():
        if not winxp_load_config():
            winxp_pick_data_dir(root)
    else:
        winxp_load_config()
    app = XPApp(root, vars(args))
    if not args.shot:
        root.after(150, app.bring_self_to_front)
    if args.upd:
        root.after(500, lambda: app.check_update(False))
    if args.shot:
        root.after(250, lambda: run_shots(app, args.shot))
    elif args.no_splash:
        root.after(500, app.maybe_offer_win7)
    root.mainloop()


if __name__ == "__main__":
    main()