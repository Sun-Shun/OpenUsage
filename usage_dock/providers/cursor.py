"""Cursor billing-period usage from the local account token."""

from __future__ import annotations

import sqlite3
import threading
import time
from pathlib import Path

from ..cache import generation, ttl
from ..keyring import read_secret_json
from ..model import ProviderSnapshot
from ..net import request_json
from ..quota import parse_cursor_period
from .base import UsageProvider

_USAGE_URL = "https://api2.cursor.sh/aiserver.v1.DashboardService/GetCurrentPeriodUsage"
_cache: tuple[int, float, ProviderSnapshot] | None = None
_token_cache: tuple[str, float] | None = None
_lock = threading.Lock()
_TOKEN_TTL = 120.0


def _read_access_token() -> str:
    secret = read_secret_json("cursor-credentials")
    if secret:
        token = secret.get("accessToken")
        if isinstance(token, str) and token.strip():
            return token.strip()
    db = Path.home() / ".config" / "Cursor" / "User" / "globalStorage" / "state.vscdb"
    if not db.exists():
        return ""
    con = None
    try:
        con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        row = con.execute(
            "SELECT value FROM ItemTable WHERE key = 'cursorAuth/accessToken'"
        ).fetchone()
    except sqlite3.Error:
        return ""
    finally:
        if con is not None:
            con.close()
    if not row or not row[0]:
        return ""
    value = row[0].decode("utf-8", "replace") if isinstance(row[0], bytes) else str(row[0])
    return value.strip().strip('"')


def _access_token(force: bool = False) -> str:
    global _token_cache
    now = time.time()
    if not force and _token_cache and now - _token_cache[1] < _TOKEN_TTL:
        return _token_cache[0]
    token = _read_access_token()
    if token:
        _token_cache = (token, now)
    else:
        _token_cache = None
    return token


def _plan_name() -> str | None:
    db = Path.home() / ".config" / "Cursor" / "User" / "globalStorage" / "state.vscdb"
    if not db.exists():
        return None
    con = None
    try:
        con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        row = con.execute(
            "SELECT value FROM ItemTable WHERE key = 'cursorAuth/stripeMembershipType'"
        ).fetchone()
    except sqlite3.Error:
        return None
    finally:
        if con is not None:
            con.close()
    if not row or not row[0]:
        return None
    value = row[0].decode("utf-8", "replace") if isinstance(row[0], bytes) else str(row[0])
    text = value.strip().strip('"')
    return text.capitalize() if text else None


class CursorProvider(UsageProvider):
    id = "cursor"
    name = "Cursor"
    mark = "▶"

    def detect(self) -> bool:
        return (Path.home() / ".cursor").exists() or bool(_access_token())

    def read(self) -> ProviderSnapshot:
        global _cache, _token_cache
        with _lock:
            now = time.time()
            if _cache and _cache[0] == generation() and now - _cache[1] < ttl():
                return _cache[2]
            plan = _plan_name()
            token = _access_token()
            if not token:
                snap = ProviderSnapshot(
                    id=self.id,
                    name=self.name,
                    mark=self.mark,
                    plan=plan,
                    source="已安装，没有可读的账户登录",
                )
                _cache = (generation(), time.time(), snap)
                return snap
            status, payload, error = request_json(
                _USAGE_URL,
                method="POST",
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json",
                    "Connect-Protocol-Version": "1",
                },
                body={},
            )
            if status in (401, 403):
                token = _access_token(force=True)
                if token:
                    status, payload, error = request_json(
                        _USAGE_URL,
                        method="POST",
                        headers={
                            "Authorization": f"Bearer {token}",
                            "Content-Type": "application/json",
                            "Connect-Protocol-Version": "1",
                        },
                        body={},
                    )
            windows = parse_cursor_period(payload) if status == 200 and isinstance(payload, dict) else []
            if windows:
                snap = ProviderSnapshot(
                    id=self.id,
                    name=self.name,
                    mark=self.mark,
                    plan=plan,
                    windows=windows,
                    source="Cursor 账户本周期用量",
                )
            else:
                snap = ProviderSnapshot(
                    id=self.id,
                    name=self.name,
                    mark=self.mark,
                    plan=plan,
                    error=error or f"HTTP {status}" if status else "网络失败",
                    source="读取账户用量失败",
                )
            _cache = (generation(), time.time(), snap)
            return snap


PROVIDER = CursorProvider()
