"""Build a portable x64 ZIP from an MSYS2 UCRT64 prefix and a compiled launcher."""

import argparse
import shutil
import subprocess
import tempfile
import tomllib
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "dist/windows"
VERSION = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"]


def build(prefix: Path, launcher: Path) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=OUT) as directory:
        stage = Path(directory) / "OpenUsage"
        stage.mkdir()
        shutil.copy2(launcher, stage / "OpenUsage.exe")
        copy_runtime(prefix, stage / "runtime")
        package(stage)


def copy_runtime(prefix: Path, runtime: Path) -> None:
    for pattern in ("bin/*.dll", "bin/python.exe", "bin/pythonw.exe", "bin/gdk-pixbuf-query-loaders.exe",
                    "lib/python3.*/**/*", "lib/girepository-1.0/*", "lib/gdk-pixbuf-2.0/**/*.dll",
                    "share/glib-2.0/schemas/*", "share/icons/**/*", "share/locale/zh_CN/**/*",
                    "share/licenses/**/*", "share/themes/**/*", "share/mime/**/*", "etc/**/*"):
        for path in prefix.glob(pattern):
            rel = path.relative_to(prefix)
            if not path.is_file() or path.suffix in (".pyc", ".a") or "__pycache__" in rel.parts:
                continue
            if "test" in rel.parts or "idlelib" in rel.parts:
                continue
            target = runtime / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)
    subprocess.run(["glib-compile-schemas", runtime / "share/glib-2.0/schemas"], check=True)


def package(stage: Path) -> None:
    for name in ("main.py", "LICENSE", "README.md", "README.zh-CN.md", "INSTALL_FOR_AGENTS.md",
                 "assets/preview-macos.png", "assets/openusage.png"):
        (stage / name).parent.mkdir(exist_ok=True)
        shutil.copy2(ROOT / name, stage / name)
    shutil.copytree(ROOT / "usage_dock", stage / "usage_dock", dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    with ZipFile(OUT / f"OpenUsage-{VERSION}-Windows-x64.zip", "w", ZIP_DEFLATED) as archive:
        for item in stage.rglob("*"):
            if item.is_file() and "__pycache__" not in item.parts:
                archive.write(item, item.relative_to(stage.parent))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prefix", type=Path)
    parser.add_argument("launcher", type=Path)
    args = parser.parse_args()
    build(args.prefix, args.launcher)
