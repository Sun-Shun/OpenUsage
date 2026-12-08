import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from usage_dock import linux


class LinuxLauncherTest(unittest.TestCase):
    def test_launch_and_opt_in_autostart_share_updated_icon(self):
        with tempfile.TemporaryDirectory(prefix="OpenUsage test ") as tmp:
            home = Path(tmp)
            data = home / "user data"
            config = home / "user config"
            with patch.object(Path, "home", return_value=home), patch.dict(os.environ, {
                "XDG_CONFIG_HOME": str(config), "XDG_DATA_HOME": str(data),
            }), patch.object(linux, "APP_ROOT", home / "OpenUsage source"):
                linux.install_launchers()
                desktop = data / "applications/usage-dock.desktop"
                icon = data / "usage-dock/openusage.png"
                self.assertEqual(icon.read_bytes(), linux.APP_ICON.read_bytes())
                self.assertIn(f'"{home}/OpenUsage source/main.py"', desktop.read_text())
                self.assertIn(f"Icon={icon}", desktop.read_text())
                self.assertFalse(linux.autostart_enabled())
                linux.set_autostart(True)
                self.assertTrue(linux.autostart_enabled())
                self.assertEqual(desktop.read_bytes(), (config / "autostart/usage-dock.desktop").read_bytes())
                linux.set_autostart(False)
                self.assertFalse(linux.autostart_enabled())
