"""OpenCode local token and cost totals from its session table."""

from __future__ import annotations

import os
import shutil
import sqlite3
from pathlib import Path

from ..local_spend import format_spend, spend_windows
from ..model import ProviderSnapshot
from .base import UsageProvider

_QUERY_V2 = """
SELECT COUNT(*),
       COALESCE(SUM(tokens_input), 0),
       COALESCE(SUM(tokens_output), 0),
       COALESCE(SUM(tokens_reasoning), 0),
       COALESCE(SUM(cost), 0)
FROM session_v2
"""

_QUERY_V1 = """
SELECT COUNT(*),
       COALESCE(SUM(prompt_tokens), 0),
       COALESCE(SUM(completion_tokens), 0),
       0,
       COALESCE(SUM(cost), 0)
FROM session
"""

_QUERY_SESSION_TOTALS = _QUERY_V2.replace("FROM session_v2", "FROM session")
_QUERY_SESSION_COUNT = "SELECT COUNT(*), 0, 0, 0, 0 FROM session"


def read_totals(db_path: Path) -> tuple[int, int, float] | None:
    if not db_path.exists():
        return None
    uri = f"{db_path.absolute().as_uri()}?mode=ro"
    try:
        con = sqlite3.connect(uri, uri=True)
    except sqlite3.Error:
        return None
    row = None
    try:
        for query in (_QUERY_V2, _QUERY_SESSION_TOTALS, _QUERY_V1, _QUERY_SESSION_COUNT):
            try:
                row = con.execute(query).fetchone()
                if row is not None and int(row[0] or 0) > 0:
                    break
            except sqlite3.Error:
                continue
    finally:
        con.close()
    if row is None:
        return None
    count, inp, out, reasoning, cost = row
    tokens = int(inp or 0) + int(out or 0) + int(reasoning or 0)
    return int(count or 0), tokens, float(cost or 0)


class OpenCodeProvider(UsageProvider):
    id = "opencode"
    name = "OpenCode"
    mark = "◇"

    def __init__(self, db_path: Path | None = None) -> None:
        data = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share").expanduser()
        self.db_path = db_path or data / "opencode" / "opencode.db"

    def detect(self) -> bool:
        return self.db_path.is_file() or (Path.home() / ".opencode").is_dir() or bool(shutil.which("opencode"))

    def read(self) -> ProviderSnapshot:
        totals = read_totals(self.db_path)
        if not totals or totals[0] == 0:
            logged = spend_windows("opencode")
            if logged:
                return ProviderSnapshot(
                    id=self.id,
                    name=self.name,
                    mark=self.mark,
                    windows=logged,
                    source="本地代理记录的 5 小时 / 7 天用量",
                )
            return ProviderSnapshot(
                id=self.id,
                name=self.name,
                mark=self.mark,
                source="已安装，还没有会话计数",
            )
        count, tokens, cost = totals
        bits = [part for part in (format_spend(cost, tokens, 0), f"{count} 个会话") if part]
        return ProviderSnapshot(
            id=self.id,
            name=self.name,
            mark=self.mark,
            note=" · ".join(bits),
            source="opencode.db 会话合计",
        )


PROVIDER = OpenCodeProvider()
