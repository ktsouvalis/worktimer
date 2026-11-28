"""Worktimer: alternating work / break countdown in a small fixed-size window."""

import json
import os
import shutil
import subprocess
import sys
import time
import tkinter as tk
from pathlib import Path

APP = "worktimer"
CONFIG = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / APP / "config.json"
DEFAULTS = {"work": 50, "break": 10, "rounds": 0, "sound": True}
SOUND = "/usr/share/sounds/freedesktop/stereo/complete.oga"

BG = "#1e1e2e"
PANEL = "#2a2a3d"
FG = "#cdd6f4"
MUTED = "#8b8fa8"
WORK = "#e5534b"
BREAK = "#3fb950"
IDLE = "#7aa2f7"
FONT = "DejaVu Sans"

WIDTH, HEIGHT = 340, 400


def resource(name: str) -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))
    return base / name


def load_config() -> dict:
    try:
        data = json.loads(CONFIG.read_text())
        return {**DEFAULTS, **{k: data[k] for k in DEFAULTS if k in data}}
    except (OSError, ValueError):
        return dict(DEFAULTS)


def save_config(cfg: dict) -> None:
    try:
        CONFIG.parent.mkdir(parents=True, exist_ok=True)
        CONFIG.write_text(json.dumps(cfg, indent=2))
    except OSError:
        pass


