"""Managed account controls embedded in the dock settings."""

from __future__ import annotations

import threading
from pathlib import Path

from gi.repository import Gdk, GLib, Gtk, Pango

from .i18n import tr
from .model import ProviderSnapshot
from .tool_icon import ToolIcon
from .providers._claude_accounts import (
    ClaudeAccount,
    add_claude_account,
    list_claude_accounts,
    remove_claude_account,
)
from .providers._codex_accounts import (
    AccountError,
    CodexAccount,
    codex_executable,
    discard_pending,
    list_accounts,
    new_account,
    sign_in,
    sign_in_default,
    sign_out,
)
from .theme import style_dialog, style_input


class AccountPanel(Gtk.Box):
    def __init__(self, on_change, show_error) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self._on_change = on_change
        self._show_error = show_error
        self._cancel: threading.Event | None = None
        self._active = True
        self.connect("destroy", self._destroy_panel)
        title = Gtk.Label(label=tr("账号"), xalign=0, hexpand=True)
        title.get_style_context().add_class("section")
        header = Gtk.Box(spacing=8)
        header.pack_start(title, True, True, 0)
        add = Gtk.MenuButton(label=tr("＋ 添加额外账号"))
        add.get_style_context().add_class("seg")
        add.get_style_context().add_class("primary")
        popover = Gtk.Popover.new(add)
        popover.get_style_context().add_class("account-popover")
        popover.set_position(Gtk.PositionType.BOTTOM)
        choices = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, border_width=8)
        for provider, text, description, callback in (
            ("codex", tr("添加额外 Codex 账号"), tr("用独立配置登录另一个 ChatGPT 账号"), self._add),
            ("claude", tr("添加额外 Claude Code 配置"), tr("从另一个配置目录读取用量"), self._add_claude),
        ):
            item = Gtk.Button()
            item.get_accessible().set_name(text)
            content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
            title = Gtk.Label(label=text, xalign=0)
            title.get_style_context().add_class("choice-title")
            subtitle = Gtk.Label(label=description, xalign=0, wrap=True, max_width_chars=24)
            subtitle.get_style_context().add_class("help")
            content.pack_start(title, False, False, 0)
            content.pack_start(subtitle, False, False, 0)
            choice = Gtk.Box(spacing=8)
            choice.pack_start(ToolIcon(provider, size=20), False, False, 0)
            choice.pack_start(content, True, True, 0)
            item.add(choice)
            item.connect("clicked", self._choose_account, popover, callback)
            choices.pack_start(item, False, False, 0)
        popover.add(choices)
        choices.show_all()
        add.set_popover(popover)
        header.pack_end(add, False, False, 0)
        self.pack_start(header, False, False, 0)
        default_row = Gtk.Box(spacing=8)
        default_row.get_style_context().add_class("account-row")
        default_text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, hexpand=True)
        title = Gtk.Label(label=tr("Codex · 本机账号"), xalign=0)
        default_text.pack_start(title, False, False, 0)
        self._status_label = Gtk.Label(label=tr("正在检查登录状态…"), xalign=0, wrap=True)
        self._status_label.get_style_context().add_class("field-label")
        default_text.pack_start(self._status_label, False, False, 0)
        default_row.pack_start(ToolIcon("codex", size=18), False, False, 0)
        default_row.pack_start(default_text, True, True, 0)
        self._default_status: str | None = None
        self._default_button = Gtk.Button(valign=Gtk.Align.CENTER)
        self._default_button.get_style_context().add_class("seg")
        self._default_button.set_no_show_all(True)
        self._default_button.connect("clicked", self._default_action)
        default_row.pack_end(self._default_button, False, False, 0)
        self.pack_start(default_row, False, False, 0)
        self._rows = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self.pack_start(self._rows, False, False, 0)
        self.rebuild()

    def update_default(self, snapshot: ProviderSnapshot | None, *, checking: bool) -> None:
        status = snapshot.auth_status if snapshot else None
        if status is None and not checking:
            status = "not-installed" if snapshot is None else "unavailable"
        plan = snapshot.plan if snapshot else None
        statuses = {
            None: (tr("正在检查登录状态…"), None),
            "signed-out": (tr("尚未登录"), tr("登录本机账号")),
            "signed-in": (tr("已登录 ChatGPT") + (f" · {plan}" if plan else ""), None),
            "other-auth": (tr("已配置 API 密钥或其他登录方式"), None),
            "not-installed": (tr("未找到 Codex CLI"), tr("安装说明")),
            "unavailable": (tr("暂时无法确认登录状态"), tr("重新检查")),
        }
        text, action = statuses.get(status, statuses["unavailable"])
        if snapshot and status == "signed-in" and not snapshot.windows:
            text = tr("已登录 · 暂无可读配额")
        if snapshot and snapshot.auth_hint:
            text += f"\n{snapshot.auth_hint}"
        self._default_status = status
        self._status_label.set_text(text)
        if action:
            self._default_button.set_label(action)
        self._default_button.set_visible(bool(action))

    def _default_action(self, _button) -> None:
        if self._default_status == "signed-out":
            self._login(None)
        elif self._default_status == "not-installed":
            try:
                Gtk.show_uri_on_window(self.get_toplevel(), "https://developers.openai.com/codex/cli/", Gdk.CURRENT_TIME)
            except GLib.Error:
                self._show_error(tr("无法打开浏览器"), tr("请在 OpenAI 开发者文档中查看 Codex CLI 安装说明。"))
        else:
            self._on_change(None)

    def _choose_account(self, button, popover: Gtk.Popover, callback) -> None:
        popover.popdown()
        GLib.idle_add(callback, button)

    def rebuild(self) -> None:
        for child in self._rows.get_children():
            child.destroy()
        for account in (*list_accounts(), *list_claude_accounts()):
            row = Gtk.Box(spacing=6)
            row.get_style_context().add_class("account-row")
            claude = isinstance(account, ClaudeAccount)
            tool = "Claude Code" if claude else "Codex"
            name = Gtk.Label(label=f"{tool} · {account.label}", xalign=0, hexpand=True)
            name.set_ellipsize(Pango.EllipsizeMode.END)
            name.set_tooltip_text(account.label)
            row.pack_start(ToolIcon("claude" if claude else "codex", size=18), False, False, 0)
            row.pack_start(name, True, True, 0)
            controls = ((tr("移除"), self._remove_claude),) if claude else ((tr("重新登录"), self._reconnect), (tr("移除"), self._remove))
            for label, callback in controls:
                control = Gtk.Button(label=label)
                control.get_style_context().add_class("seg")
                control.connect("clicked", callback, account)
                row.pack_start(control, False, False, 0)
            self._rows.pack_start(row, False, False, 0)
        self._rows.show_all()

    def _destroy_panel(self, _panel) -> None:
        self._active = False
        if self._cancel is not None:
            self._cancel.set()

    def _dialog(self, title: str) -> Gtk.Dialog:
        dialog = Gtk.Dialog(title=title, transient_for=self.get_toplevel(), modal=True, destroy_with_parent=True)
        style_dialog(dialog)
        dialog.set_decorated(False)
        dialog.set_resizable(False)
        dialog.set_default_size(360, -1)
        content = dialog.get_content_area()
        content.set_border_width(18)
        content.set_spacing(9)
        heading = Gtk.Label(label=title, xalign=0, wrap=True)
        heading.get_style_context().add_class("dialog-title")
        content.pack_start(heading, False, False, 0)
        actions = dialog.get_action_area()
        actions.get_style_context().add_class("dialog-actions")
        actions.set_margin_end(14)
        actions.set_margin_bottom(12)
        actions.set_spacing(8)
        return dialog

    def _add(self, _button) -> None:
        if not codex_executable():
            self._show_error(tr("无法添加账号"), tr("请先安装 Codex CLI。"))
            return
        label = self._ask_label(tr("添加额外 Codex 账号"), tr("额外账号") + f" {len(list_accounts()) + 1}")
        if label is None:
            return
        try:
            account = new_account(label)
        except (AccountError, OSError) as exc:
            self._show_error(tr("无法添加账号"), str(exc))
            return
        self._login(account, new=True)

    def _ask_label(self, title: str, default: str) -> str | None:
        dialog = self._dialog(title)
        field = Gtk.Label(label=tr("账号昵称"), xalign=0)
        field.get_style_context().add_class("dialog-field")
        dialog.get_content_area().pack_start(field, False, False, 0)
        entry = Gtk.Entry(placeholder_text=tr("账号名称，例如「工作」"), activates_default=True, max_length=32)
        style_input(entry)
        entry.get_accessible().set_name(tr("账号昵称"))
        entry.set_text(default)
        dialog.get_content_area().pack_start(entry, False, False, 0)
        dialog.add_button(tr("取消"), Gtk.ResponseType.CANCEL)
        confirm = dialog.add_button(tr("继续"), Gtk.ResponseType.OK)
        confirm.get_style_context().add_class("primary")
        dialog.set_default_response(Gtk.ResponseType.OK)
        dialog.show_all()
        entry.grab_focus()
        entry.select_region(0, -1)
        response = dialog.run()
        label = entry.get_text()
        dialog.destroy()
        return label if response == Gtk.ResponseType.OK else None

    def _add_claude(self, _button) -> None:
        chooser = Gtk.FileChooserNative.new(
            tr("选择另一个 Claude Code 配置目录（CLAUDE_CONFIG_DIR）"), self.get_toplevel(),
            Gtk.FileChooserAction.SELECT_FOLDER, tr("继续"), tr("取消"),
        )
        response = chooser.run()
        folder = chooser.get_filename()
        chooser.destroy()
        if response != Gtk.ResponseType.ACCEPT or not folder:
            return
        home = Path(folder)
        label = self._ask_label(tr("添加额外 Claude Code 配置"), home.name[:32].lstrip("."))
        if label is None:
            return
        try:
            add_claude_account(label, home)
        except (ValueError, OSError) as exc:
            self._show_error(tr("无法添加 Claude Code 配置"), str(exc))
            return
        self.rebuild()
        self._on_change(None)

    def _remove_claude(self, _button, account: ClaudeAccount) -> None:
        try:
            remove_claude_account(account)
        except OSError as exc:
            self._show_error(tr("无法移除 Claude Code 配置"), str(exc))
            return
        self.rebuild()
        self._on_change(account.id)

    def _reconnect(self, _button, account: CodexAccount) -> None:
        self._login(account)

    def _login(self, account: CodexAccount | None, *, new: bool = False) -> None:
        dialog = self._dialog(tr("登录额外账号") + f" · {account.label}" if account else tr("登录本机 Codex 账号"))
        status = Gtk.Label(label=tr("正在连接 Codex…"), xalign=0, wrap=True)
        status.get_style_context().add_class("help")
        dialog.get_content_area().pack_start(status, True, True, 0)
        visit = Gtk.Button(label=tr("打开 ChatGPT 登录"))
        visit.get_style_context().add_class("primary")
        visit.set_sensitive(False)
        dialog.get_content_area().pack_start(visit, False, False, 0)
        dialog.add_button(tr("关闭"), Gtk.ResponseType.CANCEL)
        cancel = self._cancel = threading.Event()

        def ready(url: str) -> None:
            if cancel.is_set() or not self._active:
                return
            if account:
                status.set_text(tr("请在浏览器中选择要添加的额外 ChatGPT 账号。它将独立显示用量。"))
            else:
                status.set_text(tr("请在浏览器中完成 ChatGPT 授权。授权后会检查本机 Codex 的登录状态。"))
            def open_login(_button) -> None:
                try:
                    Gtk.show_uri_on_window(dialog, url, Gdk.CURRENT_TIME)
                except GLib.Error:
                    status.set_text(tr("无法打开默认浏览器，请检查系统设置后重试。"))

            visit.connect("clicked", open_login)
            visit.set_sensitive(True)

        def finish(error: str | None) -> None:
            if not self._active:
                return
            if error is None:
                self.rebuild()
                self._on_change(None)
                if not cancel.is_set():
                    dialog.response(Gtk.ResponseType.OK)
            elif not cancel.is_set():
                status.set_text(tr(error))
                status.get_style_context().add_class("error")
                visit.set_sensitive(False)

        def work() -> None:
            try:
                on_url = lambda url: GLib.idle_add(ready, url)
                if account:
                    sign_in(account, on_url, cancel)
                else:
                    sign_in_default(on_url, cancel)
            except (AccountError, OSError) as exc:
                if new and account:
                    discard_pending(account)
                detail = str(exc) if isinstance(exc, AccountError) else tr("暂时无法完成登录，请重试。")
                GLib.idle_add(finish, detail)
            else:
                GLib.idle_add(finish, None)

        dialog.show_all()
        threading.Thread(target=work, daemon=True).start()
        dialog.run()
        cancel.set()
        self._cancel = None
        dialog.destroy()

    def _remove(self, button, account: CodexAccount) -> None:
        confirm = Gtk.MessageDialog(
            transient_for=self.get_toplevel(), modal=True, destroy_with_parent=True,
            message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.NONE,
            text=tr("退出并移除「{}」？").format(account.label),
        )
        style_dialog(confirm)
        confirm.add_button(tr("取消"), Gtk.ResponseType.CANCEL)
        confirm.add_button(tr("退出并移除"), Gtk.ResponseType.OK).get_style_context().add_class("danger")
        response = confirm.run()
        confirm.destroy()
        if response != Gtk.ResponseType.OK:
            return
        button.set_sensitive(False)

        def finish(error: str | None) -> None:
            if not self._active:
                return
            if error:
                button.set_sensitive(True)
                self._show_error(tr("无法移除账号"), error)
                return
            self.rebuild()
            self._on_change(account.id)

        def work() -> None:
            try:
                sign_out(account)
            except (AccountError, OSError) as exc:
                GLib.idle_add(finish, str(exc))
            else:
                GLib.idle_add(finish, None)

        threading.Thread(target=work, daemon=True).start()
