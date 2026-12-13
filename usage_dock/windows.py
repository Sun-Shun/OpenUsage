"""Windows desktop integration for portable and source installations."""

import subprocess
import sys
import winreg
from pathlib import Path

from .assets import APP_ROOT

_RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"


def _command() -> str:
    launcher = APP_ROOT / "OpenUsage.exe"
    if launcher.is_file():
        return f'"{launcher}"'
    python = Path(sys.executable).with_name("pythonw.exe")
    return subprocess.list2cmdline([str(python), str(APP_ROOT / "main.py")])


def autostart_enabled() -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN) as key:
            return winreg.QueryValueEx(key, "OpenUsage")[0] == _command()
    except FileNotFoundError:
        return False


def set_autostart(enabled: bool) -> None:
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, _RUN, 0, winreg.KEY_SET_VALUE) as key:
        if enabled:
            winreg.SetValueEx(key, "OpenUsage", 0, winreg.REG_SZ, _command())
        else:
            try:
                winreg.DeleteValue(key, "OpenUsage")
            except FileNotFoundError:
                pass


def prepare_runtime() -> None:
    """Resolve GTK resources relative to the extracted folder before importing gi."""
    import os
    from .settings import config_dir

    runtime = APP_ROOT / "runtime"
    binary = runtime / "bin"
    if not (binary / "libgtk-3-0.dll").is_file():
        return
    os.environ["PATH"] = str(binary) + os.pathsep + os.environ.get("PATH", "")
    os.environ["GI_TYPELIB_PATH"] = str(runtime / "lib/girepository-1.0")
    os.environ["XDG_DATA_DIRS"] = str(runtime / "share")
    os.environ["GSETTINGS_SCHEMA_DIR"] = str(runtime / "share/glib-2.0/schemas")
    os.environ["GSETTINGS_BACKEND"] = "memory"
    loaders = runtime / "lib/gdk-pixbuf-2.0/2.10.0/loaders"
    os.environ["GDK_PIXBUF_MODULEDIR"] = str(loaders)
    cache = config_dir() / "loaders.cache"
    data = subprocess.check_output([binary / "gdk-pixbuf-query-loaders.exe", *loaders.glob("*.dll")],
                                   creationflags=subprocess.CREATE_NO_WINDOW)
    cache.write_bytes(data)
    os.environ["GDK_PIXBUF_MODULE_FILE"] = str(cache)
