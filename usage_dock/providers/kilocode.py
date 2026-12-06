from ._vscode_tasks import TaskExtensionProvider


class KiloCodeProvider(TaskExtensionProvider):
    id = "kilocode"
    name = "Kilo Code"
    mark = "K"
    extension_id = "kilocode.kilo-code"


PROVIDER = KiloCodeProvider()
