"""Assets used by the launcher and the GTK window."""

from pathlib import Path

APP_ROOT = Path(__file__).resolve().parent.parent
APP_ICON = APP_ROOT / "assets" / "openusage.png"
APP_MARK = Path(__file__).resolve().parent / "icons" / "openusage-mark.png"
