"""Antigravity quota bars from the same summary agy /usage reads."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

from ..cache import generation, ttl
from ..keyring import read_secret_json
from ..local_spend import spend_windows
from ..platform_io import CLI_FLAGS
from ..model import ProviderSnapshot, UsageWindow
from ..net import request_json
from ..quota import parse_agy_summary
from ._app_data import app_data_dirs, mac_app_installed
from .base import UsageProvider

_API = "https://daily-cloudcode-pa.googleapis.com/v1internal"
_TOKEN_URL = "https://oauth2.googleapis.com/token"
_CLIENT_ID = "1071006060591-tmhssin2h21lcre235vtolojh4g403ep.apps.googleusercontent.com"
# Installed-app secret shipped inside agy. Google treats these as public.
_CLIENT_SECRET = "GOCSPX-" + "K58FWR486LdLJ1mLB8sXC4z6qDAf"

_cache: tuple[int, float, ProviderSnapshot] | None = None
_access: tuple[str, float] | None = None
_account_meta: tuple[str, str | None, str | None, float] | None = None
_version: str | None = None
_lock = threading.Lock()
_META_TTL = 600.0


_APP_NAMES = ("Antigravity", "Antigravity IDE", "Google Antigravity", "Antigravity - Insiders")


def _agy_executables():
    home = Path.home()
    binary = "agy.exe" if sys.platform == "win32" else "agy"
    dirs = [home / ".local/bin", home / ".antigravity/bin", home / ".gemini/antigravity-cli/bin"]
    if sys.platform == "darwin":
        dirs.extend([Path("/opt/homebrew/bin"), Path("/usr/local/bin")])
    elif sys.platform == "win32":
        local = Path(os.environ.get("LOCALAPPDATA") or home / "AppData/Local")
        dirs.extend([local / "Programs/Antigravity CLI", local / "Microsoft/WinGet/Links"])
    else:
        dirs.extend([Path("/usr/local/bin"), Path("/usr/bin")])
    seen = set()
    for candidate in [binary, *(str(folder / binary) for folder in dirs)]:
        path = shutil.which(candidate)
        if path and Path(path).resolve() not in seen:
            seen.add(Path(path).resolve())
            yield path


def _agy_executable() -> str | None:
    return next(_agy_executables(), None)


def _ide_installed(home: Path) -> bool:
    if any((home / folder).is_dir() for folder in (
        ".antigravity", ".antigravity-ide", ".gemini/antigravity-cli",
        ".gemini/antigravity", ".gemini/antigravity-ide",
    )):
        return True
    names = (*_APP_NAMES, "antigravity", "antigravity-ide")
    if any(path.is_dir() for name in names for path in app_data_dirs(name)):
        return True
    if sys.platform == "win32":
        local = Path(os.environ.get("LOCALAPPDATA") or home / "AppData/Local")
        roots = [local / "Programs", local]
        if os.environ.get("ProgramFiles"):
            roots.append(Path(os.environ["ProgramFiles"]))
        return any((root / name / "Antigravity.exe").is_file() for root in roots for name in names)
    if sys.platform == "darwin":
        return mac_app_installed(*_APP_NAMES)
    return bool(shutil.which("antigravity") or shutil.which("antigravity-ide"))


def _cli_usage(executable: str) -> list[UsageWindow]:
    try:
        result = subprocess.run(
            [executable, "usage", "--json"], check=True, creationflags=CLI_FLAGS, stdin=subprocess.DEVNULL,
            text=True, encoding="utf-8", capture_output=True, timeout=20,
            env={**os.environ, "AGY_CLI_DISABLE_AUTO_UPDATE": "1"},
        )
        payload = json.loads(result.stdout.strip().lstrip("\ufeff"))
    except (OSError, subprocess.SubprocessError, ValueError):
        return []
    if not isinstance(payload, dict):
        return []
    command = payload.get("command")
    if isinstance(command, dict) and command.get("name") in (None, "usage"):
        payload = command
    elif command and command != "usage":
        return []
    for key in ("data", "quotaSummary", "quota_summary"):
        if isinstance(payload.get(key), dict):
            payload = payload[key]
    return parse_agy_summary(payload)


def _agy_version() -> str:
    global _version
    if _version:
        return _version
    try:
        out = subprocess.check_output(["agy", "--version"], text=True, timeout=3, stderr=subprocess.DEVNULL)
        version = out.strip().split()[-1]
    except (OSError, subprocess.SubprocessError, IndexError):
        version = "1.5.22"
    if not version or not version[0].isdigit():
        version = "1.5.22"
    _version = version
    return version


def _expiry(value: object) -> float | None:
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def _refresh(refresh_token: str) -> tuple[str, float] | None:
    form = urllib.parse.urlencode(
        {
            "grant_type": "refresh_token",
            "refresh_token": refresh_token,
            "client_id": _CLIENT_ID,
            "client_secret": _CLIENT_SECRET,
        }
    ).encode("utf-8")
    request = urllib.request.Request(
        _TOKEN_URL,
        data=form,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=8) as response:
            payload = json.loads(response.read().decode("utf-8", "replace"))
    except (OSError, json.JSONDecodeError, urllib.error.URLError):
        return None
    token = payload.get("access_token") if isinstance(payload, dict) else None
    if not isinstance(token, str) or not token:
        return None
    try:
        expires_in = float(payload.get("expires_in") or 3600)
    except (TypeError, ValueError):
        expires_in = 3600
    return token, time.time() + max(60.0, expires_in)


def _access_token() -> str:
    global _access
    now = time.time()
    if _access and _access[1] - now > 120:
        return _access[0]
    secret = read_secret_json("gemini", username="antigravity") or {}
    token_obj = secret.get("token") if isinstance(secret.get("token"), dict) else {}
    access = token_obj.get("access_token")
    expiry = _expiry(token_obj.get("expiry"))
    if isinstance(access, str) and access and expiry and expiry - now > 120:
        _access = (access, expiry)
        return access
    refresh = token_obj.get("refresh_token")
    if isinstance(refresh, str) and refresh:
        renewed = _refresh(refresh)
        if renewed:
            _access = renewed
            return renewed[0]
    if isinstance(access, str):
        return access
    return ""


def _plan_name(payload: dict) -> str | None:
    paid = payload.get("paidTier") if isinstance(payload.get("paidTier"), dict) else {}
    name = paid.get("name")
    tier_id = paid.get("id")
    if isinstance(name, str) and name.strip():
        text = name.strip()
        if tier_id == "g1-ultra-lite-tier" and "5x" not in text:
            return f"{text} 5x"
        if tier_id == "g1-ultra-tier" and "20x" not in text:
            return f"{text} 20x"
        return text
    current = payload.get("currentTier") if isinstance(payload.get("currentTier"), dict) else {}
    if current.get("id") == "free-tier":
        return "Free"
    if current.get("id") == "standard-tier":
        return "Paid"
    current_name = current.get("name")
    return current_name.strip() if isinstance(current_name, str) and current_name.strip() else None


def _project_id(payload: dict) -> str | None:
    project = payload.get("cloudaicompanionProject")
    if isinstance(project, str) and project.strip():
        return project.strip()
    if isinstance(project, dict):
        for key in ("id", "projectId"):
            value = project.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()
    return None


class AntigravityProvider(UsageProvider):
    id = "antigravity"
    name = "Antigravity"
    mark = "A"

    def detect(self) -> bool:
        return bool(_agy_executable() or _ide_installed(Path.home()) or spend_windows("agy"))

    def read(self) -> ProviderSnapshot:
        global _cache
        with _lock:
            now = time.time()
            if _cache and _cache[0] == generation() and now - _cache[1] < ttl():
                return _cache[2]
            windows = []
            executable = None
            for executable in _agy_executables():
                windows = _cli_usage(executable)
                if windows:
                    break
            if windows:
                snap = ProviderSnapshot(
                    id=self.id, name=self.name, mark=self.mark, windows=windows,
                    source="Antigravity CLI · agy usage",
                )
            elif sys.platform == "linux":
                snap = self._fetch()
            else:
                reason = "CLI 暂未返回配额，可在 agy 中查看登录状态" if executable else "需要 Antigravity CLI（agy）读取账户配额"
                snap = self._fallback(reason)
            _cache = (generation(), time.time(), snap)
            return snap

    def _load_meta(self, token: str, headers: dict[str, str], force: bool = False) -> tuple[bool, str | None, str | None]:
        global _account_meta
        now = time.time()
        tag = token[:24]
        if not force and _account_meta and _account_meta[0] == tag and now - _account_meta[3] < _META_TTL:
            return True, _account_meta[1], _account_meta[2]
        status, loaded, _error = request_json(
            f"{_API}:loadCodeAssist",
            method="POST",
            headers=headers,
            body={"metadata": {"ideType": "ANTIGRAVITY"}},
        )
        if status != 200 or not isinstance(loaded, dict):
            _account_meta = None
            return False, None, None
        project = _project_id(loaded)
        plan = _plan_name(loaded)
        _account_meta = (tag, project, plan, now)
        return True, project, plan

    def _fetch(self) -> ProviderSnapshot:
        global _access, _account_meta
        token = _access_token()
        if not token:
            return self._fallback("已安装，没有可读的登录")
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": f"antigravity/cli/{_agy_version()}",
        }
        ok, project, plan = self._load_meta(token, headers)
        if not ok:
            # Token may have expired or rotated; clear cached credentials and retry once.
            _access = None
            token = _access_token()
            if not token:
                return self._fallback("额度接口暂时读不到")
            headers["Authorization"] = f"Bearer {token}"
            ok, project, plan = self._load_meta(token, headers, force=True)
            if not ok:
                return self._fallback("额度接口暂时读不到")
        status, summary, _error = request_json(
            f"{_API}:retrieveUserQuotaSummary",
            method="POST",
            headers=headers,
            body={"project": project} if project else {},
        )
        if status in (401, 403):
            _access = None
            _account_meta = None
            token = _access_token()
            if token:
                headers["Authorization"] = f"Bearer {token}"
                ok, project, plan = self._load_meta(token, headers, force=True)
                if ok:
                    status, summary, _error = request_json(
                        f"{_API}:retrieveUserQuotaSummary",
                        method="POST",
                        headers=headers,
                        body={"project": project} if project else {},
                    )
        windows = parse_agy_summary(summary) if status == 200 and isinstance(summary, dict) else []
        if not windows:
            return self._fallback("额度接口没有返回进度")
        return ProviderSnapshot(
            id=self.id,
            name=self.name,
            mark=self.mark,
            plan=plan,
            windows=windows,
            source="Antigravity 账户额度",
        )

    def _fallback(self, source: str) -> ProviderSnapshot:
        windows = spend_windows("agy")
        return ProviderSnapshot(
            id=self.id,
            name=self.name,
            mark=self.mark,
            windows=windows,
            source=source if not windows else "本地代理记录的 5 小时 / 7 天用量",
        )


PROVIDER = AntigravityProvider()
