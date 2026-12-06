"""Collect license notices and source URLs for the runtime shipped in the DMG."""

import ast
import re
import shutil
import subprocess
import sys
from importlib.metadata import distribution
from pathlib import Path


def copy_notices(source: Path, destination: Path) -> None:
    for path in source.iterdir():
        if path.is_file() and re.match(r"LICENSE|COPYING|COPYRIGHT|NOTICE|AUTHORS|[ALM]GPL[-_.]", path.name, re.I):
            shutil.copyfile(path, destination / path.name)


def main() -> None:
    analysis, dest = map(Path, sys.argv[1:])
    dest.mkdir(parents=True, exist_ok=True)
    shutil.copyfile("LICENSE", dest / "OpenUsage.txt")
    cellar = Path(subprocess.check_output(["brew", "--cellar"], text=True).strip()).resolve()
    kegs = set()
    for group in ast.literal_eval(analysis.read_text(encoding="utf-8")):
        if not isinstance(group, list):
            continue
        for entry in group:
            if not isinstance(entry, tuple) or len(entry) != 3 or not isinstance(entry[1], str):
                continue
            source = Path(entry[1]).resolve()
            if source.is_relative_to(cellar):
                kegs.add(cellar.joinpath(*source.relative_to(cellar).parts[:2]))
    sources = ["OpenUsage source: https://github.com/Sun-Shun/OpenUsage\n\nBundled dependencies:\n"]
    for keg in sorted(kegs):
        name = keg.parent.name
        target = dest / name
        target.mkdir(exist_ok=True)
        copy_notices(keg, target)
        for doc in (keg / "share" / "doc").glob("*"):
            if doc.is_dir():
                copy_notices(doc, target)
        formula = next((keg / ".brew").glob("*.rb"), None)
        if formula:
            urls = re.findall(r'^\s*url\s+"(https?://[^"]+)"', formula.read_text(encoding="utf-8"), re.M)
        elif name.startswith("python@"):
            version = keg.name.split("_", 1)[0]
            urls = [f"https://www.python.org/ftp/python/{version}/Python-{version}.tar.xz"]
        else:
            urls = []
        urls.append(f"https://formulae.brew.sh/formula/{name}")
        sources.append(f"{name} {keg.name}\n" + "\n".join(dict.fromkeys(urls)) + "\n")
    for name, url in (
        ("pyinstaller", "https://pypi.org/project/pyinstaller/"),
        ("pyinstaller-hooks-contrib", "https://pypi.org/project/pyinstaller-hooks-contrib/"),
        ("certifi", "https://pypi.org/project/certifi/"),
    ):
        package = distribution(name)
        target = dest / name
        target.mkdir(exist_ok=True)
        for item in package.files or ():
            if "licenses" in item.parts:
                shutil.copyfile(package.locate_file(item), target / item.name)
        sources.append(f"{name} {package.version}\n{url}{package.version}/\n")
    (dest / "Sources.txt").write_text("\n".join(sources), encoding="utf-8")


if __name__ == "__main__":
    main()
