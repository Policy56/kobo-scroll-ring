#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
kobo_simulator.py - Teste la bague sur le PC comme si c'était la Kobo.
(Kobo simulator: test your ring and its config on a Windows PC.)

Une fausse page de liseuse s'ouvre. Chaque geste ou bouton de la bague est
traité comme le fera le plugin sur la Kobo : mêmes événements Linux, même
détection du sens, même fichier de config (choisi par le nom ou l'adresse
de la bague). La page tourne en conséquence.

    python kobo_simulator.py                      configs de examples/
    python kobo_simulator.py --btpt E:\.btpt      le dossier .btpt de la Kobo
    python kobo_simulator.py --btpt ..\sortie\.btpt   config de ring_sniffer.py

Échap : quitter. Le fichier de config est relu automatiquement s'il change.
La bague doit être appairée en Bluetooth avec le PC (Windows uniquement).
"""

import argparse
import ctypes
import ctypes.wintypes as wt
import os
import random
import sys
import time
import tkinter as tk
import traceback
from collections import deque

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ring_sniffer as rs  # noqa: E402

# Affichage net sur les écrans à mise à l'échelle (125 %, 150 %...)
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
# Par défaut : les configs d'exemple du dépôt (examples/J06, examples/T01...)
DEFAULT_BTPT = os.path.normpath(os.path.join(HERE, "..", "examples"))

# Détection du glissement : même code que le plugin (src/btpt.cc), porté en
# Python dans swipe_tracker.py et testé sur les mêmes gestes.
from swipe_tracker import CONTACT_BITS, DIRECTIONS, SYN_REPORT, SwipeTracker  # noqa: E402,F401


# --------------------------------------------------------------------------
# Fichier de config .btpt (même format et même recherche que le plugin)
# --------------------------------------------------------------------------
CODES = {"EV_SYN": 0, "EV_KEY": 1, "EV_REL": 2, "EV_ABS": 3, "EV_MSC": 4,
         "BTN_MOUSE": 0x110, "BTN_GAMEPAD": 0x130, "BTN_A": 0x130, "BTN_B": 0x131,
         "BTN_X": 0x133, "BTN_Y": 0x134, "ABS_MT_POSITION_X": 0x35,
         "ABS_MT_POSITION_Y": 0x36}
CODES.update(rs.KEY)
CODES.update(rs.REL)
CODES.update(rs.ABS)
SUFFIXES = (" Consumer Control", " System Control", " Wireless Radio Control",
            " Keyboard", " Keypad", " Mouse", " Touchscreen", " Touchpad",
            " Stylus", " Pen", " Gamepad", " Joystick", " Dial", " UNKNOWN")


def parse_code(s):
    try:
        return int(s, 0)
    except ValueError:
        return CODES.get(s)


class Config:
    def __init__(self, path, how):
        self.path, self.how = path, how
        self.swipe, self.exact, self.threshold, self.warnings = {}, [], 0, []
        self.mtime = os.path.getmtime(path)
        with open(path, encoding="utf-8", errors="replace") as f:
            for raw in f:
                line = raw.strip()
                if not line or line.startswith("#"):
                    continue
                parts = line.split()
                if len(parts) == 2 and parts[0].upper() == "SWIPE_THRESHOLD":
                    try:
                        self.threshold = int(parts[1], 0)
                    except ValueError:
                        self.warnings.append("seuil invalide : " + line)
                    continue
                if len(parts) == 3 and parts[1].upper() == "SWIPE":
                    d = parts[2].upper()
                    if d in DIRECTIONS:
                        self.swipe[d] = parts[0]
                    else:
                        self.warnings.append("direction inconnue : " + line)
                    continue
                if len(parts) == 4:
                    vals = [parse_code(p) for p in parts[1:]]
                    if None in vals:
                        self.warnings.append("code inconnu (ignoré ici) : " + line)
                    else:
                        self.exact.append((tuple(vals), parts[0], " ".join(parts[1:])))
                    continue
                self.warnings.append("ligne invalide (ignorée) : " + line)


def find_config(btpt_dir, name, address):
    if not os.path.isdir(btpt_dir):
        return None
    addr = address.replace(":", "").lower()
    for f in os.listdir(btpt_dir):
        if addr and f.lower() == addr:
            return Config(os.path.join(btpt_dir, f), "trouvé par l'adresse Bluetooth")
    if name and os.path.isfile(os.path.join(btpt_dir, name)):
        return Config(os.path.join(btpt_dir, name), "trouvé par le nom « %s »" % name)
    for suf in SUFFIXES:
        if name.endswith(suf) and os.path.isfile(os.path.join(btpt_dir, name[:-len(suf)])):
            return Config(os.path.join(btpt_dir, name[:-len(suf)]), "trouvé par le nom")
    return None


# --------------------------------------------------------------------------
# Raw Input dans la boucle de Tk : une fenêtre cachée avec sa propre WNDPROC
# --------------------------------------------------------------------------
WNDPROC = ctypes.WINFUNCTYPE(rs.LRESULT, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM)


class WNDCLASSW(ctypes.Structure):
    _fields_ = [("style", wt.UINT), ("lpfnWndProc", WNDPROC), ("cbClsExtra", ctypes.c_int),
                ("cbWndExtra", ctypes.c_int), ("hInstance", wt.HINSTANCE), ("hIcon", wt.HICON),
                ("hCursor", wt.HANDLE), ("hbrBackground", wt.HBRUSH),
                ("lpszMenuName", wt.LPCWSTR), ("lpszClassName", wt.LPCWSTR)]


rs.user32.DefWindowProcW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
rs.user32.DefWindowProcW.restype = rs.LRESULT
rs.user32.RegisterClassW.argtypes = [ctypes.POINTER(WNDCLASSW)]
rs.user32.RegisterClassW.restype = wt.ATOM
rs.kernel32.GetModuleHandleW.argtypes = [wt.LPCWSTR]
rs.kernel32.GetModuleHandleW.restype = wt.HMODULE


class TkCapture(rs.Capture):
    CLASS = "SimulateurKoboRawInput"

    def create_window(self):
        self.zone, self.shown = False, False
        self._proc = WNDPROC(self._wndproc)  # garder la référence
        hinst = rs.kernel32.GetModuleHandleW(None)
        wc = WNDCLASSW()
        wc.lpfnWndProc = self._proc
        wc.hInstance = hinst
        wc.lpszClassName = self.CLASS
        rs.user32.RegisterClassW(ctypes.byref(wc))
        self.hwnd = rs.user32.CreateWindowExW(0, self.CLASS, "", 0, 0, 0, 0, 0,
                                              None, None, hinst, None)
        if not self.hwnd:
            raise OSError("fenêtre Raw Input impossible (erreur %d)" % ctypes.get_last_error())

    def _wndproc(self, hwnd, msg, wparam, lparam):
        if msg == rs.WM_INPUT:
            try:
                self.on_input(ctypes.c_void_p(lparam))
            except Exception:
                traceback.print_exc()
        return rs.user32.DefWindowProcW(hwnd, msg, wparam, lparam)


# --------------------------------------------------------------------------
# Interface
# --------------------------------------------------------------------------
ARROWS = {"LEFT": "←", "RIGHT": "→", "UP": "↑", "DOWN": "↓", "TAP": "●"}
DIR_FR = {"LEFT": "Glissement vers la gauche", "RIGHT": "Glissement vers la droite",
          "UP": "Glissement vers le haut", "DOWN": "Glissement vers le bas",
          "TAP": "Appui (tap)"}
METHODS = {"nextPage": "Page suivante", "prevPage": "Page précédente",
           "nextChapter": "Chapitre suivant", "prevChapter": "Chapitre précédent"}
PAPER, INK, GREY = "#f3f1ec", "#222222", "#b9b5ac"
PANEL, ACCENT, OKC, MUTED, HILITE = "#ffffff", "#2b5d8a", "#1f7a3a", "#8a8a8a", "#fff2b3"
PAGES, CHAPTER = 240, 20


class App:
    def __init__(self, root, args):
        self.root = root
        self.args = args
        self.page = 1
        self.queue = deque()
        self.states = {}
        self.history = deque(maxlen=14)
        self.flashing = False

        root.title("Simulateur Kobo - test de la bague")
        root.configure(bg=PANEL)
        self.s = root.winfo_fpixels("1i") / 96.0  # 1.0 à 100 %, 2.0 à 200 %
        self.map_sig = None
        px = lambda v: int(v * self.s)
        wrap = px(430)
        try:
            root.state("zoomed")  # plein écran : les "touchers" de la bague tombent ici
        except tk.TclError:
            root.geometry("1280x800")
        root.bind("<Escape>", lambda e: root.destroy())

        # --- liseuse
        left = tk.Frame(root, bg="#d9d6cf")
        left.pack(side="left", fill="both", expand=True)
        self.canvas = tk.Canvas(left, bg="#d9d6cf", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda e: self.draw_page())

        # --- panneau
        right = tk.Frame(root, bg=PANEL, width=px(490), padx=px(24), pady=px(20))
        right.pack(side="right", fill="y")
        right.pack_propagate(False)
        f_title = ("Segoe UI", 11, "bold")
        tk.Label(right, text="DERNIER GESTE", font=f_title, fg=MUTED, bg=PANEL).pack(anchor="w")
        self.arrow = tk.Label(right, text="–", font=("Segoe UI Symbol", 72), fg=ACCENT, bg=PANEL)
        self.arrow.pack(anchor="w")
        self.dir_lbl = tk.Label(right, text="Utilise la bague…", font=("Segoe UI", 18, "bold"),
                                fg=INK, bg=PANEL, justify="left", wraplength=wrap)
        self.dir_lbl.pack(anchor="w")
        self.delta_lbl = tk.Label(right, text=" ", font=("Consolas", 11), fg=MUTED, bg=PANEL)
        self.delta_lbl.pack(anchor="w")
        self.action_lbl = tk.Label(right, text=" ", font=("Segoe UI", 17, "bold"), fg=OKC, bg=PANEL)
        self.action_lbl.pack(anchor="w", pady=(6, 14))

        tk.Frame(right, height=1, bg="#e3e3e3").pack(fill="x", pady=6)
        tk.Label(right, text="FICHIER DE CONFIG", font=f_title, fg=MUTED, bg=PANEL).pack(anchor="w")
        self.cfg_lbl = tk.Label(right, text="", font=("Segoe UI", 10), fg=INK, bg=PANEL,
                                justify="left", wraplength=wrap)
        self.cfg_lbl.pack(anchor="w", pady=(2, 6))
        self.map_frame = tk.Frame(right, bg=PANEL)
        self.map_frame.pack(fill="x")
        self.rows = {}
        tk.Label(right, text="Bague J06 : bouton Bas = ↑, Haut = ↓, OK = ●",
                 font=("Segoe UI", 9), fg=MUTED, bg=PANEL, justify="left",
                 wraplength=wrap).pack(anchor="w", pady=(4, 0))

        tk.Frame(right, height=1, bg="#e3e3e3").pack(fill="x", pady=10)
        tk.Label(right, text="HISTORIQUE", font=f_title, fg=MUTED, bg=PANEL).pack(anchor="w")
        self.hist = tk.Text(right, height=14, width=1, font=("Consolas", 10), bg=PANEL, fg=INK,
                            relief="flat", wrap="none", cursor="arrow")
        self.hist.pack(fill="both", expand=True, pady=(4, 8))
        self.hist.tag_configure("ok", foreground=OKC)
        self.hist.tag_configure("none", foreground=MUTED)
        self.hist.configure(state="disabled")

        self.status = tk.Label(right, text="", font=("Segoe UI", 10), fg=INK, bg=PANEL,
                               justify="left", wraplength=wrap)
        self.status.pack(anchor="w")
        tk.Label(right, text="Échap : quitter · la config est relue toute seule",
                 font=("Segoe UI", 9), fg=MUTED, bg=PANEL, justify="left",
                 wraplength=wrap).pack(anchor="w")

        # --- bague
        self.cap = TkCapture(title="sim")
        self.cap.create_window()
        self.cap.listeners.append(self.on_event)
        self.cap.rescan(force=True)
        self.refresh_side()
        root.after(15, self.poll)
        root.after(1000, self.housekeeping)
        if args.duree:
            root.after(int(args.duree * 1000), root.destroy)

    # ------------------------------------------------------------ données
    def state_for(self, dev):
        st = self.states.get(dev.key)
        if st is None:
            tr = SwipeTracker()
            rng = rs.xy_range_of(dev)
            tr.auto_threshold = rng // 20 if rng > 20 else 10
            st = {"tracker": tr, "cfg": None, "dev": dev}
            self.states[dev.key] = st
            self.load_cfg(st)
        return st

    def load_cfg(self, st):
        dev = st["dev"]
        try:
            st["cfg"] = find_config(self.args.btpt, dev.name, dev.address)
        except OSError as e:
            st["cfg"] = None
            print("Lecture de la config impossible :", e)
        cfg = st["cfg"]
        st["tracker"].threshold = cfg.threshold if cfg else 0

    def on_event(self, t, dev, col, ev, emitted, raw):
        # Appelé depuis la WNDPROC : on met en file, l'interface traite dans poll()
        self.queue.append((t, dev, emitted))

    def poll(self):
        while self.queue:
            t, dev, emitted = self.queue.popleft()
            st = self.state_for(dev)
            cfg, tr = st["cfg"], st["tracker"]
            for e in emitted:
                if cfg:
                    for test, method, txt in cfg.exact:
                        if e == test:
                            self.gesture(None, 0, 0, method, "événement " + txt)
                tr.feed(*e)
                if e[0] == rs.EV_KEY and e[2] == 1 and e[1] not in CONTACT_BITS:
                    if not (cfg and any(e == x[0] for x in cfg.exact)):
                        self.gesture(None, 0, 0, None, rs.ev_str(*e))
            d = tr.feed(rs.EV_SYN, SYN_REPORT, 0)  # fin du rapport HID = fin de trame
            if d:
                method = cfg.swipe.get(d) if cfg else None
                self.gesture(d, tr.last_dx, tr.last_dy, method, None)
        self.root.after(15, self.poll)

    def housekeeping(self):
        self.cap.rescan()
        for st in self.states.values():
            cfg = st["cfg"]
            try:
                if cfg is None or os.path.getmtime(cfg.path) != cfg.mtime:
                    self.load_cfg(st)
            except OSError:
                self.load_cfg(st)
        self.refresh_side()
        self.root.after(1000, self.housekeeping)

    # ------------------------------------------------------------ actions
    def gesture(self, direction, dx, dy, method, event_txt):
        stamp = time.strftime("%H:%M:%S")
        if direction:
            self.arrow.configure(text=ARROWS[direction])
            self.dir_lbl.configure(text=DIR_FR[direction])
            self.delta_lbl.configure(text="dx = %+d   dy = %+d" % (dx, dy))
            what = "%-6s" % direction
        else:
            self.arrow.configure(text="⌨")
            self.dir_lbl.configure(text="Touche / événement")
            self.delta_lbl.configure(text=event_txt)
            what = event_txt
        if method:
            label = METHODS.get(method, "« %s » (méthode inconnue)" % method)
            self.action_lbl.configure(text="→ " + label, fg=OKC)
            self.turn(method)
            self.history.appendleft((stamp, what, label, "ok"))
            self.highlight(direction)
        else:
            self.action_lbl.configure(text="Aucune action configurée", fg=MUTED)
            self.history.appendleft((stamp, what, "rien", "none"))
        self.hist.configure(state="normal")
        self.hist.delete("1.0", "end")
        for s, w, a, tag in self.history:
            self.hist.insert("end", "%s  %-7s %s\n" % (s, w[:30], a), tag)
        self.hist.configure(state="disabled")

    def turn(self, method):
        p = self.page
        if method == "nextPage":
            p = min(PAGES, p + 1)
        elif method == "prevPage":
            p = max(1, p - 1)
        elif method == "nextChapter":
            p = min(PAGES, ((p - 1) // CHAPTER + 1) * CHAPTER + 1)
        elif method == "prevChapter":
            start = ((p - 1) // CHAPTER) * CHAPTER + 1
            p = max(1, start - CHAPTER if p == start else start)
        if p != self.page:
            self.page = p
            self.flash()

    def highlight(self, direction):
        row = self.rows.get(direction)
        if not row:
            return
        for w in row:
            w.configure(bg=HILITE)
        self.root.after(700, lambda: [w.configure(bg=PANEL) for w in row if w.winfo_exists()])

    # ------------------------------------------------------------ dessin
    def flash(self):
        # Rafraîchissement e-ink : la page passe au noir un instant
        self.flashing = True
        self.draw_page()
        self.root.after(90, self._end_flash)

    def _end_flash(self):
        self.flashing = False
        self.draw_page()

    def draw_page(self):
        c = self.canvas
        c.delete("all")
        W, H = max(c.winfo_width(), 200), max(c.winfo_height(), 200)
        ph = H - 80
        pw = min(W - 80, int(ph * 0.75))
        ph = int(pw / 0.75)
        x0, y0 = (W - pw) // 2, (H - ph) // 2
        # boîtier de la liseuse
        c.create_rectangle(x0 - 26, y0 - 26, x0 + pw + 26, y0 + ph + 56, fill="#2f2f2f", outline="")
        if self.flashing:
            c.create_rectangle(x0, y0, x0 + pw, y0 + ph, fill="#111111", outline="")
            return
        c.create_rectangle(x0, y0, x0 + pw, y0 + ph, fill=PAPER, outline="")
        m = int(pw * 0.09)
        rnd = random.Random(self.page)
        chapter = (self.page - 1) // CHAPTER + 1
        y = y0 + m
        if (self.page - 1) % CHAPTER == 0:
            c.create_text(x0 + pw // 2, y + 30, text="Chapitre %d" % chapter,
                          font=("Georgia", -max(16, pw // 16), "bold"), fill=INK)
            y += 110
        line_h = max(10, pw // 30)
        bar = max(3, line_h // 3)
        while y < y0 + ph - m - 30:
            if rnd.random() < 0.12:  # fin de paragraphe
                y += line_h
                continue
            indent = 0
            width = pw - 2 * m
            if rnd.random() < 0.18:
                width = int(width * rnd.uniform(0.3, 0.8))
            c.create_rectangle(x0 + m + indent, y, x0 + m + width, y + bar, fill=GREY, outline="")
            y += line_h
        c.create_text(x0 + pw // 2, y0 + ph - m // 2 - 6,
                      text="Page %d sur %d · Chapitre %d" % (self.page, PAGES, chapter),
                      font=("Georgia", -max(11, pw // 42)), fill="#555555")
        # barre de progression
        c.create_rectangle(x0 + m, y0 + ph - 10, x0 + pw - m, y0 + ph - 7, fill="#dddddd", outline="")
        c.create_rectangle(x0 + m, y0 + ph - 10, x0 + m + int((pw - 2 * m) * self.page / PAGES),
                           y0 + ph - 7, fill="#777777", outline="")

    def refresh_side(self):
        devs = list(self.cap.devs.values())
        if devs:
            d = devs[0]
            self.status.configure(text='Bague connectée : "%s" (%s)' % (d.display_name, rs.fmt_addr(d.address)),
                                  fg=OKC)
            st = self.state_for(d)
        else:
            self.status.configure(text="En attente de la bague… (elle doit être appairée en Bluetooth avec le PC)",
                                  fg="#a05a00")
            st = None
        cfg = st["cfg"] if st else None
        if st and cfg:
            thr = cfg.threshold or st["tracker"].auto_threshold
            txt = "%s\n(%s, seuil %d)" % (cfg.path, cfg.how, thr)
            if cfg.warnings:
                txt += "\n⚠ " + "\n⚠ ".join(cfg.warnings)
        elif st:
            txt = ('Aucun fichier pour "%s" dans\n%s\n→ sur la Kobo, la bague ne ferait rien.'
                   % (st["dev"].name, self.args.btpt))
        else:
            txt = self.args.btpt
        self.cfg_lbl.configure(text=txt)

        sig = (cfg.path, cfg.mtime) if cfg else None
        if sig == self.map_sig and self.rows:
            return
        self.map_sig = sig
        for w in self.map_frame.winfo_children():
            w.destroy()
        self.rows = {}
        for i, d in enumerate(DIRECTIONS):
            method = cfg.swipe.get(d) if cfg else None
            a = tk.Label(self.map_frame, text="%s  %s" % (ARROWS[d], DIR_FR[d]), font=("Segoe UI", 11),
                         fg=INK, bg=PANEL, anchor="w", width=26)
            b = tk.Label(self.map_frame, text=METHODS.get(method, method) if method else "—",
                         font=("Segoe UI", 11, "bold" if method else "normal"),
                         fg=OKC if method else MUTED, bg=PANEL, anchor="w")
            a.grid(row=i, column=0, sticky="w")
            b.grid(row=i, column=1, sticky="w")
            self.rows[d] = (a, b)
        if cfg:
            for j, (_, method, txt) in enumerate(cfg.exact):
                tk.Label(self.map_frame, text=txt, font=("Consolas", 9), fg=INK, bg=PANEL,
                         anchor="w").grid(row=10 + j, column=0, sticky="w")
                tk.Label(self.map_frame, text=METHODS.get(method, method), font=("Segoe UI", 10, "bold"),
                         fg=OKC, bg=PANEL, anchor="w").grid(row=10 + j, column=1, sticky="w")


def main():
    ap = argparse.ArgumentParser(description="Teste la bague sur une fausse page de Kobo.")
    ap.add_argument("--btpt", default=DEFAULT_BTPT, help="dossier .btpt contenant la config")
    ap.add_argument("--duree", type=float, default=0, help="fermer après N secondes (tests)")
    args = ap.parse_args()
    root = tk.Tk()
    App(root, args)
    root.mainloop()


if __name__ == "__main__":
    main()
