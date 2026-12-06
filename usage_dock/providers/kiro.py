from ._app_data import app_data_dirs
from .base import InstalledProbe


class KiroProvider(InstalledProbe):
    id = "kiro"
    name = "Kiro"
    mark = "◆"
    homes = ("~/.kiro",)
    binaries = ("kiro",)

    def detect(self) -> bool:
        return any(path.is_dir() for path in app_data_dirs("Kiro")) or super().detect()


PROVIDER = KiroProvider()
