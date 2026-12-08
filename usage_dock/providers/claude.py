"""Claude usage.

The current account is the Zhipu GLM plan selected in cc-switch. Quota comes
from Zhipu's monitor API when that plan exists. Otherwise the dock shows the
5-hour and 7-day totals already logged by the local proxy, then transcript
counters.
"""

from __future__ import annotations

import json
import os
import threading
import time
from dataclasses import replace
from pathlib import Path

from ..cache import generation, ttl
from ..local_spend import current_provider_name, spend_windows
from ..model import ProviderSnapshot, UsageWindow
from ..net import request_json
from ..present import window_from_limit, windows_from_rate_limits
from ..quota import parse_zhipu_quota
from .base import UsageProvider

_ZHIPU_QUOTA = "https://open.bigmodel.cn/api/monitor/usage/quota/limit"
_cache: tuple[int, float, list[UsageWindow]] | None = None
_lock = threading.Lock()


def _format_tokens(count: int) -> str:
    if count >= 1_000_000:
        return f"{count / 1_000_000:.1f}M tok"
    if count >= 1000:
        return f"{count / 1000:.1f}k tok"
    return f"{count} tok"


def _format_cost(cost: float) -> str:
    if cost <= 0:
        return ""
    if cost < 0.01:
        return f"${cost:.4f}"
    return f"${cost:.2f}"


def summarize_transcript(path: Path) -> tuple[float, int, list[UsageWindow]]:
    cost = 0.0
    tokens = 0
    windows: list[UsageWindow] = []
    with path.open("r", encoding="utf-8", errors="ignore") as handle:
        for line in handle:
            if (
                "cost-state" not in line
                and '"usage"' not in line
                and "rate_limits" not in line
                and "used_percent" not in line
            ):
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(obj, dict):
                continue
            if obj.get("type") == "cost-state":
                try:
                    cost = float(obj.get("totalCostUSD") or 0)
                except (TypeError, ValueError):
                    pass
            message = obj.get("message")
            usage = message.get("usage") if isinstance(message, dict) else None
            if isinstance(usage, dict):
                for key in ("input_tokens", "output_tokens"):
                    try:
                        tokens += int(usage.get(key) or 0)
                    except (TypeError, ValueError):
                        pass
            payload = obj.get("rate_limits")
            if isinstance(payload, dict):
                parsed = windows_from_rate_limits(payload)
                if not parsed:
                    for field, key, label in (("five_hour", "session", "5h"), ("seven_day", "weekly", "wk")):
                        item = payload.get(field)
                        if isinstance(item, dict):
                            window = window_from_limit({**item, "used_percent": item.get("used_percentage")}, key, label)
                            if window:
                                parsed.append(window)
                if parsed:
                    windows = parsed
    return cost, tokens, windows


def recent_transcripts(projects: Path, limit: int = 6) -> list[Path]:
    if not projects.exists():
        return []
    files = [path for path in projects.rglob("*.jsonl") if path.is_file()]
    files.sort(key=lambda path: path.stat().st_mtime, reverse=True)
    return files[:limit]


def _zhipu_key() -> str:
    db = Path.home() / ".cc-switch" / "cc-switch.db"
    if db.exists():
        import sqlite3

        con = None
        row = None
        try:
            con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
            row = con.execute(
                "SELECT settings_config FROM providers WHERE app_type = 'claude' AND is_current = 1 LIMIT 1"
            ).fetchone()
        except sqlite3.Error:
            row = None
        finally:
            if con is not None:
                con.close()
        if row and row[0]:
            try:
                config = json.loads(row[0])
                key = (config.get("env") or {}).get("ANTHROPIC_AUTH_TOKEN")
                if isinstance(key, str) and key.strip():
                    return key.strip()
            except json.JSONDecodeError:
                pass
    settings = Path.home() / ".claude" / "settings.json"
    if not settings.exists():
        return ""
    try:
        env = json.loads(settings.read_text(encoding="utf-8")).get("env") or {}
    except (OSError, json.JSONDecodeError):
        return ""
    key = env.get("ANTHROPIC_AUTH_TOKEN")
    return key.strip() if isinstance(key, str) else ""


def zhipu_windows(now: float | None = None) -> list[UsageWindow]:
    global _cache
    with _lock:
        now = time.time() if now is None else now
        if _cache and _cache[0] == generation() and now - _cache[1] < ttl():
            return _cache[2]
        key = _zhipu_key()
        windows: list[UsageWindow] = []
        if key:
            status, payload, _error = request_json(
                _ZHIPU_QUOTA,
                headers={
                    "Authorization": key,
                    "Content-Type": "application/json",
                    "Accept-Language": "en-US,en",
                },
            )
            if status == 200 and isinstance(payload, dict):
                windows = parse_zhipu_quota(payload)
        _cache = (generation(), now, windows)
        return windows


class ClaudeProvider(UsageProvider):
    id = "claude"
    name = "Claude"
    mark = "✳"

    def __init__(self, home: Path | None = None) -> None:
        self.home = home or Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude").expanduser()

    def detect(self) -> bool:
        return self.home.exists() or (Path.home() / ".claude.json").exists()

    def read(self) -> ProviderSnapshot:
        plan = current_provider_name("claude")
        quota = zhipu_windows()
        if quota:
            return ProviderSnapshot(
                id=self.id,
                name=self.name,
                mark=self.mark,
                plan=plan,
                windows=quota,
                source="智谱套餐额度",
                account="本机默认",
            )
        logged = spend_windows("claude")
        if logged:
            return ProviderSnapshot(
                id=self.id,
                name=self.name,
                mark=self.mark,
                plan=plan,
                windows=logged,
                source="本地代理记录的 5 小时 / 7 天用量",
                account="本机默认",
            )
        return replace(self.read_local(plan), account="本机默认")

    def read_local(self, plan: str | None) -> ProviderSnapshot:
        files = recent_transcripts(self.home / "projects")
        if not files:
            return ProviderSnapshot(
                id=self.id,
                name=self.name,
                mark=self.mark,
                plan=plan,
                source="已安装，还没有用量记录",
            )
        cost = 0.0
        tokens = 0
        windows: list[UsageWindow] = []
        used = 0
        for path in files:
            if path.stat().st_size > 8_000_000:
                continue
            file_cost, file_tokens, file_windows = summarize_transcript(path)
            cost += file_cost
            tokens += file_tokens
            if file_windows and not windows:
                windows = file_windows
            used += 1
            if used >= 4:
                break
        parts = [part for part in (_format_cost(cost), _format_tokens(tokens) if tokens else "") if part]
        note = " · ".join(parts) if parts else None
        if windows:
            return ProviderSnapshot(
                id=self.id,
                name=self.name,
                mark=self.mark,
                plan=plan,
                windows=windows,
                source="会话里的配额快照",
            )
        if note:
            return ProviderSnapshot(
                id=self.id,
                name=self.name,
                mark=self.mark,
                plan=plan,
                windows=[UsageWindow("session", "会话", detail=note)],
                source="最近会话的本地计数",
            )
        return ProviderSnapshot(
            id=self.id,
            name=self.name,
            mark=self.mark,
            plan=plan,
            source="已安装，还没有用量记录",
        )


PROVIDER = ClaudeProvider()
