"""Usage totals already recorded by the local cc-switch proxy."""

from __future__ import annotations

import sqlite3
import time
from pathlib import Path

from .model import UsageWindow

_FIVE_HOURS = 5 * 60 * 60
_WEEK = 7 * 24 * 60 * 60


def default_db() -> Path:
    return Path.home() / ".cc-switch" / "cc-switch.db"


def _money(cost: float) -> str:
    if cost <= 0:
        return ""
    if cost < 0.01:
        return f"${cost:.4f}"
    return f"${cost:.2f}"


def _tokens(count: int) -> str:
    if count >= 1_000_000:
        return f"{count / 1_000_000:.1f}M tok"
    if count >= 1000:
        return f"{count / 1000:.1f}k tok"
    if count > 0:
        return f"{count} tok"
    return ""


def format_spend(cost: float, tokens: int, requests: int) -> str:
    parts = [part for part in (_money(cost), _tokens(tokens)) if part]
    if not parts and requests:
        return f"{requests} 次"
    return " · ".join(parts)


def spend_windows(
    app_type: str,
    *,
    db_path: Path | None = None,
    now: float | None = None,
) -> list[UsageWindow]:
    path = db_path or default_db()
    if not path.exists():
        return []
    now = time.time() if now is None else now
    try:
        con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    except sqlite3.Error:
        return []
    try:
        rows = con.execute(
            """
            SELECT created_at,
                   COALESCE(total_cost_usd, 0),
                   COALESCE(input_tokens, 0),
                   COALESCE(output_tokens, 0),
                   COALESCE(cache_read_tokens, 0),
                   COALESCE(cache_creation_tokens, 0)
            FROM proxy_request_logs
            WHERE app_type = ? AND created_at >= ?
            """,
            (app_type, now - _WEEK),
        ).fetchall()
    except sqlite3.Error:
        return []
    finally:
        con.close()

    def rollup(since: float) -> tuple[float, int, int]:
        cost = 0.0
        tokens = 0
        count = 0
        for created, row_cost, inp, out, cache_read, cache_create in rows:
            try:
                stamp = float(created)
            except (TypeError, ValueError):
                continue
            if stamp < since:
                continue
            count += 1
            try:
                cost += float(row_cost or 0)
            except (TypeError, ValueError):
                pass
            for value in (inp, out, cache_read, cache_create):
                try:
                    tokens += int(value or 0)
                except (TypeError, ValueError):
                    pass
        return cost, tokens, count

    windows: list[UsageWindow] = []
    for key, label, seconds in (("session", "5h", _FIVE_HOURS), ("weekly", "7d", _WEEK)):
        cost, tokens, count = rollup(now - seconds)
        detail = format_spend(cost, tokens, count)
        if not detail:
            continue
        windows.append(UsageWindow(key=key, label=label, detail=detail))
    return windows


def current_provider_name(app_type: str, db_path: Path | None = None) -> str | None:
    path = db_path or default_db()
    if not path.exists():
        return None
    con = None
    try:
        con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        row = con.execute(
            "SELECT name FROM providers WHERE app_type = ? AND is_current = 1 LIMIT 1",
            (app_type,),
        ).fetchone()
    except sqlite3.Error:
        return None
    finally:
        if con is not None:
            con.close()
    if not row or not row[0] or row[0] == "default":
        return None
    return str(row[0])
