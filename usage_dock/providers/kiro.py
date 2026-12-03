from .base import InstalledProbe


class KiroProvider(InstalledProbe):
    id = "kiro"
    name = "Kiro"
    mark = "◆"
    homes = ("~/.kiro", "~/.config/Kiro")
    binaries = ("kiro",)


PROVIDER = KiroProvider()
