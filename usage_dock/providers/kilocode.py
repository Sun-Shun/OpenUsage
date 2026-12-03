from ._vscode_tasks import TaskExtensionProvider
from .base import UsageProvider


class KiloCodeProvider(TaskExtensionProvider, UsageProvider):
    id = "kilocode"
    name = "Kilo Code"
    mark = "K"
    extension_id = "kilocode.kilo-code"


PROVIDER = KiloCodeProvider()
