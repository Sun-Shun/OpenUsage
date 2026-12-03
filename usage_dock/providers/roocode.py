from ._vscode_tasks import TaskExtensionProvider
from .base import UsageProvider


class RooCodeProvider(TaskExtensionProvider, UsageProvider):
    id = "roocode"
    name = "Roo Code"
    mark = "R"
    extension_id = "rooveterinaryinc.roo-cline"


PROVIDER = RooCodeProvider()
