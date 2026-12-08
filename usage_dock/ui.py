"""Always-on-top desktop dock. Presentation follows Orca's usage roster."""

from __future__ import annotations

import math
import shutil
import subprocess
import sys
import threading
from pathlib import Path

import cairo
import gi

gi.require_foreign("cairo")
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("Pango", "1.0")
from gi.repository import Gdk, GLib, Gtk, Pango

from .cache import invalidate, set_ttl
from .model import ProviderSnapshot, UsageWindow
from .present import (
    apply_budgets,
    apply_order,
    fill_fraction,
    format_remaining,
    has_usage,
    shown_percent,
    tone,
)
from .providers.feeds import import_feed
from .registry import collect_snapshots, iter_providers
from .settings import Settings, load_settings, save_settings

_MACOS = sys.platform == "darwin"
_USAGE_MODES = [("used", "已用"), ("left", "剩余")]

_TONES = {
    "green": (0.239, 0.863, 0.592),
    "yellow": (0.961, 0.769, 0.318),
    "red": (0.937, 0.325, 0.314),
    "muted": (1, 1, 1),
}

# Stable tint per tool so a narrow stack is easy to scan.
_ACCENTS = {
    "cursor": (0.45, 0.66, 0.98),
    "codex": (0.18, 0.78, 0.62),
    "antigravity": (0.98, 0.62, 0.22),
    "claude": (0.93, 0.49, 0.36),
    "gemini": (0.38, 0.74, 0.98),
    "opencode": (0.73, 0.48, 0.96),
    "copilot": (0.58, 0.66, 0.82),
    "cline": (0.33, 0.82, 0.72),
    "roocode": (0.95, 0.44, 0.58),
    "kilocode": (0.96, 0.76, 0.26),
    "windsurf": (0.24, 0.76, 0.88),
    "aider": (0.56, 0.84, 0.38),
    "continue": (0.64, 0.60, 0.96),
    "kiro": (0.78, 0.52, 0.96),
    "qwen": (0.48, 0.56, 0.98),
}
_FALLBACK_ACCENTS = (
    (0.86, 0.48, 0.68),
    (0.42, 0.80, 0.78),
    (0.92, 0.74, 0.32),
    (0.55, 0.58, 0.95),
)

_CSS = b"""
window, window.background { background-color: transparent; }
window.settings-error { background-color: #1b1c20; color: #f4f4f5; }
window.settings-error label { color: #f4f4f5; }
.dock {
  background-color: transparent;
  padding: 8px;
}
.dock label { color: #ececee; }
.dock label.muted { color: #8b8b93; }
.dock label.sub { color: #8b8b93; font-size: 10px; }
.dock label.green { color: #3ddc97; }
.dock label.yellow { color: #f5c451; }
.dock label.red { color: #ef5350; }
.dock label.title { font-weight: 700; font-size: 13px; }
.dock .settings-page,
.dock .settings-page viewport {
  background-color: #1b1c20;
  color: #f4f4f5;
}
.dock .settings-page label { color: #f4f4f5; font-size: 13px; }
.dock .settings-page label.section { font-weight: 600; color: #d1d5df; }
.dock .settings-page checkbutton { padding: 3px 0; }
.dock .settings-page checkbutton check {
  min-width: 14px;
  min-height: 14px;
  margin-right: 4px;
  background: #30333b;
  border: 1px solid #8992a5;
  border-radius: 4px;
  box-shadow: none;
}
.dock .settings-page checkbutton check:checked {
  background-color: #476fab;
  border-color: #91bbff;
  color: #ffffff;
}
.dock scrollbar, .dock scrollbar trough {
  background: transparent;
  border: none;
}
.dock scrollbar slider {
  min-width: 4px;
  min-height: 24px;
  border-radius: 2px;
  background: rgba(255, 255, 255, 0.22);
  border: none;
}
.dock scrollbar slider:hover { background-color: rgba(255, 255, 255, 0.38); }
.drag-grip {
  padding: 2px 4px;
  border-radius: 6px;
}
.drag-grip:hover {
  background-color: rgba(255, 255, 255, 0.10);
}
.drag-grip:hover label.muted {
  color: #ececee;
}
button.flat, button.flat:hover, button.flat:active {
  background: none;
  border: none;
  box-shadow: none;
  color: #c8c8ce;
  padding: 2px 6px;
  border-radius: 6px;
}
button.flat:hover { background-color: rgba(255, 255, 255, 0.08); }
button.flat.on {
  background-color: rgba(255, 255, 255, 0.14);
  color: #ffffff;
}
button.seg, button.seg:hover, button.seg:active {
  background: #30333b;
  color: #f4f4f5;
  border: 1px solid #4e5563;
  box-shadow: none;
  border-radius: 6px;
  padding: 4px 6px;
  min-width: 0;
}
button.seg:hover { background-color: #414654; }
button.seg.on, button.seg.on:hover {
  background-color: #36547e;
  border-color: #91bbff;
}
button.pill, button.pill:hover, button.pill:active {
  background: #30333b;
  border: 1px solid #4e5563;
  box-shadow: none;
  border-radius: 6px;
  padding: 2px 8px;
}
.dock .settings-page button.pill label { font-size: 12px; }
button.pill.on {
  background-color: #234e3e;
  border-color: #4f9b7b;
}
entry.budget-entry {
  background: #30333b;
  color: #f4f4f5;
  border: 1px solid #60697a;
  border-radius: 6px;
  padding: 2px 6px;
  min-height: 0;
  font-size: 12px;
}
entry.budget-entry placeholder { color: #c6cbd5; }
entry.budget-entry:focus {
  border-color: #91bbff;
}
button.seg:focus, button.pill:focus { border-color: #b8d4ff; }
.sep { background-color: rgba(255, 255, 255, 0.08); min-height: 1px; }
"""


def _app_dir() -> Path:
    return Path(__file__).resolve().parent.parent


def desktop_entry() -> str:
    script = _app_dir() / "main.py"
    return (
        "[Desktop Entry]\n"
        "Name=用量\n"
        "Comment=挂在桌面上的本地 AI 工具用量\n"
        f"Exec=python3 {script}\n"
        "Icon=utilities-system-monitor\n"
        "Terminal=false\n"
        "Type=Application\n"
        "Categories=Utility;\n"
        "StartupNotify=false\n"
    )


def install_launcher() -> None:
    dest = Path.home() / ".local" / "share" / "applications" / "usage-dock.desktop"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(desktop_entry(), encoding="utf-8")


def systemd_service_unit() -> str:
    script = _app_dir() / "main.py"
    return (
        "[Unit]\n"
        "Description=OpenUsage Desktop AI Usage Dock\n"
        "After=graphical-session.target\n"
        "\n"
        "[Service]\n"
        "Type=simple\n"
        f"ExecStart={sys.executable} {script}\n"
        "Restart=on-failure\n"
        "RestartSec=3\n"
        "\n"
        "[Install]\n"
        "WantedBy=graphical-session.target\n"
    )


