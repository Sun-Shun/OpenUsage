"""OpenCode local token and cost totals from its session table."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from ..local_spend import spend_windows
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


def read_totals(db_path: Path) -> tuple[int, int, float] | None:
    if not db_path.exists():
        return None
    uri = f"file:{db_path}?mode=ro"
    try:
        con = sqlite3.connect(uri, uri=True)
    except sqlite3.Error:
        return None
    row = None
    try:
        for query in (_QUERY_V2, _QUERY_V1):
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
        self.db_path = db_path or (Path.home() / ".local" / "share" / "opencode" / "opencode.db")

    def detect(self) -> bool:
        return self.db_path.exists() or (Path.home() / ".opencode").exists()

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
        bits = []
        if cost > 0:
            bits.append(f"${cost:.2f}" if cost >= 0.01 else f"${cost:.4f}")
        if tokens:
            bits.append(f"{tokens / 1000:.1f}k tok" if tokens >= 1000 else f"{tokens} tok")
        bits.append(f"{count} 个会话")
        return ProviderSnapshot(
            id=self.id,
            name=self.name,
            mark=self.mark,
            note=" · ".join(bits),
            source="opencode.db 会话合计",
        )


PROVIDER = OpenCodeProvider()
