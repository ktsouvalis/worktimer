"""Worktimer: alternating work / break countdown in a small fixed-size window."""

import json
import locale
import os
import shutil
import socket
import subprocess
import sys
import time
import tkinter as tk
from pathlib import Path

from worktimer.tray import make_tray

APP = "worktimer"
CONFIG = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / APP / "config.json"
DEFAULTS = {"work": 50, "break": 10, "rounds": 0, "sound": True, "notify": True, "lang": ""}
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

STRINGS = {
    "en": {
        "ready": "READY", "done": "DONE", "work": "WORK", "break": "BREAK", "paused": "paused",
        "work_name": "Work", "break_name": "Break",
        "work_min": "Work (minutes)", "break_min": "Break (minutes)",
        "rounds": "Rounds (0 = forever)", "sound": "Sound", "notify": "Notification",
        "start": "Start", "pause": "Pause", "resume": "Resume", "next": "Next", "reset": "Reset",
        "round": "Round {n}", "hint": "Space: start / pause   ·   Esc: reset",
        "n_done_t": "Done", "n_done_b": "All rounds are complete.",
        "n_work_t": "Back to work", "n_work_b": "Work for {m} minutes",
        "n_break_t": "Break time", "n_break_b": "Break for {m} minutes",
        "other": "EL", "show_hide": "Show / hide window", "quit": "Quit",
    },
    "el": {
        "ready": "ΕΤΟΙΜΟ", "done": "ΤΕΛΟΣ", "work": "ΕΡΓΑΣΙΑ", "break": "ΔΙΑΛΕΙΜΜΑ", "paused": "παύση",
        "work_name": "Εργασία", "break_name": "Διάλειμμα",
        "work_min": "Εργασία (λεπτά)", "break_min": "Διάλειμμα (λεπτά)",
        "rounds": "Γύροι (0 = συνεχώς)", "sound": "Ήχος", "notify": "Ειδοποίηση",
        "start": "Έναρξη", "pause": "Παύση", "resume": "Συνέχεια", "next": "Επόμενο", "reset": "Επαναφορά",
        "round": "Γύρος {n}", "hint": "Space: έναρξη / παύση   ·   Esc: επαναφορά",
        "n_done_t": "Τέλος", "n_done_b": "Ολοκληρώθηκαν όλοι οι γύροι.",
        "n_work_t": "Ώρα για δουλειά", "n_work_b": "Εργασία {m} λεπτά",
        "n_break_t": "Διάλειμμα", "n_break_b": "Διάλειμμα {m} λεπτά",
        "other": "EN", "show_hide": "Εμφάνιση / απόκρυψη", "quit": "Έξοδος",
    },
}


def system_lang() -> str:
    for var in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        val = os.environ.get(var, "")
        if val:
            return "el" if val.lower().startswith("el") else "en"
    loc = (locale.getlocale()[0] or "").lower()
    return "el" if loc.startswith("el") else "en"


def resource(name: str) -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))
    return base / name


