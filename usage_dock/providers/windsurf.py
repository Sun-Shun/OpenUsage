"""Windsurf local presence and Cascade session count."""

from __future__ import annotations

import shutil
from pathlib import Path

from ..model import ProviderSnapshot
from ._app_data import app_data_dirs
from .base import UsageProvider


class WindsurfProvider(UsageProvider):
    id = "windsurf"
    name = "Windsurf"
    mark = "W"

    def __init__(self, home: Path | None = None) -> None:
        self.home = home or Path.home()

    def detect(self) -> bool:
        return (
            (self.home / ".codeium" / "windsurf").exists()
            or any(path.is_dir() for path in app_data_dirs("Windsurf", self.home))
            or bool(shutil.which("windsurf"))
        )

    def read(self) -> ProviderSnapshot:
        cascade = self.home / ".codeium" / "windsurf" / "cascade"
        if cascade.exists():
            sessions = [p for p in cascade.iterdir() if p.is_file() and p.suffix == ".pb"]
            if sessions:
                return ProviderSnapshot(
                    id=self.id,
                    name=self.name,
                    mark=self.mark,
                    note=f"{len(sessions)} 个 Cascade 会话",
                    source="~/.codeium/windsurf/cascade",
                )
        return ProviderSnapshot(
            id=self.id,
            name=self.name,
            mark=self.mark,
            source="已安装，本地没有配额快照",
        )


PROVIDER = WindsurfProvider()
