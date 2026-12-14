"""Shared styling for the dock, settings, and account flows."""

import math

from gi.repository import Gtk


def rounded_rect(cr, x, y, width, height, radius) -> None:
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


def stylesheet(accent: str, *, light: bool = False) -> bytes:
    colors = LIGHT if light else f"@define-color accent {accent};".encode("ascii") + DARK
    return colors + CSS


DARK = b"""
@define-color surface mix(#1c2029, @accent, 0.085);
@define-color panel mix(#242832, @accent, 0.13);
@define-color input mix(#11141c, @accent, 0.055);
@define-color border mix(#343945, @accent, 0.22);
@define-color text mix(#ffffff, @accent, 0.06);
@define-color secondary mix(#bfc4ce, @accent, 0.21);
@define-color subtle #bbb6b1;
@define-color wash mix(@input, @accent, 0.26);
@define-color highlight mix(@accent, #ffffff, 0.54);
@define-color sky mix(#181c26, @accent, 0.115);
@define-color floor_bg mix(#10131a, @accent, 0.035);
@define-color glass mix(#1c222d, @accent, 0.23);
@define-color divider mix(@surface, @accent, 0.13);
@define-color accent_ink #191c24;

@define-color normal_value mix(@accent, #ffffff, 0.20);
@define-color warning #ffdb80;
@define-color critical #ff978e;
@define-color card_edge #42444a;
@define-color card_base #24272e;
@define-color swatch_edge transparent;
"""

LIGHT = b"""
@define-color surface #ffffff;
@define-color panel #f4f5f7;
@define-color input #edf0f4;
@define-color border #c3c8d0;
@define-color text #1d232e;
@define-color secondary #485260;
@define-color subtle #636c78;
@define-color accent #ac470e;
@define-color wash #ffe6d4;
@define-color highlight #803309;
@define-color sky #ffffff;
@define-color floor_bg #f4f5f8;
@define-color glass #fffbf5;
@define-color divider #dadfe5;
@define-color accent_ink #ffffff;
@define-color normal_value #913903;
@define-color warning #855700;
@define-color critical #ad2135;
@define-color card_edge #cdd2d9;
@define-color card_base #ffffff;
@define-color swatch_edge #a5acb6;
"""

