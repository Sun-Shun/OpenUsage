from __future__ import annotations

import shutil
from pathlib import Path

from ..local_spend import spend_windows
from ..model import ProviderSnapshot
from .base import UsageProvider


class QwenProvider(UsageProvider):
    id = "qwen"
    name = "Qwen Code"
    mark = "Q"

    def __init__(self, home: Path | None = None) -> None:
        self.home = home or Path.home()

    def detect(self) -> bool:
        return (self.home / ".qwen").exists() or bool(shutil.which("qwen"))

    def read(self) -> ProviderSnapshot:
        windows = spend_windows("qwen")
        if windows:
            return ProviderSnapshot(
                id=self.id,
                name=self.name,
                mark=self.mark,
                windows=windows,
                source="本地代理记录的 5 小时 / 7 天用量",
            )
        return ProviderSnapshot(
            id=self.id,
            name=self.name,
            mark=self.mark,
            source="已安装，还没有用量记录",
        )


PROVIDER = QwenProvider()
