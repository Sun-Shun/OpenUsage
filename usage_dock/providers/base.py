"""Provider contract.

Drop a module into ``usage_dock/providers`` or ``~/.config/usage-dock/providers``
and expose ``PROVIDER``. The dock imports every such module on each refresh.
"""

from __future__ import annotations

import shutil
from pathlib import Path

from ..model import ProviderSnapshot


class UsageProvider:
    id: str = "provider"
    name: str = "Provider"
    mark: str = "•"

    def detect(self) -> bool:
        return False

    def read(self) -> ProviderSnapshot:
        return ProviderSnapshot(id=self.id, name=self.name, mark=self.mark, source="已安装")


class InstalledProbe(UsageProvider):
    """Shows a tool that is present locally but has no quota file yet."""

    homes: tuple[str, ...] = ()
    binaries: tuple[str, ...] = ()

    def detect(self) -> bool:
        for home in self.homes:
            if Path(home).expanduser().exists():
                return True
        return any(shutil.which(binary) for binary in self.binaries)

    def read(self) -> ProviderSnapshot:
        return ProviderSnapshot(
            id=self.id,
            name=self.name,
            mark=self.mark,
            source="已安装，本地没有配额快照",
        )
