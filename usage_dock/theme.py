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


def stylesheet(accent: str) -> bytes:
    return f"@define-color accent {accent};".encode("ascii") + CSS


CSS = b"""
@define-color surface #262930;
@define-color panel #34373e;
@define-color input #1c1f25;
@define-color border #50535b;
@define-color text #faf6ef;
@define-color secondary #d2cdc7;
@define-color subtle #bbb6b1;
@define-color wash mix(@input, @accent, 0.26);
@define-color highlight mix(@accent, #ffffff, 0.54);
@define-color sky mix(#1c2029, @accent, 0.08);
@define-color accent_ink #191c24;

window.usage-window, window.usage-window.background { background: transparent; }
.dock { padding: 10px 10px 7px; }
.dock-header { padding: 2px 1px 2px 3px; }
.dock label, .dialog-surface label, .account-popover label { color: @text; text-shadow: none; }
.dock label.muted, .dock label.sub, .dock label.account-name, .dock label.reset,
.dialog-surface label.help, .account-popover label.help { color: @secondary; }
.dock label.sub, .dock label.account-name, .dock label.reset { font-size: 11px; }
.dock label.green { color: mix(@accent, #ffffff, 0.20); }
.dock label.yellow { color: #f4d177; }
.dock label.red, .dialog-surface label.error { color: #ff9186; }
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
  border: 1px solid #3c4149;
  border-radius: 11px;
  padding: 10px;
}
.dock label.section { font-size: 13px; font-weight: 700; }
.dock label.field-label { color: @secondary; font-size: 12px; }
.settings-section .segmented {
  background: @input;
  border: 1px solid #454852;
  border-radius: 8px;
  padding: 2px;
}
.settings-section .settings-row { padding: 2px 0; }
.settings-section .account-row, .settings-section .tool-row {
  border-top: 1px solid #3c4149;
  padding: 5px 0 1px;
}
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
.dock scrollbar slider { background: rgba(190, 181, 174, 0.55); border: none; border-radius: 5px; min-width: 4px; min-height: 24px; }
.dock scrollbar slider:hover { background: #c2b6ad; }
.dock .drag-grip { padding: 2px 2px; border-radius: 5px; }
.dock .drag-grip:hover { background: #464147; }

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
.dialog-surface entry selection, .dock entry.budget-entry selection { background: @wash; color: #ffffff; }
.dialog-surface entry:focus, .dock entry.budget-entry:focus { border-color: @accent; }
.dialog-surface .dialog-actions { margin-top: 6px; }
.dialog-surface button { min-height: 26px; padding: 5px 12px; }
.dock button.primary, .dialog-surface button.primary { background: @accent; border-color: @accent; }
.dock button.primary label, .dialog-surface button.primary label { color: @accent_ink; font-weight: 700; }
.dock button.primary:hover, .dialog-surface button.primary:hover { background: @highlight; }
.dock button.primary:focus, .dialog-surface button.primary:focus { outline-color: @accent_ink; }
.dialog-surface button.primary:disabled { background: @panel; border-color: @border; }
.dialog-surface button.primary:disabled label { color: @subtle; }
.dialog-surface button.danger { background: #532937; border-color: #ac6778; }
.dialog-surface button.danger:hover { background: #6b3347; }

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
    provider.load_from_data(b"@define-color placeholder_text_color #bbb6b1;")
    entry.get_style_context().add_provider(provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