def load_config() -> dict:
    try:
        data = json.loads(CONFIG.read_text())
        cfg = {**DEFAULTS, **{k: data[k] for k in DEFAULTS if k in data}}
        if "notify" not in data:  # older configs had one "sound" switch for both
            cfg["notify"] = cfg["sound"]
    except (OSError, ValueError):
        cfg = dict(DEFAULTS)
    if cfg["lang"] not in STRINGS:
        cfg["lang"] = system_lang()
    return cfg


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
    def __init__(self, root: tk.Tk, hidden: bool = False):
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
        self.tray = make_tray(self, str(resource("icon.png")))
        if self.tray:
            self._pump()
            if hidden:
                self.root.withdraw()
        self._render()

    def t(self, key: str, **kw) -> str:
        return STRINGS[self.cfg["lang"]][key].format(**kw)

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
        r.protocol("WM_DELETE_WINDOW", self.close)
        r.bind("<space>", lambda e: self.toggle())
        r.bind("<Escape>", lambda e: self.reset())

    # ---------- UI ----------
    def _build_ui(self):
        r = self.root

        self.lang_btn = tk.Label(r, font=(FONT, 9, "bold"), bg=BG, fg=MUTED, cursor="hand2")
        self.lang_btn.place(x=WIDTH - 10, y=8, anchor="ne")
        self.lang_btn.bind("<Button-1>", lambda e: self.switch_lang())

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
        self.labels = {}
        rows = [("work", "work_min", 1, 600),
                ("break", "break_min", 1, 600),
                ("rounds", "rounds", 0, 99)]
        for i, (key, text_key, lo, hi) in enumerate(rows):
            lbl = tk.Label(box, font=(FONT, 10), bg=PANEL, fg=FG, anchor="w")
            lbl.grid(row=i, column=0, sticky="w", pady=3)
            self.labels[text_key] = lbl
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

        checks = tk.Frame(box, bg=PANEL)
        checks.grid(row=3, column=0, columnspan=2, sticky="w", pady=(4, 0))
        self.sound_var = tk.BooleanVar(value=self.cfg["sound"])
        self.notify_var = tk.BooleanVar(value=self.cfg["notify"])
        for key, var in (("sound", self.sound_var), ("notify", self.notify_var)):
            self.labels[key] = tk.Checkbutton(
                checks, variable=var, font=(FONT, 10), bg=PANEL, fg=FG, selectcolor=BG,
                activebackground=PANEL, activeforeground=FG, highlightthickness=0, bd=0,
                command=self._save)
            self.labels[key].pack(side="left", padx=(0, 16))

        # buttons
        btns = tk.Frame(r, bg=BG)
        btns.pack(pady=16)
        self.start_btn = self._button(btns, self.toggle, IDLE, width=9)
        self.start_btn.grid(row=0, column=0, padx=4)
        self.labels["next"] = self._button(btns, self.skip, PANEL, width=7)
        self.labels["next"].grid(row=0, column=1, padx=4)
        self.labels["reset"] = self._button(btns, self.reset, PANEL, width=9)
        self.labels["reset"].grid(row=0, column=2, padx=4)

    def _button(self, parent, cmd, color, width):
        return tk.Button(parent, command=cmd, width=width, font=(FONT, 10, "bold"),
                         bg=color, fg=FG if color == PANEL else BG, activebackground=FG,
                         activeforeground=BG, relief="flat", bd=0, padx=6, pady=6,
                         highlightthickness=0, cursor="hand2")

    def switch_lang(self):
        self.cfg["lang"] = "en" if self.cfg["lang"] == "el" else "el"
        self._save()
        self._render()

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
        if self.phase in ("idle", "done"):
            for key in ("work", "break", "rounds"):
                self.cfg[key] = self._read(key)
        self.cfg["sound"] = self.sound_var.get()
        self.cfg["notify"] = self.notify_var.get()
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
            title, body = self.t("n_done_t"), self.t("n_done_b")
        elif self.phase == "work":
            title, body = self.t("n_work_t"), self.t("n_work_b", m=self.cfg["work"])
        else:
            title, body = self.t("n_break_t"), self.t("n_break_b", m=self.cfg["break"])
        if self.sound_var.get():
            self._run("paplay", SOUND) or self.root.bell()
        if self.notify_var.get():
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
        for key, widget in self.labels.items():
            widget.config(text=self.t(key))
        self.lang_btn.config(text=self.t("other"))

        color = {"work": WORK, "break": BREAK}.get(self.phase, IDLE)
        if self.phase == "idle":
            try:
                secs = max(1, int(float(self.vars["work"][0].get()))) * 60
            except ValueError:
                secs = 0
            label = self.t("ready")
        elif self.phase == "done":
            label, secs = self.t("done"), 0
        else:
            label = self.t(self.phase)
            secs = self.remaining
            if not self.running:
                label += "  ·  " + self.t("paused")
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
            self.round_lbl.config(text=self.t("round", n=self.round) + (f" / {rounds}" if rounds else ""))
        else:
            self.round_lbl.config(text=self.t("hint"))

        self.start_btn.config(text=self.t("pause") if self.running else
                              self.t("resume") if self.phase in ("work", "break") else self.t("start"))
        state = "disabled" if self.phase in ("work", "break") else "normal"
        for sp in self.spins:
            sp.config(state=state)
        self._update_tray(label, secs)
        if self.phase in ("work", "break"):
            self.root.title(f"{fmt(secs)} {self.t(self.phase + '_name')} · Worktimer")
        else:
            self.root.title("Worktimer")

    # ---------- window / panel ----------
    def _pump(self):
        self.tray.pump()
        self.root.after(50, self._pump)

    def close(self):
        """Window X: hide to the panel when there is a panel icon, otherwise quit."""
        if self.tray:
            self._save()
            self.root.withdraw()
        else:
            self.quit()

    def show_window(self):
        r = self.root
        r.deiconify()
        r.lift()
        r.focus_force()

    def toggle_window(self):
        if self.root.state() in ("withdrawn", "iconic"):
            self.show_window()
        else:
            self.root.withdraw()

    def _update_tray(self, label, secs):
        if not self.tray:
            return
        active = self.phase in ("work", "break")
        text = fmt(secs) if active else ""
        if active and not self.running:
            text = "⏸ " + text
        tip = "Worktimer"
        if active or self.phase == "done":
            tip += " · " + label
            if self.round:
                rounds = self.cfg["rounds"]
                tip += " · " + self.t("round", n=self.round) + (f" / {rounds}" if rounds else "")
        self.tray.update(text, tip,
                         {"show_hide": self.t("show_hide"), "start": self.start_btn["text"],
                          "next": self.t("next"), "reset": self.t("reset"), "quit": self.t("quit")},
                         {"next": active, "reset": self.phase != "idle"})

    def quit(self):
        self._save()
        if self.tray:
            self.tray.destroy()
        self.root.destroy()


SOCKET = Path(os.environ.get("XDG_RUNTIME_DIR", f"/tmp/{APP}-{os.getuid()}")) / f"{APP}.sock"


def single_instance(hidden: bool):
    """Return a listening socket for the first instance, or None after waking the running one."""
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as c:
            c.connect(str(SOCKET))
            if not hidden:
                c.sendall(b"show")
            return None
    except OSError:
        pass
    try:
        SOCKET.unlink()
    except OSError:
        pass
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        SOCKET.parent.mkdir(parents=True, exist_ok=True)
        s.bind(str(SOCKET))
        s.listen(2)
        s.setblocking(False)
    except OSError:
        s.close()
        return False          # cannot guard: run anyway
    return s


def main():
    hidden = "--hidden" in sys.argv[1:]
    server = single_instance(hidden)
    if server is None:
        return
    root = tk.Tk(className=APP)
    app = Worktimer(root, hidden=hidden)

    if server:
        def poll():
            try:
                conn, _ = server.accept()
                with conn:
                    conn.settimeout(0.5)
                    if conn.recv(16) == b"show":
                        app.show_window()
            except (BlockingIOError, OSError):
                pass
            root.after(300, poll)
        poll()
    try:
        root.mainloop()
    finally:
        if server:
            server.close()
            try:
                SOCKET.unlink()
            except OSError:
                pass



if __name__ == "__main__":
    main()
