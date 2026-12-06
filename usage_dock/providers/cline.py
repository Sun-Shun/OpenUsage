from ._vscode_tasks import TaskExtensionProvider


class ClineProvider(TaskExtensionProvider):
    id = "cline"
    name = "Cline"
    mark = "C"
    extension_id = "saoudrizwan.claude-dev"
    alternate_extension_ids = ("hybridtalentcomputing.cline-chinese",)
    extra_homes = (".cline",)


PROVIDER = ClineProvider()
