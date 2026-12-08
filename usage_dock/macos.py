"""Install the Finder launcher and manage per-user macOS login startup."""

from __future__ import annotations

import os
import plistlib
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

from .assets import APP_ICON

_APP_ID = "com.sun-shun.openusage"


def _app_path() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent.parent.parent
    return Path.home() / "Applications" / "OpenUsage.app"


def _command() -> list[str]:
    # Keep Homebrew's stable opt/bin path across patch-version upgrades.
    script = Path(__file__).resolve().parent.parent / "main.py"
    return [sys.executable, str(script)]


def _write_launcher(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        '#!/bin/sh\nexport PATH=' + shlex.quote(str(Path(sys.executable).parent))
        + ':/opt/homebrew/bin:/usr/local/bin:"$HOME/.local/bin":"$HOME/.opencode/bin":"$HOME/.cargo/bin":"$PATH"\n'
        + f'exec {shlex.join(_command())} "$@"\n',
        encoding="utf-8",
    )
    path.chmod(0o755)


def build_icon(destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as folder:
        iconset = Path(folder) / "OpenUsage.iconset"
        iconset.mkdir()
        for size in (16, 32, 128, 256, 512):
            for scale, suffix in ((1, ""), (2, "@2x")):
                pixels = str(size * scale)
                target = iconset / f"icon_{size}x{size}{suffix}.png"
                subprocess.run(
                    ["/usr/bin/sips", "-z", pixels, pixels, str(APP_ICON), "--out", str(target)],
                    check=True, stdout=subprocess.DEVNULL,
                )
        subprocess.run(["/usr/bin/iconutil", "-c", "icns", str(iconset), "-o", str(destination)], check=True)


def install_launchers() -> None:
    app = _app_path()
    executable = app / "Contents" / "MacOS" / "OpenUsage"
    icon = app / "Contents" / "Resources" / "OpenUsage.icns"
    build_icon(icon)
    _write_launcher(executable)
    (app / "Contents" / "Info.plist").write_bytes(plistlib.dumps({
        "CFBundleDisplayName": "OpenUsage",
        "CFBundleExecutable": executable.name,
        "CFBundleIdentifier": _APP_ID,
        "CFBundleIconFile": icon.name,
        "CFBundleName": "OpenUsage",
        "CFBundlePackageType": "APPL",
        "LSUIElement": True,
    }))
    cli = Path.home() / ".local" / "bin" / "usage-dock"
    _write_launcher(cli)
    print(f"Installed {app}")
    print(f"Launch: open {shlex.quote(str(app))}")
    print(f"Usage summary: {shlex.quote(str(cli))} --dump")


def autostart_enabled() -> bool:
    return _login_agent().is_file()


def _login_agent() -> Path:
    return Path.home() / "Library" / "LaunchAgents" / f"{_APP_ID}.plist"


def set_autostart(enabled: bool) -> None:
    agent = _login_agent()
    if not enabled:
        agent.unlink(missing_ok=True)
        return
    app = _app_path()
    if not (app / "Contents" / "MacOS" / "OpenUsage").is_file():
        command = _command()
    else:
        command = ["/usr/bin/open", "-g", str(app)]
    agent.parent.mkdir(parents=True, exist_ok=True)
    pending = agent.with_suffix(".tmp")
    pending.write_bytes(plistlib.dumps({
        "Label": _APP_ID,
        "ProgramArguments": command,
        "RunAtLoad": True,
        "LimitLoadToSessionType": "Aqua",
    }))
    os.replace(pending, agent)


if __name__ == "__main__":
    install_launchers()
