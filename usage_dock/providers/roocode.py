from ._vscode_tasks import TaskExtensionProvider


class RooCodeProvider(TaskExtensionProvider):
    id = "roocode"
    name = "Roo Code"
    mark = "R"
    extension_id = "rooveterinaryinc.roo-cline"


PROVIDER = RooCodeProvider()
