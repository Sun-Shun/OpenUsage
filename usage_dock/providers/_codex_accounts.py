"""Isolated ChatGPT accounts managed by the local Codex App Server."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import threading
import time
from contextlib import contextmanager
from dataclasses import dataclass, replace
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4

from ..platform_io import CLI_FLAGS, lock_file, pipe_ready
from ..cache import generation, ttl
from ..model import ProviderSnapshot
from ..present import windows_from_rate_limits
from ..settings import config_dir
from ._app_data import desktop_cli
from .base import UsageProvider

_METADATA = "openusage-profile.json"
_ID = re.compile(r"[0-9a-f]{32}")


class AccountError(Exception):
    pass


@dataclass(frozen=True)
class CodexAccount:
    home: Path
    label: str

    @property
    def id(self) -> str:
        return f"codex:{self.home.name}"


def codex_executable() -> str | None:
    executable = desktop_cli("codex")
    if executable or os.name == "nt":
        return executable
    local = Path.home()
    bundled = "Contents/Resources/codex-cli/CodexCLI.app/Contents/MacOS/codex"
    for candidate in (
        "/Applications/Codex.app/Contents/Resources/codex", str(local / "Applications/Codex.app/Contents/Resources/codex"),
        f"/Applications/ChatGPT.app/{bundled}", str(local / "Applications/ChatGPT.app" / bundled),
    ):
        if executable := shutil.which(candidate):
            return executable
    return None


def _root() -> Path:
    return config_dir() / "accounts" / "codex"


def default_codex_home() -> Path:
    return Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex").expanduser().absolute()


def list_accounts() -> list[CodexAccount]:
    accounts = []
    for metadata in _root().glob(f"*/{_METADATA}"):
        if not _ID.fullmatch(metadata.parent.name) or metadata.parent.is_symlink() or metadata.is_symlink():
            continue
        try:
            data = json.loads(metadata.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        label = data.get("label") if isinstance(data, dict) else None
        if isinstance(label, str) and label.strip():
            accounts.append(CodexAccount(metadata.parent, label.strip()))
    return sorted(accounts, key=lambda account: (account.label.casefold(), account.id))


def new_account(label: str) -> CodexAccount:
    label = label.strip()
    if not label or len(label) > 32:
        raise AccountError("请输入 1–32 个字符的账号名称。")
    if any(account.label.casefold() == label.casefold() for account in list_accounts()):
        raise AccountError("已有同名的 Codex 账号。")
    home = _root() / uuid4().hex
    home.mkdir(mode=0o700, parents=True)
    return CodexAccount(home, label)


@contextmanager
def _account_lock(home: Path, *, wait: bool = True):
    with (home / ".openusage-lock").open("a") as handle:
        lock_file(handle, wait=wait)
        yield


class _Server:
    """Read newline-delimited RPC from one private stdio subprocess."""

    def __init__(self, process: subprocess.Popen, cancel: threading.Event) -> None:
        self.process = process
        self.cancel = cancel
        self.buffer = bytearray()
        self.request_id = 0

    def send(self, message: dict) -> None:
        assert self.process.stdin is not None
        self.process.stdin.write(json.dumps(message).encode() + b"\n")
        self.process.stdin.flush()

    def receive(self, deadline: float) -> dict:
        assert self.process.stdout is not None
        fd = self.process.stdout.fileno()
        while not self.cancel.is_set():
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise AccountError("等待 Codex 响应超时，请重试。")
            if (end := self.buffer.find(b"\n")) >= 0:
                line = self.buffer[:end]
                del self.buffer[:end + 1]
                try:
                    message = json.loads(line)
                except ValueError:
                    continue
                if isinstance(message, dict):
                    return message
            elif pipe_ready(fd, min(remaining, 0.2)):
                chunk = os.read(fd, 65536)
                if not chunk or len(self.buffer) > 4_000_000:
                    raise AccountError("Codex 未返回可读的响应，请检查 CLI 版本。")
                self.buffer.extend(chunk)
        raise AccountError("已取消。")

    def call(self, method: str, params: dict | None = None) -> dict:
        self.request_id += 1
        request = {"id": self.request_id, "method": method}
        if params is not None:
            request["params"] = params
        self.send(request)
        deadline = time.monotonic() + 12
        while True:
            message = self.receive(deadline)
            if message.get("id") == self.request_id:
                result = message.get("result")
                if "error" in message:
                    raise AccountError("Codex 无法完成请求，请检查登录状态或重试。")
                return result if isinstance(result, dict) else {}


@contextmanager
def _server(home: Path, cancel: threading.Event | None = None, *, isolated: bool = True):
    executable = codex_executable()
    if not executable:
        raise AccountError("未找到 Codex CLI。")
    env = {**os.environ, "CODEX_HOME": str(home)}
    command = [executable, "app-server"]
    if isolated:
        for key in ("OPENAI_API_KEY", "CODEX_API_KEY", "CODEX_ACCESS_TOKEN", "CODEX_CHATGPT_AUTH_TOKEN"):
            env.pop(key, None)
        command.extend(["-c", 'cli_auth_credentials_store="file"'])
    with subprocess.Popen(
        command,
        cwd=home, env=env, creationflags=CLI_FLAGS, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
    ) as process:
        server = _Server(process, cancel or threading.Event())
        try:
            server.call("initialize", {"clientInfo": {"name": "openusage", "title": "OpenUsage", "version": "0.3.11"}})
            server.send({"method": "initialized"})
            yield server
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=1)
                except subprocess.TimeoutExpired:
                    process.kill()


def _browser_sign_in(server: _Server, on_url, cancel: threading.Event) -> None:
    result = server.call("account/login/start", {"type": "chatgpt"})
    url = result.get("authUrl", "")
    login_id = result.get("loginId")
    parsed = urlsplit(url) if isinstance(url, str) else urlsplit("")
    if not login_id or parsed.scheme != "https" or parsed.netloc != "auth.openai.com":
        raise AccountError("Codex 未返回有效的官方登录链接。")
    on_url(url)
    deadline = time.monotonic() + 300
    while not cancel.is_set():
        message = server.receive(deadline)
        params = message.get("params") or {}
        if message.get("method") != "account/login/completed" or params.get("loginId") != login_id:
            continue
        if params.get("success") is not True:
            raise AccountError("ChatGPT 登录未完成，请重试。")
        return
    raise AccountError("已取消。")


def sign_in(account: CodexAccount, on_url, cancel: threading.Event) -> None:
    """Delegate OAuth to Codex and keep its credentials in this account's home."""
    with _account_lock(account.home), _server(account.home, cancel) as server:
        _browser_sign_in(server, on_url, cancel)
        (account.home / _METADATA).write_text(json.dumps({"label": account.label}, ensure_ascii=False), encoding="utf-8")


