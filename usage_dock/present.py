"""Formatting shared by the dock and tests. Matches Orca's usage presentation."""

from __future__ import annotations

from dataclasses import replace
import math
import re
import time

from .i18n import tr
from .model import ProviderSnapshot, UsageWindow

_COST_RE = re.compile(r"\$([0-9]+(?:\.[0-9]+)?)")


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
        return tr("刚刚")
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


def apply_budget(snap: ProviderSnapshot, budget: float | None) -> ProviderSnapshot:
    if budget is None or not math.isfinite(budget) or budget <= 0:
        return snap
    target_idx: int | None = None
    for idx, win in enumerate(snap.windows):
        if win.used_percent is not None or not win.detail:
            continue
        if _COST_RE.search(win.detail):
            if win.key == "weekly" or win.label == "7d":
                target_idx = idx
                break
            if target_idx is None:
                target_idx = idx
    if target_idx is not None:
        win = snap.windows[target_idx]
        match = _COST_RE.search(win.detail or "")
        if match:
            cost = float(match.group(1))
            pct = max(0.0, min(100.0, (cost / budget) * 100.0))
            budget_str = f"${int(round(budget))}" if abs(budget - round(budget)) < 0.005 else f"${budget:.2f}"
            new_detail = (win.detail or "").replace(match.group(0), f"{match.group(0)} / {budget_str}", 1)
            new_windows = list(snap.windows)
            new_windows[target_idx] = replace(win, used_percent=pct, detail=new_detail)
            return replace(snap, windows=new_windows)
    if not snap.windows and snap.note:
        match = _COST_RE.search(snap.note)
        if match:
            cost = float(match.group(1))
            pct = max(0.0, min(100.0, (cost / budget) * 100.0))
            budget_str = f"${int(round(budget))}" if abs(budget - round(budget)) < 0.005 else f"${budget:.2f}"
            new_detail = snap.note.replace(match.group(0), f"{match.group(0)} / {budget_str}", 1)
            return replace(snap, windows=[UsageWindow("budget", "预算", used_percent=pct, detail=new_detail)])
    return snap


def apply_budgets(snaps: list[ProviderSnapshot], budgets: dict[str, float] | None) -> list[ProviderSnapshot]:
    if not budgets:
        return snaps
    return [apply_budget(snap, budgets.get(snap.id)) for snap in snaps]


def apply_order(snaps: list[ProviderSnapshot], order: list[str] | None) -> list[ProviderSnapshot]:
    if not order:
        return sort_snapshots(snaps)
    rank = {provider_id: index for index, provider_id in enumerate(order)}

    def key(snap: ProviderSnapshot) -> tuple[int, bool, str]:
        provider = _account_group(snap.id)
        managed = provider != snap.id
        fallback = rank.get(provider, len(rank)) if managed else len(rank)
        return rank.get(snap.id, fallback), managed, (snap.account or snap.name).casefold()

    return sorted(snaps, key=key)


def sort_snapshots(snaps: list[ProviderSnapshot]) -> list[ProviderSnapshot]:
    def key(snap: ProviderSnapshot):
        has_meter = 0 if snap.worst_percent() >= 0 else 1
        has_note = 0 if snap.note else 1
        return (has_meter, -snap.worst_percent(), has_note, snap.name.lower())

    groups: dict[str, list[ProviderSnapshot]] = {}
    for snap in sorted(snaps, key=key):
        groups.setdefault(_account_group(snap.id), []).append(snap)
    for provider, group in groups.items():
        group.sort(key=lambda snap: (snap.id != provider, (snap.account or snap.name).casefold()))
    return [snap for group in groups.values() for snap in group]


def _account_group(ident: str) -> str:
    provider, _, _ = ident.partition(":")
    return provider if provider in {"codex", "claude"} else ident


def mini_layout(count: int, scale: int, columns: int = 0) -> tuple[int, int]:
    """A manual column preference survives changes in the number of accounts."""
    auto = 1 if count <= 1 else 2 if count in (2, 4) else 3 if count <= 9 else 4
    if not columns:
        columns = round(auto * scale / 100)
        if scale <= 80 and auto > 1:
            columns = min(auto - 1, columns)
    columns = min(max(1, count), max(1, columns))
    base = 40 if count <= 1 or count > 9 else 44 if count > 4 else 48
    return columns, 2 * round(base * scale / 200)


def resize_edge(x, y, width, height):
    """Widen the targets near corners without taking space from the title bar."""
    horizontal = "w" if x < 15 else "e" if x >= width - 15 else ""
    vertical = "n" if y < 15 else "s" if y >= height - 15 else ""
    if horizontal and vertical:
        return vertical + horizontal
    if min(x, width - x) <= 7:
        return horizontal
    if min(y, height - y) <= 7:
        return vertical
    return ""


