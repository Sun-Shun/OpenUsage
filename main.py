#!/usr/bin/env python3
"""Hang a local AI usage dock on the current desktop."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from usage_dock.i18n import localized_snapshot, set_language, tr
from usage_dock.platform_io import lock_file
from usage_dock.present import format_remaining, sort_snapshots
from usage_dock.registry import collect_snapshots
from usage_dock.settings import config_dir, load_settings


def dump() -> None:
    set_language(load_settings().language)
    snaps = sort_snapshots(collect_snapshots())
    if not snaps:
        print(tr("没有发现本地 AI 工具"))
        return
    for snap in map(localized_snapshot, snaps):
        plan = f" · {snap.plan}" if snap.plan else ""
        account = f" · {snap.account}" if snap.account else ""
        note = f"  {snap.note}" if snap.note else ""
        print(f"{snap.mark} {snap.name}{account}{plan}{note}")
        print(f"  {snap.source}")
        for window in snap.windows:
            remain = format_remaining(window.resets_at)
            extra = f"  {tr('配额重置')} {remain}" if remain else ""
            if window.used_percent is None:
                used = window.detail or "—"
            else:
                used = f"{window.used_percent:.0f}% {tr('已用')}"
            print(f"  {window.label:>4}  {used}{extra}")
        if snap.error:
            print(f"  {tr('错误')} {snap.error}")


def main() -> None:
    if "--dump" in sys.argv:
        if sys.platform == "win32" and sys.stdout is not None:
            sys.stdout.reconfigure(encoding="utf-8")
        dump()
        return
    lock_path = config_dir() / "dock.lock"
    handle = lock_path.open("a+b")
    try:
        lock_file(handle)
    except BlockingIOError:
        set_language(load_settings().language)
        print(tr("用量挂件已经在桌面上。"))
        return
    if sys.platform == "win32":
        from usage_dock.windows import prepare_runtime
        prepare_runtime()
    from usage_dock.ui import run

    run()


if __name__ == "__main__":
    main()
