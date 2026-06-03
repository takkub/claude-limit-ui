from __future__ import annotations

import logging
import tkinter as tk

from app.config import config_path, load_config, log_path
from app.platform_dirs import open_path
from app.poller import Poller
from app.tray import Tray
from app.window import FloatingWindow

_log = logging.getLogger(__name__)


def main() -> None:
    cfg = load_config()
    root = tk.Tk()

    def quit_app() -> None:
        poller.stop()
        tray.stop()
        root.after(0, root.destroy)

    def open_settings() -> None:
        try:
            open_path(config_path())
        except Exception:
            _log.exception("Failed to open settings file")

    def open_log() -> None:
        try:
            open_path(log_path())
        except Exception:
            _log.exception("Failed to open log file")

    window = FloatingWindow(
        root, cfg,
        on_reload=lambda: poller.poll_now(),
        on_quit=quit_app,
        on_settings=open_settings,
        on_interval_change=lambda s: poller.set_interval(s),
    )
    poller = Poller(
        cfg.poll_interval,
        on_update=lambda d: root.after(0, window.update_usage, d),
        on_schedule=lambda s: root.after(0, window.set_next_poll, s),
    )
    tray = Tray(
        on_show=lambda: root.after(0, window.show),
        on_reload=lambda: poller.poll_now(),
        on_open_log=open_log,
        on_quit=lambda: root.after(0, quit_app),
    )
    poller.start()
    tray.run_detached()
    root.mainloop()


if __name__ == "__main__":
    main()
