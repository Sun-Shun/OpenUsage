import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from usage_dock.i18n import localized_snapshot, set_language
from usage_dock.model import ProviderSnapshot, UsageWindow
from usage_dock.providers._app_data import app_data_dirs
from usage_dock.settings import Settings, load_settings, save_settings


class DesktopTest(unittest.TestCase):
    def test_palette_roundtrip_and_fallback(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "settings.json"
            with patch("usage_dock.settings.settings_path", return_value=path):
                save_settings(Settings(palette="jade"))
                self.assertEqual(load_settings().palette, "jade")
                for invalid in ("unknown", None, []):
                    self.assertEqual(Settings(palette=invalid).palette, "apricot")

    def test_language_persists_and_invalid_languages_fall_back(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "settings.json"
            with patch("usage_dock.settings.settings_path", return_value=path):
                path.write_text('{"width": 400}', encoding="utf-8")
                settings = load_settings()
                self.assertEqual(settings.language, "zh")
                settings.language = "en"
                save_settings(settings)
                self.assertEqual(load_settings().language, "en")
                self.assertEqual(load_settings().width, 400)
                self.assertEqual(Settings(language="unknown").language, "zh")

    def test_language_switch_keeps_profile_names_and_original_values(self):
        self.addCleanup(set_language, "zh")
        snap = ProviderSnapshot("codex:work", "Codex", "C", account="工作",
                                windows=[UsageWindow("total", "总", 72)])
        set_language("en")
        translated = localized_snapshot(snap)
        self.assertEqual(translated.account, "工作")
        self.assertEqual(translated.windows[0].label, "Total")
        self.assertEqual(translated.windows[0].used_percent, 72)
        set_language("zh")
        self.assertEqual(localized_snapshot(snap).windows[0].label, "总")

    def test_windows_editor_profiles_use_roaming_app_data(self):
        with patch("sys.platform", "win32"), patch.dict(os.environ, {"APPDATA": "Roaming"}):
            self.assertEqual(app_data_dirs("Cursor")[0], Path("Roaming/Cursor"))
            self.assertEqual(app_data_dirs("Code", Path("Test"))[0], Path("Test/AppData/Roaming/Code"))
