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
import os
import tempfile
from pathlib import Path

from ..model import ProviderSnapshot, UsageWindow
from ..present import has_usage
from ..settings import config_dir
from .base import UsageProvider


def snapshot_from_feed(path: Path) -> ProviderSnapshot:
    return _parse_feed(path.read_text(encoding="utf-8"), path)


def _text_field(data: dict, key: str) -> str | None:
    value = data.get(key)
    if value is not None and not isinstance(value, str):
        raise ValueError(f"{key} 必须是文本")
    return value


def _parse_feed(text: str, path: Path) -> ProviderSnapshot:
    raw = json.loads(text)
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
                detail=_text_field(item, "detail"),
            )
        )
    return ProviderSnapshot(
        id=ident,
        name=str(raw.get("name") or ident),
        mark=str(raw.get("mark") or ident[:1].upper()),
        plan=_text_field(raw, "plan"),
        windows=windows,
        note=_text_field(raw, "note"),
        source=f"feed {path.name}",
    )


def import_feed(source: Path, provider_ids: set[str]) -> ProviderSnapshot:
    directory = config_dir() / "feeds"
    dest = directory / source.with_suffix(".json").name
    text = source.read_text(encoding="utf-8-sig")
    snap = _parse_feed(text, dest)
    if not has_usage(snap):
        raise ValueError("文件需要包含用量、明细或备注。")
    if snap.id in provider_ids or any(existing.id == snap.id for existing in FeedProvider(directory).collect()):
        raise ValueError(f"工具 ID「{snap.id}」已存在。")
    directory.mkdir(parents=True, exist_ok=True)
    pending = tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=directory, delete=False)
    try:
        with pending:
            pending.write(text)
        if os.name == "nt":
            os.rename(pending.name, dest)
        else:
            os.link(pending.name, dest)
    except FileExistsError as exc:
        raise ValueError(f"文件「{dest.name}」已存在。") from exc
    finally:
        Path(pending.name).unlink(missing_ok=True)
    return snap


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
