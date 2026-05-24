import tkinter as tk
from tkinter import messagebox
import time
import json
from pathlib import Path

# ── Config ──────────────────────────────────────────────────────────
CONFIG_FILE = Path.home() / ".pomodoro_config.json"
DEFAULT_CONFIG = {
    "work": 25,
    "short_break": 5,
    "long_break": 15,
    "long_break_interval": 4,
    "always_on_top": True,
}

C = {
    "bg": "#1a1a2e",
    "fg": "#e0e0e0",
    "accent": "#e94560",
    "accent2": "#0f3460",
    "green": "#16c79a",
    "yellow": "#f5a623",
    "font": ("Segoe UI", 10),
    "font_large": ("Segoe UI", 48, "bold"),
    "font_medium": ("Segoe UI", 14),
    "font_small": ("Segoe UI", 9),
}

STATES = {
    "work": "WORK",
    "short_break": "SHORT BREAK",
    "long_break": "LONG BREAK",
    "stopped": "STOPPED",
}


def _lighten(hex_color, factor=0.2):
    h = hex_color.lstrip("#")
    r, g, b = int(h[:2], 16), int(h[2:4], 16), int(h[4:], 16)
    r = min(255, int(r + (255 - r) * factor))
    g = min(255, int(g + (255 - g) * factor))
    b = min(255, int(b + (255 - b) * factor))
    return f"#{r:02x}{g:02x}{b:02x}"


def _make_btn(parent, text, color, cmd):
    btn = tk.Button(
        parent, text=text, command=cmd,
        font=C["font"], bg=color, fg="white",
        relief="flat", padx=16, pady=4, bd=0, cursor="hand2",
        activebackground=_lighten(color), activeforeground="white",
    )
    btn.bind("<Enter>", lambda e: btn.config(bg=_lighten(color)))
    btn.bind("<Leave>", lambda e: btn.config(bg=color))
    return btn


