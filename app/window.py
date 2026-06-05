from __future__ import annotations

import logging
import sys
import time
import tkinter as tk
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

try:
    from PIL import Image, ImageTk
    _PIL_AVAILABLE = True
except ImportError:
    _PIL_AVAILABLE = False

from app.api_client import LimitWindow, UsageData
from app.config import AppConfig, save_config

_log = logging.getLogger(__name__)

_BG = "#0d1117"
_HEADER_BG = "#161b22"
_TEXT = "#e6edf3"
_TEXT_DIM = "#8b949e"
_BAR_BG = "#30363d"
_GREEN = "#3fb950"
_YELLOW = "#d29922"
_RED = "#f85149"
_GRAY = "#484f58"

if sys.platform == "win32":
    _FONT_MONO = "Consolas"
    _FONT_UI = "Segoe UI"
elif sys.platform == "darwin":
    _FONT_MONO = "Menlo"
    _FONT_UI = "Helvetica Neue"
else:
    _FONT_MONO = "DejaVu Sans Mono"
    _FONT_UI = "DejaVu Sans"

_WIN_NAMES = ("five_hour", "seven_day", "seven_day_sonnet")
_WIN_LABELS = {"five_hour": "5h", "seven_day": "7d", "seven_day_sonnet": "7d·S"}
_BAR_W = 160
_BAR_H = 12


def _bar_color(util: float) -> str:
    if util < 85:
        return "#e0772e"
    return "#e5484d"


def _reset_label(win: LimitWindow) -> str:
    delta = win.resets_at - datetime.now(tz=win.resets_at.tzinfo)
    total_seconds = int(delta.total_seconds())
    if total_seconds <= 0:
        return "resetting…"
    total_minutes = total_seconds // 60
    hours = total_minutes // 60
    minutes = total_minutes % 60
    days = hours // 24
    remaining_hours = hours % 24
    if days >= 1:
        return f"in {days}d {remaining_hours}h"
    if hours >= 1:
        return f"in {hours}h {minutes}m"
    return f"in {total_minutes}m"


class _BarRow(tk.Frame):
    def __init__(self, parent: tk.Widget, label: str) -> None:
        super().__init__(parent, bg=_BG)

        tk.Label(
            self, text=label, fg=_TEXT_DIM, bg=_BG,
            width=5, anchor="w", font=(_FONT_MONO, 9),
        ).pack(side="left", padx=(0, 4))

        self._canvas = tk.Canvas(
            self, width=_BAR_W, height=_BAR_H, bg=_BG, highlightthickness=0,
        )
        self._canvas.pack(side="left")
        self._canvas.create_rectangle(0, 0, _BAR_W, _BAR_H, fill=_BAR_BG, outline="", tags="bg")
        self._fill_id = self._canvas.create_rectangle(0, 0, 0, _BAR_H, fill=_GRAY, outline="", tags="fill")

        self._pct_lbl = tk.Label(
            self, text="—%", fg=_TEXT, bg=_BG,
            width=5, anchor="e", font=(_FONT_MONO, 9),
        )
        self._pct_lbl.pack(side="left", padx=(4, 0))

        self._reset_lbl = tk.Label(
            self, text="", fg=_TEXT_DIM, bg=_BG,
            width=14, anchor="w", font=(_FONT_MONO, 8),
        )
        self._reset_lbl.pack(side="left", padx=(6, 0))

    def update_data(self, win: LimitWindow | None) -> None:
        if win is None:
            self._canvas.itemconfig(self._fill_id, fill=_GRAY)
            self._canvas.coords(self._fill_id, 0, 0, 0, _BAR_H)
            self._pct_lbl.config(text="—%")
            self._reset_lbl.config(text="")
            return
        util = max(0.0, min(100.0, win.utilization))
        fill_w = int(_BAR_W * util / 100)
        self._canvas.itemconfig(self._fill_id, fill=_bar_color(util))
        self._canvas.coords(self._fill_id, 0, 0, fill_w, _BAR_H)
        self._pct_lbl.config(text=f"{util:.0f}%")
        self._reset_lbl.config(text=_reset_label(win))


