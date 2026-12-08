"""Install the Linux launcher and manage per-user desktop autostart."""

from __future__ import annotations

import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

from .assets import APP_ICON, APP_ROOT


def _xdg(var: str, fallback: str) -> Path:
    directory = Path(os.environ.get(var, ""))
    return directory if directory.is_absolute() else Path.home() / fallback


def _command() -> list[str]:
    return [sys.executable, str(APP_ROOT / "main.py")]


def _exec_argument(value: str) -> str:
    # Exec expands % codes, and its quoting is applied after desktop-file unescaping.
    for original, replacement in (("\\", "\\\\\\\\"), ('"', '\\\\"'), ("`", "\\\\`"), ("$", "\\\\$"), ("%", "%%")):
        value = value.replace(original, replacement)
    return f'"{value}"'


def desktop_entry() -> str:
    launch = " ".join(_exec_argument(part) for part in _command())
    icon_path = _xdg("XDG_DATA_HOME", ".local/share") / "usage-dock" / "openusage.png"
    icon = str(icon_path).replace("\\", "\\\\") if icon_path.is_file() else "utilities-system-monitor"
    return (
        "[Desktop Entry]\n"
        "Name=OpenUsage\n"
        "Comment=AI coding tool usage\n"
        "Comment[zh_CN]=桌面 AI 工具用量\n"
        f"Exec={launch}\n"
        f"Icon={icon}\n"
        "Terminal=false\n"
        "Type=Application\n"
        "Categories=Utility;\n"
        "StartupWMClass=OpenUsage\n"
    )


def install_launcher() -> None:
    data = _xdg("XDG_DATA_HOME", ".local/share")
    icon = data / "usage-dock" / "openusage.png"
    if APP_ICON.is_file():
        icon.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(APP_ICON, icon)
    dest = data / "applications" / "usage-dock.desktop"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(desktop_entry(), encoding="utf-8")


def _autostart_entry() -> Path:
    return _xdg("XDG_CONFIG_HOME", ".config") / "autostart" / "usage-dock.desktop"


def _legacy_service(action: str) -> bool:
    service = _xdg("XDG_CONFIG_HOME", ".config") / "systemd/user/usage-dock.service"
    legacy_default = Path.home() / ".config/systemd/user/usage-dock.service"
    if not (service.is_file() or legacy_default.is_file()) or not shutil.which("systemctl"):
        return False
    try:
        result = subprocess.run(
            ["systemctl", "--user", action, "usage-dock.service"],
            capture_output=True, text=True, timeout=3,
        )
        return result.stdout.strip() in {"enabled", "enabled-runtime"} if action == "is-enabled" else result.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def autostart_enabled() -> bool:
    return _autostart_entry().is_file() or _legacy_service("is-enabled")


def set_autostart(enabled: bool) -> None:
    dest = _autostart_entry()
    if _legacy_service("is-enabled") and not _legacy_service("disable"):
        raise OSError("无法停用旧版 OpenUsage 的 systemd 用户服务。")
    if enabled:
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(desktop_entry(), encoding="utf-8")
    else:
        dest.unlink(missing_ok=True)


def install_launchers() -> None:
    install_launcher()
    cli = Path.home() / ".local" / "bin" / "usage-dock"
    cli.parent.mkdir(parents=True, exist_ok=True)
    cli.write_text(f'#!/bin/sh\nexec {shlex.join(_command())} "$@"\n', encoding="utf-8")
    cli.chmod(0o755)
    print(f"Installed OpenUsage. Launch: {shlex.quote(str(cli))}")


if __name__ == "__main__":
    install_launchers()