CSS = b"""
window.usage-window, window.usage-window.background { background: transparent; }
.dock { padding: 10px 10px 7px; }
menu.usage-choices { background: @surface; border: 1px solid @border; padding: 4px; }
menu.usage-choices menuitem { padding: 6px 10px; border-radius: 5px; }
menu.usage-choices menuitem label, menu.usage-choices arrow { color: @text; }
menu.usage-choices menuitem:disabled label { color: @secondary; font-size: 12px; }
menu.usage-choices menuitem:hover { background: @wash; }
menu.usage-choices separator { background: @border; min-height: 1px; margin: 3px 6px; }
menu.usage-choices radio { color: @accent; }
.dock.rings { padding: 9px 10px; }
.dock label.ring-mode { font-size: 11px; font-weight: 600; color: @secondary; }
.dock-header { padding: 2px 1px 2px 3px; }
.dock label, .dialog-surface label, .account-popover label { color: @text; text-shadow: none; }
.dock label.muted, .dock label.sub, .dock label.account-name, .dock label.reset,
.dialog-surface label.help, .account-popover label.help { color: @secondary; }
.dock label.sub, .dock label.account-name, .dock label.reset { font-size: 11px; }
.dock label.green { color: @normal_value; }
.dock label.yellow { color: @warning; }
.dock label.red, .dialog-surface label.error { color: @critical; }
.dock label.title { font-weight: 700; font-size: 16px; }
.dock label.tool-name { font-weight: 700; font-size: 14px; }
.dock label.quota-window { font-size: 12px; }
.dock label.quota-number { font-family: Menlo, monospace; font-weight: 700; font-size: 12px; }
.dock label.plan {
  background: mix(@surface, @accent, 0.16);
  border-radius: 5px;
  color: @highlight;
  font-size: 10px;
  padding: 2px 6px;
}

.dock .settings-page, .dock .settings-page viewport { background: transparent; }
.settings-section {
  background: @surface;
  border: 1px solid @divider;
  border-radius: 11px;
  padding: 10px;
}
.dock label.section { font-size: 13px; font-weight: 700; }
.dock label.field-label { color: @secondary; font-size: 12px; }
.settings-section .segmented {
  background: @input;
  border: 1px solid @border;
  border-radius: 8px;
  padding: 2px;
}
.settings-section .settings-row { padding: 2px 0; }
.settings-section .account-row, .settings-section .tool-row {
  border-top: 1px solid @divider;
  padding: 5px 0 1px;
}
.dock scale { min-width: 44px; padding: 4px 7px; }
.dock scale trough { background: @border; min-height: 4px; border: none; }
.dock scale highlight { background: @accent; border: none; }
.dock scale slider { background: @accent; min-width: 12px; min-height: 12px; border: 1px solid @surface; }
.dock checkbutton { padding: 3px 0; }
.dock checkbutton label { font-size: 12px; color: @secondary; }
.dock checkbutton check {
  min-width: 14px;
  min-height: 14px;
  margin-right: 4px;
  background: @input;
  border: 1px solid #96999e;
  border-radius: 4px;
  box-shadow: none;
}
.dock checkbutton check:checked { background: @accent; border-color: @accent; color: @accent_ink; }

.dock scrollbar { background: transparent; }
.dock scrollbar trough { background: transparent; border-radius: 6px; }
.dock scrollbar slider { background: alpha(@secondary, 0.55); border: none; border-radius: 5px; min-width: 4px; min-height: 24px; }
.dock scrollbar slider:hover { background: @secondary; }
.dock .drag-grip { padding: 2px 2px; border-radius: 5px; }
.dock .drag-grip:hover { background: @panel; }

.dock button.flat, .dock button.seg, .dock button.pill, .dialog-surface button, .account-popover button {
  color: @text;
  background: @panel;
  border: 1px solid @border;
  border-radius: 7px;
  box-shadow: none;
  text-shadow: none;
  padding: 4px 7px;
  min-width: 0;
  min-height: 20px;
}
.dock button label, .dialog-surface button label, .account-popover button label {
  color: @text;
  text-shadow: none;
  font-size: 12px;
}
.dock button.flat { min-width: 20px; padding: 2px 5px; background: transparent; border-color: transparent; }
.dock-header button.flat label { font-size: 15px; }
.dock .mac-controls button.flat {
  min-width: 20px; min-height: 22px;
  padding: 0; border: none; background: transparent; box-shadow: none;
}
.dock .segmented button.swatch label { text-shadow: 0 0 2px @swatch_edge; }
.dock .segmented button.swatch { padding: 2px 3px; }
.dock .card-dismiss { padding: 0 4px; }
.dock .card-dismiss label { color: @secondary; }
.dock button:hover, .dialog-surface button:hover, .account-popover button:hover { background: mix(@panel, @accent, 0.14); }
.dock button:focus, .dialog-surface button:focus, .account-popover button:focus {
  border-color: @accent;
  outline-color: @accent;
}
.dock .segmented button.seg { background: transparent; border-color: transparent; padding: 2px 4px; }
.dock .segmented button.seg:hover { background: mix(@input, @accent, 0.15); }
.dock .segmented button.seg.on, .dock button.flat.on { background: @wash; border-color: mix(@input, @accent, 0.68); }
.dock .segmented button.seg.on label, .dock button.flat.on label { color: @highlight; font-weight: 700; }
.dock button.pill { min-width: 48px; min-height: 18px; padding: 1px 4px; }
.dock button.pill.on { background: @wash; border-color: @accent; }
.dock button.pill.on label { color: @highlight; }

.dialog-surface, .dialog-body, .dialog-surface headerbar {
  background: @surface;
  color: @text;
  text-shadow: none;
}
.dialog-surface .dialog-title { font-size: 17px; font-weight: 700; color: @text; }
.dialog-surface .dialog-field { font-size: 13px; font-weight: 700; }
.dialog-surface .help, .account-popover .help { font-size: 12px; color: @secondary; }
.dialog-surface entry, .dock entry.budget-entry {
  background: @input;
  color: @text;
  border: 1px solid #87858a;
  border-radius: 8px;
  box-shadow: none;
  text-shadow: none;
  padding: 7px 10px;
  min-height: 23px;
  caret-color: @text;
}
.dialog-surface entry { font-size: 14px; }
.dock entry.budget-entry { min-height: 18px; padding: 2px 5px; font-size: 12px; }
.dialog-surface entry selection, .dock entry.budget-entry selection { background: @wash; color: @text; }
.dialog-surface entry:focus, .dock entry.budget-entry:focus { border-color: @accent; }
.dialog-surface .dialog-actions { margin-top: 6px; }
.dialog-surface button { min-height: 26px; padding: 5px 12px; }
.dock button.primary, .dialog-surface button.primary { background: @accent; border-color: @accent; }
.dock button.primary label, .dialog-surface button.primary label { color: @accent_ink; font-weight: 700; }
.dock button.primary:hover, .dialog-surface button.primary:hover { background: @highlight; }
.dock button.primary:focus, .dialog-surface button.primary:focus { outline-color: @accent_ink; }
.dialog-surface button.primary:disabled { background: @panel; border-color: @border; }
.dialog-surface button.primary:disabled label { color: @subtle; }
.dialog-surface button.danger { background: mix(@surface, @critical, 0.14); border-color: @critical; }
.dialog-surface button.danger:hover { background: mix(@surface, @critical, 0.24); }

popover.account-popover, popover.account-popover.background {
  background: @surface;
  border: 1px solid @border;
  border-radius: 10px;
  color: @text;
}
.account-popover button { padding: 7px 9px; }
.account-popover button .choice-title { font-weight: 700; }
"""


def style_dialog(dialog) -> None:
    dialog.get_style_context().add_class("dialog-surface")
    dialog.get_child().get_style_context().add_class("dialog-body")
    # Quartz can paint the native window background in the desktop theme. Paint
    # the same surface behind the GTK content so the two cannot disagree.
    dialog.set_app_paintable(True)

    def paint(widget, cr):
        found, color = widget.get_style_context().lookup_color("surface")
        if found:
            cr.set_source_rgb(color.red, color.green, color.blue)
            cr.paint()
        return False

    dialog.connect("draw", paint)


def style_input(entry: Gtk.Entry) -> None:
    # GTK3 entries resolve their placeholder using a named color on the widget.
    provider = Gtk.CssProvider()
    provider.load_from_data(b"@define-color placeholder_text_color @subtle;")
    entry.get_style_context().add_provider(provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
