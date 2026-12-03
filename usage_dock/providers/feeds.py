"""JSON feeds dropped into ~/.config/usage-dock/feeds appear as modules.

A feed file looks like::

    {
      "id": "grok",
      "name": "Grok",
      "mark": "G",
      "plan": "Super",
      "windows": [
        {"key": "session", "label": "5h", "usedPercent": 12, "resetsAt": 1796300000}
      ]
    }
"""

from __future__ import annotations

import json
from pathlib import Path

from ..model import ProviderSnapshot, UsageWindow
from ..settings import config_dir
from .base import UsageProvider


def snapshot_from_feed(path: Path) -> ProviderSnapshot:
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("feed 必须是对象")
    ident = str(raw.get("id") or path.stem)
    windows: list[UsageWindow] = []
    for item in raw.get("windows") or []:
        if not isinstance(item, dict):
            continue
        used = item.get("usedPercent", item.get("used_percent"))
        resets = item.get("resetsAt", item.get("resets_at"))
        windows.append(
            UsageWindow(
                key=str(item.get("key") or item.get("label") or "window"),
                label=str(item.get("label") or "usage"),
                used_percent=float(used) if used is not None else None,
                resets_at=float(resets) if resets is not None else None,
                detail=item.get("detail"),
            )
        )
    return ProviderSnapshot(
        id=ident,
        name=str(raw.get("name") or ident),
        mark=str(raw.get("mark") or ident[:1].upper()),
        plan=raw.get("plan"),
        windows=windows,
        note=raw.get("note"),
        source=f"feed {path.name}",
    )


class FeedProvider(UsageProvider):
    id = "feeds"
    name = "Feeds"
    mark = "+"

    def __init__(self, directory: Path | None = None) -> None:
        self.directory = directory or (config_dir() / "feeds")

    def collect(self) -> list[ProviderSnapshot]:
        if not self.directory.exists():
            return []
        snaps: list[ProviderSnapshot] = []
        for path in sorted(self.directory.glob("*.json")):
            try:
                snaps.append(snapshot_from_feed(path))
            except (OSError, json.JSONDecodeError, ValueError, TypeError) as exc:
                snaps.append(
                    ProviderSnapshot(
                        id=f"feed:{path.stem}",
                        name=path.stem,
                        mark="!",
                        error=exc.__class__.__name__,
                        source=path.name,
                    )
                )
        return snaps


PROVIDER = FeedProvider()