def sign_in_default(on_url, cancel: threading.Event) -> None:
    home = default_codex_home()
    home.mkdir(mode=0o700, parents=True, exist_ok=True)
    with _account_lock(home), _server(home, cancel, isolated=False) as server:
        if server.call("account/read", {}).get("account") is not None:
            raise AccountError("本机 Codex 已配置账号。可在设置中刷新状态，或添加额外账号。")
        _browser_sign_in(server, on_url, cancel)
        details = server.call("account/read", {}).get("account")
        if not isinstance(details, dict) or details.get("type") != "chatgpt":
            raise AccountError("Codex 尚未确认登录，请刷新状态或重试。")


def sign_out(account: CodexAccount) -> None:
    with _account_lock(account.home):
        with _server(account.home) as server:
            server.call("account/logout")
        (account.home / _METADATA).unlink(missing_ok=True)


def discard_pending(account: CodexAccount) -> None:
    if not (account.home / _METADATA).exists():
        shutil.rmtree(account.home, ignore_errors=True)


def _limits_snapshot(account: CodexAccount, account_data: dict, limits: dict) -> ProviderSnapshot:
    primary = limits.get("rateLimits")
    buckets = limits.get("rateLimitsByLimitId")
    buckets = buckets if isinstance(buckets, dict) else {}
    primary = primary if isinstance(primary, dict) else {}
    primary_id = primary.get("limitId")
    core_id = "codex" if isinstance(buckets.get("codex"), dict) else primary_id
    core = buckets.get(core_id)
    core = core if isinstance(core, dict) else {}
    windows = windows_from_rate_limits(core)
    # Only combine periods from the same response and quota pool.
    if primary_id in (None, core_id):
        seen = {w.key for w in windows}
        windows.extend(w for w in windows_from_rate_limits(primary) if w.key not in seen)
    for key, bucket in buckets.items():
        if key == core_id or not isinstance(bucket, dict):
            continue
        label = bucket.get("limitName") or key
        windows.extend(
            replace(window, key=f"{key}:{window.key}", label=f"{label} {window.label}")
            for window in windows_from_rate_limits(bucket)
        )
    plan = account_data.get("planType") or core.get("planType") or primary.get("planType")
    return ProviderSnapshot(
        account.id, "Codex", "⚙", plan=plan.title() if isinstance(plan, str) else None,
        windows=windows, source="Codex App Server · 账户配额", account=account.label,
        note=None if windows else "已登录，暂无可读取的配额",
    )


