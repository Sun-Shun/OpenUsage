import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from usage_dock.model import ProviderSnapshot, UsageWindow
from usage_dock.present import card_windows, summary_value, windows_from_rate_limits
from usage_dock.providers import antigravity as agy
from usage_dock.providers._codex_accounts import CodexAccount, _limits_snapshot


class CodexVisibilityTest(unittest.TestCase):
    def test_compact_keeps_both_base_periods_but_summary_keeps_one(self):
        for ident in ("codex", "codex:work"):
            snap = ProviderSnapshot(ident, "Codex", "C", plan="Plus", windows=[
                UsageWindow("weekly", "wk", 70), UsageWindow("session", "5h", 0),
                UsageWindow("other:session", "Other 5h", 30),
            ])
            self.assertEqual([w.used_percent for w in card_windows(snap, False)], [0, 70])
            self.assertEqual(len(card_windows(snap, True)), 3)
            self.assertEqual(summary_value(snap, False)[0], "30%")

    def test_week_only_primary_does_not_invent_a_five_hour_value(self):
        windows = windows_from_rate_limits({"primary": {"usedPercent": 12, "windowDurationMins": 10080}})
        self.assertEqual(windows[0].key, "weekly")
        snap = ProviderSnapshot("codex", "Codex", "C", plan="Plus", windows=windows)
        for detailed in (False, True):
            rows = card_windows(snap, detailed)
            self.assertEqual([(w.label, w.used_percent) for w in rows], [("5h", None), ("wk", 12)])
            self.assertTrue(rows[0].detail)
        self.assertEqual(len(snap.windows), 1)
        snap.plan = "Free"
        self.assertEqual(card_windows(snap, False), windows)

    def test_merge_only_matching_quota_pools(self):
        for pool in ("codex", "other"):
            snap = _limits_snapshot(CodexAccount(Path("work"), "Work"), {"planType": "plus"}, {
                "rateLimits": {"limitId": pool, "secondary": {"usedPercent": 42}},
                "rateLimitsByLimitId": {"codex": {"primary": {"usedPercent": 11}}},
            })
            self.assertEqual([w.used_percent for w in snap.windows], [11, 42] if pool == "codex" else [11])


class AntigravityVisibilityTest(unittest.TestCase):
    def test_case_sensitive_editor_and_custom_config(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(agy.sys, "platform", "linux"), \
                patch.object(agy.shutil, "which", return_value=None), patch.object(Path, "home", return_value=Path(tmp)):
            for parent in (".config", "custom"):
                folder = Path(tmp, parent, "Antigravity")
                folder.mkdir(parents=True)
                with patch.dict(os.environ, XDG_CONFIG_HOME=str(folder.parent)):
                    self.assertTrue(agy.PROVIDER.detect())
                folder.rmdir()

    def test_proxy_only_usage_detected_without_ide_or_cli(self):
        with patch.object(agy, "_agy_executable", return_value=None), \
                patch.object(agy, "_ide_installed", return_value=False), \
                patch.object(agy, "spend_windows", return_value=[UsageWindow("weekly", "7d", detail="4 tok")]):
            self.assertTrue(agy.PROVIDER.detect())

    def test_windows_local_install(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(agy.sys, "platform", "win32"), \
                patch.dict(os.environ, LOCALAPPDATA=tmp):
            exe = Path(tmp, "Programs/Antigravity/Antigravity.exe")
            exe.parent.mkdir(parents=True)
            exe.touch()
            self.assertTrue(agy._ide_installed(Path(tmp)))

    def test_gui_path_can_find_user_cli(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(Path, "home", return_value=Path(tmp)), \
                patch.dict(os.environ, PATH=""):
            cli = Path(tmp, ".local/bin/agy.exe" if os.name == "nt" else ".local/bin/agy")
            cli.parent.mkdir(parents=True)
            cli.touch()
            cli.chmod(0o755)
            self.assertEqual(Path(agy._agy_executable()), cli)

    def test_raw_and_wrapped_cli_responses(self):
        data = {"buckets": [{"bucket_id": "GEMINI_5H", "remaining_fraction": 0},
                            {"id": "next-weekly", "remainingFraction": 1}]}
        with patch.object(agy.subprocess, "run") as run:
            for obj in (data, {"data": data}, {"command": "usage", "data": {"quotaSummary": data}}):
                run.return_value.stdout = "\ufeff" + json.dumps(obj)
                self.assertEqual([w.used_percent for w in agy._cli_usage("agy")], [100, 0])

    def test_second_executable_when_first_returns_no_quota(self):
        rows = [UsageWindow("gemini-5h", "Gemini 5h", 5)]
        with patch.object(agy, "_cache", None), patch.object(agy, "_agy_executables", return_value=["a", "b"]), \
                patch.object(agy, "_cli_usage", side_effect=[[], rows]):
            self.assertEqual(agy.PROVIDER.read().windows, rows)