def resize_bounds(edge, rect, dx, dy, minimum, maximum, quantum=1):
    """Clamp the moving edges, leaving the opposite edges stationary."""
    x, y, w, h = rect
    width, height = w, h
    if "e" in edge or "w" in edge:
        target = w + (dx if "e" in edge else -dx)
        units = max(math.ceil(minimum[0] / quantum), min(maximum[0] // quantum, round(target / quantum)))
        width = units * quantum
    if "n" in edge or "s" in edge:
        height = max(minimum[1], min(maximum[1], round(h + (dy if "s" in edge else -dy))))
    return (x + (w - width if "w" in edge else 0),
            y + (h - height if "n" in edge else 0), width, height)


def fit_rings(count: int, width: int, height: int) -> tuple[int, int, int]:
    """Largest readable complete grid. Scroll vertically at the smallest scale."""
    if count <= 1:
        scale = min(200, max(75, min((width - 28) * 100 // 112, (height - 18) * 100 // 40)))
        return 1, mini_layout(1, scale)[1], scale
    for scale in range(200, 74, -5):
        diameter = mini_layout(count, scale)[1]
        heading = max(16, round(18 * scale / 100)) + 4
        cell_width = max(diameter, math.ceil(32 * scale / 100))
        cell_height = diameter + max(15, math.ceil(16 * scale / 100)) + 2
        columns = min(count, max(1, (width - 10) // (cell_width + 10)))
        rows = math.ceil(count / columns)
        if 18 + heading + rows * cell_height + (rows - 1) * 7 <= height or scale == 75:
            return columns, diameter, scale


def strip_layout(count: int, width: int, height: int) -> tuple[int, int]:
    """Add rows when a taller strip can show more items without scrolling."""
    rows = min(max(1, count), max(1, (height - 11) // 26))
    # Aim for labelled cells, using extra rows only where the width needs them.
    columns = min(max(1, count), max(1, math.ceil(count / rows), (width - 48) // 126))
    if count:
        columns = math.ceil(count / math.ceil(count / columns))
    return columns, (width - 54 - 6 * (columns - 1)) // columns


def drop_index(heights: list[int], moving: int, top: float, spacing: int) -> int:
    """Compare the moving center to stable midpoints with the source gap removed."""
    center = top + heights[moving] / 2
    y = 0
    slot = 0
    for index, height in enumerate(heights):
        if index == moving:
            continue
        # Shift the threshold by half the moving height for equal travel either way.
        if center < y + (height + heights[moving] + spacing) / 2:
            break
        slot += 1
        y += height + spacing
    return slot


def summary_snapshot(snap: ProviderSnapshot, key: str | None) -> ProviderSnapshot:
    """Scope all summary renderers to one period without changing full cards."""
    if not key:
        return snap
    window = next((w for w in snap.windows if w.key == key), None)
    if window is None:
        # Never substitute another period's percentage for a pinned limit.
        return replace(snap, windows=[], note="所选用量暂未返回")
    return replace(snap, windows=[window])


def summary_window(snap: ProviderSnapshot) -> UsageWindow | None:
    """Use the same quota for the ring, its percentage and the strip."""
    return next((w for w in snap.windows if w.key == "total" and w.used_percent is not None), None) or snap.tightest()


def summary_value(snap: ProviderSnapshot, show_used: bool) -> tuple[str, str, str]:
    """One value per account. Independent quota periods cannot be added."""
    window = summary_window(snap)
    if window and window.used_percent is not None:
        value = f"{shown_percent(window.used_percent, show_used)}%"
        mode = tr("已用") if show_used else tr("剩余")
        return value, f"{tr(window.label)} {mode} {value}", tone(window.used_percent)

    if snap.id == "copilot" and snap.windows:
        counts = [re.match(r"(\d+) 个本地会话", w.detail or "") for w in snap.windows]
        count = sum(int(match[1]) for match in counts if match)
        if count:
            return f"{count}{tr('次')}", tr(f"{count} 个本地会话"), "muted"
    period = next((w for w in snap.windows if w.key == "weekly" and w.detail), window)
    detail = (period.detail if period else None) or snap.note or snap.error or "暂无用量"
    amount = detail.partition(" · ")[0].strip()
    count = re.match(r"^(\d+) 个.*(会话|任务)$", amount)
    if count:
        amount = count[1] + tr("项" if count[2] == "任务" else "次")
    if not re.match(r"^[$¥€]?\d", amount) or len(amount) > 14:
        amount = "—"
    return tr(amount), f"{tr(period.label)} {tr(detail)}" if period else tr(detail), "muted"


def chip_label(window: UsageWindow, show_used: bool) -> str:
    if window.used_percent is None:
        return window.detail or window.label
    percent = shown_percent(window.used_percent, show_used)
    return f"{percent}% {window.label}"


def card_windows(snap: ProviderSnapshot, show_all: bool) -> list[UsageWindow]:
    """Keep both Codex periods visible without changing the collapsed summary."""
    if snap.id.partition(":")[0] == "codex":
        periods = {w.label: w for w in snap.windows if w.label in ("5h", "wk")}
        if periods:
            rows = []
            for label in ("5h", "wk"):
                if label in periods:
                    rows.append(periods[label])
                elif (snap.plan or "").casefold() == "plus":
                    rows.append(UsageWindow("missing-" + label, label, detail=tr("未返回")))
            if show_all:
                rows.extend(w for w in snap.windows if w.label not in periods)
            return rows
    if show_all:
        return snap.windows
    headline = snap.tightest()
    return [headline] if headline else []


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
    minutes = node.get("window_minutes", node.get("windowMinutes", node.get("windowDurationMins")))
    try:
        minutes_f = float(minutes) if minutes is not None else None
    except (TypeError, ValueError):
        minutes_f = None
    label = label_for_minutes(minutes_f, fallback)
    # A weekly-only account can report its week in the primary slot.
    return UsageWindow(
        key={"5h": "session", "wk": "weekly", "30d": "monthly"}.get(label, key),
        label=label,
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