def read_default_account(home: Path) -> ProviderSnapshot:
    status = ProviderSnapshot("codex", "Codex", "⚙", account="本机账号")
    if not codex_executable():
        return replace(status, auth_status="not-installed", source="未找到 Codex CLI")
    if not home.is_dir():
        return replace(status, auth_status="signed-out", source="本机 Codex 尚未登录")
    try:
        with _account_lock(home, wait=False), _server(home, isolated=False) as server:
            details = server.call("account/read", {}).get("account")
            if details is None:
                return replace(status, auth_status="signed-out", source="本机 Codex 尚未登录")
            if not isinstance(details, dict) or details.get("type") != "chatgpt":
                return replace(status, auth_status="other-auth", source="Codex 使用 API 密钥或其他登录方式")
            status.auth_status = "signed-in"
            email = details.get("email")
            if isinstance(email, str):
                name, separator, domain = email.partition("@")
                if separator and name and domain:
                    status.auth_hint = f"{name[0]}***@{domain}"
            plan = details.get("planType")
            status.plan = plan.title() if isinstance(plan, str) else None
            snap = _limits_snapshot(CodexAccount(home, "本机账号"), details, server.call("account/rateLimits/read"))
            return replace(snap, id=status.id, auth_status=status.auth_status, auth_hint=status.auth_hint)
    except (AccountError, OSError):
        if status.auth_status == "signed-in":
            return replace(status, source="已登录，暂时无法读取账户配额")
        return replace(status, auth_status="unavailable", source="暂时无法确认本机 Codex 登录状态")


class CodexAccountProvider(UsageProvider):
    name = "Codex"
    mark = "⚙"
    _cache: dict[str, tuple[int, float, ProviderSnapshot]] = {}

    def __init__(self, account: CodexAccount) -> None:
        self.account = account
        self.id = account.id

    def detect(self) -> bool:
        return (self.account.home / _METADATA).is_file()

    def read(self) -> ProviderSnapshot:
        stamp = generation()
        cached = self._cache.get(self.id)
        if cached and cached[0] == stamp and time.monotonic() - cached[1] < ttl():
            return cached[2]
        try:
            with _account_lock(self.account.home, wait=False), _server(self.account.home) as server:
                details = server.call("account/read", {}).get("account")
                if not isinstance(details, dict) or details.get("type") != "chatgpt":
                    raise AccountError("请在设置中重新登录。")
                snap = _limits_snapshot(self.account, details, server.call("account/rateLimits/read"))
        except BlockingIOError:
            if cached:
                return cached[2]
            return ProviderSnapshot(self.id, self.name, self.mark, note="正在更新账号", account=self.account.label)
        except (AccountError, OSError) as exc:
            detail = str(exc) if isinstance(exc, AccountError) else "暂时无法启动 Codex CLI。"
            snap = ProviderSnapshot(self.id, self.name, self.mark, error=detail, account=self.account.label)
        self._cache[self.id] = (stamp, time.monotonic(), snap)
        return snap


def account_providers() -> list[CodexAccountProvider]:
    return [CodexAccountProvider(account) for account in list_accounts()]
