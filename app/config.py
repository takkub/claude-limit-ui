from __future__ import annotations

import logging
import tomllib
from dataclasses import dataclass
from pathlib import Path

from app.platform_dirs import user_data_dir

_log = logging.getLogger(__name__)


def _setup_logging() -> None:
    if _log.handlers:
        return
    log_dir = user_data_dir()
    log_dir.mkdir(parents=True, exist_ok=True)
    handler = logging.FileHandler(log_dir / "app.log", encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    _log.addHandler(handler)
    _log.setLevel(logging.DEBUG)


@dataclass
class WindowConfig:
    x: int = 100
    y: int = 100
    opacity: float = 0.92
    always_on_top: bool = True
    theme: str = "dark"


@dataclass
class AppConfig:
    window: WindowConfig
    poll_interval: int = 120


def log_path() -> Path:
    return user_data_dir() / "app.log"


def config_path() -> Path:
    return user_data_dir() / "config.toml"


def _default_toml() -> str:
    return (
        "[window]\n"
        "x = 100\n"
        "y = 100\n"
        "opacity = 0.92\n"
        "always_on_top = true\n"
        'theme = "dark"\n'
        "\n"
        "[poll]\n"
        "interval = 120\n"
    )


def load_config() -> AppConfig:
    _setup_logging()
    path = config_path()
    if not path.exists():
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(_default_toml(), encoding="utf-8")
            _log.info("Created default config at %s", path)
        except Exception as exc:
            _log.error("Failed to write default config: %s", exc)
        return AppConfig(window=WindowConfig())
    try:
        with open(path, "rb") as f:
            data = tomllib.load(f)
        win = data.get("window", {})
        poll = data.get("poll", {})
        window_cfg = WindowConfig(
            x=int(win.get("x", 100)),
            y=int(win.get("y", 100)),
            opacity=float(win.get("opacity", 0.92)),
            always_on_top=bool(win.get("always_on_top", True)),
            theme=str(win.get("theme", "dark")),
        )
        return AppConfig(
            window=window_cfg,
            poll_interval=int(poll.get("interval", 120)),
        )
    except Exception as exc:
        _log.error("Failed to load config from %s: %s", path, exc)
        return AppConfig(window=WindowConfig())


def save_config(cfg: AppConfig) -> None:
    _setup_logging()
    path = config_path()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        w = cfg.window
        always_on_top_str = "true" if w.always_on_top else "false"
        toml_text = (
            "[window]\n"
            f"x = {w.x}\n"
            f"y = {w.y}\n"
            f"opacity = {w.opacity}\n"
            f"always_on_top = {always_on_top_str}\n"
            f'theme = "{w.theme}"\n'
            "\n"
            "[poll]\n"
            f"interval = {cfg.poll_interval}\n"
        )
        path.write_text(toml_text, encoding="utf-8")
    except Exception as exc:
        _log.error("Failed to save config to %s: %s", path, exc)
