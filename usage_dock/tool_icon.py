"""Offline provider artwork shared by all GTK views."""

from functools import lru_cache
from pathlib import Path

import cairo
from gi.repository import Gtk

from .theme import rounded_rect


@lru_cache(maxsize=64)
def _artwork(tool: str, size: int, scale: int) -> cairo.ImageSurface | None:
    if not tool.isascii() or not tool.isalnum():
        return None
    path = Path(__file__).with_name("icons") / f"{tool}.png"
    try:
        source = cairo.ImageSurface.create_from_png(str(path))
    except (OSError, cairo.Error):
        return None
    pixels = size * scale
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, pixels, pixels)
    paint = cairo.Context(surface)
    rounded_rect(paint, 0, 0, pixels, pixels, pixels * 0.2)
    paint.clip()
    if tool == "qwen":
        paint.set_source_rgb(0.94, 0.95, 1)
        paint.paint()
        paint.translate(pixels * 0.08, pixels * 0.08)
        paint.scale(0.84, 0.84)
    paint.scale(pixels / source.get_width(), pixels / source.get_height())
    paint.set_source_surface(source)
    paint.get_source().set_filter(cairo.FILTER_BEST)
    paint.paint()
    surface.set_device_scale(scale, scale)
    return surface


class ToolIcon(Gtk.DrawingArea):
    def __init__(self, provider_id: str, mark: str = "", size: int = 22) -> None:
        super().__init__()
        self.tool = provider_id.partition(":")[0]
        self.mark = mark
        self.size = size
        self.set_size_request(size, size)
        self.set_valign(Gtk.Align.CENTER)
        self.set_halign(Gtk.Align.CENTER)
        self.connect("draw", self._draw)

    def set_icon(self, provider_id: str, mark: str) -> None:
        tool = provider_id.partition(":")[0]
        if (self.tool, self.mark) != (tool, mark):
            self.tool, self.mark = tool, mark
            self.queue_draw()

    def _draw(self, _widget, cr) -> bool:
        size = self.size
        image = _artwork(self.tool, size, self.get_scale_factor())
        if image is not None:
            cr.set_source_surface(image)
            cr.paint()
        else:
            # Imported feeds can supply a text mark without an icon file.
            layout = self.create_pango_layout((self.mark or self.tool or "•")[:1])
            width, height = layout.get_pixel_size()
            Gtk.render_layout(self.get_style_context(), cr, (size - width) / 2, (size - height) / 2, layout)
        return False
