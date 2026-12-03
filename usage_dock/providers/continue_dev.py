"""Continue.dev local session counter."""

from __future__ import annotations

import json
from pathlib import Path

from ..model import ProviderSnapshot
from .base import UsageProvider


class ContinueProvider(UsageProvider):
    id = "continue"
    name = "Continue"
    mark = "≫"

    def __init__(self, home: Path | None = None) -> None:
        self.home = home or Path.home()

    def detect(self) -> bool:
        return (self.home / ".continue").exists()

    def read(self) -> ProviderSnapshot:
        sessions_dir = self.home / ".continue" / "sessions"
        index = sessions_dir / "sessions.json"
        count = 0
        if index.exists():
            try:
                data = json.loads(index.read_text(encoding="utf-8", errors="ignore"))
                if isinstance(data, list):
                    count = len(data)
            except (OSError, json.JSONDecodeError):
                count = 0
        elif sessions_dir.exists():
            count = len([p for p in sessions_dir.glob("*.json") if p.name != "sessions.json"])
        if count > 0:
            return ProviderSnapshot(
                id=self.id,
                name=self.name,
                mark=self.mark,
                note=f"{count} 个会话",
                source="~/.continue/sessions",
            )
        return ProviderSnapshot(
            id=self.id,
            name=self.name,
            mark=self.mark,
            source="已安装，还没有会话记录",
        )


PROVIDER = ContinueProvider()
