#!/usr/bin/env python3
"""Hang a local AI usage dock on the current desktop."""

from __future__ import annotations

import fcntl
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from usage_dock.present import format_remaining, sort_snapshots
from usage_dock.registry import collect_snapshots
from usage_dock.settings import config_dir


def dump() -> None:
    snaps = sort_snapshots(collect_snapshots())
    if not snaps:
        print("没有发现本地 AI 工具")
        return
    for snap in snaps:
        plan = f" · {snap.plan}" if snap.plan else ""
        account = f" · {snap.account}" if snap.account else ""
        note = f"  {snap.note}" if snap.note else ""
        print(f"{snap.mark} {snap.name}{account}{plan}{note}")
        print(f"  {snap.source}")
        for window in snap.windows:
            remain = format_remaining(window.resets_at)
            extra = f"  剩余 {remain}" if remain else ""
            if window.used_percent is None:
                used = window.detail or "—"
            else:
                used = f"{window.used_percent:.0f}% used"
            print(f"  {window.label:>4}  {used}{extra}")
        if snap.error:
            print(f"  错误 {snap.error}")


def main() -> None:
    if "--dump" in sys.argv:
        dump()
        return
    lock_path = config_dir() / "dock.lock"
    handle = lock_path.open("w")
    try:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print("用量挂件已经在桌面上。")
        return
    handle.write(str(Path.cwd()))
    handle.flush()
    from usage_dock.ui import run

    run()


if __name__ == "__main__":
    main()
