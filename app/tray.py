from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from pathlib import Path

import pystray
from PIL import Image, ImageDraw

_log = logging.getLogger(__name__)
_ICON_PATH = Path(__file__).parent.parent / "assets" / "icon.ico"


def _make_fallback_icon() -> Image.Image:
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.ellipse((4, 4, 60, 60), fill="#3fb950")
    return img


def _load_icon() -> Image.Image:
    if _ICON_PATH.exists():
        try:
            return Image.open(_ICON_PATH)
        except Exception:
            _log.warning("Failed to load icon.ico, using fallback")
    return _make_fallback_icon()


class Tray:
    def __init__(
        self,
        on_show: Callable[[], None],
        on_reload: Callable[[], None],
        on_open_log: Callable[[], None],
        on_quit: Callable[[], None],
    ) -> None:
        self._on_show = on_show
        self._on_reload = on_reload
        self._on_open_log = on_open_log
        self._on_quit = on_quit
        self._icon: pystray.Icon | None = None

    def run_detached(self) -> None:
        icon_image = _load_icon()
        menu = pystray.Menu(
            pystray.MenuItem("Show", self._on_show, default=True),
            pystray.MenuItem("Reload", self._on_reload),
            pystray.MenuItem("Open Log", self._on_open_log),
            pystray.MenuItem("Quit", self._on_quit),
        )
        self._icon = pystray.Icon("claude-limit-ui", icon_image, "Claude Limit", menu)
        thread = threading.Thread(target=self._icon.run, daemon=True, name="tray-thread")
        thread.start()

    def stop(self) -> None:
        if self._icon is not None:
            try:
                self._icon.stop()
            except Exception:
                _log.exception("Error stopping tray icon")
