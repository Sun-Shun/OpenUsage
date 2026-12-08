import json
import stat
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from usage_dock.model import ProviderSnapshot, UsageWindow
from usage_dock.present import apply_order
from usage_dock.providers import _codex_accounts as accounts
from usage_dock.providers import _claude_accounts as claude


class CodexAccountsTest(unittest.TestCase):
    def test_default_account_is_verified_before_live_limits_and_masks_address(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(accounts, "codex_executable", return_value="codex"):
            home = Path(tmp)
            self.assertEqual(accounts.read_default_account(home / "absent").auth_status, "signed-out")
            with patch.object(accounts, "_server") as factory:
                server = factory.return_value.__enter__.return_value
                server.call.return_value = {"account": None}
                self.assertEqual(accounts.read_default_account(home).auth_status, "signed-out")
                server.call.assert_called_once_with("account/read", {})
                factory.assert_called_with(home, isolated=False)
                server.call.side_effect = [
                    {"account": {"type": "chatgpt", "email": "person@example.com", "planType": "plus"}},
                    {"rateLimits": {"primary": {"usedPercent": 25, "windowDurationMins": 300}}},
                ]
                snap = accounts.read_default_account(home)
                self.assertEqual((snap.id, snap.auth_status, snap.auth_hint), ("codex", "signed-in", "p***@example.com"))
                self.assertEqual(snap.windows[0].used_percent, 25)

    def test_default_sign_in_declines_to_replace_an_existing_login(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(accounts, "default_codex_home", return_value=Path(tmp)):
            with patch.object(accounts, "_server") as factory:
                server = factory.return_value.__enter__.return_value
                server.call.return_value = {"account": {"type": "chatgpt"}}
                with self.assertRaisesRegex(accounts.AccountError, "已配置账号"):
                    accounts.sign_in_default(lambda *_: self.fail("Existing account should remain active"), threading.Event())
                server.call.assert_called_once_with("account/read", {})
                self.assertFalse((Path(tmp) / "openusage-profile.json").exists())

    def test_default_order_keeps_codex_accounts_together(self):
        sample = [
            ProviderSnapshot("codex", "Codex", "C", windows=[UsageWindow("wk", "wk", 30)]),
            ProviderSnapshot("antigravity", "Antigravity", "A", windows=[UsageWindow("wk", "wk", 65)]),
            ProviderSnapshot("codex:work", "Codex", "C", windows=[UsageWindow("wk", "wk", 90)], account="Work"),
        ]
        self.assertEqual([snap.id for snap in apply_order(sample, None)], ["codex", "codex:work", "antigravity"])
        custom = ["codex:work", "antigravity", "codex"]
        self.assertEqual([snap.id for snap in apply_order(sample, custom)], custom)
        self.assertEqual(
            [snap.id for snap in apply_order(list(reversed(sample)), ["codex", "antigravity"])],
            ["codex", "codex:work", "antigravity"],
        )

    def test_sign_in_stores_only_alias_and_accounts_have_independent_quota(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(accounts, "config_dir", return_value=Path(tmp)):
            work = accounts.new_account("工作")
            personal = accounts.new_account("个人")
            self.assertNotEqual(work.home, personal.home)
            self.assertEqual(stat.S_IMODE(work.home.stat().st_mode), 0o700)
            self.assertEqual(accounts.list_accounts(), [])

            with patch.object(accounts, "_server") as server_factory:
                server = server_factory.return_value.__enter__.return_value
                server.call.return_value = {
                    "authUrl": "https://auth.openai.com/oauth/authorize", "loginId": "login-1",
                }
                server.receive.return_value = {
                    "method": "account/login/completed", "params": {"loginId": "login-1", "success": True},
                }
                for profile in (work, personal):
                    accounts.sign_in(profile, lambda *_: None, threading.Event())
                    self.assertEqual(server_factory.call_args.args[0], profile.home)
                    metadata = profile.home / "openusage-profile.json"
                    self.assertEqual(json.loads(metadata.read_text()), {"label": profile.label})

                providers = {provider.id: provider for provider in accounts.account_providers()}
                self.assertEqual(set(providers), {work.id, personal.id})
                for profile, percentage in ((work, 18), (personal, 67)):
                    server.call.side_effect = [
                        {"account": {"type": "chatgpt", "planType": "plus"}},
                        {"rateLimits": {"primary": {"usedPercent": percentage, "windowDurationMins": 300}}},
                    ]
                    snapshot = providers[profile.id].read()
                    self.assertEqual(server_factory.call_args.args[0], profile.home)
                    self.assertEqual(snapshot.account, profile.label)
                    self.assertEqual([(w.label, w.used_percent) for w in snapshot.windows], [("5h", percentage)])

                server.call.side_effect = None
                accounts.sign_out(work)
                self.assertEqual(server_factory.call_args.args[0], work.home)
                server.call.assert_called_with("account/logout")
                self.assertEqual(accounts.list_accounts(), [personal])

    def test_unrecognized_login_host_leaves_profile_unregistered(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(accounts, "config_dir", return_value=Path(tmp)):
            profile = accounts.new_account("Test")
            with patch.object(accounts, "_server") as factory:
                server = factory.return_value.__enter__.return_value
                server.call.return_value = {"authUrl": "https://auth.openai.com.example.org/start", "loginId": "id"}
                with self.assertRaises(accounts.AccountError):
                    accounts.sign_in(profile, lambda *_: self.fail("Unexpected login URL"), threading.Event())
            accounts.discard_pending(profile)
            self.assertFalse(profile.home.exists())
            self.assertEqual(accounts.list_accounts(), [])


class ClaudeAccountsTest(unittest.TestCase):
    def test_linked_profiles_read_only_their_own_history_and_remove_only_the_link(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(claude, "config_dir", return_value=Path(tmp) / "app"):
            root = Path(tmp)
            profiles = []
            for name, used in (("工作", 21), ("个人", 64)):
                profile = root / name
                sessions = profile / "projects"
                sessions.mkdir(parents=True)
                (sessions / "sample.jsonl").write_text(json.dumps({
                    "rate_limits": {"five_hour": {"used_percentage": used, "resets_at": 1800000000}},
                }) + "\n", encoding="utf-8")
                profiles.append(claude.add_claude_account(name, profile))
            with patch.object(claude, "_claude_status", return_value={"loggedIn": True}) as status:
                snapshots = {provider.id: provider.read() for provider in claude.claude_account_providers()}
            self.assertEqual({call.args[0] for call in status.call_args_list}, {profile.home for profile in profiles})
            self.assertEqual(snapshots[profiles[0].id].windows[0].used_percent, 21)
            self.assertEqual(snapshots[profiles[1].id].windows[0].used_percent, 64)
            self.assertEqual(snapshots[profiles[1].id].account, "个人")
            claude.remove_claude_account(profiles[0])
            self.assertTrue((profiles[0].home / "projects" / "sample.jsonl").is_file())
            self.assertEqual(claude.list_claude_accounts(), [profiles[1]])

    def test_rejects_duplicate_profile_and_default_config(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(claude, "config_dir", return_value=Path(tmp) / "app"):
            default = Path(tmp) / "default"
            extra = Path(tmp) / "extra"
            default.mkdir()
            extra.mkdir()
            with patch.dict(claude.os.environ, {"CLAUDE_CONFIG_DIR": str(default)}):
                with self.assertRaisesRegex(ValueError, "默认配置"):
                    claude.add_claude_account("默认", default)
                claude.add_claude_account("备用", extra)
                with self.assertRaisesRegex(ValueError, "已添加"):
                    claude.add_claude_account("重复", extra)
