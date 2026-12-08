"""Shared styling for the dock, settings, and account flows."""

from gi.repository import Gtk

CSS = b"""
@define-color surface #131d2a;
@define-color panel #1a2737;
@define-color input #0f1926;
@define-color border #3a4d64;
@define-color text #f2f7ff;
@define-color secondary #c0cee0;
@define-color subtle #a5b8cf;
@define-color accent #77e1c1;
@define-color accent_ink #112a26;

window.usage-window, window.usage-window.background { background: transparent; }
.dock { padding: 10px 10px 7px; }
.dock-header { padding: 2px 1px 2px 3px; }
.dock label, .dialog-surface label, .account-popover label { color: @text; text-shadow: none; }
.dock label.muted, .dock label.sub, .dock label.account-name, .dock label.reset,
.dialog-surface label.help, .account-popover label.help { color: @secondary; }
.dock label.sub, .dock label.account-name, .dock label.reset { font-size: 11px; }
.dock label.green { color: #83e9be; }
.dock label.yellow { color: #ffcb78; }
.dock label.red, .dialog-surface label.error { color: #ff9298; }
.dock label.title { font-weight: 700; font-size: 16px; }
.dock label.tool-name { font-weight: 700; font-size: 14px; }
.dock label.quota-window { font-size: 12px; }
.dock label.quota-number { font-family: Menlo, monospace; font-weight: 700; font-size: 12px; }
.dock label.plan {
  background: #25354a;
  border-radius: 5px;
  color: #e4eeff;
  font-size: 10px;
  padding: 2px 6px;
}

.dock .settings-page, .dock .settings-page viewport { background: transparent; }
.settings-section {
  background: @surface;
  border: 1px solid #28384c;
  border-radius: 11px;
  padding: 10px;
}
.dock label.section { font-size: 13px; font-weight: 700; }
.dock label.field-label { color: @secondary; font-size: 12px; }
.settings-section .segmented {
  background: @input;
  border: 1px solid #31435a;
  border-radius: 8px;
  padding: 2px;
}
.settings-section .settings-row { padding: 2px 0; }
.settings-section .account-row, .settings-section .tool-row {
  border-top: 1px solid #28384c;
  padding: 5px 0 1px;
}
.dock checkbutton { padding: 3px 0; }
.dock checkbutton label { font-size: 12px; color: @secondary; }
.dock checkbutton check {
  min-width: 14px;
  min-height: 14px;
  margin-right: 4px;
  background: @input;
  border: 1px solid #8298b4;
  border-radius: 4px;
  box-shadow: none;
}
.dock checkbutton check:checked { background: @accent; border-color: @accent; color: @accent_ink; }

.dock scrollbar { background: transparent; }
.dock scrollbar trough { background: #1b293a; border-radius: 6px; }
.dock scrollbar slider { background: #647b98; border: 2px solid #1b293a; border-radius: 7px; min-width: 6px; }
.dock scrollbar slider:hover { background: #8ca5c4; }
.dock .drag-grip { padding: 2px 2px; border-radius: 5px; }
.dock .drag-grip:hover { background: #2a3a50; }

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
.dock button:hover, .dialog-surface button:hover, .account-popover button:hover { background: #2a3f56; }
.dock button:focus, .dialog-surface button:focus, .account-popover button:focus {
  border-color: @accent;
  outline-color: @accent;
}
.dock .segmented button.seg { background: transparent; border-color: transparent; padding: 2px 4px; }
.dock .segmented button.seg:hover { background: #243b4e; }
.dock .segmented button.seg.on, .dock button.flat.on { background: #244638; border-color: #4b8473; }
.dock .segmented button.seg.on label, .dock button.flat.on label { color: #d5fff0; font-weight: 700; }
.dock button.pill { min-width: 48px; min-height: 18px; padding: 1px 4px; }
.dock button.pill.on { background: #223b34; border-color: #416c5f; }
.dock button.pill.on label { color: #ceffed; }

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
  border: 1px solid #6b83a0;
  border-radius: 8px;
  box-shadow: none;
  text-shadow: none;
  padding: 7px 10px;
  min-height: 23px;
  caret-color: @text;
}
.dialog-surface entry { font-size: 14px; }
.dock entry.budget-entry { min-height: 18px; padding: 2px 5px; font-size: 12px; }
.dialog-surface entry selection, .dock entry.budget-entry selection { background: #417b70; color: #ffffff; }
.dialog-surface entry:focus, .dock entry.budget-entry:focus { border-color: @accent; }
.dialog-surface .dialog-actions { margin-top: 6px; }
.dialog-surface button { min-height: 26px; padding: 5px 12px; }
.dock button.primary, .dialog-surface button.primary { background: @accent; border-color: @accent; }
.dock button.primary label, .dialog-surface button.primary label { color: @accent_ink; font-weight: 700; }
.dock button.primary:hover, .dialog-surface button.primary:hover { background: #9af0d5; }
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
    provider.load_from_data(b"@define-color placeholder_text_color #a5b8cf;")
    entry.get_style_context().add_provider(provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
