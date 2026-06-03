from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

import re
import shutil
import subprocess

import httpx

from app.platform_dirs import user_data_dir

_CRED_PATH = Path.home() / ".claude" / ".credentials.json"
_USAGE_URL = "https://api.anthropic.com/api/oauth/usage"
_TOKEN_URL = "https://console.anthropic.com/v1/oauth/token"
_CLIENT_ID = "9d1c250a-e61b-44d9-88ed-5944d1962f5e"
_HEADERS_BASE = {
    "anthropic-beta": "oauth-2025-04-20",
    "x-app": "cli",
}
_TIMEOUT = httpx.Timeout(connect=5.0, read=10.0, write=10.0, pool=5.0)
_DEFAULT_USER_AGENT = "claude-cli/2.1.146 (external, cli)"
_cached_ua: str | None = None


def _detect_cli_version() -> str | None:
    try:
        exe = shutil.which("claude")
        if not exe:
            return None
        result = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=5)
        match = re.search(r"(\d+\.\d+\.\d+)", result.stdout)
        return match.group(1) if match else None
    except Exception:
        return None


def _resolve_user_agent() -> str:
    global _cached_ua
    if _cached_ua is not None:
        return _cached_ua
    ver = _detect_cli_version()
    _cached_ua = f"claude-cli/{ver} (external, cli)" if ver else _DEFAULT_USER_AGENT
    return _cached_ua

_log = logging.getLogger(__name__)


class RateLimited(Exception):
    def __init__(self, retry_after: float | None) -> None:
        super().__init__(f"HTTP 429 — retry after {retry_after}s")
        self.retry_after: float | None = retry_after


def _parse_retry_after(value: str | None) -> float | None:
    if not value:
        return None
    try:
        return float(int(value.strip()))
    except ValueError:
        pass
    try:
        dt = parsedate_to_datetime(value)
        delta = (dt - datetime.now(tz=timezone.utc)).total_seconds()
        return max(0.0, delta)
    except Exception:
        return None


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
class LimitWindow:
    name: str
    utilization: float
    resets_at: datetime


@dataclass
class UsageData:
    plan: str
    windows: list[LimitWindow]
    extra_usage_enabled: bool
    status: str = "ok"
    fetched_at: datetime | None = None


def _plan_label(subscription_type: str | None, rate_limit_tier: str | None) -> str:
    sub = (subscription_type or "").lower().strip()
    tier = (rate_limit_tier or "").lower().strip()
    if "max" in tier and "20x" in tier:
        return "Max 20x"
    if "max" in tier and "5x" in tier:
        return "Max 5x"
    if "pro" in tier:
        return "Pro"
    if "free" in tier:
        return "Free"
    if sub == "max":
        return "Max"
    return subscription_type.title() if subscription_type and subscription_type.strip() else "Unknown"


def _normalize_creds(raw: dict) -> dict:
    creds = raw.get("claudeAiOauth") or raw.get("claudeAiOauthAccount") or raw
    exp = creds.get("expiresAt") or creds.get("expires_at") or 0
    if exp > 1e12:
        exp = int(exp) // 1000
    subscription_type: str | None = creds.get("subscriptionType")
    rate_limit_tier: str | None = creds.get("rateLimitTier")
    return {
        "access_token": creds.get("accessToken") or creds.get("access_token"),
        "refresh_token": creds.get("refreshToken") or creds.get("refresh_token"),
        "expires_at": int(exp),
        "plan": _plan_label(subscription_type, rate_limit_tier),
    }


def _write_refreshed_token(
    raw: dict,
    new_access_token: str,
    new_refresh_token: str | None,
    expires_in: int,
) -> None:
    new_expires_at_ms = int((datetime.now(tz=timezone.utc).timestamp() + expires_in) * 1000)
    if "claudeAiOauth" in raw:
        raw["claudeAiOauth"]["accessToken"] = new_access_token
        if new_refresh_token:
            raw["claudeAiOauth"]["refreshToken"] = new_refresh_token
        raw["claudeAiOauth"]["expiresAt"] = new_expires_at_ms
    elif "claudeAiOauthAccount" in raw:
        raw["claudeAiOauthAccount"]["access_token"] = new_access_token
        if new_refresh_token:
            raw["claudeAiOauthAccount"]["refresh_token"] = new_refresh_token
        raw["claudeAiOauthAccount"]["expires_at"] = new_expires_at_ms // 1000
    else:
        raw["access_token"] = new_access_token
        if new_refresh_token:
            raw["refresh_token"] = new_refresh_token
        raw["expires_at"] = new_expires_at_ms // 1000
    _CRED_PATH.write_text(json.dumps(raw, indent=2), encoding="utf-8")


def _refresh_and_persist(raw: dict, refresh_token: str) -> str:
    resp = httpx.post(
        _TOKEN_URL,
        data={
            "grant_type": "refresh_token",
            "refresh_token": refresh_token,
            "client_id": _CLIENT_ID,
        },
        timeout=_TIMEOUT,
    )
    resp.raise_for_status()
    token_data = resp.json()
    new_access_token: str = token_data["access_token"]
    new_refresh_token: str | None = token_data.get("refresh_token")
    expires_in: int = int(token_data.get("expires_in", 3600))
    _write_refreshed_token(raw, new_access_token, new_refresh_token, expires_in)
    return new_access_token


def _parse_window(name: str, obj: dict | None) -> LimitWindow | None:
    if not obj or obj.get("resets_at") is None:
        return None
    return LimitWindow(
        name=name,
        utilization=float(obj.get("utilization") or 0.0),
        resets_at=datetime.fromisoformat(obj["resets_at"]),
    )


def fetch_usage() -> UsageData | None:
    _setup_logging()
    try:
        raw = json.loads(_CRED_PATH.read_text(encoding="utf-8"))
        creds = _normalize_creds(raw)
        token: str | None = creds["access_token"]
        if not token:
            _log.error("No access token found in credentials file")
            return None
        now_ts = datetime.now(tz=timezone.utc).timestamp()
        if creds["expires_at"] <= now_ts + 300:
            rt: str | None = creds["refresh_token"]
            if not rt:
                _log.error("Token expired and no refresh token available")
                return None
            _log.info("Token near expiry, refreshing")
            token = _refresh_and_persist(raw, rt)
        resp = httpx.get(
            _USAGE_URL,
            headers={**_HEADERS_BASE, "user-agent": _resolve_user_agent(), "Authorization": f"Bearer {token}"},
            timeout=_TIMEOUT,
        )
        resp.raise_for_status()
        data = resp.json()
        windows = [
            w
            for name in ("five_hour", "seven_day", "seven_day_sonnet")
            if (w := _parse_window(name, data.get(name))) is not None
        ]
        return UsageData(
            plan=creds["plan"],
            windows=windows,
            extra_usage_enabled=bool((data.get("extra_usage") or {}).get("is_enabled")),
            status="ok",
            fetched_at=datetime.now(tz=timezone.utc),
        )
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code == 429:
            retry_after = _parse_retry_after(exc.response.headers.get("Retry-After"))
            raise RateLimited(retry_after) from exc
        _log.error("HTTP %s from usage API", exc.response.status_code)
    except httpx.RequestError as exc:
        _log.error("Network error fetching usage: %s", type(exc).__name__)
    except Exception as exc:
        _log.error("Unexpected error in fetch_usage: %s", type(exc).__name__)
    return None
