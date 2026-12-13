import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from usage_dock.i18n import localized_snapshot, set_language
from usage_dock.model import ProviderSnapshot, UsageWindow
from usage_dock.providers._app_data import app_data_dirs, desktop_cli
from usage_dock.settings import Settings, load_settings, save_settings


class DesktopTest(unittest.TestCase):
    def test_mini_scale_is_independent_of_normal_window_size(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "settings.json"
            with patch("usage_dock.settings.settings_path", return_value=path):
                for scale in (75, 100, 150, 200):
                    save_settings(Settings(mini_scale=scale, width=360, height=580))
                    saved = load_settings()
                    self.assertEqual((saved.mini_scale, saved.width, saved.height), (scale, 360, 580))
                for invalid in (False, "100", None, 74, 201):
                    self.assertEqual(Settings(mini_scale=invalid).mini_scale, 100)

    def test_transparency_and_white_theme_persist(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "settings.json"
            with patch("usage_dock.settings.settings_path", return_value=path):
                for level in (0, 15, 30, 45):
                    save_settings(Settings(palette="white", transparency=level))
                    saved = load_settings()
                    self.assertEqual((saved.palette, saved.transparency), ("white", level))
                for invalid in (False, "30", None, -1, 100, []):
                    self.assertEqual(Settings(transparency=invalid).transparency, 15)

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

    def test_linux_editor_profiles_prefer_absolute_xdg_directory(self):
        with tempfile.TemporaryDirectory() as tmp, patch("sys.platform", "linux"), patch.dict(os.environ, XDG_CONFIG_HOME=tmp):
            self.assertEqual(app_data_dirs("Code"), (Path(tmp) / "Code", Path.home() / ".config/Code"))
            os.environ["XDG_CONFIG_HOME"] = "relative"
            self.assertEqual(app_data_dirs("Code"), (Path.home() / ".config/Code",))

    def test_windows_gui_cli_finds_winget_and_npm(self):
        for name, target in (("codex", "Local/Microsoft/WinGet/Links/codex.exe"), ("claude", "Roaming/npm/claude.cmd")):
            with patch("sys.platform", "win32"), patch.dict(os.environ, APPDATA="Roaming", LOCALAPPDATA="Local"), \
                    patch("shutil.which", side_effect=lambda path: path if Path(path) == Path(target) else None):
                self.assertEqual(desktop_cli(name), str(Path(target)))

    def test_windows_editor_profiles_use_roaming_app_data(self):
        with patch("sys.platform", "win32"), patch.dict(os.environ, {"APPDATA": "Roaming"}):
            self.assertEqual(app_data_dirs("Cursor")[0], Path("Roaming/Cursor"))
            self.assertEqual(app_data_dirs("Code", Path("Test"))[0], Path("Test/AppData/Roaming/Code"))
