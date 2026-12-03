"""Aider local usage from analytics or chat history."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from ..model import ProviderSnapshot
from .base import UsageProvider


class AiderProvider(UsageProvider):
    id = "aider"
    name = "Aider"
    mark = "⚡"

    def __init__(self, home: Path | None = None) -> None:
        self.home = home or Path.home()

    def detect(self) -> bool:
        return (
            (self.home / ".aider.conf.yml").exists()
            or (self.home / ".aider").exists()
            or (self.home / ".aider.chat.history.md").exists()
            or bool(shutil.which("aider"))
        )

    def read(self) -> ProviderSnapshot:
        analytics = self.home / ".aider" / "analytics.jsonl"
        if analytics.exists():
            cost = 0.0
            tokens = 0
            events = 0
            try:
                for line in analytics.read_text(encoding="utf-8", errors="ignore").splitlines():
                    if not line.strip():
                        continue
                    obj = json.loads(line)
                    if not isinstance(obj, dict):
                        continue
                    events += 1
                    props = obj.get("properties") if isinstance(obj.get("properties"), dict) else obj
                    try:
                        cost += float(props.get("cost") or props.get("total_cost") or 0)
                    except (TypeError, ValueError):
                        pass
                    for key in ("prompt_tokens", "completion_tokens", "total_tokens"):
                        try:
                            tokens += int(props.get(key) or 0)
                        except (TypeError, ValueError):
                            pass
            except (OSError, json.JSONDecodeError):
                events = 0
            if events:
                parts = []
                if cost > 0:
                    parts.append(f"${cost:.2f}" if cost >= 0.01 else f"${cost:.4f}")
                if tokens > 0:
                    parts.append(f"{tokens / 1000:.1f}k tok" if tokens >= 1000 else f"{tokens} tok")
                parts.append(f"{events} 次")
                return ProviderSnapshot(
                    id=self.id,
                    name=self.name,
                    mark=self.mark,
                    note=" · ".join(parts),
                    source="~/.aider/analytics.jsonl",
                )
        return ProviderSnapshot(
            id=self.id,
            name=self.name,
            mark=self.mark,
            source="已安装，还没有用量记录",
        )


PROVIDER = AiderProvider()
