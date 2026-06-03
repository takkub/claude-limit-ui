from __future__ import annotations

import dataclasses
import logging
import random
import threading
from collections.abc import Callable
from datetime import datetime

from app.api_client import LimitWindow, RateLimited, UsageData, fetch_usage
from app.platform_dirs import user_data_dir

_log = logging.getLogger(__name__)

_WINDOW_LABEL: dict[str, str] = {
    "five_hour": "5h",
    "seven_day": "7d",
    "seven_day_sonnet": "7dS",
}


def _format_summary(data: UsageData) -> str:
    parts: list[str] = []
    reset5h: datetime | None = None
    for w in data.windows:
        label = _WINDOW_LABEL.get(w.name, w.name)
        pct = round(w.utilization)
        parts.append(f"{label} {pct}%")
        if w.name == "five_hour":
            reset5h = w.resets_at
    summary = " · ".join(parts)
    if reset5h is not None:
        summary += f" (+reset5h {reset5h.astimezone().strftime('%H:%M')})"
    return summary


def _setup_logging() -> None:
    if _log.handlers:
        return
    log_dir = user_data_dir()
    log_dir.mkdir(parents=True, exist_ok=True)
    handler = logging.FileHandler(log_dir / "app.log", encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    _log.addHandler(handler)
    _log.setLevel(logging.DEBUG)


class Poller:
    def __init__(
        self,
        interval_s: int,
        on_update: Callable[[UsageData | None], None],
        on_schedule: Callable[[float], None] | None = None,
    ) -> None:
        _setup_logging()
        self._interval_s = interval_s
        self._on_update = on_update
        self._on_schedule = on_schedule
        self._timer: threading.Timer | None = None
        self._lock = threading.Lock()
        self._running = False
        self._last_data: UsageData | None = None

    def start(self) -> None:
        self._running = True
        t = threading.Thread(target=self._do_poll, daemon=True)
        t.start()

    def stop(self) -> None:
        self._running = False
        with self._lock:
            if self._timer is not None:
                self._timer.cancel()
                self._timer = None

    def poll_now(self) -> None:
        with self._lock:
            if self._timer is not None:
                self._timer.cancel()
                self._timer = None
        t = threading.Thread(target=self._do_poll, daemon=True)
        t.start()

    def set_interval(self, seconds: int) -> None:
        with self._lock:
            self._interval_s = seconds
            if self._timer is not None:
                self._timer.cancel()
                self._timer = None
        t = threading.Thread(target=self._do_poll, daemon=True)
        t.start()

    def _schedule_next(self, delay: float | None = None) -> None:
        if not self._running:
            return
        with self._lock:
            if self._running:
                if delay is None:
                    jitter = random.uniform(0, min(self._interval_s * 0.2, 10))
                    actual_delay = self._interval_s + jitter
                else:
                    actual_delay = delay
                if self._on_schedule is not None:
                    self._on_schedule(actual_delay)
                self._timer = threading.Timer(actual_delay, self._do_poll)
                self._timer.daemon = True
                self._timer.start()

    def _emit(self, data: UsageData | None) -> None:
        try:
            self._on_update(data)
        except Exception as exc:
            _log.error("Error in on_update callback: %s", exc)

    def _do_poll(self) -> None:
        try:
            data = fetch_usage()
            if data is not None:
                self._last_data = data
                self._emit(data)
                _log.info("poll OK · %s · %s", data.plan, _format_summary(data))
            else:
                _log.warning("poll FAILED · showing %s", "last-known" if self._last_data else "offline")
                self._emit(self._last_data)
            self._schedule_next()
        except RateLimited as e:
            backoff = max(e.retry_after if e.retry_after is not None else 0.0, 300.0)
            _log.warning("poll 429 RATE-LIMITED · backoff %.0fs · showing last-known", backoff)
            if self._last_data is not None:
                stale = dataclasses.replace(self._last_data, status="rate_limited")
            else:
                stale = UsageData(
                    plan="—",
                    windows=[],
                    extra_usage_enabled=False,
                    status="rate_limited",
                    fetched_at=None,
                )
            self._emit(stale)
            self._schedule_next(delay=backoff)
        except Exception as exc:
            _log.error("Unhandled error in poll: %s", exc)
            self._emit(self._last_data)
            self._schedule_next()
