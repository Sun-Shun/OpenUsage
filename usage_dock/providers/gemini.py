from pathlib import Path

from ..local_spend import spend_windows
from ..model import ProviderSnapshot
from .base import UsageProvider


class GeminiProvider(UsageProvider):
    id = "gemini"
    name = "Gemini"
    mark = "✦"

    def detect(self) -> bool:
        return (Path.home() / ".gemini").exists()

    def read(self) -> ProviderSnapshot:
        windows = spend_windows("gemini")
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
            source="已安装，近 7 天没有用量记录",
        )


PROVIDER = GeminiProvider()
