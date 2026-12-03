from .base import InstalledProbe


class CopilotProvider(InstalledProbe):
    id = "copilot"
    name = "Copilot"
    mark = "●"
    homes = ("~/.copilot",)
    binaries = ("copilot",)


PROVIDER = CopilotProvider()
