"""Copy this file to ~/.config/usage-dock/providers/ to add a tool module.

The dock imports every module that defines PROVIDER. No restart is required
beyond the next refresh.
"""

from __future__ import annotations

from usage_dock.model import ProviderSnapshot, UsageWindow
from usage_dock.providers.base import UsageProvider


class ExampleProvider(UsageProvider):
    id = "example"
    name = "Example"
    mark = "E"

    def detect(self) -> bool:
        return False

    def read(self) -> ProviderSnapshot:
        return ProviderSnapshot(
            id=self.id,
            name=self.name,
            mark=self.mark,
            plan="Local",
            windows=[UsageWindow("session", "5h", used_percent=10)],
            source="example provider",
        )


PROVIDER = ExampleProvider()
