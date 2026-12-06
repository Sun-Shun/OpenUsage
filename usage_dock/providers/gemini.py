import os
import shutil
from pathlib import Path

from ..local_spend import spend_windows
from ..model import ProviderSnapshot
from ._app_data import mac_app_installed
from .base import UsageProvider


class GeminiProvider(UsageProvider):
    id = "gemini"
    name = "Gemini"
    mark = "✦"

    def detect(self) -> bool:
        if mac_app_installed("Gemini") or shutil.which("gemini"):
            return True
        cli_home = Path(os.environ.get("GEMINI_CLI_HOME") or Path.home()).expanduser() / ".gemini"
        return any((cli_home / item).exists() for item in ("tmp", "settings.json", "oauth_creds.json"))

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
            source="已安装，暂无可读取的 Gemini 用量记录",
        )


PROVIDER = GeminiProvider()
