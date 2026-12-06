"""Codex quota from the latest local session rollout.

Codex writes ``rate_limits`` into ``~/.codex/sessions/**/rollout-*.jsonl``.
The dock reads that file and does not open ``auth.json``.
"""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

from ..model import ProviderSnapshot
from ..present import windows_from_rate_limits
from .base import UsageProvider


def recent_rollouts(base: Path, max_days: int = 14) -> list[Path]:
    if not base.exists():
        return []
    candidates: list[Path] = list(base.glob("rollout-*.jsonl"))
    day_dirs: list[Path] = []
    years = sorted((p for p in base.iterdir() if p.is_dir() and p.name.isdigit()), reverse=True)
    for year in years:
        months = sorted((p for p in year.iterdir() if p.is_dir() and p.name.isdigit()), reverse=True)
        for month in months:
            days = sorted((p for p in month.iterdir() if p.is_dir() and p.name.isdigit()), reverse=True)
            for day in days:
                day_dirs.append(day)
                if len(day_dirs) >= max_days:
                    break
            if len(day_dirs) >= max_days:
                break
        if len(day_dirs) >= max_days:
            break
    for day in day_dirs:
        candidates.extend(day.glob("rollout-*.jsonl"))
    candidates.sort(key=lambda path: path.stat().st_mtime, reverse=True)
    return candidates


def newest_rollout(base: Path) -> Path | None:
    candidates = recent_rollouts(base)
    return candidates[0] if candidates else None


def tail_text(path: Path, limit: int = 500_000) -> str:
    size = path.stat().st_size
    with path.open("rb") as handle:
        if size > limit:
            handle.seek(size - limit)
        data = handle.read().decode("utf-8", "ignore")
    if size > limit:
        data = data.split("\n", 1)[-1]
    return data


def latest_rate_limits(text: str) -> dict | None:
    found: dict | None = None
    for line in text.splitlines():
        if "rate_limits" not in line and "used_percent" not in line:
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            continue
        payload = _find_rate_limits(obj)
        if payload:
            found = payload
    return found


def _node_has_percent(node: object) -> bool:
    return isinstance(node, dict) and any(
        key in node
        for key in ("used_percent", "usedPercent", "remaining_percent", "remainingPercent")
    )


def _find_rate_limits(obj: object, depth: int = 0) -> dict | None:
    if depth > 6 or not isinstance(obj, dict):
        return None
    limits = obj.get("rate_limits")
    if isinstance(limits, dict):
        return limits
    if any(_node_has_percent(obj.get(key)) for key in ("primary", "secondary", "individual_limit")):
        return obj
    found = None
    for value in obj.values():
        if isinstance(value, dict):
            found = _find_rate_limits(value, depth + 1) or found
    return found


def snapshot_from_file(path: Path) -> ProviderSnapshot:
    payload = latest_rate_limits(tail_text(path))
    plan = None
    windows = []
    if payload:
        raw_plan = payload.get("plan_type") or payload.get("planType")
        if isinstance(raw_plan, str) and raw_plan.strip():
            plan = raw_plan.strip().capitalize()
        windows = windows_from_rate_limits(payload)
    return ProviderSnapshot(
        id="codex",
        name="Codex",
        mark="⚙",
        plan=plan,
        windows=windows,
        source="~/.codex 会话记录" if windows else "已安装，会话里还没有配额",
    )


class CodexProvider(UsageProvider):
    id = "codex"
    name = "Codex"
    mark = "⚙"

    def __init__(self, home: Path | None = None) -> None:
        self.home = home or Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex").expanduser()

    def detect(self) -> bool:
        return self.home.is_dir() or bool(shutil.which("codex"))

    def read(self) -> ProviderSnapshot:
        candidates = recent_rollouts(self.home / "sessions") or recent_rollouts(
            self.home / "archived_sessions"
        )
        if not candidates:
            return ProviderSnapshot(
                id=self.id,
                name=self.name,
                mark=self.mark,
                source="已安装，还没有会话记录",
            )
        fallback: ProviderSnapshot | None = None
        for path in candidates[:6]:
            try:
                snap = snapshot_from_file(path)
            except OSError as exc:
                if fallback is None:
                    fallback = ProviderSnapshot(
                        id=self.id,
                        name=self.name,
                        mark=self.mark,
                        error=str(exc),
                        source="读取失败",
                    )
                continue
            snap.id = self.id
            snap.name = self.name
            snap.mark = self.mark
            if snap.windows:
                return snap
            if fallback is None:
                fallback = snap
        assert fallback is not None
        return fallback


PROVIDER = CodexProvider()
