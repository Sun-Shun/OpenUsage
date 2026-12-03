"""Formatting shared by the dock and tests. Matches Orca's usage presentation."""

from __future__ import annotations

import math
import time

from .model import ProviderSnapshot, UsageWindow


def clamp_round(value: float) -> int:
    """Round half away from zero, then clamp to 0–100. Same number drives label and fill."""
    if not math.isfinite(value):
        return 0
    rounded = int(math.floor(float(value) + 0.5))
    return max(0, min(100, rounded))


def tone(used_percent: float | None) -> str:
    if used_percent is None:
        return "muted"
    used = clamp_round(used_percent)
    if used >= 90:
        return "red"
    if used >= 80:
        return "yellow"
    return "green"


def shown_percent(used_percent: float, show_used: bool) -> int:
    used = clamp_round(used_percent)
    return used if show_used else 100 - used


def fill_fraction(used_percent: float, show_used: bool) -> float:
    return shown_percent(used_percent, show_used) / 100.0


def label_for_minutes(minutes: float | None, fallback: str) -> str:
    if minutes is None:
        return fallback
    try:
        minutes = float(minutes)
    except (TypeError, ValueError):
        return fallback
    if not math.isfinite(minutes) or minutes <= 0:
        return fallback
    known = (
        (300, "5h"),
        (10080, "wk"),
        (43200, "30d"),
    )
    for target, label in known:
        if abs(minutes - target) <= 1:
            return label
    if minutes < 90:
        return f"{int(round(minutes))}m"
    if minutes < 60 * 36:
        return f"{int(round(minutes / 60))}h"
    return f"{int(round(minutes / 1440))}d"


def _as_unix(ts: float) -> float:
    if ts > 10_000_000_000:
        return ts / 1000.0
    return ts


def format_remaining(resets_at: float | None, now: float | None = None) -> str | None:
    if resets_at is None:
        return None
    try:
        ts = _as_unix(float(resets_at))
    except (TypeError, ValueError):
        return None
    if not math.isfinite(ts):
        return None
    now = time.time() if now is None else now
    delta = int(ts - now)
    if delta <= 30:
        return "刚刚"
    minutes, _seconds = divmod(delta, 60)
    hours, minutes = divmod(minutes, 60)
    days, hours = divmod(hours, 24)
    if days:
        return f"{days}d {hours}h"
    if hours:
        return f"{hours}h {minutes}m"
    return f"{minutes}m"


def has_usage(snap: ProviderSnapshot) -> bool:
    if any(w.used_percent is not None or (w.detail and w.detail.strip()) for w in snap.windows):
        return True
    return bool((snap.note and snap.note.strip()) or (snap.error and snap.error.strip()))


def apply_order(snaps: list[ProviderSnapshot], order: list[str] | None) -> list[ProviderSnapshot]:
    if not order:
        return sort_snapshots(snaps)
    rank = {provider_id: index for index, provider_id in enumerate(order)}
    return sorted(snaps, key=lambda snap: (rank.get(snap.id, len(rank)), snap.name.lower()))


def sort_snapshots(snaps: list[ProviderSnapshot]) -> list[ProviderSnapshot]:
    def key(snap: ProviderSnapshot):
        has_meter = 0 if snap.worst_percent() >= 0 else 1
        has_note = 0 if snap.note else 1
        return (has_meter, -snap.worst_percent(), has_note, snap.name.lower())

    return sorted(snaps, key=key)


def chip_label(window: UsageWindow, show_used: bool) -> str:
    if window.used_percent is None:
        return window.detail or window.label
    percent = shown_percent(window.used_percent, show_used)
    return f"{percent}% {window.label}"


def window_from_limit(node: object, key: str, fallback: str) -> UsageWindow | None:
    if not isinstance(node, dict):
        return None
    used = node.get("used_percent", node.get("usedPercent"))
    if used is None:
        remaining = node.get("remaining_percent", node.get("remainingPercent"))
        if remaining is None:
            return None
        try:
            used = 100 - float(remaining)
        except (TypeError, ValueError):
            return None
    try:
        used_f = float(used)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(used_f):
        return None
    resets = node.get("resets_at", node.get("resetsAt"))
    try:
        resets_f = float(resets) if resets is not None else None
    except (TypeError, ValueError):
        resets_f = None
    minutes = node.get("window_minutes", node.get("windowMinutes"))
    try:
        minutes_f = float(minutes) if minutes is not None else None
    except (TypeError, ValueError):
        minutes_f = None
    return UsageWindow(
        key=key,
        label=label_for_minutes(minutes_f, fallback),
        used_percent=used_f,
        resets_at=resets_f,
    )


def windows_from_rate_limits(payload: dict) -> list[UsageWindow]:
    windows: list[UsageWindow] = []
    primary = window_from_limit(payload.get("primary"), "session", "5h")
    secondary = window_from_limit(payload.get("secondary"), "weekly", "wk")
    if primary:
        windows.append(primary)
    if secondary:
        windows.append(secondary)
    if windows:
        return windows
    monthly = window_from_limit(
        payload.get("individual_limit") or payload.get("individualLimit"),
        "monthly",
        "30d",
    )
    if monthly:
        windows.append(monthly)
    return windows
