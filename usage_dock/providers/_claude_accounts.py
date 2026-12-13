"""Show independent Claude Code profiles without copying or changing their credentials."""

from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
import time
from dataclasses import dataclass, replace
from pathlib import Path
from uuid import uuid4

from ..cache import generation, ttl
from ..platform_io import CLI_FLAGS
from ..model import ProviderSnapshot
from ..settings import config_dir
from ._app_data import desktop_cli
from .base import UsageProvider
from .claude import ClaudeProvider


@dataclass(frozen=True)
class ClaudeAccount:
    ident: str
    label: str
    home: Path

    @property
    def id(self) -> str:
        return f"claude:{self.ident}"


def _accounts_dir() -> Path:
    return config_dir() / "accounts" / "claude"


def list_claude_accounts() -> list[ClaudeAccount]:
    accounts = []
    for path in _accounts_dir().glob("*.json"):
        if not re.fullmatch(r"[0-9a-f]{32}", path.stem) or path.is_symlink():
            continue
        try:
            saved = json.loads(path.read_text(encoding="utf-8"))
            home = Path(saved["home"])
            label = saved["label"]
            if home.is_absolute() and isinstance(label, str) and label.strip():
                accounts.append(ClaudeAccount(path.stem, label, home))
        except (KeyError, OSError, TypeError, ValueError):
            continue
    return sorted(accounts, key=lambda account: account.label.casefold())


def add_claude_account(label: str, home: Path) -> ClaudeAccount:
    label = label.strip()
    if not label or len(label) > 32:
        raise ValueError("请输入 1–32 个字符的账号名称。")
    home = home.resolve(strict=True)
    default = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude").expanduser().resolve()
    if home in {default, (Path.home() / ".claude").resolve()}:
        raise ValueError("本机默认配置已显示，请选择另一个 CLAUDE_CONFIG_DIR。")
    if not home.is_dir():
        raise ValueError("请选择 Claude Code 配置文件夹。")
    accounts = list_claude_accounts()
    if any(account.home == home for account in accounts):
        raise ValueError("此 Claude Code 配置已添加。")
    if any(account.label.casefold() == label.casefold() for account in accounts):
        raise ValueError("已有同名的 Claude Code 配置。")
    account = ClaudeAccount(uuid4().hex, label, home)
    folder = _accounts_dir()
    folder.mkdir(parents=True, exist_ok=True)
    pending = tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=folder, delete=False)
    path = Path(pending.name)
    try:
        with pending:
            json.dump({"home": str(home), "label": label}, pending, ensure_ascii=False)
        os.replace(path, folder / f"{account.ident}.json")
    finally:
        path.unlink(missing_ok=True)
    return account


def remove_claude_account(account: ClaudeAccount) -> None:
    (_accounts_dir() / f"{account.ident}.json").unlink(missing_ok=True)
    ClaudeAccountProvider._cache.pop(account.id, None)


def _claude_status(home: Path) -> dict | None:
    executable = desktop_cli("claude")
    if not executable:
        return None
    env = {key: value for key, value in os.environ.items() if not key.startswith(("ANTHROPIC_", "CLAUDE_CODE_USE_"))}
    env.pop("CLAUDE_CODE_OAUTH_TOKEN", None)
    env["CLAUDE_CONFIG_DIR"] = str(home)
    env["DISABLE_AUTOUPDATER"] = "1"
    try:
        result = subprocess.run(
            [executable, "auth", "status", "--json"], cwd=config_dir(), env=env,
            creationflags=CLI_FLAGS, stdin=subprocess.DEVNULL, capture_output=True, timeout=8,
        )
        payload = json.loads(result.stdout)
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    return payload if isinstance(payload, dict) and isinstance(payload.get("loggedIn"), bool) else None


class ClaudeAccountProvider(UsageProvider):
    name = "Claude Code"
    mark = "✳"
    _cache: dict[str, tuple[int, float, ProviderSnapshot]] = {}

    def __init__(self, account: ClaudeAccount) -> None:
        self.account = account
        self.id = account.id

    def detect(self) -> bool:
        return True

    def read(self) -> ProviderSnapshot:
        stamp = generation()
        cached = self._cache.get(self.id)
        if cached and cached[0] == stamp and time.monotonic() - cached[1] < ttl():
            return cached[2]
        account = self.account
        snapshot = ProviderSnapshot(self.id, self.name, self.mark, account=account.label)
        if not account.home.is_dir():
            snapshot.error = "找不到此 Claude Code 配置目录"
        else:
            auth = _claude_status(account.home)
            snapshot = replace(
                ClaudeProvider(home=account.home).read_local(None),
                id=self.id, name=self.name, account=account.label,
            )
            if not snapshot.windows:
                if not auth:
                    snapshot.note = "暂无本地用量，无法验证 Claude Code 登录"
                elif not auth["loggedIn"]:
                    snapshot.note = "此 Claude Code 配置尚未登录"
                else:
                    snapshot.note = "已登录，暂无此配置的本地用量"
        self._cache[self.id] = stamp, time.monotonic(), snapshot
        return snapshot


def claude_account_providers() -> list[ClaudeAccountProvider]:
    return [ClaudeAccountProvider(account) for account in list_claude_accounts()]
