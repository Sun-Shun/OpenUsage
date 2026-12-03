from ._vscode_tasks import TaskExtensionProvider
from .base import UsageProvider


class ClineProvider(TaskExtensionProvider, UsageProvider):
    id = "cline"
    name = "Cline"
    mark = "C"
    extension_id = "saoudrizwan.claude-dev"
    extra_homes = (".cline",)


PROVIDER = ClineProvider()