def set_autostart(enabled: bool) -> None:
    if _MACOS:
        from .macos import set_autostart as set_macos_autostart

        set_macos_autostart(enabled)
        return

    dest = Path.home() / ".config" / "autostart" / "usage-dock.desktop"
    dest.parent.mkdir(parents=True, exist_ok=True)
    if enabled:
        dest.write_text(desktop_entry(), encoding="utf-8")
    elif dest.exists():
        dest.unlink()

    if not shutil.which("systemctl"):
        return
    unit_path = Path.home() / ".config" / "systemd" / "user" / "usage-dock.service"
    try:
        if enabled:
            unit_path.parent.mkdir(parents=True, exist_ok=True)
            unit_path.write_text(systemd_service_unit(), encoding="utf-8")
            subprocess.run(["systemctl", "--user", "daemon-reload"], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            subprocess.run(["systemctl", "--user", "enable", "usage-dock.service"], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            subprocess.run(["systemctl", "--user", "disable", "usage-dock.service"], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        pass


def _rounded(cr, x, y, width, height, radius) -> None:
    radius = min(radius, width / 2, height / 2)
    if radius <= 0:
        cr.rectangle(x, y, width, height)
        return
    cr.new_sub_path()
    cr.arc(x + width - radius, y + radius, radius, -math.pi / 2, 0)
    cr.arc(x + width - radius, y + height - radius, radius, 0, math.pi / 2)
    cr.arc(x + radius, y + height - radius, radius, math.pi / 2, math.pi)
    cr.arc(x + radius, y + radius, radius, math.pi, 3 * math.pi / 2)
    cr.close_path()


def _set_tone_class(label: Gtk.Label, tone_name: str) -> None:
    ctx = label.get_style_context()
    for name in ("green", "yellow", "red", "muted"):
        if name == tone_name:
            ctx.add_class(name)
        else:
            ctx.remove_class(name)


def _set_cursor(widget: Gtk.Widget, name: str | None) -> None:
    win = widget.get_window()
    if win is None:
        return
    if name is None:
        win.set_cursor(None)
        return
    cursor = Gdk.Cursor.new_from_name(widget.get_display(), name)
    win.set_cursor(cursor)


class Meter(Gtk.DrawingArea):
    def __init__(self, width: int = 72, expand: bool = False) -> None:
        super().__init__()
        self.fraction = 0.0
        self.tone_name = "muted"
        self.set_size_request(48 if expand else width, 6)
        self.set_valign(Gtk.Align.CENTER)
        self.set_vexpand(False)
        self.set_hexpand(expand)
        self.connect("draw", self._draw)

    def set_meter(self, fraction: float, tone_name: str) -> None:
        clamped = max(0.0, min(1.0, fraction))
        if abs(clamped - self.fraction) < 1e-4 and tone_name == self.tone_name:
            return
        self.fraction = clamped
        self.tone_name = tone_name
        self.queue_draw()

    def _draw(self, _widget, cr) -> bool:
        width = max(1, self.get_allocated_width())
        bar_h = 6
        y = max(0, (self.get_allocated_height() - bar_h) / 2)
        _rounded(cr, 0, y, width, bar_h, bar_h / 2)
        cr.set_source_rgba(1, 1, 1, 0.10)
        cr.fill()
        fill = width * self.fraction
        if fill <= 0:
            return False
        color = _TONES.get(self.tone_name, _TONES["muted"])
        _rounded(cr, 0, y, max(fill, 4), bar_h, bar_h / 2)
        if self.tone_name == "muted":
            cr.set_source_rgba(1, 1, 1, 0.28)
        else:
            cr.set_source_rgb(*color)
        cr.fill()
        return False


def accent_for(provider_id: str) -> tuple[float, float, float]:
    if provider_id in _ACCENTS:
        return _ACCENTS[provider_id]
    index = sum(provider_id.encode("utf-8")) % len(_FALLBACK_ACCENTS)
    return _FALLBACK_ACCENTS[index]


def _label(text: str, *classes: str, expand: bool = False, wrap: bool = False) -> Gtk.Label:
    widget = Gtk.Label(label=text)
    widget.set_xalign(0)
    widget.set_yalign(0.5)
    if wrap:
        widget.set_line_wrap(True)
        widget.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
        widget.set_ellipsize(Pango.EllipsizeMode.NONE)
        widget.set_width_chars(6)
    else:
        widget.set_ellipsize(Pango.EllipsizeMode.END)
    if expand:
        widget.set_hexpand(True)
    context = widget.get_style_context()
    for name in classes:
        context.add_class(name)
    return widget


class ToolIcon(Gtk.DrawingArea):
    """Crisp per-tool vector badge drawn with Cairo."""

    def __init__(self, provider_id: str, mark: str, rgb: tuple[float, float, float], size: int = 20) -> None:
        super().__init__()
        self.provider_id = provider_id
        self.mark = mark
        self.rgb = rgb
        self.set_size_request(size, size)
        self.set_valign(Gtk.Align.CENTER)
        self.set_halign(Gtk.Align.CENTER)
        self.connect("draw", self._draw)

    def set_icon(self, provider_id: str, mark: str, rgb: tuple[float, float, float]) -> None:
        if self.provider_id == provider_id and self.mark == mark and self.rgb == rgb:
            return
        self.provider_id = provider_id
        self.mark = mark
        self.rgb = rgb
        self.queue_draw()

    def _draw(self, _widget, cr) -> bool:
        w = self.get_allocated_width()
        h = self.get_allocated_height()
        size = min(w, h)
        if size <= 2:
            return False
        ox = (w - size) / 2.0
        oy = (h - size) / 2.0
        r, g, b = self.rgb

        _rounded(cr, ox, oy, size, size, max(4.0, size * 0.28))
        cr.set_source_rgba(r, g, b, 0.28)
        cr.fill_preserve()
        cr.set_source_rgba(r, g, b, 0.55)
        cr.set_line_width(1.0)
        cr.stroke()

        cx = ox + size / 2.0
        cy = oy + size / 2.0
        s = size * 0.34
        cr.set_source_rgba(0.96, 0.96, 0.98, 0.96)
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.set_line_join(cairo.LINE_JOIN_ROUND)

        pid = self.provider_id
        if pid == "cursor":
            # Cursor isometric 3D cube mark
            cr.set_line_width(1.35)
            pts = [
                (cx, cy - s * 0.92),
                (cx + s * 0.80, cy - s * 0.46),
                (cx + s * 0.80, cy + s * 0.46),
                (cx, cy + s * 0.92),
                (cx - s * 0.80, cy + s * 0.46),
                (cx - s * 0.80, cy - s * 0.46),
            ]
            cr.move_to(*pts[0])
            for px, py in pts[1:]:
                cr.line_to(px, py)
            cr.close_path()
            cr.stroke()
            # Inner cube facet
            cr.move_to(cx, cy)
            cr.line_to(cx + s * 0.80, cy - s * 0.46)
            cr.move_to(cx, cy)
            cr.line_to(cx - s * 0.80, cy - s * 0.46)
            cr.move_to(cx, cy)
            cr.line_to(cx, cy + s * 0.92)
            cr.stroke()
            # Bright top-right highlight triangle
            cr.move_to(cx, cy - s * 0.92)
            cr.line_to(cx + s * 0.80, cy - s * 0.46)
            cr.line_to(cx, cy)
            cr.close_path()
            cr.fill()
        elif pid == "codex":
            # OpenAI / Codex 6-petal interlocking knot
            cr.set_line_width(1.25)
            ring_r = s * 0.44
            offset = s * 0.38
            for idx in range(6):
                ang = idx * math.pi / 3.0 - math.pi / 2.0
                px = cx + math.cos(ang) * offset
                py = cy + math.sin(ang) * offset
                cr.arc(px, py, ring_r, ang - 1.15, ang + 1.45)
                cr.stroke()
        elif pid == "antigravity":
            # Antigravity sleek orbital A / lifted delta
            cr.set_line_width(1.65)
            cr.move_to(cx - s * 0.68, cy + s * 0.78)
            cr.curve_to(cx - s * 0.38, cy - s * 0.15, cx - s * 0.16, cy - s * 0.82, cx, cy - s * 0.85)
            cr.curve_to(cx + s * 0.16, cy - s * 0.82, cx + s * 0.38, cy - s * 0.15, cx + s * 0.68, cy + s * 0.78)
            cr.stroke()
            cr.move_to(cx - s * 0.85, cy + s * 0.35)
            cr.curve_to(cx - s * 0.25, cy - s * 0.05, cx + s * 0.25, cy - s * 0.05, cx + s * 0.85, cy + s * 0.35)
            cr.stroke()
        elif pid == "claude":
            # Claude 12-ray starburst asterisk
            cr.set_line_width(1.35)
            for idx in range(12):
                ang = idx * math.pi / 6.0
                inner = s * 0.18 if idx % 2 == 0 else s * 0.28
                outer = s * 0.92 if idx % 2 == 0 else s * 0.72
                cr.move_to(cx + math.cos(ang) * inner, cy + math.sin(ang) * inner)
                cr.line_to(cx + math.cos(ang) * outer, cy + math.sin(ang) * outer)
                cr.stroke()
        elif pid == "gemini":
            # Gemini 4-point concave sparkle star
            cr.move_to(cx, cy - s * 0.95)
            cr.curve_to(cx + s * 0.14, cy - s * 0.14, cx + s * 0.14, cy - s * 0.14, cx + s * 0.95, cy)
            cr.curve_to(cx + s * 0.14, cy + s * 0.14, cx + s * 0.14, cy + s * 0.14, cx, cy + s * 0.95)
            cr.curve_to(cx - s * 0.14, cy + s * 0.14, cx - s * 0.14, cy + s * 0.14, cx - s * 0.95, cy)
            cr.curve_to(cx - s * 0.14, cy - s * 0.14, cx - s * 0.14, cy - s * 0.14, cx, cy - s * 0.95)
            cr.close_path()
            cr.fill()
        elif pid == "opencode":
            # OpenCode nested square frame + inner solid block
            cr.set_line_width(1.5)
            cr.rectangle(cx - s * 0.78, cy - s * 0.78, s * 1.56, s * 1.56)
            cr.stroke()
            cr.rectangle(cx - s * 0.32, cy - s * 0.32, s * 0.64, s * 0.64)
            cr.fill()
        elif pid == "copilot":
            # GitHub Copilot visor + goggles
            cr.set_line_width(1.45)
            _rounded(cr, cx - s * 0.88, cy - s * 0.36, s * 1.76, s * 0.88, s * 0.40)
            cr.stroke()
            cr.arc(cx - s * 0.35, cy + s * 0.08, s * 0.19, 0, 2 * math.pi)
            cr.arc(cx + s * 0.35, cy + s * 0.08, s * 0.19, 0, 2 * math.pi)
            cr.fill()
            cr.move_to(cx - s * 0.55, cy - s * 0.38)
            cr.line_to(cx - s * 0.72, cy - s * 0.74)
            cr.move_to(cx + s * 0.55, cy - s * 0.38)
            cr.line_to(cx + s * 0.72, cy - s * 0.74)
            cr.stroke()
        elif pid == "cline":
            cr.set_line_width(1.7)
            cr.arc(cx + s * 0.12, cy, s * 0.65, 0.55, 2 * math.pi - 0.55)
            cr.stroke()
        elif pid == "roocode":
            cr.set_line_width(1.6)
            cr.move_to(cx - s * 0.50, cy + s * 0.72)
            cr.line_to(cx - s * 0.50, cy - s * 0.72)
            cr.line_to(cx + s * 0.35, cy - s * 0.72)
            cr.arc(cx + s * 0.20, cy - s * 0.34, s * 0.38, -math.pi / 2, math.pi / 2)
            cr.line_to(cx - s * 0.50, cy + s * 0.04)
            cr.stroke()
            cr.move_to(cx + s * 0.05, cy + s * 0.04)
            cr.line_to(cx + s * 0.62, cy + s * 0.72)
            cr.stroke()
        elif pid == "kilocode":
            cr.set_line_width(1.7)
            cr.move_to(cx - s * 0.48, cy - s * 0.72)
            cr.line_to(cx - s * 0.48, cy + s * 0.72)
            cr.stroke()
            cr.move_to(cx + s * 0.52, cy - s * 0.72)
            cr.line_to(cx - s * 0.35, cy)
            cr.line_to(cx + s * 0.52, cy + s * 0.72)
            cr.stroke()
        elif pid == "windsurf":
            cr.set_line_width(1.6)
            cr.move_to(cx - s * 0.82, cy - s * 0.25)
            cr.curve_to(cx - s * 0.30, cy - s * 0.75, cx + s * 0.25, cy + s * 0.25, cx + s * 0.82, cy - s * 0.25)
            cr.stroke()
            cr.move_to(cx - s * 0.82, cy + s * 0.35)
            cr.curve_to(cx - s * 0.30, cy - s * 0.15, cx + s * 0.25, cy + s * 0.85, cx + s * 0.82, cy + s * 0.35)
            cr.stroke()
        elif pid == "aider":
            cr.move_to(cx + s * 0.18, cy - s * 0.88)
            cr.line_to(cx - s * 0.52, cy + s * 0.08)
            cr.line_to(cx + s * 0.04, cy + s * 0.08)
            cr.line_to(cx - s * 0.18, cy + s * 0.88)
            cr.line_to(cx + s * 0.52, cy - s * 0.08)
            cr.line_to(cx - s * 0.04, cy - s * 0.08)
            cr.close_path()
            cr.fill()
        elif pid == "continue":
            cr.set_line_width(1.6)
            cr.move_to(cx - s * 0.65, cy - s * 0.52)
            cr.line_to(cx - s * 0.05, cy)
            cr.line_to(cx - s * 0.65, cy + s * 0.52)
            cr.stroke()
            cr.move_to(cx + s * 0.05, cy - s * 0.52)
            cr.line_to(cx + s * 0.65, cy)
            cr.line_to(cx + s * 0.05, cy + s * 0.52)
            cr.stroke()
        elif pid == "kiro":
            cr.move_to(cx, cy - s * 0.88)
            cr.line_to(cx + s * 0.72, cy)
            cr.line_to(cx, cy + s * 0.88)
            cr.line_to(cx - s * 0.72, cy)
            cr.close_path()
            cr.fill()
        elif pid == "qwen":
            cr.set_line_width(1.6)
            cr.arc(cx, cy - s * 0.06, s * 0.64, 0, 2 * math.pi)
            cr.stroke()
            cr.move_to(cx + s * 0.25, cy + s * 0.28)
            cr.line_to(cx + s * 0.78, cy + s * 0.78)
            cr.stroke()
        else:
            cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
            cr.set_font_size(size * 0.56)
            ext = cr.text_extents(self.mark or "•")
            cr.move_to(cx - (ext.width / 2.0 + ext.x_bearing), cy - (ext.height / 2.0 + ext.y_bearing))
            cr.show_text(self.mark or "•")
        return False


class _WindowRow:
    """In-place updatable row for a single UsageWindow."""

    def __init__(self, window: UsageWindow, show_used: bool) -> None:
        self.has_meter = window.used_percent is not None
        self.meter: Meter | None = None
        self.pct_label: Gtk.Label | None = None
        self.remain_label: Gtk.Label | None = None
        self.detail_label: Gtk.Label | None = None
        self.sub_label: Gtk.Label | None = None
        self.name_label = _label(window.label, "muted")

        if self.has_meter:
            self.box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
            bar_row = Gtk.Box(spacing=6)
            bar_row.pack_start(self.name_label, False, False, 0)
            self.meter = Meter(expand=True)
            self.pct_label = _label("", "muted")
            self.remain_label = _label("", "muted")
            self.remain_label.set_tooltip_text("配额重置倒计时")
            bar_row.pack_start(self.meter, True, True, 0)
            bar_row.pack_start(self.pct_label, False, False, 0)
            bar_row.pack_start(self.remain_label, False, False, 0)
            self.box.pack_start(bar_row, False, False, 0)
            if window.detail:
                self.sub_label = _label(window.detail, "sub", expand=True)
                self.sub_label.set_xalign(1.0)
                self.box.pack_start(self.sub_label, False, False, 0)
        else:
            self.box = Gtk.Box(spacing=6)
            self.box.pack_start(self.name_label, False, False, 0)
            self.detail_label = _label("", "muted", expand=True, wrap=True)
            self.box.pack_start(self.detail_label, True, True, 0)
        self.update(window, show_used)

    def update(self, window: UsageWindow, show_used: bool) -> None:
        if self.name_label.get_text() != window.label:
            self.name_label.set_text(window.label)
        if not self.has_meter:
            text = window.detail or "—"
            if self.detail_label is not None and self.detail_label.get_text() != text:
                self.detail_label.set_text(text)
            return
        assert window.used_percent is not None
        assert self.meter is not None and self.pct_label is not None and self.remain_label is not None
        tone_name = tone(window.used_percent)
        self.meter.set_meter(fill_fraction(window.used_percent, show_used), tone_name)
        pct_text = f"{shown_percent(window.used_percent, show_used)}%"
        if self.pct_label.get_text() != pct_text:
            self.pct_label.set_text(pct_text)
        _set_tone_class(self.pct_label, tone_name)
        remain = format_remaining(window.resets_at) or ""
        if self.remain_label.get_text() != remain:
            self.remain_label.set_text(remain)
        self.remain_label.set_visible(bool(remain))
        self.remain_label.set_no_show_all(not remain)
        if self.sub_label is not None and window.detail:
            if self.sub_label.get_text() != window.detail:
                self.sub_label.set_text(window.detail)


class ToolCard(Gtk.EventBox):
    def __init__(self, provider_id: str, rgb: tuple[float, float, float]) -> None:
        super().__init__()
        self.provider_id = provider_id
        self.rgb = rgb
        self._dragged = False
        self._structure_sig: tuple | None = None
        self._window_rows: list[_WindowRow] = []
        self._note_label: Gtk.Label | None = None
        self._error_label: Gtk.Label | None = None

        self.set_app_paintable(True)
        self.body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self.body.set_margin_start(8)
        self.body.set_margin_end(8)
        self.body.set_margin_top(7)
        self.body.set_margin_bottom(7)
        self.add(self.body)

        self.head = Gtk.Box(spacing=6)
        self.drag_handle = Gtk.EventBox()
        self.drag_handle.set_valign(Gtk.Align.FILL)
        self.drag_handle.get_style_context().add_class("drag-grip")
        self.drag_handle.add_events(
            Gdk.EventMask.BUTTON_PRESS_MASK
            | Gdk.EventMask.BUTTON_RELEASE_MASK
            | Gdk.EventMask.POINTER_MOTION_MASK
            | Gdk.EventMask.ENTER_NOTIFY_MASK
            | Gdk.EventMask.LEAVE_NOTIFY_MASK
        )
        grip = _label("⋮", "muted")
        grip.set_tooltip_text("按住上下拖动排序")
        self.drag_handle.add(grip)
        self.drag_handle.connect("enter-notify-event", self._on_grip_enter)
        self.drag_handle.connect("leave-notify-event", self._on_grip_leave)
        self.head.pack_start(self.drag_handle, False, False, 0)

        self._icon = ToolIcon(provider_id, "", rgb)
        self.head.pack_start(self._icon, False, False, 0)

        self._title_label = _label("", expand=True, wrap=True)
        self.head.pack_start(self._title_label, True, True, 0)

        self._headline_label = _label("", "muted")
        self.head.pack_start(self._headline_label, False, False, 0)

        self.hide_button = Gtk.Button(label="×")
        self.hide_button.get_style_context().add_class("flat")
        self.hide_button.set_tooltip_text("隐藏")
        self.head.pack_end(self.hide_button, False, False, 0)

        self.body.pack_start(self.head, False, False, 0)
        self._rows_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self.body.pack_start(self._rows_box, False, False, 0)
        self.connect("draw", self._draw)

    def _on_grip_enter(self, widget, _event) -> bool:
        if not self._dragged:
            _set_cursor(widget, "grab")
        return False

    def _on_grip_leave(self, widget, _event) -> bool:
        if not self._dragged:
            _set_cursor(widget, None)
        return False

    def set_dragged(self, active: bool) -> None:
        if self._dragged == active:
            return
        self._dragged = active
        _set_cursor(self.drag_handle, "grabbing" if active else "grab")
        self.queue_draw()

    def update(self, snap: ProviderSnapshot, show_used: bool, show_all: bool) -> bool:
        """Update card contents in-place. Returns True when row structure changed."""
        self.set_tooltip_text(snap.source or None)
        self._icon.set_icon(snap.id, snap.mark, self.rgb)
        title = snap.name if not snap.plan else f"{snap.name} · {snap.plan}"
        if self._title_label.get_text() != title:
            self._title_label.set_text(title)

        headline = snap.tightest()
        if headline is not None and headline.used_percent is not None:
            hl_text = f"{shown_percent(headline.used_percent, show_used)}%"
            hl_tone = tone(headline.used_percent)
            if self._headline_label.get_text() != hl_text:
                self._headline_label.set_text(hl_text)
            _set_tone_class(self._headline_label, hl_tone)
            self._headline_label.set_no_show_all(False)
            self._headline_label.show()
        else:
            self._headline_label.set_no_show_all(True)
            self._headline_label.hide()

        windows = snap.windows if show_all else ([headline] if headline is not None else [])
        windows = [item for item in windows if item is not None]
        note = snap.note or (snap.source if not snap.error else "")
        show_note = bool(not windows and note)
        show_err = bool(snap.error)
        sig = (
            tuple((item.key, item.used_percent is not None, bool(item.detail)) for item in windows),
            show_note,
            show_err,
        )
        if sig == self._structure_sig:
            for row, item in zip(self._window_rows, windows):
                row.update(item, show_used)
            if show_note and self._note_label is not None and self._note_label.get_text() != note:
                self._note_label.set_text(note)
            if show_err and self._error_label is not None and snap.error is not None:
                if self._error_label.get_text() != snap.error:
                    self._error_label.set_text(snap.error)
            return False

        self._structure_sig = sig
        for child in self._rows_box.get_children():
            self._rows_box.remove(child)
            child.destroy()
        self._window_rows = []
        self._note_label = None
        self._error_label = None
        for item in windows:
            row = _WindowRow(item, show_used)
            self._window_rows.append(row)
            self._rows_box.pack_start(row.box, False, False, 0)
        if show_note:
            self._note_label = _label(note, "muted", expand=True, wrap=True)
            self._rows_box.pack_start(self._note_label, False, False, 0)
        if show_err and snap.error:
            self._error_label = _label(snap.error, "red", expand=True)
            self._rows_box.pack_start(self._error_label, False, False, 0)
        self._rows_box.show_all()
        for row in self._window_rows:
            if row.remain_label is not None and not row.remain_label.get_text():
                row.remain_label.hide()
        return True

    def _draw(self, _widget, cr) -> bool:
        width = self.get_allocated_width()
        height = self.get_allocated_height()
        if width <= 0 or height <= 0:
            return False
        red, green, blue = self.rgb
        _rounded(cr, 0, 0, width, height, 10)
        cr.set_source_rgba(red, green, blue, 0.30 if self._dragged else 0.20)
        cr.fill()
        if self._dragged:
            _rounded(cr, 1, 1, width - 2, height - 2, 9)
            cr.set_source_rgba(red, green, blue, 0.90)
            cr.set_line_width(1.5)
            cr.stroke()
        cr.rectangle(0, 8, 3, max(4, height - 16))
        cr.set_source_rgba(red, green, blue, 0.95)
        cr.fill()
        return False


class UsageDock(Gtk.Window):
    def __init__(
        self,
        settings: Settings | None = None,
        present: bool = True,
        persist_geometry: bool = True,
    ) -> None:
        super().__init__(title="用量")
        self.settings = settings or load_settings()
        if _MACOS and settings is None:
            from .macos import autostart_enabled

            self.settings.autostart = autostart_enabled()
        self._present = present
        self._persist_geometry = persist_geometry
        self._press: tuple[float, float, int, int] | None = None
        self._dragging = False
        self._reorder: dict | None = None
        self._auto_scroll_id = 0
        self._cards: Gtk.Box | None = None
        self._card_map: dict[str, ToolCard] = {}
        self._empty_label: Gtk.Label | None = None
        self._snaps: list[ProviderSnapshot] = []
        self._snaps_by_id: dict[str, ProviderSnapshot] = {}
        self._fetching = False
        self._pending_refresh = False
        self._pending_snaps = False
        self._refresh_gen = 0
        self._fitting = False
        self._fit_queued = False
        self._fitting_target: tuple[int, int] | None = None
        self._anchored = bool(self.settings.user_placed)
        self._save_timer = 0
        self._tools_sig: tuple | None = None
        self._budget_timers: dict[str, int] = {}
        self._settings_open = False
        self._timer = 0
        set_ttl(self.settings.refresh_seconds)
        self._apply_window_hints()
        self._apply_css()

        self.root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.root.get_style_context().add_class("dock")
        self.root.set_app_paintable(True)
        self.root.connect("draw", self._paint_panel)
        self.connect("draw", self._clear_window)
        self.connect("destroy", self._on_destroy)
        self.add(self.root)

        self._build_frame()
        self.refresh()
        self._timer = GLib.timeout_add_seconds(self.settings.refresh_seconds, self._tick)

    def _apply_window_hints(self) -> None:
        self.set_app_paintable(True)
        visual = self.get_screen().get_rgba_visual()
        if visual is not None:
            self.set_visual(visual)
        self.set_decorated(False)
        self.set_keep_above(True)
        if not _MACOS:
            self.stick()
            self.set_skip_taskbar_hint(True)
            self.set_skip_pager_hint(True)
        self.set_accept_focus(True)
        self.set_focus_on_map(False)
        # Quartz hides utility windows when another application gets focus.
        self.set_type_hint(Gdk.WindowTypeHint.DOCK if _MACOS else Gdk.WindowTypeHint.UTILITY)
        self.set_resizable(True)
        self.set_default_size(self.settings.width, self.settings.height)
        geometry = Gdk.Geometry()
        geometry.min_width = 220
        geometry.min_height = 180
        self.set_geometry_hints(None, geometry, Gdk.WindowHints.MIN_SIZE)
        self.connect("configure-event", self._on_configure)
        self.set_role("usage-dock")

    def _schedule_save(self) -> None:
        if not self._persist_geometry:
            return
        if self._save_timer:
            GLib.source_remove(self._save_timer)
        self._save_timer = GLib.timeout_add(300, self._flush_save)

    def _flush_save(self) -> bool:
        self._save_timer = 0
        save_settings(self.settings)
        return False

    def _on_destroy(self, _widget) -> None:
        if self._timer:
            GLib.source_remove(self._timer)
            self._timer = 0
        if self._auto_scroll_id:
            GLib.source_remove(self._auto_scroll_id)
            self._auto_scroll_id = 0
        for timer_id in self._budget_timers.values():
            GLib.source_remove(timer_id)
        self._budget_timers.clear()
        if self._save_timer:
            GLib.source_remove(self._save_timer)
            self._save_timer = 0
            save_settings(self.settings)

    def _on_configure(self, _widget, event) -> bool:
        if not self._persist_geometry:
            return False
        if event.width < 80 or event.height < 80:
            return False
        changed = False
        is_fitted_size = (
            self._fitting
            or (
                self._fitting_target is not None
                and abs(event.width - self._fitting_target[0]) <= 2
                and abs(event.height - self._fitting_target[1]) <= 2
            )
        )
        if not is_fitted_size:
            self._fitting_target = None
            if event.width != self.settings.width or event.height != self.settings.height:
                self.settings.width = int(event.width)
                self.settings.height = int(event.height)
                changed = True
        track_position = self.settings.user_placed if _MACOS else self._anchored
        if track_position and "Wayland" not in type(self.get_display()).__name__:
            pos_x, pos_y = self.get_position()
            if (pos_x, pos_y) != (self.settings.x, self.settings.y):
                self.settings.x = pos_x
                self.settings.y = pos_y
                self.settings.user_placed = True
                changed = True
        if changed:
            self._schedule_save()
        return False

    def _clear_window(self, _widget, cr) -> bool:
        cr.save()
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_rgba(0, 0, 0, 0)
        cr.paint()
        cr.restore()
        return False

    def _paint_panel(self, widget, cr) -> bool:
        width = widget.get_allocated_width()
        height = widget.get_allocated_height()
        if width <= 0 or height <= 0:
            return False
        cr.save()
        _rounded(cr, 0, 0, width, height, 16)
        cr.set_source_rgba(0.106, 0.110, 0.125, 0.96)
        cr.fill()
        _rounded(cr, 0.5, 0.5, width - 1, height - 1, 15.5)
        cr.set_source_rgba(1, 1, 1, 0.10)
        cr.set_line_width(1)
        cr.stroke()
        cr.restore()
        return False

    def _apply_css(self) -> None:
        provider = Gtk.CssProvider()
        provider.load_from_data(_CSS)
        Gtk.StyleContext.add_provider_for_screen(
            self.get_screen(),
            provider,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
        )

    def _build_settings_page(self) -> Gtk.ScrolledWindow:
        scroll = Gtk.ScrolledWindow()
        scroll.get_style_context().add_class("settings-page")
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_overlay_scrolling(False)
        scroll.set_vexpand(True)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box.set_margin_start(4)
        box.set_margin_end(4)
        box.set_margin_top(2)
        box.set_margin_bottom(4)

        box.pack_start(_label("百分比显示", "section"), False, False, 0)
        self.used_buttons = self._segment(
            _USAGE_MODES,
            self._usage_mode(),
            self._on_mode,
        )
        box.pack_start(self.used_buttons, False, False, 0)

        box.pack_start(_label("卡片密度", "section"), False, False, 0)
        self.density_buttons = self._segment(
            [("compact", "紧凑"), ("detailed", "详细")],
            self.settings.density,
            self._on_density,
        )
        box.pack_start(self.density_buttons, False, False, 0)

        box.pack_start(_label("刷新间隔", "section"), False, False, 0)
        interval = str(self.settings.refresh_seconds)
        if interval not in {"5", "15", "30", "60"}:
            interval = "15"
        self.refresh_buttons = self._segment(
            [("5", "5秒"), ("15", "15秒"), ("30", "30秒"), ("60", "60秒")],
            interval,
            self._on_interval,
        )
        box.pack_start(self.refresh_buttons, False, False, 0)

        sep1 = Gtk.Box()
        sep1.get_style_context().add_class("sep")
        box.pack_start(sep1, False, False, 2)

        self.hide_empty_check = Gtk.CheckButton(label="隐藏暂无用量的工具")
        self.hide_empty_check.set_active(self.settings.hide_empty)
        self.hide_empty_check.connect("toggled", self._on_hide_empty)
        box.pack_start(self.hide_empty_check, False, False, 0)

        self.autostart = Gtk.CheckButton(label="登录后自动打开" if _MACOS else "开机时挂到桌面")
        self.autostart.set_active(self.settings.autostart)
        self.autostart.connect("toggled", self._on_autostart)
        box.pack_start(self.autostart, False, False, 0)

        sep2 = Gtk.Box()
        sep2.get_style_context().add_class("sep")
        box.pack_start(sep2, False, False, 2)

        box.pack_start(_label("本地工具管理（可设 7 天预算 $）", "section"), False, False, 0)
        add_tool = Gtk.Button(label="导入工具 JSON")
        add_tool.get_style_context().add_class("seg")
        add_tool.set_tooltip_text("用 JSON 文件添加自定义用量来源")
        add_tool.connect("clicked", self._import_tool)
        box.pack_start(add_tool, False, False, 0)
        self._tools_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        box.pack_start(self._tools_box, False, False, 0)

        actions = Gtk.Box(spacing=6)
        actions.set_margin_top(4)
        refresh_btn = Gtk.Button(label="立即刷新")
        refresh_btn.get_style_context().add_class("seg")
        refresh_btn.connect("clicked", lambda *_: self.refresh(force=True))
        back_btn = Gtk.Button(label="返回")
        back_btn.get_style_context().add_class("seg")
        back_btn.get_style_context().add_class("on")
        back_btn.connect("clicked", lambda *_: self._toggle_settings(False))
        actions.pack_start(refresh_btn, True, True, 0)
        actions.pack_start(back_btn, True, True, 0)
        box.pack_start(actions, False, False, 0)

        scroll.add(box)
        return scroll

    def _segment(self, options: list[tuple[str, str]], active: str, callback) -> Gtk.Box:
        row = Gtk.Box(spacing=4)
        row.set_homogeneous(True)
        for key, text in options:
            button = Gtk.Button(label=text)
            button.get_style_context().add_class("seg")
            if key == active:
                button.get_style_context().add_class("on")
            button.connect("clicked", callback, key)
            row.pack_start(button, True, True, 0)
        return row

    def _detected_tools(self) -> list[tuple[str, str, str]]:
        """Return (id, name, mark) for all locally detected providers plus any hidden ids."""
        seen = {snap.id: (snap.name, snap.mark) for snap in self._snaps}
        for ident in self.settings.hidden or []:
            seen.setdefault(ident, (ident, "•"))
        return sorted(
            ((ident, name, mark) for ident, (name, mark) in seen.items()),
            key=lambda tool: tool[1].casefold(),
        )

    def _sync_segments(self) -> None:
        self._paint_segment(self.used_buttons, self._usage_mode())
        self._paint_segment(self.density_buttons, self.settings.density)
        self._paint_segment(self.refresh_buttons, str(self.settings.refresh_seconds))
        self.hide_empty_check.set_active(self.settings.hide_empty)
        self.autostart.set_active(self.settings.autostart)
        if not self._settings_open:
            return
        tools = self._detected_tools()
        hidden = set(self.settings.hidden or [])
        native_quota = {"cursor", "codex", "antigravity"}
        native_quota.update(
            snap.id for snap in self._snaps if any(w.used_percent is not None for w in snap.windows)
        )
        sig = tuple((ident, name, mark, ident not in hidden, ident in native_quota) for ident, name, mark in tools)
        if sig == self._tools_sig:
            return
        self._tools_sig = sig
        for child in self._tools_box.get_children():
            self._tools_box.remove(child)
            child.destroy()
        budgets = self.settings.budgets or {}
        for ident, name, mark, shown, has_native in sig:
            row = Gtk.Box(spacing=6)
            row.pack_start(ToolIcon(ident, mark, accent_for(ident), size=16), False, False, 0)
            row.pack_start(_label(name, expand=True), True, True, 0)
            if not has_native:
                entry = Gtk.Entry()
                entry.get_style_context().add_class("budget-entry")
                entry.set_width_chars(6)
                entry.set_max_length(10)
                entry.set_placeholder_text("预算$")
                entry.set_tooltip_text("设置 7 天预算（美元），填后显示进度条")
                entry.set_input_purpose(Gtk.InputPurpose.NUMBER)
                if ident in budgets:
                    val = budgets[ident]
                    entry.set_text(str(int(val)) if abs(val - round(val)) < 0.005 else f"{val:.2f}")
                entry.connect("changed", self._on_budget_changed, ident)
                entry.connect("activate", self._on_budget_commit, ident)
                entry.connect("focus-out-event", self._on_budget_focus_out, ident)
                row.pack_start(entry, False, False, 0)
            btn = Gtk.Button(label="显示" if shown else "已隐藏")
            btn.get_style_context().add_class("pill")
            if shown:
                btn.get_style_context().add_class("on")
            btn.connect("clicked", self._toggle_provider, ident)
            row.pack_end(btn, False, False, 0)
            self._tools_box.pack_start(row, False, False, 0)
        self._tools_box.show_all()

    def _paint_segment(self, row: Gtk.Box, active: str) -> None:
        labels = {
            "已用": "used",
            "剩余": "left",
            "紧凑": "compact",
            "详细": "detailed",
            "5秒": "5",
            "15秒": "15",
            "30秒": "30",
            "60秒": "60",
        }
        for button in row.get_children():
            key = labels.get(button.get_label(), "")
            context = button.get_style_context()
            if key == active:
                context.add_class("on")
            else:
                context.remove_class("on")

    def _usage_mode(self) -> str:
        return "used" if self.settings.usage_show_used else "left"

    def _on_mode(self, _button, key: str) -> None:
        if key == self._usage_mode():
            return
        self.settings.usage_show_used = key == "used"
        self._schedule_save()
        self._sync_segments()
        self._fill_cards()

    def _import_tool(self, _button) -> None:
        chooser = Gtk.FileChooserNative.new(
            "导入工具 JSON", self, Gtk.FileChooserAction.OPEN, "导入", "取消",
        )
        json_files = Gtk.FileFilter()
        json_files.set_name("JSON 文件")
        json_files.add_pattern("*.json")
        json_files.add_pattern("*.JSON")
        chooser.add_filter(json_files)
        response = chooser.run()
        filename = chooser.get_filename()
        chooser.destroy()
        if response != Gtk.ResponseType.ACCEPT or not filename:
            return
        try:
            snap = import_feed(Path(filename), {provider.id for provider in iter_providers()})
        except (OSError, ValueError, TypeError) as exc:
            self._settings_error("无法导入工具", str(exc))
            return
        self._unhide(None, snap.id)
        self._toggle_settings(False)

    def _on_density(self, _button, key: str) -> None:
        self.settings.density = key
        self._schedule_save()
        self._sync_segments()
        self._fill_cards()

    def _on_interval(self, _button, key: str) -> None:
        self.settings.refresh_seconds = int(key)
        set_ttl(self.settings.refresh_seconds)
        self._schedule_save()
        self._sync_segments()
        self._restart_timer()
        self.refresh(force=True)

    def _on_hide_empty(self, button: Gtk.CheckButton) -> None:
        self.settings.hide_empty = button.get_active()
        self._schedule_save()
        self._fill_cards()

    def _restart_timer(self) -> None:
        if self._timer:
            GLib.source_remove(self._timer)
        self._timer = GLib.timeout_add_seconds(self.settings.refresh_seconds, self._tick)

    def _on_autostart(self, button: Gtk.CheckButton) -> None:
        enabled = button.get_active()
        if enabled == self.settings.autostart:
            return
        try:
            set_autostart(enabled)
        except OSError as exc:
            button.set_active(self.settings.autostart)
            self._settings_error("无法更改自动启动设置", str(exc))
            return
        self.settings.autostart = enabled
        self._schedule_save()

    def _settings_error(self, title: str, detail: str) -> None:
        dialog = Gtk.MessageDialog(
            transient_for=self, modal=True, message_type=Gtk.MessageType.ERROR,
            buttons=Gtk.ButtonsType.CLOSE, text=title,
        )
        dialog.get_style_context().add_class("settings-error")
        dialog.format_secondary_text(detail)
        dialog.run()
        dialog.destroy()

    def _apply_budget_text(self, text: str, ident: str) -> None:
        raw = text.strip().lstrip("$￥").strip()
        budgets = dict(self.settings.budgets or {})
        if not raw:
            changed = ident in budgets
            budgets.pop(ident, None)
        else:
            try:
                val = float(raw)
            except ValueError:
                return
            if val <= 0 or val != val:
                return
            changed = budgets.get(ident) != val
            budgets[ident] = val
        if not changed:
            return
        self.settings.budgets = budgets
        self._schedule_save()
        self._fill_cards()

    def _on_budget_changed(self, entry: Gtk.Entry, ident: str) -> None:
        old = self._budget_timers.pop(ident, 0)
        if old:
            GLib.source_remove(old)

        def commit() -> bool:
            self._budget_timers.pop(ident, None)
            self._apply_budget_text(entry.get_text(), ident)
            return False

        self._budget_timers[ident] = GLib.timeout_add(300, commit)

    def _on_budget_commit(self, entry: Gtk.Entry, ident: str) -> None:
        old = self._budget_timers.pop(ident, 0)
        if old:
            GLib.source_remove(old)
        self._apply_budget_text(entry.get_text(), ident)

    def _on_budget_focus_out(self, entry: Gtk.Entry, _event, ident: str) -> bool:
        self._on_budget_commit(entry, ident)
        return False

    def _toggle_provider(self, _button, ident: str) -> None:
        hidden = list(self.settings.hidden or [])
        if ident in hidden:
            self._unhide(None, ident)
        else:
            self._hide_provider(None, ident)

    def _unhide(self, _button, ident: str) -> None:
        self.settings.hidden = [item for item in (self.settings.hidden or []) if item != ident]
        self._schedule_save()
        self._tools_sig = None
        self._sync_segments()
        self._fill_cards()
        self.refresh(force=True)

    def _hide_provider(self, _button, ident: str) -> None:
        hidden = list(self.settings.hidden or [])
        if ident not in hidden:
            hidden.append(ident)
        self.settings.hidden = hidden
        self._schedule_save()
        self._tools_sig = None
        self._sync_segments()
        self._fill_cards()

    def _tick(self) -> bool:
        self.refresh()
        return True

    def refresh(self, force: bool = False) -> None:
        if self._fetching:
            if force:
                self._pending_refresh = True
            return
        self._fetching = True
        self._pending_refresh = False
        self._refresh_gen += 1
        gen = self._refresh_gen

        def on_batch(batch: list[ProviderSnapshot]) -> None:
            GLib.idle_add(self._apply_batch, gen, batch)

        def work() -> None:
            if force:
                invalidate()
            snaps = collect_snapshots(on_batch=on_batch)
            GLib.idle_add(self._finish_refresh, gen, snaps)

        threading.Thread(target=work, daemon=True).start()

    def _apply_batch(self, gen: int, batch: list[ProviderSnapshot]) -> bool:
        if gen != self._refresh_gen:
            return False
        for snap in batch:
            self._snaps_by_id[snap.id] = snap
        self._snaps = list(self._snaps_by_id.values())
        if self._reorder is not None:
            self._pending_snaps = True
            return False
        self._fill_cards()
        if self._settings_open:
            self._sync_segments()
        return False

    def _finish_refresh(self, gen: int, snaps: list[ProviderSnapshot]) -> bool:
        if gen != self._refresh_gen:
            return False
        self._fetching = False
        self._snaps = snaps
        self._snaps_by_id = {snap.id: snap for snap in snaps}
        if self._reorder is not None:
            self._pending_snaps = True
        else:
            self._fill_cards()
        if self._settings_open:
            self._sync_segments()
        if self._pending_refresh:
            self.refresh(force=True)
        return False

    def _shown_snaps(self) -> list[ProviderSnapshot]:
        hidden = set(self.settings.hidden or [])
        visible = [
            snap for snap in self._snaps
            if snap.id not in hidden and (not self.settings.hide_empty or has_usage(snap))
        ]
        budgeted = apply_budgets(visible, self.settings.budgets)
        return apply_order(budgeted, self.settings.order)

    def _title_text(self) -> str:
        if self._settings_open:
            return "用量 · 设置"
        arrow = "▾" if self.settings.expanded else "▸"
        return f"用量 {arrow}"

    def _build_frame(self) -> None:
        top = Gtk.Box(spacing=4)
        grip = Gtk.EventBox()
        grip.add_events(
            Gdk.EventMask.BUTTON_PRESS_MASK
            | Gdk.EventMask.BUTTON_RELEASE_MASK
            | Gdk.EventMask.POINTER_MOTION_MASK
        )
        grip.connect("button-press-event", self._on_press)
        grip.connect("button-release-event", self._on_release)
        grip.connect("motion-notify-event", self._on_motion)
        self._title_widget = _label(self._title_text(), "title", expand=True)
        self._title_widget.set_tooltip_text("拖动这里移动窗口，点击展开。卡片左侧 ⋮ 可上下拖动排序")
        grip.add(self._title_widget)
        top.pack_start(grip, True, True, 0)

        self._gear_button = Gtk.Button(label="⚙")
        self._gear_button.get_style_context().add_class("flat")
        self._gear_button.set_tooltip_text("用量设置")
        self._gear_button.connect("clicked", self._open_settings)
        top.pack_start(self._gear_button, False, False, 0)
        close = Gtk.Button(label="×")
        close.get_style_context().add_class("flat")
        close.set_tooltip_text("关闭 OpenUsage")
        close.connect("clicked", lambda *_: self.close())
        top.pack_start(close, False, False, 0)
        self.root.pack_start(top, False, False, 0)

        self._stack = Gtk.Stack()
        self._stack.set_transition_type(Gtk.StackTransitionType.NONE)
        self._stack.set_vhomogeneous(False)
        self._stack.set_vexpand(True)

        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_overlay_scrolling(True)
        scroll.set_propagate_natural_height(True)
        scroll.set_min_content_height(80)
        scroll.set_max_content_height(720)
        scroll.set_vexpand(True)
        self._scroll = scroll
        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        body.set_app_paintable(True)
        body.connect_after("draw", self._draw_drop_indicator)
        self._cards = body
        scroll.add(body)
        self._stack.add_named(scroll, "cards")

        self._settings_page = self._build_settings_page()
        self._stack.add_named(self._settings_page, "settings")
        scroll.show_all()
        self._settings_page.show_all()
        self._stack.set_visible_child_name("cards")
        self.root.pack_start(self._stack, True, True, 0)

        resize = Gtk.EventBox()
        resize.set_halign(Gtk.Align.END)
        resize.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        handle = _label("◢", "muted")
        handle.set_tooltip_text("拖动调整大小")
        resize.add(handle)
        resize.connect("button-press-event", self._begin_resize)
        self.root.pack_start(resize, False, False, 0)
        if self._present:
            self.show_all()

    def _toggle_settings(self, open_state: bool | None = None) -> None:
        target = (not self._settings_open) if open_state is None else open_state
        if target == self._settings_open:
            return
        self._settings_open = target
        ctx = self._gear_button.get_style_context()
        if target:
            ctx.add_class("on")
            self._sync_segments()
            self._stack.set_visible_child_name("settings")
        else:
            ctx.remove_class("on")
            self._stack.set_visible_child_name("cards")
            self._fit_height()
        self._title_widget.set_text(self._title_text())

    def _open_settings(self, _button) -> None:
        self._toggle_settings()

    def _make_card(self, snap: ProviderSnapshot) -> ToolCard:
        card = ToolCard(snap.id, accent_for(snap.id))
        card.drag_handle.connect("button-press-event", self._reorder_press, snap.id)
        card.drag_handle.connect("motion-notify-event", self._reorder_motion, snap.id)
        card.drag_handle.connect("button-release-event", self._reorder_release, snap.id)
        card.drag_handle.connect("grab-broken-event", self._reorder_broken, snap.id)
        card.hide_button.connect("clicked", self._hide_provider, snap.id)
        return card

    def _fill_cards(self) -> None:
        if self._cards is None:
            return
        snaps = self._shown_snaps()
        show_used = self.settings.usage_show_used
        show_all = self.settings.expanded or self.settings.density == "detailed"
        structure_changed = False

        if not snaps:
            for ident, card in list(self._card_map.items()):
                self._cards.remove(card)
                card.destroy()
                del self._card_map[ident]
                structure_changed = True
            if self._fetching and not self._snaps:
                text = "正在读取用量…"
            elif self._snaps:
                text = "当前没有可显示的用量"
            else:
                text = "没有发现本地 AI 工具"
            if self._empty_label is None:
                self._empty_label = _label(text, "muted")
                self._cards.pack_start(self._empty_label, False, False, 0)
                self._empty_label.show()
                structure_changed = True
            elif self._empty_label.get_text() != text:
                self._empty_label.set_text(text)
            if structure_changed:
                self._fit_height()
            return

        if self._empty_label is not None:
            self._cards.remove(self._empty_label)
            self._empty_label.destroy()
            self._empty_label = None
            structure_changed = True

        wanted_ids = [snap.id for snap in snaps]
        wanted_set = set(wanted_ids)
        for ident in list(self._card_map):
            if ident not in wanted_set:
                card = self._card_map.pop(ident)
                self._cards.remove(card)
                card.destroy()
                structure_changed = True

        for snap in snaps:
            card = self._card_map.get(snap.id)
            if card is None:
                card = self._make_card(snap)
                self._card_map[snap.id] = card
                self._cards.pack_start(card, False, False, 0)
                card.update(snap, show_used, show_all)
                card.show_all()
                for row in card._window_rows:
                    if row.remain_label is not None and not row.remain_label.get_text():
                        row.remain_label.hide()
                structure_changed = True
            else:
                if card.update(snap, show_used, show_all):
                    structure_changed = True

        current_ids = [card.provider_id for card in self._tool_cards()]
        if current_ids != wanted_ids:
            for idx, ident in enumerate(wanted_ids):
                self._cards.reorder_child(self._card_map[ident], idx)
            structure_changed = True

        if structure_changed:
            self._fit_height()

    def _draw_drop_indicator(self, widget, cr) -> bool:
        if not self._reorder or not self._reorder.get("active"):
            return False
        y = self._reorder.get("indicator_y")
        if y is None:
            return False
        width = widget.get_allocated_width()
        if width <= 16:
            return False
        rgb = self._reorder.get("rgb", (0.45, 0.66, 0.98))
        red, green, blue = rgb
        cr.save()
        _rounded(cr, 4, y - 1.5, width - 8, 3.0, 1.5)
        cr.set_source_rgba(red, green, blue, 0.95)
        cr.fill()
        cr.arc(6, y, 3.5, 0, 2 * math.pi)
        cr.arc(width - 6, y, 3.5, 0, 2 * math.pi)
        cr.fill()
        cr.restore()
        return False

    def _reorder_press(self, widget, event, provider_id: str) -> bool:
        if event.button != 1 or self._cards is None:
            return False
        coords = widget.translate_coordinates(self._cards, event.x, event.y)
        if coords is None:
            return False
        _x, y = coords
        cards = self._tool_cards()
        moving = next((c for c in cards if c.provider_id == provider_id), None)
        if moving is None or len(cards) < 2:
            return False
        self._reorder = {
            "id": provider_id,
            "handle": widget,
            "card": moving,
            "rgb": moving.rgb,
            "start_y": y,
            "active": False,
            "cur_idx": cards.index(moving),
            "slot": cards.index(moving),
            "indicator_y": None,
            "last_y": y,
        }
        return True

    def _reorder_motion(self, widget, event, provider_id: str) -> bool:
        state = self._reorder
        if not state or state["id"] != provider_id or self._cards is None:
            return False
        coords = widget.translate_coordinates(self._cards, event.x, event.y)
        if coords is None:
            return True
        _x, y = coords
        state["last_y"] = y
        if not state["active"]:
            if abs(y - state["start_y"]) < 4:
                return True
            state["active"] = True
            state["card"].set_dragged(True)
            if self._auto_scroll_id == 0:
                self._auto_scroll_id = GLib.timeout_add(30, self._auto_scroll_tick)
        self._update_drop_target(y)
        return True

    def _update_drop_target(self, pointer_y: float) -> None:
        state = self._reorder
        if not state or self._cards is None:
            return
        cards = self._tool_cards()
        if not cards:
            return
        slot = 0
        for card in cards:
            alloc = card.get_allocation()
            mid = alloc.y + alloc.height / 2.0
            if pointer_y > mid:
                slot += 1
        cur_idx = state["cur_idx"]
        final_idx = slot if slot <= cur_idx else slot - 1
        if final_idx == cur_idx:
            ind_y = None
        elif slot == 0:
            ind_y = max(2.0, cards[0].get_allocation().y - 3.0)
        elif slot >= len(cards):
            last = cards[-1].get_allocation()
            ind_y = float(last.y + last.height + 3.0)
        else:
            prev_alloc = cards[slot - 1].get_allocation()
            next_alloc = cards[slot].get_allocation()
            ind_y = (prev_alloc.y + prev_alloc.height + next_alloc.y) / 2.0
        if state["slot"] != slot or state["indicator_y"] != ind_y:
            state["slot"] = slot
            state["indicator_y"] = ind_y
            self._cards.queue_draw()

    def _auto_scroll_tick(self) -> bool:
        state = self._reorder
        if not state or not state.get("active") or self._scroll is None or self._cards is None:
            self._auto_scroll_id = 0
            return False
        vadj = self._scroll.get_vadjustment()
        if vadj is None:
            return True
        upper = vadj.get_upper()
        page = vadj.get_page_size()
        if upper <= page:
            return True
        val = vadj.get_value()
        rel_y = state["last_y"] - val
        delta = 0.0
        if rel_y < 24:
            delta = -8.0
        elif rel_y > page - 24:
            delta = 8.0
        if delta != 0.0:
            new_val = max(0.0, min(upper - page, val + delta))
            if new_val != val:
                vadj.set_value(new_val)
                state["last_y"] += new_val - val
                self._update_drop_target(state["last_y"])
        return True

    def _reorder_release(self, _widget, event, provider_id: str) -> bool:
        if event.button != 1:
            return False
        self._end_reorder(provider_id, commit=True)
        return True

    def _reorder_broken(self, _widget, _event, provider_id: str) -> bool:
        self._end_reorder(provider_id, commit=False)
        return False

    def _end_reorder(self, provider_id: str, commit: bool) -> None:
        state = self._reorder
        if not state or state["id"] != provider_id:
            return
        self._reorder = None
        if self._auto_scroll_id:
            GLib.source_remove(self._auto_scroll_id)
            self._auto_scroll_id = 0
        for timer_id in self._budget_timers.values():
            GLib.source_remove(timer_id)
        self._budget_timers.clear()
        card: ToolCard = state["card"]
        card.set_dragged(False)
        if commit and state["active"] and self._cards is not None:
            cur_idx = state["cur_idx"]
            slot = state["slot"]
            final_idx = slot if slot <= cur_idx else slot - 1
            if final_idx != cur_idx:
                self._cards.reorder_child(card, final_idx)
                self._save_order()
        if self._cards is not None:
            self._cards.queue_draw()
        if self._pending_snaps:
            self._pending_snaps = False
            self._fill_cards()

    def _save_order(self) -> None:
        self.settings.order = [card.provider_id for card in self._tool_cards()]
        self._schedule_save()

    def _tool_cards(self) -> list[ToolCard]:
        if self._cards is None:
            return []
        return [card for card in self._cards.get_children() if isinstance(card, ToolCard)]

    def _fit_height(self) -> None:
        if self._settings_open or self.settings.user_sized or not self._present or self._cards is None:
            return
        if self._fit_queued:
            return
        self._fit_queued = True
        GLib.idle_add(self._fit_height_now)

    def _fit_height_now(self) -> bool:
        self._fit_queued = False
        if self._settings_open or self.settings.user_sized or self.get_window() is None or self._cards is None:
            return False
        cur_w, cur_h = self.get_size()
        width = max(cur_w, self.settings.width)
        avail_w = max(180, width - 32)
        _minimum, content = self._cards.get_preferred_height_for_width(avail_w)
        screen = self.get_screen()
        if _MACOS:
            display = self.get_display()
            monitor = display.get_monitor_at_window(self.get_window())
            geo = monitor.get_workarea()
        else:
            geo = screen.get_monitor_geometry(screen.get_primary_monitor())
        height = min(max(content + 64, 220), max(220, geo.height - 72))
        if self._scroll is not None:
            self._scroll.set_max_content_height(max(160, height - 64))
        if abs(cur_w - width) <= 1 and abs(cur_h - height) <= 1:
            return False
        self._fitting = True
        self._fitting_target = (width, height)
        self.resize(width, height)
        self.settings.height = height
        self._fitting = False
        if _MACOS and not self.settings.user_placed:
            self._anchor_bottom()
        return False

    def _begin_resize(self, _widget, event) -> bool:
        if event.button != 1:
            return False
        self.settings.user_sized = True
        self._fitting_target = None
        self._schedule_save()
        self.begin_resize_drag(
            Gdk.WindowEdge.SOUTH_EAST,
            event.button,
            int(event.x_root),
            int(event.y_root),
            event.time,
        )
        return True

    def _on_press(self, _widget, event) -> bool:
        if event.button != 1:
            return False
        self._press = (event.x_root, event.y_root, event.time, event.button)
        self._dragging = False
        return True

    def _on_motion(self, _widget, event) -> bool:
        if not self._press or self._dragging:
            return False
        dx = event.x_root - self._press[0]
        dy = event.y_root - self._press[1]
        if dx * dx + dy * dy < 16:
            return False
        x_root, y_root, press_time, button = self._press
        self._press = None
        self._dragging = False
        self._anchored = True
        self.settings.user_placed = True
        self.begin_move_drag(button, int(x_root), int(y_root), press_time)
        return True

    def _on_release(self, _widget, event) -> bool:
        pressed = self._press
        dragged = self._dragging
        self._press = None
        self._dragging = False
        if pressed and not dragged and event.button == 1:
            if self._settings_open:
                self._toggle_settings(False)
                return True
            self.settings.expanded = not self.settings.expanded
            self._title_widget.set_text(self._title_text())
            self._schedule_save()
            self._fill_cards()
            return True
        if dragged:
            self.settings.user_placed = True
            self.settings.x, self.settings.y = self.get_position()
            self._schedule_save()
        return False

    def _anchor_bottom(self, tries: int = 0) -> bool:
        if self.settings.user_placed:
            return False
        if _MACOS:
            display = self.get_display()
            geo = display.get_primary_monitor().get_workarea()
            gap = 16
        else:
            screen = self.get_screen()
            geo = screen.get_monitor_geometry(screen.get_primary_monitor())
            gap = 48
        width, height = self._fitting_target if _MACOS and self._fitting_target else self.get_size()
        if width < 20 or height < 20:
            if tries < 20:
                GLib.timeout_add(60, self._anchor_bottom, tries + 1)
            return False
        x = geo.x + max(16, (geo.width - width) // 2)
        y = geo.y + max(0, geo.height - height - gap)
        self.move(x, y)
        self._anchored = True
        return False


def run() -> None:
    if not _MACOS:
        install_launcher()
    window = UsageDock()
    window.connect("destroy", Gtk.main_quit)
    window.show_all()
    if window.settings.user_placed and window.settings.x is not None and window.settings.y is not None:
        window.move(window.settings.x, window.settings.y)
    else:
        GLib.timeout_add(60, window._anchor_bottom, 0)
    Gtk.main()
