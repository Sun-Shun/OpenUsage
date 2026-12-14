"""Always-on-top desktop dock. Presentation follows Orca's usage roster."""

from __future__ import annotations

from functools import lru_cache
import math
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

from .accounts_ui import AccountPanel
from .assets import APP_ICON, APP_MARK
from .cache import invalidate, set_ttl
from .i18n import localized_snapshot, set_language, tr
from .model import ProviderSnapshot, UsageWindow
from .present import (
    apply_budgets,
    apply_order,
    card_windows,
    drop_index,
    fit_rings,
    resize_edge,
    resize_bounds,
    strip_layout,
    fill_fraction,
    format_remaining,
    has_usage,
    mini_layout,
    shown_percent,
    summary_snapshot,
    summary_value,
    summary_window,
    tone,
)
from .providers.feeds import import_feed
from .registry import collect_snapshots, iter_providers
from .settings import (
    MINI_SCALE_MAX, MINI_SCALE_MIN, PALETTES, TRANSPARENCY_LEVELS, Settings, load_settings, save_settings,
)
from .tool_icon import ToolIcon
from .theme import rounded_rect, stylesheet, style_dialog, style_input

_MACOS = sys.platform == "darwin"
_WINDOWS = sys.platform == "win32"
if _MACOS:
    from . import macos as desktop
elif _WINDOWS:
    from . import windows as desktop
else:
    from . import linux as desktop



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
_CARD_SURFACE = (0.141, 0.153, 0.18)




def _window_width(width: int) -> int:
    # Quartz rounds the native view up to 16 points. Request that same width
    # from GDK so the right-hand corners are inside its initial drawing region.
    return (width + 15) // 16 * 16 if _MACOS else width


@lru_cache(maxsize=16)
def _badge_surface(points: int) -> cairo.ImageSurface | None:
    try:
        icon = cairo.ImageSurface.create_from_png(str(APP_MARK))
    except (cairo.Error, OSError):
        return None
    size = points * 2
    scaled = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
    paint = cairo.Context(scaled)
    # The mark's alpha-weighted center sits at 45.4% of its transparent canvas.
    paint.translate(0, round(size * 0.046))
    paint.scale(size / icon.get_width(), size / icon.get_height())
    paint.set_source_surface(icon)
    paint.get_source().set_filter(cairo.FILTER_BEST)
    paint.paint()
    scaled.set_device_scale(2, 2)
    return scaled


def _app_badge(points: int = 28) -> Gtk.Image | None:
    surface = _badge_surface(points)
    return Gtk.Image.new_from_surface(surface) if surface is not None else None


class MacControls(Gtk.Box):
    """Draw 12-point lights at 20-point intervals with adjacent hit areas."""

    COLORS = ((255, 95, 87), (255, 189, 46), (40, 200, 64))

    def __init__(self, close, settings, refresh):
        super().__init__(valign=Gtk.Align.CENTER)
        self.get_style_context().add_class("mac-controls")
        self.set_margin_end(4)
        for index, button in enumerate((close, settings, refresh)):
            # Keep native button activation, tooltips and accessibility names.
            button.get_child().set_no_show_all(True)
            button.get_child().hide()
            button.connect("draw", self._paint_light, index)
            self.add(button)

    def _paint_light(self, button, cr, index):
        cr.save()
        cr.translate(button.get_allocated_width() / 2, button.get_allocated_height() / 2)
        pressed = button.get_state_flags() & Gtk.StateFlags.ACTIVE
        factor = (0.79 if pressed else 1) / 255
        cr.set_source_rgb(*(channel * factor for channel in self.COLORS[index]))
        cr.arc(0, 0, 6, 0, math.tau)
        cr.fill()
        cr.set_source_rgba(0, 0, 0, 0.15)
        cr.set_line_width(0.65)
        cr.arc(0, 0, 5.675, 0, math.tau)
        cr.stroke()
        if button.has_visible_focus():
            cr.set_source_rgb(*_theme_rgb(button, "accent"))
            cr.set_line_width(1.4)
            cr.arc(0, 0, 8, 0, math.tau)
            cr.stroke()
        # Draw on the same center as the light, independent of the system font.
        cr.scale(0.86, 0.86)
        cr.set_source_rgba(0, 0, 0, 0.90)
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.set_line_join(cairo.LINE_JOIN_ROUND)
        cr.set_line_width(1.35)
        if index == 0:
            for sign in (-1, 1):
                cr.move_to(-2.35, sign * 2.35)
                cr.line_to(2.35, -sign * 2.35)
            cr.stroke()
        elif index == 1 and button.get_style_context().has_class("on"):
            cr.move_to(3, 0)
            cr.line_to(-3, 0)
            cr.move_to(-0.5, -2.5)
            cr.line_to(-3, 0)
            cr.line_to(-0.5, 2.5)
            cr.stroke()
        elif index == 1:
            # A solid gear with a transparent hub stays legible at 12 points.
            for tooth in range(8):
                for offset, radius in ((-0.32, 3), (-0.18, 4.25), (0.18, 4.25), (0.32, 3)):
                    angle = tooth * math.pi / 4 + offset
                    cr.line_to(radius * math.cos(angle), radius * math.sin(angle))
            cr.close_path()
            cr.new_sub_path()
            cr.arc(0, 0, 1.55, 0, math.tau)
            cr.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
            cr.fill()
        else:
            cr.arc(0, 0, 3.15, 0.23, math.tau - 0.57)
            cr.move_to(2.85, -3.65)
            cr.line_to(2.85, -1.45)
            cr.line_to(0.65, -1.45)
            cr.stroke()
        cr.restore()
        return True


def _draw_header_symbol(label, cr) -> bool:
    """Keep title controls readable even when the system font lacks symbols."""
    symbol = label.get_text()
    color = label.get_style_context().get_color(label.get_state_flags())
    cr.save()
    cr.translate(label.get_allocated_width() / 2, label.get_allocated_height() / 2)
    cr.set_source_rgba(color.red, color.green, color.blue, color.alpha)
    cr.set_line_width(1.55)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.set_line_join(cairo.LINE_JOIN_ROUND)
    if symbol == "⚙":
        cr.arc(0, 0, 4.8, 0, math.tau)
        cr.stroke()
        cr.arc(0, 0, 1.8, 0, math.tau)
        cr.fill()
        cr.set_line_width(2.1)
        for _ in range(8):
            cr.move_to(0, 5)
            cr.line_to(0, 6.4)
            cr.rotate(math.pi / 4)
    elif symbol == "↻":
        cr.arc(0, 0, 5.4, 0.25, math.tau - 0.55)
        cr.move_to(4.7, -6.7)
        cr.line_to(4.7, -2.6)
        cr.line_to(0.6, -2.6)
    elif symbol == "←":
        cr.move_to(6, 0)
        cr.line_to(-6, 0)
        cr.move_to(-1, -5)
        cr.line_to(-6, 0)
        cr.line_to(-1, 5)
    else:
        cr.move_to(-4.2, -4.2)
        cr.line_to(4.2, 4.2)
        cr.move_to(-4.2, 4.2)
        cr.line_to(4.2, -4.2)
    cr.stroke()
    cr.restore()
    return True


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


def _theme_rgb(widget, name):
    _, color = widget.get_style_context().lookup_color(name)
    return color.red, color.green, color.blue


def _meter_color(widget, tone_name):
    name = {"green": "accent", "yellow": "warning", "red": "critical"}.get(tone_name, "secondary")
    return _theme_rgb(widget, name)


