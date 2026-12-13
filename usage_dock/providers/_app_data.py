"""Locate editor settings on Linux, macOS and Windows."""

from __future__ import annotations

import os
import sys
from pathlib import Path

_EDITORS = ("Code", "Cursor", "VSCodium", "Windsurf", "Code - Insiders")


def app_data_dirs(app: str, home: Path | None = None) -> tuple[Path, ...]:
    root = home or Path.home()
    linux = root / ".config" / app
    if sys.platform == "win32":
        roaming = Path(os.environ["APPDATA"]) if home is None and os.environ.get("APPDATA") else root / "AppData/Roaming"
        return roaming / app, linux
    if sys.platform == "darwin":
        return root / "Library" / "Application Support" / app, linux
    return (linux,)


def editor_user_dirs(home: Path | None = None):
    for editor in _EDITORS:
        for root in app_data_dirs(editor, home):
            user = root / "User"
            yield user
            yield from (path for path in (user / "profiles").glob("*") if path.is_dir())


def mac_app_installed(*names: str) -> bool:
    return sys.platform == "darwin" and any(
        (folder / f"{name}.app").is_dir()
        for folder in (Path("/Applications"), Path.home() / "Applications")
        for name in names
    )