# ── App ─────────────────────────────────────────────────────────────
class PomodoroApp:
    def __init__(self):
        self.config = self._load_config()
        self.state = "stopped"
        self.running = False
        self.session_count = 0
        self.remaining = 0
        self.total = 0
        self._start_time = 0
        self._timer_id = None
        self._win = None
        self._setup_ui()

    # ── persistence ────────────────────────────────────────────────
    @staticmethod
    def _load_config():
        if CONFIG_FILE.exists():
            try:
                data = json.loads(CONFIG_FILE.read_text())
                return {**DEFAULT_CONFIG, **data}
            except Exception:
                pass
        return dict(DEFAULT_CONFIG)

    def _save_config(self):
        try:
            CONFIG_FILE.write_text(json.dumps(self.config, indent=2))
        except Exception:
            pass

    # ── UI ─────────────────────────────────────────────────────────
    def _setup_ui(self):
        self._win = tk.Tk()
        self._win.title("Pomodoro")
        self._win.geometry("380x520")
        self._win.configure(bg=C["bg"])
        self._win.resizable(False, False)
        self._win.attributes("-topmost", self.config["always_on_top"])

        container = tk.Frame(self._win, bg=C["bg"])
        container.pack(expand=True, fill="both", padx=20, pady=10)

        # Phase label
        self._phase_var = tk.StringVar(value="POMODORO")
        tk.Label(
            container, textvariable=self._phase_var,
            font=C["font_medium"], fg=C["accent"], bg=C["bg"],
        ).pack(pady=(5, 0))

        # Session counter
        self._session_var = tk.StringVar(value="Session #0")
        tk.Label(
            container, textvariable=self._session_var,
            font=C["font_small"], fg=C["fg"], bg=C["bg"],
        ).pack()

        # Canvas (circular progress + timer text)
        self._canvas = tk.Canvas(
            container, width=260, height=260,
            bg=C["bg"], highlightthickness=0,
        )
        self._canvas.pack(pady=10)

        self._timer_var = tk.StringVar(value=f"{self.config['work']:02d}:00")
        self._canvas.create_text(
            130, 130, text=self._timer_var.get(),
            font=C["font_large"], fill=C["fg"], tags="timer",
        )

        # Control buttons
        btn_frame = tk.Frame(container, bg=C["bg"])
        btn_frame.pack(pady=5)

        self._start_btn = _make_btn(btn_frame, "▶  START", C["green"], self._toggle)
        self._start_btn.pack(side="left", padx=4)

        _make_btn(btn_frame, "↺  RESET", C["yellow"], self._reset).pack(side="left", padx=4)

        # Settings
        gear_frame = tk.Frame(container, bg=C["bg"])
        gear_frame.pack(pady=3)
        _make_btn(gear_frame, "⚙  Settings", C["accent2"], self._open_settings).pack()

        self._win.protocol("WM_DELETE_WINDOW", self._on_close)

    # ── timer logic ───────────────────────────────────────────────
    def _get_duration(self):
        if self.state == "work":
            return self.config["work"] * 60
        elif self.state == "short_break":
            return self.config["short_break"] * 60
        elif self.state == "long_break":
            return self.config["long_break"] * 60
        return 0

    def _start_phase(self, state, inc_session=False):
        self.state = state
        self.total = self._get_duration()
        self.remaining = self.total
        self._phase_var.set(STATES[state])
        if inc_session:
            self.session_count += 1
        self._update_display()

    def _toggle(self):
        if not self.running:
            if self.state == "stopped":
                self._start_phase("work", inc_session=True)
            self.running = True
            self._start_time = time.time()
            self._start_btn.config(text="⏸  PAUSE", bg=C["accent"],
                                   activebackground=_lighten(C["accent"]))
            self._tick()
        else:
            self.running = False
            if self._timer_id:
                self._win.after_cancel(self._timer_id)
                self._timer_id = None
            self._start_btn.config(text="▶  RESUME", bg=C["green"],
                                   activebackground=_lighten(C["green"]))

    def _reset(self):
        self.running = False
        if self._timer_id:
            self._win.after_cancel(self._timer_id)
            self._timer_id = None
        self.state = "stopped"
        self.remaining = 0
        self.total = 0
        self._phase_var.set("POMODORO")
        self._timer_var.set(f"{self.config['work']:02d}:00")
        self._session_var.set(f"Session #{self.session_count}")
        self._update_canvas(0)
        self._start_btn.config(text="▶  START", bg=C["green"],
                               activebackground=_lighten(C["green"]))

    def _tick(self):
        if not self.running:
            return
        elapsed = time.time() - self._start_time
        self.remaining = max(0, self.total - int(elapsed))
        self._update_display()

        if self.remaining <= 0:
            self._phase_complete()
            return

        self._timer_id = self._win.after(200, self._tick)

    def _update_display(self):
        mins, secs = divmod(self.remaining, 60)
        self._timer_var.set(f"{mins:02d}:{secs:02d}")
        progress = 1 - (self.remaining / self.total) if self.total > 0 else 0
        self._update_canvas(progress)
        self._session_var.set(f"Session #{self.session_count}")

    def _update_canvas(self, progress):
        self._canvas.delete("all")
        cx = cy = 130
        r = 100

        # Background ring
        self._canvas.create_oval(
            cx - r, cy - r, cx + r, cy + r,
            outline="#2a2a4a", width=8,
        )

        # Progress arc
        if progress > 0:
            color = C["accent"] if self.state == "work" else C["green"]
            self._canvas.create_arc(
                cx - r, cy - r, cx + r, cy + r,
                start=90, extent=-360 * progress,
                outline=color, width=8, style="arc",
            )

        # Timer text
        self._canvas.create_text(
            cx, cy, text=self._timer_var.get(),
            font=C["font_large"], fill=C["fg"],
        )

    def _phase_complete(self):
        self.running = False
        self._start_btn.config(text="▶  START", bg=C["green"],
                               activebackground=_lighten(C["green"]))
        self._beep()
        try:
            self._win.deiconify()
            self._win.lift()
        except Exception:
            pass

        if self.state == "work":
            is_long = (self.session_count % self.config["long_break_interval"] == 0)
            next_state = "long_break" if is_long else "short_break"
            key = "long_break" if is_long else "short_break"
            dur = self.config[key]
            label = STATES[next_state]
            messagebox.showinfo("Timer Complete",
                                f"Work session finished!\n{label} ({dur} min) starting.")
            self._start_phase(next_state)
            self._toggle()  # auto-start break
        else:
            self.session_count += 1
            messagebox.showinfo("Timer Complete", "Break over! Time to focus.")
            self._start_phase("work")
            self._toggle()  # auto-start work

    @staticmethod
    def _beep():
        try:
            import winsound
            winsound.Beep(800, 300)
            winsound.Beep(1000, 300)
        except Exception:
            print("\a", end="", flush=True)

    # ── settings window ───────────────────────────────────────────
    def _open_settings(self):
        win = tk.Toplevel(self._win)
        win.title("Settings")
        win.geometry("320x300")
        win.configure(bg=C["bg"])
        win.resizable(False, False)
        win.transient(self._win)
        win.grab_set()

        fields = [
            ("Work (min)", "work"),
            ("Short Break (min)", "short_break"),
            ("Long Break (min)", "long_break"),
            ("Sessions before long break", "long_break_interval"),
        ]

        entries = {}
        for i, (label, key) in enumerate(fields):
            tk.Label(win, text=label, font=C["font"], fg=C["fg"], bg=C["bg"]).grid(
                row=i, column=0, sticky="w", padx=15, pady=6,
            )
            e = tk.Entry(win, font=C["font"], width=6, justify="center", bd=2, relief="solid")
            e.insert(0, str(self.config[key]))
            e.grid(row=i, column=1, sticky="w", padx=5, pady=6)
            entries[key] = e

        atop_var = tk.BooleanVar(value=self.config["always_on_top"])
        tk.Checkbutton(
            win, text="Always on top", variable=atop_var,
            font=C["font"], fg=C["fg"], bg=C["bg"],
            selectcolor=C["bg"], activebackground=C["bg"],
            activeforeground=C["fg"],
        ).grid(row=len(fields), column=0, columnspan=2, sticky="w", padx=15, pady=4)

        def save():
            for key, e in entries.items():
                try:
                    val = int(e.get())
                    if val < 1:
                        raise ValueError
                    self.config[key] = val
                except ValueError:
                    messagebox.showerror("Invalid",
                                         f"Please enter a positive integer for {key}.",
                                         parent=win)
                    return
            self.config["always_on_top"] = atop_var.get()
            self._win.attributes("-topmost", self.config["always_on_top"])
            self._save_config()
            if self.state == "stopped":
                self._timer_var.set(f"{self.config['work']:02d}:00")
                self._update_canvas(0)
            win.destroy()

        _make_btn(win, "Save", C["green"], save).grid(
            row=len(fields) + 1, column=0, columnspan=2, pady=15)

    # ── lifecycle ─────────────────────────────────────────────────
    def _on_close(self):
        if self.running:
            if not messagebox.askyesno("Quit", "Timer is running. Quit anyway?"):
                return
        if self._timer_id:
            self._win.after_cancel(self._timer_id)
        self._win.destroy()

    def run(self):
        self._win.mainloop()


if __name__ == "__main__":
    PomodoroApp().run()