class FloatingWindow:
    def __init__(
        self,
        root: tk.Tk,
        cfg: AppConfig,
        on_reload: Callable[[], None],
        on_quit: Callable[[], None],
        on_settings: Callable[[], None],
        on_interval_change: Callable[[int], None] = lambda _: None,
    ) -> None:
        self._root = root
        self._cfg = cfg
        self._on_reload = on_reload
        self._on_quit = on_quit
        self._on_settings = on_settings
        self._on_interval_change = on_interval_change
        self._expanded = True
        self._dragging = False
        self._drag_start_x = 0
        self._drag_start_y = 0
        self._win_start_x = 0
        self._win_start_y = 0
        self._plan = "—"
        self._rows: dict[str, _BarRow] = {}
        self._last_status: str = "ok"
        self._next_poll_monotonic: float | None = None
        self._tick_id: str | None = None
        self._build_ui()

    def _load_header_icon(self) -> None:
        if not _PIL_AVAILABLE:
            return
        ico_path = Path(__file__).parent.parent / "assets" / "icon.ico"
        try:
            img = Image.open(ico_path).convert("RGBA").resize((18, 18), Image.LANCZOS)
            self._icon_img = ImageTk.PhotoImage(img)
            self._icon_lbl = tk.Label(
                self._header, image=self._icon_img,
                bg=_HEADER_BG, cursor="fleur", padx=6,
            )
            self._icon_lbl.pack(side="left")
        except Exception:
            _log.exception("Failed to load header icon")

    def _build_ui(self) -> None:
        root = self._root
        cfg = self._cfg

        root.overrideredirect(True)
        root.wm_attributes("-topmost", cfg.window.always_on_top)
        root.wm_attributes("-alpha", cfg.window.opacity)
        root.geometry(f"+{cfg.window.x}+{cfg.window.y}")
        root.update_idletasks()
        screen_w = root.winfo_screenwidth()
        screen_h = root.winfo_screenheight()
        win_w = root.winfo_width()
        win_h = root.winfo_height()
        if win_w > 1 and win_h > 1:
            new_x = max(0, min(cfg.window.x, max(0, screen_w - win_w)))
            new_y = max(0, min(cfg.window.y, max(0, screen_h - win_h)))
            if new_x != cfg.window.x or new_y != cfg.window.y:
                root.geometry(f"+{new_x}+{new_y}")
                cfg.window.x = new_x
                cfg.window.y = new_y
        root.configure(bg=_BG)
        root.resizable(False, False)

        self._header = tk.Frame(root, bg=_HEADER_BG, cursor="fleur")
        self._header.pack(fill="x")

        self._icon_img: ImageTk.PhotoImage | None = None
        self._icon_lbl: tk.Label | None = None
        self._load_header_icon()

        self._title_lbl = tk.Label(
            self._header, text="Claude · —", fg=_TEXT, bg=_HEADER_BG,
            font=(_FONT_UI, 10, "bold"), anchor="w",
            padx=4 if self._icon_lbl else 8,
        )
        self._title_lbl.pack(side="left", fill="x", expand=True)

        btn_quit = tk.Label(
            self._header, text="✕", fg=_TEXT_DIM, bg=_HEADER_BG,
            font=(_FONT_UI, 9), padx=6, cursor="hand2",
        )
        btn_quit.pack(side="right")
        btn_quit.bind("<ButtonRelease-1>", lambda e: self._on_quit())

        btn_min = tk.Label(
            self._header, text="─", fg=_TEXT_DIM, bg=_HEADER_BG,
            font=(_FONT_UI, 9), padx=6, cursor="hand2",
        )
        btn_min.pack(side="right")
        btn_min.bind("<ButtonRelease-1>", lambda e: self.hide())

        self._stale_lbl = tk.Label(
            self._header, text="⏳ rate-limited", fg=_TEXT_DIM, bg=_HEADER_BG,
            font=(_FONT_MONO, 8), padx=4,
        )
        # Not packed — shown/hidden dynamically in update_usage

        self._countdown_lbl = tk.Label(
            self._header, text="", fg=_TEXT_DIM, bg=_HEADER_BG,
            font=(_FONT_MONO, 8), padx=4,
        )
        self._countdown_lbl.pack(side="right")

        tk.Label(
            self._header, text="s", fg=_TEXT_DIM, bg=_HEADER_BG,
            font=(_FONT_MONO, 8),
        ).pack(side="right")

        self._interval_var = tk.StringVar(value=str(cfg.poll_interval))
        self._interval_spinbox = tk.Spinbox(
            self._header,
            from_=5, to=3600, width=4,
            font=(_FONT_MONO, 8),
            bg=_HEADER_BG, fg=_TEXT,
            buttonbackground=_HEADER_BG,
            insertbackground=_TEXT,
            relief="flat",
            highlightthickness=0,
            textvariable=self._interval_var,
        )
        self._interval_spinbox.pack(side="right", padx=(0, 2))
        self._interval_spinbox.bind("<Return>", self._commit_interval)
        self._interval_spinbox.bind("<FocusOut>", self._commit_interval)
        self._interval_spinbox.bind("<Button-3>", lambda e: "break")

        self._body = tk.Frame(root, bg=_BG, padx=8, pady=6)
        self._body.pack(fill="both", expand=True)

        self._offline_lbl = tk.Label(
            self._body, text="— offline —", fg=_TEXT_DIM, bg=_BG,
            font=(_FONT_MONO, 9), pady=4,
        )

        for name in _WIN_NAMES:
            self._rows[name] = _BarRow(self._body, _WIN_LABELS[name])

        self._show_rows()

        drag_targets = [self._header, self._title_lbl]
        if self._icon_lbl is not None:
            drag_targets.append(self._icon_lbl)
        for widget in drag_targets:
            widget.bind("<ButtonPress-1>", self._drag_start)
            widget.bind("<B1-Motion>", self._drag_motion)
            widget.bind("<ButtonRelease-1>", self._drag_release)
            widget.bind("<Double-Button-1>", self._toggle_expand)

        root.bind_all("<Button-3>", self._show_context_menu)

    def _show_rows(self) -> None:
        self._offline_lbl.pack_forget()
        for name in _WIN_NAMES:
            if name == "five_hour" or self._expanded:
                self._rows[name].pack(fill="x", pady=2)
            else:
                self._rows[name].pack_forget()

    def _drag_start(self, event: tk.Event) -> None:
        self._drag_start_x = event.x_root
        self._drag_start_y = event.y_root
        self._win_start_x = self._root.winfo_x()
        self._win_start_y = self._root.winfo_y()
        self._dragging = False

    def _drag_motion(self, event: tk.Event) -> None:
        dx = event.x_root - self._drag_start_x
        dy = event.y_root - self._drag_start_y
        if abs(dx) > 2 or abs(dy) > 2:
            self._dragging = True
        new_x = self._win_start_x + dx
        new_y = self._win_start_y + dy
        self._root.geometry(f"+{new_x}+{new_y}")

    def _drag_release(self, event: tk.Event) -> None:
        if not self._dragging:
            return
        self._dragging = False
        self._cfg.window.x = self._root.winfo_x()
        self._cfg.window.y = self._root.winfo_y()
        try:
            save_config(self._cfg)
        except Exception:
            _log.exception("Failed to save config after drag")

    def _toggle_expand(self, event: tk.Event) -> None:
        self._expanded = not self._expanded
        self._show_rows()

    def _show_context_menu(self, event: tk.Event) -> None:
        menu = tk.Menu(
            self._root, tearoff=0,
            bg=_HEADER_BG, fg=_TEXT,
            activebackground="#21262d", activeforeground=_TEXT,
        )
        menu.add_command(label="Settings", command=self._on_settings)
        menu.add_command(label="Reload", command=self._on_reload)
        menu.add_separator()
        menu.add_command(label="Quit", command=self._on_quit)
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def _commit_interval(self, event: tk.Event) -> None:
        raw = self._interval_var.get()
        try:
            val = max(5, min(3600, int(raw)))
        except ValueError:
            self._interval_var.set(str(self._cfg.poll_interval))
            return
        self._interval_var.set(str(val))
        if val == self._cfg.poll_interval:
            return
        self._cfg.poll_interval = val
        try:
            save_config(self._cfg)
        except Exception:
            _log.exception("Failed to save config after interval change")
        self._on_interval_change(val)

    def set_next_poll(self, seconds: float) -> None:
        self._next_poll_monotonic = time.monotonic() + seconds
        if self._tick_id is None:
            self._tick_countdown()

    def _tick_countdown(self) -> None:
        if self._next_poll_monotonic is None:
            self._countdown_lbl.config(text="")
        else:
            remaining = self._next_poll_monotonic - time.monotonic()
            if remaining <= 0:
                text = "↻ …"
            else:
                prefix = "⌛ retry " if self._last_status == "rate_limited" else "↻ "
                if remaining >= 60:
                    m = int(remaining) // 60
                    s = int(remaining) % 60
                    text = f"{prefix}{m}:{s:02d}"
                else:
                    text = f"{prefix}{int(remaining)}s"
            self._countdown_lbl.config(text=text)
        self._tick_id = self._root.after(1000, self._tick_countdown)

    def update_usage(self, data: UsageData | None) -> None:
        if data is None:
            self._last_status = "offline"
            self._stale_lbl.pack_forget()
            for name in _WIN_NAMES:
                self._rows[name].pack_forget()
            self._offline_lbl.config(text="— offline —")
            self._offline_lbl.pack()
            return

        self._last_status = data.status
        if data.status == "rate_limited":
            self._stale_lbl.pack(side="right", padx=(0, 2))
            if not data.windows:
                # cold-start 429 — no cached data yet
                for name in _WIN_NAMES:
                    self._rows[name].pack_forget()
                self._offline_lbl.config(text="⏳ rate-limited")
                self._offline_lbl.pack()
                return
            # cached windows available — render bars with stale badge
            self._plan = data.plan
            self._title_lbl.config(text=f"Claude · {data.plan}")
            self._offline_lbl.pack_forget()
            win_map = {w.name: w for w in data.windows}
            for name in _WIN_NAMES:
                self._rows[name].update_data(win_map.get(name))
            self._show_rows()
            return

        # status == "ok" — fresh data
        self._stale_lbl.pack_forget()
        self._plan = data.plan
        self._title_lbl.config(text=f"Claude · {data.plan}")
        self._offline_lbl.pack_forget()
        win_map = {w.name: w for w in data.windows}
        for name in _WIN_NAMES:
            self._rows[name].update_data(win_map.get(name))
        self._show_rows()

    def show(self) -> None:
        self._root.deiconify()
        self._root.lift()

    def hide(self) -> None:
        self._root.withdraw()
