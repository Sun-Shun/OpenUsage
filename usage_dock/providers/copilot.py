from pathlib import Path

from ..model import ProviderSnapshot, UsageWindow
from ._app_data import editor_user_dirs
from .base import InstalledProbe


class CopilotProvider(InstalledProbe):
    id = "copilot"
    name = "Copilot"
    mark = "●"
    homes = ("~/.copilot",)
    binaries = ("copilot",)

    def detect(self) -> bool:
        return super().detect() or any(
            (path / "globalStorage" / "github.copilot-chat").is_dir() for path in editor_user_dirs()
        )

    def read(self) -> ProviderSnapshot:
        cli_ids = {path.parent.name for path in (Path.home() / ".copilot" / "session-state").glob("*/events.jsonl")}
        chat_ids = {
            path.stem
            for user in editor_user_dirs()
            for path in (user / "workspaceStorage").glob("*/[Gg]it[Hh]ub.copilot-chat/transcripts/*.jsonl")
        }
        windows = []
        if cli_ids:
            windows.append(UsageWindow("cli", "CLI", detail=f"{len(cli_ids)} 个本地会话"))
        if chat_ids:
            windows.append(UsageWindow("chat", "Chat", detail=f"{len(chat_ids)} 个本地会话"))
        if not windows:
            return super().read()
        return ProviderSnapshot(self.id, self.name, self.mark, windows=windows, source="Copilot 本地会话记录")


PROVIDER = CopilotProvider()
