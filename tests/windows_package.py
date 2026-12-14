"""Smoke-test an extracted Windows release on a clean runner, using bundled Python."""

import ctypes
import subprocess
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from usage_dock import settings, windows
from usage_dock.platform_io import lock_file


def check_launcher():
    user32 = ctypes.windll.user32
    assert not user32.FindWindowW(None, "OpenUsage"), "Use an isolated desktop"
    subprocess.run(["OpenUsage.exe"], check=True, timeout=20)
    for _ in range(100):
        time.sleep(0.3)
        hwnd = user32.FindWindowW(None, "OpenUsage")
        if hwnd and user32.IsWindowVisible(hwnd):
            break
    else:
        raise AssertionError("Launcher did not show the dock")
    try:
        with (settings.config_dir() / "dock.lock").open("a+b") as handle:
            try:
                lock_file(handle)
            except BlockingIOError:
                pass
            else:
                raise AssertionError("Single-instance lock missing")
    finally:
        user32.PostMessageW(hwnd, 0x10, 0, 0)
    print("Launcher, visible window and lock OK", flush=True)


def check_interface():
    windows.prepare_runtime()
    from usage_dock.ui import Gtk, ProviderSnapshot, QuotaRing, UsageDock, UsageWindow

    def settle():
        end = time.monotonic() + 0.5
        while time.monotonic() < end:
            while Gtk.events_pending():
                Gtk.main_iteration()
            time.sleep(0.01)

    def descendants(widget):
        yield widget
        if isinstance(widget, Gtk.Container):
            for child in widget.get_children():
                yield from descendants(child)

    with tempfile.TemporaryDirectory() as temp, patch.object(UsageDock, "refresh"), \
            patch.object(settings, "settings_path", return_value=Path(temp) / "settings.json"):
        dock = UsageDock(settings.Settings(width=360, height=520, user_sized=True))
        periods = [UsageWindow("session", "5h", 25), UsageWindow("weekly", "wk", 70)]
        dock._finish_refresh(0, [ProviderSnapshot("codex", "Codex", "C", plan="Plus", windows=periods),
                                 ProviderSnapshot("antigravity", "Antigravity", "A", windows=periods)])
        settle()
        assert len(dock._card_map["codex"]._window_rows) == 2
        dock._gear_button.clicked()
        dock._on_language(None, "en")
        settle()
        assert dock._title_widget.get_text() == "Settings"
        for button in dock.palette_buttons.get_children():
            button.clicked()
        dock.transparency_buttons.get_children()[2].clicked()
        settle()
        assert settings.load_settings().palette == "white"
        assert settings.load_settings().transparency == 30
        dock._toggle_settings(False)
        dock._set_summary("tiny")
        settle()
        assert len([w for w in descendants(dock) if isinstance(w, QuotaRing)]) == 2
        def pick_period(index):
            cell = dock._summary_cells["codex"]
            point = cell.translate_coordinates(dock, cell.get_allocated_width() // 2,
                                               cell.get_allocated_height() // 2)
            menu = dock._summary_menu(*point)
            item = menu.get_children()[index]
            item.activate()
            menu.destroy()
            settle()

        pick_period(3)  # 5h
        assert settings.load_settings().summary_keys == {"codex": "session"}
        ring = next(w for w in descendants(dock._summary_cells["codex"]) if isinstance(w, QuotaRing))
        assert abs(ring.fraction - 0.25) < 0.001
        width = dock.get_size()[0]
        dock._mini_scale.set_value(150)
        settle()
        assert dock.get_size()[0] > width
        dock._set_summary("strip")
        settle()
        assert dock._strip
        pick_period(4)  # weekly
        assert settings.load_settings().summary_keys == {"codex": "weekly"}
        pick_period(2)  # automatic
        assert settings.load_settings().summary_keys == {}
        from gi.repository import Gdk
        for mode in ("strip", "tiny", "full"):
            dock._set_summary(mode)
            settle()
            for horizontal in (True, False):
                x, y = dock.get_position()
                w, h = dock.get_size()
                event = SimpleNamespace(button=1, type=Gdk.EventType.BUTTON_PRESS,
                                        x_root=x + (w - 3 if horizontal else w // 2),
                                        y_root=y + (h // 2 if horizontal else h - 3))
                assert dock._on_edge_press(dock, event)
                event.x_root += 32
                event.y_root += 24
                assert dock._on_motion(dock, event)
                assert dock._on_release(dock, event)
                settle()
                expected = (w + 32, h) if horizontal else (w, h + 24)
                assert tuple(dock.get_size()) == expected, (mode, dock.get_size(), expected)
        settle()
        assert dock._title_widget.get_text() == "OpenUsage"
        dock.destroy()
    print("Quota rows, language, theme, transparency settings, rings and resize OK", flush=True)


if __name__ == "__main__":
    check_launcher()
    check_interface()
