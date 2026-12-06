"""Shared reader for VS Code-family extensions storing taskHistory.json."""

from __future__ import annotations

import json
import time
from pathlib import Path

from ..local_spend import format_spend
from ..model import ProviderSnapshot, UsageWindow
from ._app_data import editor_user_dirs
from .base import UsageProvider

_WEEK = 7 * 24 * 60 * 60
_FIVE_HOURS = 5 * 60 * 60

def extension_dirs(extension_id: str, home: Path | None = None) -> list[Path]:
    paths = (user / "globalStorage" / extension_id for user in editor_user_dirs(home))
    return [path for path in paths if path.is_dir()]


def summarize_task_history(
    history_path: Path,
    now: float | None = None,
) -> tuple[int, list[UsageWindow]]:
    """Return (total_tasks, 5h/7d UsageWindows) from a taskHistory.json file."""
    if not history_path.exists():
        return 0, []
    try:
        items = json.loads(history_path.read_text(encoding="utf-8", errors="ignore"))
    except (OSError, json.JSONDecodeError):
        return 0, []
    if not isinstance(items, list) or not items:
        return 0, []

    now_s = time.time() if now is None else now
    rows: list[tuple[float, float, int]] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        ts = item.get("ts") or item.get("timestamp") or 0
        try:
            ts_f = float(ts)
        except (TypeError, ValueError):
            ts_f = 0.0
        if ts_f > 10_000_000_000:
            ts_f /= 1000.0
        try:
            cost = float(item.get("totalCost") or 0.0)
        except (TypeError, ValueError):
            cost = 0.0
        tokens = 0
        for key in ("tokensIn", "tokensOut", "cacheWrites", "cacheReads"):
            try:
                tokens += int(item.get(key) or 0)
            except (TypeError, ValueError):
                pass
        rows.append((ts_f, cost, tokens))

    def rollup(since: float) -> tuple[float, int, int]:
        cost = 0.0
        tokens = 0
        count = 0
        for ts_f, r_cost, r_tok in rows:
            if ts_f < since:
                continue
            count += 1
            cost += r_cost
            tokens += r_tok
        return cost, tokens, count

    windows: list[UsageWindow] = []
    for key, label, span in (("session", "5h", _FIVE_HOURS), ("weekly", "7d", _WEEK)):
        cost, tokens, count = rollup(now_s - span)
        detail = format_spend(cost, tokens, count)
        if detail:
            windows.append(UsageWindow(key=key, label=label, detail=detail))
    return len(rows), windows


class TaskExtensionProvider(UsageProvider):
    """Base helper for Cline / Roo Code / Kilo Code."""

    id: str = ""
    name: str = ""
    mark: str = ""
    extension_id: str = ""
    alternate_extension_ids: tuple[str, ...] = ()
    extra_homes: tuple[str, ...] = ()

    def __init__(self, home: Path | None = None) -> None:
        self.home = home

    def _roots(self) -> list[Path]:
        roots = [
            path
            for extension in (self.extension_id, *self.alternate_extension_ids)
            for path in extension_dirs(extension, self.home)
        ]
        base = self.home or Path.home()
        for rel in self.extra_homes:
            cand = base / rel
            if cand.exists():
                roots.append(cand)
        return roots

    def detect(self) -> bool:
        return bool(self._roots())

    def read(self) -> ProviderSnapshot:
        roots = self._roots()
        all_windows: list[UsageWindow] = []
        total_tasks = 0
        for root in roots:
            tasks, windows = summarize_task_history(root / "state" / "taskHistory.json")
            total_tasks += tasks
            if windows and not all_windows:
                all_windows = windows
        if all_windows:
            return ProviderSnapshot(
                id=self.id,
                name=self.name,
                mark=self.mark,
                windows=all_windows,
                source=f"{self.name} 本地任务记录",
            )
        if total_tasks > 0:
            return ProviderSnapshot(
                id=self.id,
                name=self.name,
                mark=self.mark,
                note=f"{total_tasks} 个历史任务",
                source=f"{self.name} 本地任务记录",
            )
        return ProviderSnapshot(
            id=self.id,
            name=self.name,
            mark=self.mark,
            source="已安装，还没有任务记录",
        )