def fmt(seconds: float) -> str:
    s = max(0, int(seconds + 0.999))
    h, rem = divmod(s, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


class Worktimer:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.cfg = load_config()

        self.phase = "idle"        # idle | work | break | done
        self.running = False
        self.round = 0
        self.total = 0.0           # length of current phase, seconds
        self.remaining = 0.0       # seconds left when paused
        self.end_at = 0.0          # monotonic deadline while running
        self.tick_job = None

        self._build_window()
        self._build_ui()
        self._render()

    # ---------- window ----------
    def _build_window(self):
        r = self.root
        r.title("Worktimer")
        r.configure(bg=BG)
        r.geometry(f"{WIDTH}x{HEIGHT}")
        r.resizable(False, False)           # no resize, and the WM drops maximize
        r.minsize(WIDTH, HEIGHT)
        r.maxsize(WIDTH, HEIGHT)
        try:
            self.icon = tk.PhotoImage(file=str(resource("icon.png")))
            r.iconphoto(True, self.icon)
        except tk.TclError:
            pass
        r.protocol("WM_DELETE_WINDOW", self.quit)
        r.bind("<space>", lambda e: self.toggle())
        r.bind("<Escape>", lambda e: self.reset())

    # ---------- UI ----------
    def _build_ui(self):
        r = self.root

        self.phase_lbl = tk.Label(r, font=(FONT, 13, "bold"), bg=BG, fg=FG)
        self.phase_lbl.pack(pady=(16, 0))

        self.time_lbl = tk.Label(r, font=(FONT, 52, "bold"), bg=BG, fg=FG)
        self.time_lbl.pack()

        self.bar = tk.Canvas(r, width=WIDTH - 48, height=8, bg=PANEL, highlightthickness=0)
        self.bar.pack(pady=(2, 6))
        self.bar_fill = self.bar.create_rectangle(0, 0, 0, 8, width=0, fill=WORK)

        self.round_lbl = tk.Label(r, font=(FONT, 10), bg=BG, fg=MUTED)
        self.round_lbl.pack(pady=(0, 12))

        # settings
        box = tk.Frame(r, bg=PANEL, padx=14, pady=10)
        box.pack(padx=24, fill="x")
        self.vars = {}
        self.spins = []
        rows = [("work", "Εργασία (λεπτά)", 1, 600),
                ("break", "Διάλειμμα (λεπτά)", 1, 600),
                ("rounds", "Γύροι (0 = συνεχώς)", 0, 99)]
        for i, (key, text, lo, hi) in enumerate(rows):
            tk.Label(box, text=text, font=(FONT, 10), bg=PANEL, fg=FG, anchor="w")\
                .grid(row=i, column=0, sticky="w", pady=3)
            var = tk.StringVar(value=str(self.cfg[key]))
            sp = tk.Spinbox(box, from_=lo, to=hi, textvariable=var, width=5, justify="center",
                            font=(FONT, 10), bg=BG, fg=FG, insertbackground=FG,
                            buttonbackground=PANEL, relief="flat", highlightthickness=1,
                            highlightbackground="#3a3a52", highlightcolor=IDLE,
                            disabledbackground=PANEL, disabledforeground=MUTED)
            sp.grid(row=i, column=1, sticky="e", pady=3)
            self.vars[key] = (var, lo, hi)
            if key == "work":
                var.trace_add("write", lambda *_: self.phase == "idle" and self._render())
            self.spins.append(sp)
        box.columnconfigure(0, weight=1)

        self.sound_var = tk.BooleanVar(value=self.cfg["sound"])
        tk.Checkbutton(box, text="Ήχος και ειδοποίηση", variable=self.sound_var,
                       font=(FONT, 10), bg=PANEL, fg=FG, selectcolor=BG,
                       activebackground=PANEL, activeforeground=FG, highlightthickness=0,
                       bd=0, command=self._save).grid(row=3, column=0, columnspan=2, sticky="w", pady=(4, 0))

        # buttons
        btns = tk.Frame(r, bg=BG)
        btns.pack(pady=16)
        self.start_btn = self._button(btns, "Έναρξη", self.toggle, IDLE, width=9)
        self.start_btn.grid(row=0, column=0, padx=4)
        self._button(btns, "Επόμενο", self.skip, PANEL, width=8).grid(row=0, column=1, padx=4)
        self._button(btns, "Reset", self.reset, PANEL, width=6).grid(row=0, column=2, padx=4)

    def _button(self, parent, text, cmd, color, width):
        return tk.Button(parent, text=text, command=cmd, width=width, font=(FONT, 10, "bold"),
                         bg=color, fg=FG if color == PANEL else BG, activebackground=FG,
                         activeforeground=BG, relief="flat", bd=0, padx=6, pady=6,
                         highlightthickness=0, cursor="hand2")

    # ---------- settings ----------
    def _read(self, key) -> int:
        var, lo, hi = self.vars[key]
        try:
            v = int(float(var.get()))
        except ValueError:
            v = DEFAULTS[key]
        v = min(hi, max(lo, v))
        var.set(str(v))
        return v

    def _save(self):
        for key in ("work", "break", "rounds"):
            self.cfg[key] = self._read(key)
        self.cfg["sound"] = self.sound_var.get()
        save_config(self.cfg)

    # ---------- state machine ----------
    def toggle(self):
        if self.running:
            self.remaining = max(0.0, self.end_at - time.monotonic())
            self.running = False
            self._cancel()
        else:
            if self.phase in ("idle", "done"):
                self._save()
                self.round = 1
                self._enter("work", notify=False)
            self.end_at = time.monotonic() + self.remaining
            self.running = True
            self._tick()
        self._render()

    def skip(self):
        if self.phase in ("idle", "done"):
            return
        self._next_phase(notify=False)

    def reset(self):
        self._cancel()
        self.running = False
        self.phase = "idle"
        self.round = 0
        self._render()

    def _enter(self, phase, notify=True):
        self.phase = phase
        self.total = self.cfg[phase] * 60.0
        self.remaining = self.total
        self.end_at = time.monotonic() + self.total
        if notify:
            self._alert()

    def _next_phase(self, notify=True):
        rounds = self.cfg["rounds"]
        if self.phase == "work":
            self._enter("break", notify)
        else:
            if rounds and self.round >= rounds:
                self._cancel()
                self.running = False
                self.phase = "done"
                if notify:
                    self._alert()
                self._render()
                return
            self.round += 1
            self._enter("work", notify)
        if self.running:
            self._cancel()
            self._tick()
        self._render()

    def _tick(self):
        self.remaining = self.end_at - time.monotonic()
        if self.remaining <= 0:
            self._next_phase()
            return
        self._render()
        self.tick_job = self.root.after(200, self._tick)

    def _cancel(self):
        if self.tick_job:
            self.root.after_cancel(self.tick_job)
            self.tick_job = None

    # ---------- output ----------
    def _alert(self):
        if self.phase == "done":
            title, body = "Τέλος", "Ολοκληρώθηκαν όλοι οι γύροι."
        elif self.phase == "work":
            title, body = "Ώρα για δουλειά", f"Εργασία {self.cfg['work']} λεπτά"
        else:
            title, body = "Διάλειμμα", f"Διάλειμμα {self.cfg['break']} λεπτά"
        if self.sound_var.get():
            self._run("paplay", SOUND) or self.root.bell()
            self._run("notify-send", "-a", "Worktimer", "-i", str(resource("icon.png")), title, body)
        # bring the window forward for a moment
        self.root.deiconify()
        self.root.lift()
        self.root.attributes("-topmost", True)
        self.root.after(1500, lambda: self.root.attributes("-topmost", False))

    @staticmethod
    def _run(*cmd) -> bool:
        if not shutil.which(cmd[0]):
            return False
        try:
            subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
        except OSError:
            return False

    def _render(self):
        color = {"work": WORK, "break": BREAK}.get(self.phase, IDLE)
        if self.phase == "idle":
            try:
                secs = max(1, int(float(self.vars["work"][0].get()))) * 60
            except ValueError:
                secs = 0
            label = "ΕΤΟΙΜΟ"
        elif self.phase == "done":
            label, secs = "ΤΕΛΟΣ", 0
        else:
            label = "ΕΡΓΑΣΙΑ" if self.phase == "work" else "ΔΙΑΛΕΙΜΜΑ"
            secs = self.remaining
            if not self.running:
                label += "  ·  παύση"
        self.phase_lbl.config(text=label, fg=color)
        self.time_lbl.config(text=fmt(secs), fg=FG if self.phase in ("idle", "done") else color)

        frac = 0.0
        if self.phase in ("work", "break") and self.total:
            frac = 1 - max(0.0, secs) / self.total
        elif self.phase == "done":
            frac = 1.0
        self.bar.itemconfig(self.bar_fill, fill=color)
        self.bar.coords(self.bar_fill, 0, 0, frac * (WIDTH - 48), 8)

        rounds = self.cfg["rounds"]
        if self.round:
            self.round_lbl.config(text=f"Γύρος {self.round}" + (f" / {rounds}" if rounds else ""))
        else:
            self.round_lbl.config(text="Space: έναρξη / παύση   ·   Esc: reset")

        self.start_btn.config(text="Παύση" if self.running else
                              ("Συνέχεια" if self.phase in ("work", "break") else "Έναρξη"))
        state = "disabled" if self.phase in ("work", "break") else "normal"
        for sp in self.spins:
            sp.config(state=state)
        if self.phase in ("work", "break"):
            name = "Εργασία" if self.phase == "work" else "Διάλειμμα"
            self.root.title(f"{fmt(secs)} {name} · Worktimer")
        else:
            self.root.title("Worktimer")

    def quit(self):
        self._save()
        self.root.destroy()


def main():
    root = tk.Tk(className=APP)
    Worktimer(root)
    root.mainloop()


if __name__ == "__main__":
    main()