class QuotaRing(ToolIcon):
    """A compact gauge around the same artwork as the full card."""

    def __init__(self, snap: ProviderSnapshot, show_used: bool, diameter: int):
        super().__init__(snap.id, snap.mark, size=diameter // 2)
        self.set_size_request(diameter, diameter)
        window = summary_window(snap)
        used = window.used_percent if window else None
        self.fraction = fill_fraction(used, show_used) if used is not None else None
        self.tone_name = tone(used)

    def _draw(self, widget, cr):
        center = min(self.get_allocated_width(), self.get_allocated_height()) / 2
        stroke = center * 0.19
        radius = center - stroke / 2 - 1
        cr.save()
        cr.translate(center, center)
        if self.fraction is not None:
            cr.set_line_width(stroke)
            cr.set_source_rgba(*_theme_rgb(self, "text"), 0.14)
            cr.arc(0, 0, radius, 0, math.tau)
            cr.stroke()
            if self.fraction > 0:
                cr.set_source_rgb(*_meter_color(self, self.tone_name))
                cr.set_line_cap(cairo.LINE_CAP_ROUND)
                cr.arc(0, 0, radius, -math.pi / 2, math.tau * self.fraction - math.pi / 2)
                cr.stroke()
        else:
            # A count or a cost has no denominator.
            cr.set_source_rgba(*_theme_rgb(self, "text"), 0.065)
            cr.arc(0, 0, radius, 0, math.tau)
            cr.fill()
        cr.translate(-self.size / 2, -self.size / 2)
        super()._draw(widget, cr)
        cr.restore()
        return False


class Meter(Gtk.DrawingArea):
    def __init__(self, width: int = 72, expand: bool = False) -> None:
        super().__init__()
        self.fraction = 0.0
        self.tone_name = "muted"
        self.set_size_request(24 if expand else width, 5)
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
        bar_h = 5
        y = max(0, (self.get_allocated_height() - bar_h) / 2)
        rounded_rect(cr, 0, y, width, bar_h, bar_h / 2)
        cr.set_source_rgba(*_theme_rgb(self, "text"), 0.135)
        cr.fill()
        fill = width * self.fraction
        if fill <= 0:
            return False
        color = _meter_color(self, self.tone_name)
        rounded_rect(cr, 0, y, fill, bar_h, bar_h / 2)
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


def _surface_tint(rgb: tuple[float, float, float], strength: float, surface=_CARD_SURFACE) -> tuple[float, float, float]:
    r, g, b = (base + (tint - base) * strength for base, tint in zip(surface, rgb))
    return r, g, b


class _WindowRow:
    """In-place updatable row for a single UsageWindow."""

    def __init__(self, window: UsageWindow, show_used: bool, names: Gtk.SizeGroup, show_reset: bool) -> None:
        self.has_meter = window.used_percent is not None
        self.meter: Meter | None = None
        self.pct_label: Gtk.Label | None = None
        self.remain_label: Gtk.Label | None = None
        self.detail_label: Gtk.Label | None = None
        self.sub_label: Gtk.Label | None = None
        self.name_label = _label(window.label, "quota-window")
        self.name_label.set_max_width_chars(15)
        names.add_widget(self.name_label)

        if self.has_meter:
            self.box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            values = Gtk.Box(spacing=7)
            values.pack_start(self.name_label, False, False, 0)
            self.meter = Meter(expand=True)
            self.pct_label = _label("", "quota-number")
            self.pct_label.set_width_chars(4)
            self.pct_label.set_xalign(1)
            values.pack_start(self.meter, True, True, 0)
            values.pack_end(self.pct_label, False, False, 0)
            if show_reset:
                self.remain_label = _label("", "reset")
                self.remain_label.set_width_chars(7)
                self.remain_label.set_max_width_chars(9)
                self.remain_label.set_xalign(1)
                values.pack_end(self.remain_label, False, False, 0)
            self.box.pack_start(values, False, False, 0)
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
        assert self.meter is not None and self.pct_label is not None
        tone_name = tone(window.used_percent)
        self.meter.set_meter(fill_fraction(window.used_percent, show_used), tone_name)
        pct_text = f"{shown_percent(window.used_percent, show_used)}%"
        if self.pct_label.get_text() != pct_text:
            self.pct_label.set_text(pct_text)
        _set_tone_class(self.pct_label, tone_name)
        if self.remain_label is not None:
            remain = format_remaining(window.resets_at) or ""
            if self.remain_label.get_text() != remain:
                self.remain_label.set_text(remain)
                self.remain_label.set_tooltip_text(tr("配额重置") + f" · {remain}" if remain else None)
                self.remain_label.get_accessible().set_name(tr("配额重置") + f" {remain}" if remain else "")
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
        self.body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=7)
        self.body.set_margin_start(10)
        self.body.set_margin_end(10)
        self.body.set_margin_top(8)
        self.body.set_margin_bottom(9)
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
        grip.set_tooltip_text(tr("按住上下拖动排序"))
        self.drag_handle.add(grip)
        self.drag_handle.connect("enter-notify-event", self._on_grip_enter)
        self.drag_handle.connect("leave-notify-event", self._on_grip_leave)
        self.head.pack_start(self.drag_handle, False, False, 0)

        self._icon = ToolIcon(provider_id, size=22)
        self.head.pack_start(self._icon, False, False, 0)

        identity = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1, valign=Gtk.Align.CENTER)
        self._title_label = _label("", "tool-name", expand=True)
        identity.pack_start(self._title_label, False, False, 0)
        self._account_label = _label("", "account-name")
        identity.pack_start(self._account_label, False, False, 0)
        self.head.pack_start(identity, True, True, 0)
        self._plan_label = _label("", "plan")
        self._plan_label.set_max_width_chars(13)
        self._plan_label.set_valign(Gtk.Align.CENTER)
        self.head.pack_start(self._plan_label, False, False, 0)

        self.hide_button = Gtk.Button(label="×")
        self.hide_button.get_style_context().add_class("flat")
        self.hide_button.get_style_context().add_class("card-dismiss")
        self.hide_button.set_tooltip_text(tr("隐藏此工具"))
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
        self._icon.set_icon(snap.id, snap.mark)
        title = snap.name
        if self._title_label.get_text() != title:
            self._title_label.set_text(title)

        for label, text in ((self._account_label, snap.account), (self._plan_label, snap.plan)):
            if label.get_text() != (text or ""):
                label.set_text(text or "")
                label.set_tooltip_text(text)
            label.set_no_show_all(not text)
            label.set_visible(bool(text))

        windows = card_windows(snap, show_all)
        show_reset = any(window.used_percent is not None and window.resets_at is not None for window in windows)
        note = snap.note or (snap.source if not snap.error else "")
        show_note = bool(not windows and note)
        show_err = bool(snap.error)
        sig = (
            tuple((item.key, item.used_percent is not None, bool(item.detail)) for item in windows),
            show_reset,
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
        names = Gtk.SizeGroup(mode=Gtk.SizeGroupMode.HORIZONTAL)
        for item in windows:
            row = _WindowRow(item, show_used, names, show_reset)
            self._window_rows.append(row)
            self._rows_box.pack_start(row.box, False, False, 0)
        if show_note:
            self._note_label = _label(note, "muted", expand=True, wrap=True)
            self._rows_box.pack_start(self._note_label, False, False, 0)
        if show_err and snap.error:
            self._error_label = _label(snap.error, "red", expand=True)
            self._rows_box.pack_start(self._error_label, False, False, 0)
        self._rows_box.show_all()
        return True

    def _draw(self, _widget, cr) -> bool:
        width = self.get_allocated_width()
        height = self.get_allocated_height()
        if width <= 0 or height <= 0:
            return False
        red, green, blue = self.rgb
        rounded_rect(cr, 0.5, 0.5, width - 1, height - 1, 11)
        base = _theme_rgb(self, "card_base")
        # Keep the card more opaque than the outer panel for small quota labels.
        transparency = self.get_toplevel().settings.transparency
        cr.set_source_rgba(*_surface_tint(self.rgb, 0.11, base), 1 - transparency / 100)
        cr.fill_preserve()
        if self._dragged:
            cr.set_source_rgba(red, green, blue, 0.85)
        else:
            cr.set_source_rgb(*_theme_rgb(self, "card_edge"))
        cr.set_line_width(1)
        cr.stroke()
        return False


class UsageDock(Gtk.Window):
    def __init__(
        self,
        settings: Settings | None = None,
        present: bool = True,
        persist_geometry: bool = True,
    ) -> None:
        super().__init__(title="OpenUsage")
        self.get_style_context().add_class("usage-window")
        self.settings = settings or load_settings()
        set_language(self.settings.language)
        if settings is None:
            self.settings.autostart = desktop.autostart_enabled()
        self._present = present
        self._persist_geometry = persist_geometry
        self._press: tuple[float, float, int, int] | None = None
        self._dragging = False
        self._summary_mode = "full"
        self._resize_state = None
        self._click_timer = 0
        self._double_click = False
        self._summary_signature = None
        self._summary_cells = {}
        self._hover_edge = ""
        self._drag_origin = (0, 0)
        self._reorder: dict | None = None
        self._reorder_tick_id = 0
        self._cards: Gtk.Box | None = None
        self._card_map: dict[str, ToolCard] = {}
        self._empty_label: Gtk.Label | None = None
        self._empty_panel: Gtk.Box | None = None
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
        self._removed_accounts: set[str] = set()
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
            if not _WINDOWS:
                self.set_wmclass("openusage", "OpenUsage")
            try:
                self.set_icon_from_file(str(APP_ICON))
            except GLib.Error:
                pass
            self.stick()
            self.set_skip_taskbar_hint(True)
            self.set_skip_pager_hint(True)
        self.set_accept_focus(True)
        self.set_focus_on_map(False)
        # Quartz hides utility windows when another application gets focus.
        self.set_type_hint(Gdk.WindowTypeHint.DOCK if _MACOS else Gdk.WindowTypeHint.UTILITY)
        self.set_resizable(True)
        self.set_default_size(_window_width(self.settings.width), self.settings.height)
        self._set_minimum()
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK
                        | Gdk.EventMask.POINTER_MOTION_MASK)
        self.connect("button-press-event", self._on_edge_press)
        self.connect("motion-notify-event", self._on_motion)
        self.connect("button-release-event", self._on_release)
        self.connect("grab-broken-event", self._cancel_resize)
        self.connect("configure-event", self._on_configure)
        self.connect("size-allocate", self._on_summary_size)
        self.set_role("usage-dock")

    def _set_minimum(self) -> None:
        geometry = Gdk.Geometry()
        geometry.min_width, geometry.min_height = (80, 36) if self._mini else (220, 180)
        self.set_geometry_hints(None, geometry, Gdk.WindowHints.MIN_SIZE)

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
        self._cancel_click()
        if self._timer:
            GLib.source_remove(self._timer)
            self._timer = 0
        if self._reorder_tick_id:
            self.remove_tick_callback(self._reorder_tick_id)
            self._reorder_tick_id = 0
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
        if event.width < 80 or (not self._mini and event.height < 80):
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
        if not self._mini and not is_fitted_size:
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
        rings = self._summary_mode == "tiny"
        radius = 21 if rings else 16
        rounded_rect(cr, 0, 0, width, height, radius)
        background = cairo.LinearGradient(0, 0, width * 0.55, height)
        alpha = 1 - self.settings.transparency / 100
        background.add_color_stop_rgba(0, *_theme_rgb(widget, "glass" if rings else "sky"), alpha)
        background.add_color_stop_rgba(1, *_theme_rgb(widget, "sky" if rings else "floor_bg"), alpha)
        cr.set_source(background)
        cr.fill()
        rounded_rect(cr, 0.5, 0.5, width - 1, height - 1, radius - 0.5)
        rim = cairo.LinearGradient(0, 0, width, height)
        rim.add_color_stop_rgba(0, *_theme_rgb(widget, "highlight"), 0.41 if rings else 0.27)
        rim.add_color_stop_rgba(1, *_theme_rgb(widget, "secondary"), 0.18)
        cr.set_source(rim)
        cr.set_line_width(1)
        cr.stroke()
        if rings:
            cr.set_source_rgba(*_theme_rgb(widget, "secondary"), 0.7)
            cr.set_line_cap(cairo.LINE_CAP_ROUND)
            cr.set_line_width(1.4)
            for inset in (14, 10):
                cr.move_to(width - inset, height - 7)
                cr.line_to(width - 7, height - inset)
            cr.stroke()
        cr.restore()
        return False

    def _apply_css(self) -> None:
        self._css_provider = Gtk.CssProvider()
        self._load_palette()
        Gtk.StyleContext.add_provider_for_screen(
            self.get_screen(),
            self._css_provider,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
        )

    def _load_palette(self) -> None:
        _, accent = PALETTES[self.settings.palette]
        self._css_provider.load_from_data(stylesheet(accent, light=self.settings.palette == "white"))

    def _palette_title(self) -> str:
        name, _ = PALETTES[self.settings.palette]
        return f"{tr('主题')} · {tr(name)}"

    def _on_palette(self, _button, key: str) -> None:
        if key == self.settings.palette:
            return
        self.settings.palette = key
        self._load_palette()
        self._paint_segment(self.palette_buttons, key)
        self.palette_title.set_text(self._palette_title())
        self.queue_draw()
        self._schedule_save()

    def _on_transparency(self, _button, key: str) -> None:
        self.settings.transparency = int(key)
        self._paint_segment(self.transparency_buttons, key)
        self.queue_draw()
        self._schedule_save()

    def _build_settings_page(self) -> Gtk.ScrolledWindow:
        scroll = Gtk.ScrolledWindow()
        scroll.get_style_context().add_class("settings-page")
        scroll.set_overlay_scrolling(False)
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_vexpand(True)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box.set_margin_end(3)
        box.set_margin_bottom(3)
        field_labels = Gtk.SizeGroup(mode=Gtk.SizeGroupMode.HORIZONTAL)

        def section(title: str = "") -> Gtk.Box:
            group = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=7)
            group.get_style_context().add_class("settings-section")
            if title:
                group.pack_start(_label(title, "section"), False, False, 0)
            box.pack_start(group, False, False, 0)
            return group

        def field(title: str, control: Gtk.Widget) -> Gtk.Box:
            row = Gtk.Box(spacing=6)
            row.get_style_context().add_class("settings-row")
            label = _label(title, "field-label", expand=True)
            label.set_tooltip_text(title)
            field_labels.add_widget(label)
            row.pack_start(label, True, True, 0)
            row.pack_end(control, True, True, 0)
            return row

        language = self._segment([("zh", "中文"), ("en", "English")], self.settings.language, self._on_language)
        appearance = section()
        appearance.pack_start(field(tr("语言"), language), False, False, 0)
        self.palette_buttons = self._segment(
            [(key, "●") for key in PALETTES], self.settings.palette, self._on_palette
        )
        for button in self.palette_buttons.get_children():
            button.get_style_context().add_class("swatch")
            name, color = PALETTES[button.option_key]
            button.get_child().set_markup(f'<span foreground="{color}" size="large">●</span>')
            button.set_tooltip_text(tr(name))
            button.get_accessible().set_name(tr(name))
        palette_row = field(self._palette_title(), self.palette_buttons)
        self.palette_title = palette_row.get_children()[0]
        self.palette_title.set_tooltip_text(None)
        appearance.pack_start(palette_row, False, False, 0)
        self.transparency_buttons = self._segment(
            [(str(level), f"{level}%") for level in TRANSPARENCY_LEVELS],
            str(self.settings.transparency), self._on_transparency,
        )
        self.transparency_buttons.set_tooltip_text(tr("只调整背景，0% 为不透明"))
        appearance.pack_start(field(tr("透明度"), self.transparency_buttons), False, False, 0)

        self._account_panel = AccountPanel(self._accounts_changed, self._settings_error)
        section().pack_start(self._account_panel, False, False, 0)

        display = section(tr("显示设置"))
        self.used_buttons = self._segment(
            [("used", tr("已用")), ("left", tr("剩余"))],
            self._usage_mode(),
            self._on_mode,
        )
        display.pack_start(field(tr("百分比显示"), self.used_buttons), False, False, 0)

        self.density_buttons = self._segment(
            [("compact", tr("紧凑")), ("detailed", tr("详细"))],
            self.settings.density,
            self._on_density,
        )
        display.pack_start(field(tr("卡片密度"), self.density_buttons), False, False, 0)

        scale_row = Gtk.Box(spacing=5)
        self._mini_scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, MINI_SCALE_MIN, MINI_SCALE_MAX, 5)
        self._mini_scale.set_draw_value(False)
        self._mini_scale.set_value(self.settings.mini_scale)
        self._mini_scale.set_tooltip_text(tr("拖动四边单独调宽高，拖动四角同时调整，双击边缘恢复自动布局"))
        self._mini_scale.get_accessible().set_name(tr("迷你窗大小"))
        self._mini_scale.connect("value-changed", self._change_mini_scale)
        scale_row.pack_start(self._mini_scale, True, True, 0)
        self._scale_label = _label(f"{self.settings.mini_scale}%", "field-label")
        self._scale_label.set_width_chars(5)
        self._scale_label.set_xalign(1)
        scale_row.add(self._scale_label)
        reset = Gtk.Button(label=tr("自动"))
        reset.get_style_context().add_class("seg")
        reset.connect("clicked", self._reset_mini_layout)
        scale_row.add(reset)
        display.pack_start(field(tr("迷你窗大小"), scale_row), False, False, 0)

        self.hide_empty_check = Gtk.CheckButton(label=tr("隐藏暂无用量的工具"))
        self.hide_empty_check.set_active(self.settings.hide_empty)
        self.hide_empty_check.connect("toggled", self._on_hide_empty)
        display.pack_start(self.hide_empty_check, False, False, 0)

        behavior = section(tr("刷新与启动"))
        behavior.pack_start(_label(tr("刷新间隔"), "field-label"), False, False, 0)
        interval = str(self.settings.refresh_seconds)
        if interval not in {"5", "15", "30", "60"}:
            interval = "15"
        self.refresh_buttons = self._segment(
            [("5", tr("5秒")), ("15", tr("15秒")), ("30", tr("30秒")), ("60", tr("60秒"))],
            interval,
            self._on_interval,
        )
        behavior.pack_start(self.refresh_buttons, False, False, 0)

        self.autostart = Gtk.CheckButton(label=tr("登录后自动打开"))
        self.autostart.set_active(self.settings.autostart)
        self.autostart.connect("toggled", self._on_autostart)
        behavior.pack_start(self.autostart, False, False, 0)

        tools = section()
        title_row = Gtk.Box(spacing=6)
        title_row.pack_start(_label(tr("工具"), "section", expand=True), True, True, 0)
        add_tool = Gtk.Button(label=tr("导入 JSON"))
        add_tool.get_style_context().add_class("seg")
        add_tool.set_tooltip_text(tr("用 JSON 文件添加自定义用量来源"))
        add_tool.connect("clicked", self._import_tool)
        title_row.pack_end(add_tool, False, False, 0)
        tools.pack_start(title_row, False, False, 0)
        self._tools_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        tools.pack_start(self._tools_box, False, False, 0)

        scroll.add(box)
        return scroll

    def _segment(self, options: list[tuple[str, str]], active: str, callback) -> Gtk.Box:
        row = Gtk.Box(spacing=2)
        row.get_style_context().add_class("segmented")
        row.set_homogeneous(True)
        for key, text in options:
            button = Gtk.Button(label=text)
            button.option_key = key
            button.get_style_context().add_class("seg")
            if key == active:
                button.get_style_context().add_class("on")
            button.connect("clicked", callback, key)
            row.pack_start(button, True, True, 0)
        return row

    def _detected_tools(self) -> list[tuple[str, str, str]]:
        """Return (id, name, mark) for all locally detected providers plus any hidden ids."""
        seen = {
            snap.id: (f"{snap.name} · {snap.account}" if snap.account else snap.name, snap.mark)
            for snap in map(localized_snapshot, self._snaps)
        }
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
        self._account_panel.update_default(self._snaps_by_id.get("codex"), checking=self._fetching)
        if not self._settings_open:
            return
        tools = self._detected_tools()
        hidden = set(self.settings.hidden or [])
        native_quota = {"cursor", "codex", "antigravity"}
        native_quota.update(
            snap.id for snap in self._snaps if any(w.used_percent is not None for w in snap.windows)
        )
        sig = tuple(
            (ident, name, mark, ident not in hidden, ident in native_quota or ident.startswith("codex:"))
            for ident, name, mark in tools
        )
        agy = self._snaps_by_id.get("antigravity")
        agy_status = tr(agy.error or agy.source) if agy and not agy.windows else ""
        if (sig, agy_status) == self._tools_sig:
            return
        self._tools_sig = (sig, agy_status)
        for child in self._tools_box.get_children():
            self._tools_box.remove(child)
            child.destroy()
        budgets = self.settings.budgets or {}
        for ident, name, mark, shown, has_native in sig:
            row = Gtk.Box(spacing=6)
            row.get_style_context().add_class("tool-row")
            tool = ident.partition(":")[0]
            row.pack_start(ToolIcon(tool, mark, size=18), False, False, 0)
            tool_name = _label(name, expand=True)
            tool_name.set_tooltip_text(name)
            row.pack_start(tool_name, True, True, 0)
            if not has_native:
                entry = Gtk.Entry()
                style_input(entry)
                entry.get_style_context().add_class("budget-entry")
                entry.set_width_chars(6)
                entry.set_max_width_chars(7)
                entry.set_max_length(10)
                entry.set_placeholder_text(tr("预算 $"))
                entry.set_tooltip_text(tr("设置 7 天预算（美元），填后显示进度条"))
                entry.set_input_purpose(Gtk.InputPurpose.NUMBER)
                if ident in budgets:
                    val = budgets[ident]
                    entry.set_text(str(int(val)) if abs(val - round(val)) < 0.005 else f"{val:.2f}")
                entry.connect("changed", self._on_budget_changed, ident)
                entry.connect("activate", self._on_budget_commit, ident)
                entry.connect("focus-out-event", self._on_budget_focus_out, ident)
                row.pack_start(entry, False, False, 0)
            btn = Gtk.Button(label=tr("显示") if shown else tr("已隐藏"))
            btn.get_style_context().add_class("pill")
            if shown:
                btn.get_style_context().add_class("on")
            btn.connect("clicked", self._toggle_provider, ident)
            row.pack_end(btn, False, False, 0)
            self._tools_box.pack_start(row, False, False, 0)
            if ident == "antigravity" and agy_status:
                status = _label(agy_status, "muted", wrap=True)
                self._tools_box.pack_start(status, False, False, 0)
        self._tools_box.show_all()

    def _paint_segment(self, row: Gtk.Box, active: str) -> None:
        for button in row.get_children():
            key = button.option_key
            context = button.get_style_context()
            if key == active:
                context.add_class("on")
            else:
                context.remove_class("on")

    def _usage_mode(self) -> str:
        return "used" if self.settings.usage_show_used else "left"

    def _accounts_changed(self, removed_id: str | None) -> None:
        if removed_id:
            self._removed_accounts.add(removed_id)
            self.settings.summary_keys.pop(removed_id, None)
            self._snaps_by_id.pop(removed_id, None)
            self._snaps = [snap for snap in self._snaps if snap.id != removed_id]
            self.settings.hidden = [ident for ident in (self.settings.hidden or []) if ident != removed_id]
            self.settings.order = [ident for ident in (self.settings.order or []) if ident != removed_id]
            self._schedule_save()
            self._sync_segments()
            self._fill_cards()
        self.refresh(force=True)

    def _on_language(self, _button, key: str) -> None:
        if self.settings.language == key:
            return
        self.settings.language = key
        set_language(key)
        self._schedule_save()
        self._tools_sig = None
        self._card_map.clear()
        self._empty_panel = self._empty_label = None
        for child in self.root.get_children():
            child.destroy()
        self._settings_open = False
        self._build_frame()
        self._toggle_settings(True)
        self._fill_cards()

    def _on_mode(self, _button, key: str) -> None:
        if key == self._usage_mode():
            return
        self.settings.usage_show_used = key == "used"
        self._schedule_save()
        self._sync_segments()
        self._fill_cards()

    def _import_tool(self, _button) -> None:
        chooser = Gtk.FileChooserNative.new(
            tr("导入工具 JSON"), self, Gtk.FileChooserAction.OPEN, tr("导入"), tr("取消"),
        )
        json_files = Gtk.FileFilter()
        json_files.set_name(tr("JSON 文件"))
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
            self._settings_error(tr("无法导入工具"), str(exc))
            return
        self._unhide(None, snap.id)
        self._toggle_settings(False)

    def _on_density(self, _button, key: str) -> None:
        self.settings.expanded = False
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
            desktop.set_autostart(enabled)
        except OSError as exc:
            button.set_active(self.settings.autostart)
            self._settings_error(tr("无法更改自动启动设置"), str(exc))
            return
        self.settings.autostart = enabled
        self._schedule_save()

    def _settings_error(self, title: str, detail: str) -> None:
        dialog = Gtk.MessageDialog(
            transient_for=self, modal=True, message_type=Gtk.MessageType.ERROR,
            buttons=Gtk.ButtonsType.NONE, text=title,
        )
        style_dialog(dialog)
        dialog.add_button(tr("关闭"), Gtk.ResponseType.CLOSE)
        dialog.format_secondary_text(tr(detail))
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
            if snap.id not in self._removed_accounts:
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
        self._snaps = [snap for snap in snaps if snap.id not in self._removed_accounts]
        self._snaps_by_id = {snap.id: snap for snap in self._snaps}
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
            return tr("设置")
        return "OpenUsage"

    def _build_frame(self) -> None:
        top = Gtk.Box(spacing=5)
        top.get_style_context().add_class("dock-header")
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
        self._title_widget.set_tooltip_text(tr("单击收为横条，双击切换迷你窗。拖动可跨屏移动"))
        identity = Gtk.Box(spacing=5 if _MACOS else 7, valign=Gtk.Align.CENTER)
        self._title_widget.set_valign(Gtk.Align.CENTER)
        if _MACOS:
            self._title_widget.set_xalign(1.0)
            self._title_widget.set_margin_bottom(2)
        identity.pack_start(self._title_widget, True, True, 0)
        if badge := _app_badge():
            badge.set_valign(Gtk.Align.CENTER)
            identity.pack_start(badge, False, False, 0)
            if not _MACOS:
                identity.reorder_child(badge, 0)
        grip.add(identity)

        refresh = Gtk.Button(label="↻")
        refresh.get_style_context().add_class("flat")
        refresh.set_tooltip_text(tr("立即刷新用量"))
        refresh.get_accessible().set_name(tr("立即刷新用量"))
        refresh.connect("clicked", lambda *_: self.refresh(force=True))
        self._gear_button = Gtk.Button(label="⚙")
        self._gear_button.get_style_context().add_class("flat")
        self._gear_button.set_tooltip_text(tr("用量设置"))
        self._gear_button.get_accessible().set_name(tr("用量设置"))
        self._gear_button.connect("clicked", self._open_settings)
        close = Gtk.Button(label="×")
        close.get_style_context().add_class("flat")
        close.set_tooltip_text(tr("退出 OpenUsage"))
        close.get_accessible().set_name(tr("退出 OpenUsage"))
        close.connect("clicked", lambda *_: self.close())
        if _MACOS:
            controls = MacControls(close, self._gear_button, refresh)
            top.pack_start(controls, False, False, 0)
        else:
            controls = Gtk.Box(spacing=5, valign=Gtk.Align.CENTER)
            for button in (refresh, self._gear_button, close):
                label = button.get_child()
                label.set_size_request(18, 18)
                label.connect("draw", _draw_header_symbol)
                controls.add(button)
            top.pack_end(controls, False, False, 0)
        top.pack_start(grip, True, True, 0)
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
        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=7)
        body.set_margin_end(3)
        body.set_app_paintable(True)
        body.connect("draw", self._draw_reorder)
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
        handle.set_tooltip_text(tr("拖动调整大小"))
        resize.add(handle)
        resize.connect("button-press-event", self._begin_resize)
        self.root.pack_start(resize, False, False, 0)
        self._full_widgets = (top, self._stack, resize)
        self._mini_row = Gtk.Box(spacing=6)
        self._summary_badge = _app_badge()
        if self._summary_badge:
            self._mini_row.pack_start(self._summary_badge, False, False, 0)
        self._summary_scroll = Gtk.ScrolledWindow()
        self._summary_scroll.set_shadow_type(Gtk.ShadowType.NONE)
        self._summary_scroll.connect("scroll-event", self._scroll_summary)
        self._summary_items = Gtk.Box(spacing=6)
        self._summary_scroll.add(self._summary_items)
        self._mini_row.pack_start(self._summary_scroll, True, True, 0)
        self.root.pack_start(self._mini_row, True, True, 0)
        self._mini_row.show_all()
        self._mini_row.set_no_show_all(True)
        self._mini_row.hide()
        if self._present:
            self.show_all()

    def _scroll_summary(self, scroll, event) -> bool:
        if not self._strip:
            return False
        adjustment = scroll.get_hadjustment()
        if event.direction == Gdk.ScrollDirection.SMOOTH:
            _, dx, dy = event.get_scroll_deltas()
            step = dx if abs(dx) > abs(dy) else dy
        else:
            step = -1 if event.direction in (Gdk.ScrollDirection.UP, Gdk.ScrollDirection.LEFT) else 1
        adjustment.set_value(adjustment.get_value() + step * 54)
        return True

    @property
    def _mini(self) -> bool:
        return self._summary_mode != "full"

    @property
    def _strip(self) -> bool:
        return self._summary_mode == "strip"

    def _summary_size(self):
        size = self.settings.strip_size if self._strip else self.settings.ring_size
        if not size:
            return None
        width, height = size
        monitor = self.get_display().get_monitor_at_window(self.get_window())
        if monitor:
            area = monitor.get_workarea()
            width, height = min(width, area.width), min(height, area.height)
        if self._strip:
            return max(112, width), max(45, height)
        return max(80, width), max(48, height)

    def _ring_grid(self, snaps, values):
        size = self._summary_size()
        single = len(snaps) == 1 and (not size or size[0] >= 124)
        scale = self.settings.mini_scale
        if size:
            columns, diameter, scale = fit_rings(len(snaps), *size)
        else:
            columns, diameter = mini_layout(len(snaps), scale, self.settings.mini_columns)
        monitor = self.get_display().get_monitor_at_window(self.get_window())
        if monitor:
            columns = max(1, min(columns, (monitor.get_workarea().width - 48) // (diameter + 10)))
        self._ring_columns, self._ring_diameter = columns, diameter
        grid = Gtk.Grid(column_spacing=10, row_spacing=7, column_homogeneous=True)
        grid.set_halign(Gtk.Align.CENTER)
        if not single and (not size or size[1] >= 90):
            heading = Gtk.Box(spacing=4, halign=Gtk.Align.CENTER)
            if badge := _app_badge(max(16, round(18 * scale / 100))):
                heading.add(badge)
            heading.add(_label(tr("已用" if self.settings.usage_show_used else "剩余"), "ring-mode"))
            self._summary_items.add(heading)
        for index, (snap, (value, detail, color)) in enumerate(zip(snaps, values)):
            cell = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL if single else Gtk.Orientation.VERTICAL,
                           spacing=7 if single else 2, halign=Gtk.Align.CENTER)
            cell.add(QuotaRing(snap, self.settings.usage_show_used, diameter))
            number = _label(value, "quota-number")
            attrs = Pango.AttrList()
            attrs.insert(Pango.attr_scale_new(max(0.92, scale / 100)))
            number.set_attributes(attrs)
            if color != "muted":
                number.set_width_chars(4)
            number.set_ellipsize(Pango.EllipsizeMode.NONE)
            number.set_xalign(0.5)
            _set_tone_class(number, color)
            cell.add(number)
            title = " · ".join(filter(None, (snap.name, localized_snapshot(snap).account, detail)))
            self._register_summary_cell(cell, snap.id, title)
            # Use half-column steps to center the final row of a partial grid.
            count = min(columns, len(snaps) - index // columns * columns)
            offset = columns - count if len(snaps) > columns else 0
            grid.attach(cell, 2 * (index % columns) + offset, index // columns, 2, 1)
        self._summary_items.add(grid)

    def _update_mini(self, snaps: list[ProviderSnapshot]) -> None:
        snaps = [summary_snapshot(snap, self.settings.summary_keys.get(snap.id)) for snap in snaps]
        values = [summary_value(snap, self.settings.usage_show_used) for snap in snaps]
        size = self._summary_size()
        layout = None
        if size:
            layout = (strip_layout(len(snaps), *size) if self._strip else fit_rings(len(snaps), *size))
        signature = (self._strip, layout, bool(size and size[0] >= 124), bool(size and size[1] >= 90),
                     self._full_size[0], self.settings.mini_scale, self.settings.mini_columns, values,
                     [(snap.id, snap.name, snap.account, snap.mark) for snap in snaps])
        if signature == self._summary_signature:
            if size:
                self._resize_summary(*size)
            return
        self._summary_signature = signature
        self._summary_cells.clear()
        items = self._summary_items
        for child in items.get_children():
            child.destroy()
        items.set_valign(Gtk.Align.CENTER if size else Gtk.Align.FILL)
        items.set_orientation(Gtk.Orientation.HORIZONTAL if self._strip else Gtk.Orientation.VERTICAL)
        items.set_spacing(6 if self._strip else 4)
        if self._summary_badge:
            scale = layout[2] if size and not self._strip else self.settings.mini_scale
            badge_size = 28 if self._strip else round(28 * scale / 100)
            self._summary_badge.set_from_surface(_badge_surface(badge_size))
            self._summary_badge.set_visible(self._strip or not snaps or
                                            (len(snaps) == 1 and (not size or size[0] >= 124)))
        if not snaps:
            items.add(Gtk.Label(label="—"))
        elif not self._strip:
            self._ring_grid(snaps, values)
        else:
            self._strip_items(snaps, values)
        items.show_all()
        hint = tr("单击还原 · 双击切换迷你窗 · 滚动查看更多")
        hint += "\n" + tr("拖动四边单独调宽高，拖动四角同时调整，双击边缘恢复自动布局")
        self._mini_row.set_tooltip_text(hint + "\n" + tr("右键选择显示的用量"))
        self._fit_summary()

    def _register_summary_cell(self, widget, ident, title):
        self._summary_cells[ident] = widget
        widget.set_tooltip_text(title + "\n" + tr("右键选择显示的用量"))
        widget.get_accessible().set_name(title)

    def _select_summary(self, item, ident, key):
        if not item.get_active() or ident in self._removed_accounts:
            return
        if key:
            self.settings.summary_keys[ident] = key
        else:
            self.settings.summary_keys.pop(ident, None)
        self._schedule_save()
        if self._mini:
            self._update_mini(self._shown_snaps())

    def _usage_choices(self, snap):
        menu = Gtk.Menu()
        menu.get_style_context().add_class("usage-choices")
        selected = self.settings.summary_keys.get(snap.id)
        labels = {"5h": tr("5 小时"), "wk": tr("每周")}
        options = {None: tr("自动选择")}
        for window in snap.windows:
            if window.key:
                options.setdefault(window.key, labels.get(window.label, tr(window.label)))
        if selected and selected not in options:
            options[selected] = tr("所选用量暂未返回")
        group = None
        for key, label in options.items():
            scoped = summary_snapshot(snap, key)
            value, detail, _ = summary_value(scoped, self.settings.usage_show_used)
            item = Gtk.RadioMenuItem.new_from_widget(group)
            row = Gtk.Box(spacing=22)
            name = _label(label)
            name.set_max_width_chars(30)
            row.pack_start(name, True, True, 0)
            row.pack_end(Gtk.Label(label=value), False, False, 0)
            item.add(row)
            item.get_accessible().set_name(f"{label} {value}")
            item.set_tooltip_text(detail)
            item.set_active(key == selected)
            item.connect("toggled", self._select_summary, snap.id, key)
            menu.append(item)
            group = item
        return menu

    def _summary_menu(self, x, y):
        # Resolve against fresh data even if only an unselected quota changed.
        snaps = self._shown_snaps()
        if not snaps:
            return None
        menu = Gtk.Menu()
        menu.get_style_context().add_class("usage-choices")
        for snap in snaps:
            cell = self._summary_cells.get(snap.id)
            point = self.translate_coordinates(cell, x, y) if cell else None
            hit = (point and 0 <= point[0] < cell.get_allocated_width()
                   and 0 <= point[1] < cell.get_allocated_height())
            title = " · ".join(filter(None, (snap.name, localized_snapshot(snap).account)))
            if hit or len(snaps) == 1:
                choices = self._usage_choices(snap)
                mode = tr("已用" if self.settings.usage_show_used else "剩余")
                header = Gtk.MenuItem.new_with_label(f"{title} · {mode}")
                header.set_sensitive(False)
                choices.prepend(Gtk.SeparatorMenuItem())
                choices.prepend(header)
                return choices
            item = Gtk.MenuItem.new_with_label(title)
            item.set_submenu(self._usage_choices(snap))
            menu.append(item)
        return menu

    def _strip_items(self, snaps, values):
        items = self._summary_items
        size = self._summary_size()
        columns, space = strip_layout(len(snaps), *(size or (self._full_size[0], 45)))
        stacked = space < 59 and not size
        grid = Gtk.Grid(column_spacing=6, row_spacing=6, column_homogeneous=True,
                        row_homogeneous=True, hexpand=True)
        items.pack_start(grid, True, True, 0)
        for i, (snap, (value, detail, color)) in enumerate(zip(snaps, values)):
            tool = snap.id.partition(":")[0]
            row = Gtk.Box(spacing=2 if stacked else 5)
            if stacked:
                row.set_orientation(Gtk.Orientation.VERTICAL)
            row.set_halign(Gtk.Align.CENTER)
            row.set_valign(Gtk.Align.CENTER)
            row.pack_start(ToolIcon(tool, snap.mark, size=18), False, False, 0)
            if space >= 116:
                name = _label(snap.name, "quota-window")
                name.set_max_width_chars(max(5, (space - 65) // 8))
                row.pack_start(name, False, False, 0)
            label = Gtk.Label(label=value)
            label.get_style_context().add_class("quota-number")
            label.set_xalign(0.5 if stacked else 1)
            _set_tone_class(label, color)
            row.pack_end(label, False, False, 0)
            title = " · ".join(filter(None, (snap.name, localized_snapshot(snap).account, detail)))
            self._register_summary_cell(row, snap.id, title)
            grid.attach(row, i % columns, i // columns, 1, 1)

    def _fit_summary(self) -> None:
        # Reserve the natural grid width and scroll only if the rows exceed the display.
        scroll = self._summary_scroll
        scroll.set_min_content_height(-1)
        if size := self._summary_size():
            scroll.set_policy(Gtk.PolicyType.EXTERNAL if self._strip else Gtk.PolicyType.AUTOMATIC,
                              Gtk.PolicyType.EXTERNAL if self._strip else Gtk.PolicyType.AUTOMATIC)
            scroll.set_overlay_scrolling(True)
            self._resize_summary(*size)
            return
        if self._strip:
            scroll.set_policy(Gtk.PolicyType.EXTERNAL, Gtk.PolicyType.NEVER)
            self._resize_summary(self._full_size[0], self.root.get_preferred_height()[1])
            return

        scroll.set_overlay_scrolling(False)
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        monitor = self.get_display().get_monitor_at_window(self.get_window())
        content_height = self._summary_items.get_preferred_height()[1]
        if monitor is not None:
            # Measure the frame separately so the last row clears the rounded edge.
            frame_height = self.root.get_preferred_height()[0]
            available = max(1, monitor.get_workarea().height - frame_height - 16)
            if content_height <= available:
                scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.NEVER)
            content_height = min(content_height, available)
        scroll.set_min_content_height(content_height)
        size = self.root.get_preferred_size()[1]
        self._resize_summary(size.width, size.height)

    def _on_summary_size(self, _widget, allocation) -> None:
        # Keep the finalized allocation inside the current display.
        if not self._mini or self._dragging or self._resize_state or not self.get_mapped():
            return
        monitor = self.get_display().get_monitor_at_window(self.get_window())
        if monitor is not None:
            self._move_inside(monitor, *self.get_position(), allocation.width, allocation.height)

    def _resize_summary(self, width: int, height: int) -> None:
        width = _window_width(width)
        if self._resize_state:
            self._apply_bounds(self._resize_state["bounds"])
            return
        x, y = self.get_position()
        monitor = self.get_display().get_monitor_at_window(self.get_window())
        self._fitting_target = (width, height)
        self.resize(width, height)
        if monitor is not None:
            self._move_inside(monitor, x, y, width, height)

    def _set_summary(self, mode: str) -> None:
        if not self._mini:
            self._full_size = tuple(self.get_size())
        self._resize_state = None
        self._summary_mode = mode
        context = self.root.get_style_context()
        if mode == "tiny":
            context.add_class("rings")
        else:
            context.remove_class("rings")
        self.root.queue_draw()
        for widget in self._full_widgets:
            widget.set_no_show_all(self._mini)
            widget.set_visible(not self._mini)
        self._mini_row.set_visible(self._mini)
        self._set_minimum()
        self._summary_signature = None
        if self._mini:
            self._summary_scroll.get_hadjustment().set_value(0)
            self._summary_scroll.get_vadjustment().set_value(0)
            self._update_mini(self._shown_snaps())
        else:
            self._resize_summary(*self._full_size)
            self._fit_height()

    def _toggle_settings(self, open_state: bool | None = None) -> None:
        target = (not self._settings_open) if open_state is None else open_state
        if target == self._settings_open:
            return
        self._settings_open = target
        ctx = self._gear_button.get_style_context()
        control_label = tr("返回 OpenUsage") if target else tr("用量设置")
        if not _MACOS:
            self._gear_button.set_label("←" if target else "⚙")
        self._gear_button.set_tooltip_text(control_label)
        self._gear_button.get_accessible().set_name(control_label)
        if target:
            ctx.add_class("on")
            self._sync_segments()
            self._stack.set_visible_child_name("settings")
            self._settings_page.get_vadjustment().set_value(0)
        else:
            ctx.remove_class("on")
            self._stack.set_visible_child_name("cards")
            self._fit_height()
        self._title_widget.set_text(self._title_text())

    def _open_settings(self, _button) -> None:
        self._toggle_settings()

    def _make_card(self, snap: ProviderSnapshot) -> ToolCard:
        card = ToolCard(snap.id, accent_for(snap.id.partition(":")[0]))
        card.drag_handle.connect("button-press-event", self._reorder_press, snap.id)
        card.drag_handle.connect("motion-notify-event", self._reorder_motion, snap.id)
        card.drag_handle.connect("button-release-event", self._reorder_release, snap.id)
        card.drag_handle.connect("grab-broken-event", self._reorder_broken, snap.id)
        card.hide_button.connect("clicked", self._hide_provider, snap.id)
        return card

    def _fill_cards(self) -> None:
        if self._cards is None:
            return
        if self._reorder:
            self._pending_snaps = True
            return
        snaps = self._shown_snaps()
        if self._mini:
            self._update_mini(snaps)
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
                text = tr("正在读取用量…")
            elif self._snaps_by_id.get("codex") and self._snaps_by_id["codex"].auth_status == "signed-out":
                text = tr("本机 Codex 尚未登录。可在账号设置里完成登录，或添加独立账号。")
            elif self._snaps:
                text = tr("当前没有可显示的用量")
            else:
                text = tr("请先在对应的 AI 工具中登录，或到账号设置查看本机 Codex。")
            if self._empty_label is None:
                self._empty_label = _label(text, "muted", expand=True, wrap=True)
                self._empty_panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
                self._empty_panel.get_style_context().add_class("settings-section")
                self._empty_panel.pack_start(self._empty_label, False, False, 0)
                accounts = Gtk.Button(label=tr("查看账号设置"), halign=Gtk.Align.START)
                accounts.get_style_context().add_class("seg")
                accounts.connect("clicked", lambda *_: self._toggle_settings(True))
                self._empty_panel.pack_start(accounts, False, False, 0)
                self._cards.pack_start(self._empty_panel, False, False, 0)
                self._empty_panel.show_all()
                structure_changed = True
            elif self._empty_label.get_text() != text:
                self._empty_label.set_text(text)
            if structure_changed:
                self._fit_height()
            return

        if self._empty_panel is not None:
            self._empty_panel.destroy()
            self._empty_panel = None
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
            snap = localized_snapshot(snap)
            card = self._card_map.get(snap.id)
            if card is None:
                card = self._make_card(snap)
                self._card_map[snap.id] = card
                self._cards.pack_start(card, False, False, 0)
                card.update(snap, show_used, show_all)
                card.show_all()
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

    def _draw_reorder(self, widget, cr) -> bool:
        state = self._reorder
        if not state or not state["active"]:
            return False
        moving = state["cur_idx"]
        for index, surface in enumerate(state["surfaces"]):
            if index != moving:
                cr.set_source_surface(surface, 0, round(state["positions"][index]))
                cr.paint()
        y = round(state["top"])
        height = state["heights"][moving]
        width = widget.get_allocated_width()
        rounded_rect(cr, 1, y + 3, width - 2, height, 11)
        cr.set_source_rgba(0, 0, 0, 0.22)
        cr.fill()
        rounded_rect(cr, 0, y, width, height, 11)
        cr.set_source_rgb(*_theme_rgb(widget, "card_base"))
        cr.fill()
        cr.set_source_surface(state["surfaces"][moving], 0, y)
        cr.paint()
        rounded_rect(cr, 1, y + 1, width - 2, height - 2, 10)
        cr.set_source_rgba(*state["card"].rgb, 0.95)
        cr.set_line_width(1.5)
        cr.stroke()
        return True

    def _reorder_press(self, widget, event, provider_id: str) -> bool:
        if self._reorder and "settle" in self._reorder:
            self._end_reorder(self._reorder["id"], commit=True)
        if event.button != 1 or self._cards is None or self._reorder:
            return False
        cards = self._tool_cards()
        moving = self._card_map.get(provider_id)
        if moving not in cards or len(cards) < 2:
            return False
        idx = cards.index(moving)
        grip = widget.translate_coordinates(self._cards, 0, 0)
        if grip is None:
            return False
        self._reorder = {
            "pointer": grip[1] + event.y,
            "id": provider_id, "card": moving, "cards": cards, "active": False,
            "cur_idx": idx, "slot": idx, "start_y": event.y_root,
            "scroll_start": self._scroll.get_vadjustment().get_value(),
        }
        return True

    def _reorder_motion(self, widget, event, provider_id: str) -> bool:
        state = self._reorder
        if not state or state["id"] != provider_id or "settle" in state or self._cards is None:
            return False
        state["dy"] = event.y_root - state["start_y"]
        if not state["active"]:
            if abs(state["dy"]) < 4:
                return True
            # Cache one frame per card. Don't move the handle's native window
            # during a grab or re-layout every label on each pointer event.
            cards = state["cards"]
            state["positions"] = [c.get_allocation().y for c in cards]
            state["heights"] = [c.get_allocated_height() for c in cards]
            state["surfaces"] = []
            for card in cards:
                scale = card.get_scale_factor()
                surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, card.get_allocated_width() * scale,
                                             card.get_allocated_height() * scale)
                surface.set_device_scale(scale, scale)
                card.draw(cairo.Context(surface))
                state["surfaces"].append(surface)
            state["active"] = True
            state["card"].set_dragged(True)
            state["last_frame"] = self.get_frame_clock().get_frame_time()
            self._reorder_tick_id = self.add_tick_callback(self._reorder_frame)
        self._update_drop_target()
        self._cards.queue_draw()
        return True

    def _update_drop_target(self) -> None:
        state = self._reorder
        idx = state["cur_idx"]
        spacing = self._cards.get_spacing()
        heights = state["heights"]
        scroll = self._scroll.get_vadjustment().get_value() - state["scroll_start"]
        top = state["positions"][idx] + state["dy"] + scroll
        limit = sum(heights) + spacing * (len(heights) - 1) - heights[idx]
        state["top"] = max(0, min(limit, top))
        state["slot"] = drop_index(heights, idx, state["top"], spacing)

    def _reorder_frame(self, _widget, clock) -> bool:
        state = self._reorder
        if not state or not state["active"]:
            self._reorder_tick_id = 0
            return False
        now = clock.get_frame_time()
        dt = min(0.05, max(0, (now - state["last_frame"]) / 1_000_000))
        state["last_frame"] = now
        adj = self._scroll.get_vadjustment()
        page = adj.get_page_size()
        pointer = state["pointer"] + state["dy"] - state["scroll_start"]
        edge = min(42, page / 4)
        changed = False
        if "settle" not in state and edge and adj.get_upper() > page:
            speed = max(-1, min(1, (pointer - max(edge, min(page - edge, pointer))) / edge))
            before = adj.get_value()
            adj.set_value(before + speed * abs(speed) * 540 * dt)
            if adj.get_value() != before:
                self._update_drop_target()
                changed = True
        moving = state["cur_idx"]
        spacing = self._cards.get_spacing()
        y = 0
        for i, height in enumerate(state["heights"]):
            if i == moving:
                continue
            if i - int(i > moving) == state["slot"]:
                y += state["heights"][moving] + spacing
            diff = y - state["positions"][i]
            if diff:
                state["positions"][i] += diff if abs(diff) < 0.5 else diff * (1 - math.exp(-24 * dt))
                changed = True
            y += height + spacing
        if "settle" in state:
            start, origin, target = state["settle"]
            t = min(1.0, (now - start) / 110_000)
            if t >= 1:
                self._reorder_tick_id = 0
                self._end_reorder(state["id"], commit=True)
                return False
            state["top"] = target + (origin - target) * (1 - t) ** 3
            changed = True
        if changed:
            self._cards.queue_draw()
        return True

    def _reorder_release(self, _widget, event, provider_id: str) -> bool:
        if event.button != 1:
            return False
        state = self._reorder
        if not state or state["id"] != provider_id:
            return False
        if not state["active"]:
            self._end_reorder(provider_id, commit=False)
            return True
        remaining = state["heights"].copy()
        remaining.pop(state["cur_idx"])
        slot = state["slot"]
        target = sum(remaining[:slot]) + slot * self._cards.get_spacing()
        state["settle"] = (self.get_frame_clock().get_frame_time(), state["top"], target)
        return True

    def _reorder_broken(self, _widget, _event, provider_id: str) -> bool:
        self._end_reorder(provider_id, commit=False)
        return False

    def _end_reorder(self, provider_id: str, commit: bool) -> None:
        state = self._reorder
        if not state or state["id"] != provider_id:
            return
        self._reorder = None
        if self._reorder_tick_id:
            self.remove_tick_callback(self._reorder_tick_id)
            self._reorder_tick_id = 0
        card: ToolCard = state["card"]
        card.set_dragged(False)
        if commit and state["active"] and self._cards is not None:
            cur_idx = state["cur_idx"]
            final_idx = state["slot"]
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
        if self._mini or self._settings_open or self.settings.user_sized or not self._present or self._cards is None:
            return
        if self._fit_queued:
            return
        self._fit_queued = True
        GLib.idle_add(self._fit_height_now)

    def _fit_height_now(self) -> bool:
        self._fit_queued = False
        if self._mini or self._settings_open or self.settings.user_sized or self.get_window() is None or self._cards is None:
            return False
        cur_w, cur_h = self.get_size()
        width = _window_width(max(cur_w, self.settings.width))
        avail_w = max(180, width - 32)
        _minimum, content = self._cards.get_preferred_height_for_width(avail_w)
        monitor = self.get_display().get_monitor_at_window(self.get_window())
        if monitor is None:
            return False
        geo = monitor.get_workarea()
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
        return self._start_resize(event, "se")

    def _cancel_resize(self, *_args):
        self._resize_state = None
        return False

    def _start_resize(self, event, edge):
        if event.button != 1:
            return False
        self._cancel_click()
        self._press = None
        self._dragging = False
        if not self._mini and "Wayland" in type(self.get_display()).__name__:
            # Only the compositor can anchor a toplevel on Wayland.
            directions = {"n": "NORTH", "s": "SOUTH", "e": "EAST", "w": "WEST"}
            native = getattr(Gdk.WindowEdge, "_".join(directions[c] for c in edge))
            self.settings.user_sized = True
            self._fitting_target = None
            self.begin_resize_drag(native, event.button, int(event.x_root), int(event.y_root), event.time)
            return True
        if self._mini and event.type == Gdk.EventType.DOUBLE_BUTTON_PRESS:
            self._resize_state = None
            if self._strip:
                self.settings.strip_size = None
                self._update_mini(self._shown_snaps())
                self._schedule_save()
            else:
                self._reset_mini_layout()
            return True
        rect = (*self.get_position(), *self.get_size())
        self._resize_state = dict(edge=edge, rect=rect, bounds=rect,
                                  start=(event.x_root, event.y_root), moved=False)
        return True

    def _apply_bounds(self, bounds):
        x, y, width, height = bounds
        self._fitting_target = (width, height)
        if (x, y) != tuple(self.get_position()):
            self.move(x, y)
        self.resize(width, height)

    def _resize_motion(self, event):
        state = self._resize_state
        x, y = state["start"]
        dx, dy = event.x_root - x, event.y_root - y
        edge = state["edge"]
        if len(edge) == 1:
            if edge in ("n", "s"):
                dx = 0
            else:
                dy = 0
        if not state["moved"] and max(abs(dx), abs(dy)) < 3:
            return True
        state["moved"] = True
        minimum, maximum = (220, 180), (640, 900)
        left, top, width, height = state["rect"]
        monitor = self.get_display().get_monitor_at_window(self.get_window())
        if self._mini:
            if self._strip:
                minimum = (112, 45)
            else:
                minimum = (80, 70 if len(self._shown_snaps()) > 1 else 52)
            maximum = (32768, 32768)
        if monitor:
            area = monitor.get_workarea()
            # Bound each moving edge before applying the size. Moving the entire
            # window back on screen afterwards would displace the opposite edge.
            max_w = left + width - area.x if "w" in edge else area.x + area.width - left
            max_h = top + height - area.y if "n" in edge else area.y + area.height - top
            maximum = (min(maximum[0], max(width, max_w)), min(maximum[1], max(height, max_h)))
        bounds = resize_bounds(edge, state["rect"], dx, dy, minimum, maximum, 16 if _MACOS else 1)
        if bounds == state["bounds"]:
            return True
        state["bounds"] = bounds
        self._anchored = self.settings.user_placed = True
        if self._mini:
            if self._strip:
                self.settings.strip_size = list(bounds[2:])
            else:
                self.settings.ring_size = list(bounds[2:])
            self._update_mini(self._shown_snaps())
        else:
            self.settings.user_sized = True
            self.settings.width, self.settings.height = bounds[2:]
            self._apply_bounds(bounds)
        self._schedule_save()
        return True

    def _reset_mini_layout(self, *_args) -> None:
        self.settings.ring_size = None
        self.settings.mini_columns = 0
        self._mini_scale.set_value(100)
        if self._summary_mode == "tiny":
            self._update_mini(self._shown_snaps())
        self._schedule_save()

    def _change_mini_scale(self, slider) -> None:
        scale = round(slider.get_value())
        if scale == self.settings.mini_scale:
            return
        self.settings.ring_size = None
        self.settings.mini_columns = 0
        self.settings.mini_scale = scale
        self._scale_label.set_text(f"{scale}%")
        if self._summary_mode == "tiny":
            self._update_mini(self._shown_snaps())
        self._schedule_save()

    def _edge_at(self, event):
        left, top = self.get_position()
        return resize_edge(event.x_root - left, event.y_root - top, *self.get_size())

    def _on_edge_press(self, widget, event) -> bool:
        if self._mini and (event.button == 3 or
                           (_MACOS and event.button == 1 and getattr(event, "state", 0) & Gdk.ModifierType.CONTROL_MASK)):
            self._cancel_click()
            self._press = None
            left, top = self.get_position()
            menu = self._summary_menu(int(event.x_root - left), int(event.y_root - top))
            if menu:
                menu.attach_to_widget(self, None)
                menu.connect("selection-done", lambda widget: widget.destroy())
                menu.show_all()
                menu.popup_at_pointer(event)
            return True
        if edge := self._edge_at(event):
            return self._start_resize(event, edge)
        return self._on_press(widget, event) if self._mini else False

    def _on_press(self, widget, event) -> bool:
        if event.button != 1:
            return False
        self._cancel_click()
        self._double_click = event.type == Gdk.EventType.DOUBLE_BUTTON_PRESS
        self._drag_origin = tuple(self.get_position())
        self._press = (event.x_root, event.y_root, event.time, event.button)
        self._dragging = False
        return True

    def _on_motion(self, _widget, event) -> bool:
        if self._resize_state:
            return self._resize_motion(event)
        if not self._press:
            edge = self._edge_at(event)
            if edge != self._hover_edge:
                self._hover_edge = edge
                _set_cursor(self, edge + "-resize" if edge else None)
            return False
        x_root, y_root, press_time, button = self._press
        dx, dy = event.x_root - x_root, event.y_root - y_root
        if not self._dragging and dx * dx + dy * dy < 16:
            return True
        self._anchored = True
        self.settings.user_placed = True
        if _MACOS:
            # Quartz's built-in drag can stop at the current display's menu bar.
            self._dragging = True
            self.move(round(self._drag_origin[0] + dx), round(self._drag_origin[1] + dy))
        else:
            self._press = None
            self.begin_move_drag(button, int(x_root), int(y_root), press_time)
        return True

    def _on_release(self, _widget, event) -> bool:
        if self._resize_state and event.button == 1:
            state, self._resize_state = self._resize_state, None
            if not state["moved"] and not self._mini:
                self._set_summary("tiny")
            return True
        if not self._press or event.button != 1:
            return False
        self._press = None
        if self._dragging:
            self._dragging = False
            if self._mini:
                self._fit_summary()
            self.settings.x, self.settings.y = self.get_position()
            self._schedule_save()
        elif self._double_click:
            self._set_summary("full" if self._mini and not self._strip else "tiny")
        elif self._settings_open and not self._mini:
            self._toggle_settings(False)
        else:
            delay = self.get_settings().get_property("gtk-double-click-time")
            self._click_timer = GLib.timeout_add(delay, self._single_click)
        return True

    def _cancel_click(self) -> None:
        if self._click_timer:
            GLib.source_remove(self._click_timer)
            self._click_timer = 0

    def _single_click(self) -> bool:
        self._click_timer = 0
        self._set_summary("full" if self._mini else "strip")
        return False

    def _move_inside(self, monitor, x: int, y: int, width: int, height: int) -> None:
        area = monitor.get_workarea()
        left = max(area.x, min(x, area.x + area.width - width))
        top = max(area.y, min(y, area.y + area.height - height))
        if (left, top) != tuple(self.get_position()):
            self.move(left, top)

    def restore_position(self) -> None:
        x, y = self.settings.x, self.settings.y
        if self.settings.user_placed and isinstance(x, int) and isinstance(y, int):
            width, height = self.get_size()
            monitor = self.get_display().get_monitor_at_point(x + width // 2, y + height // 2)
            if monitor is not None:
                self._move_inside(monitor, x, y, width, height)
                return
        self.settings.user_placed = False
        GLib.timeout_add(60, self._anchor_bottom, 0)

    def _anchor_bottom(self, tries: int = 0) -> bool:
        if self.settings.user_placed or self._mini:
            return False
        display = self.get_display()
        monitor = display.get_primary_monitor() or display.get_monitor_at_window(self.get_window())
        if monitor is None:
            return False
        geo = monitor.get_workarea()
        gap = 16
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
    if not (_MACOS or _WINDOWS):
        desktop.install_launcher()
    window = UsageDock()
    window.connect("destroy", Gtk.main_quit)
    window.show_all()
    window.restore_position()
    Gtk.main()
