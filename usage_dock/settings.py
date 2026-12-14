"""Persisted dock settings. Invalid values fall back to Orca's current defaults."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path


# Stable settings key, localized name and accent.
PALETTES = {
    "apricot": ("杏橙", "#ffb27a"),
    "jade": ("青玉", "#85dfc2"),
    "sky": ("雾蓝", "#92caff"),
    "iris": ("藤紫", "#c5afff"),
    "rose": ("蔷薇", "#f7a9c6"),
    "white": ("瓷白", "#ffffff"),
}


MINI_SCALE_MIN, MINI_SCALE_MAX = 75, 200
TRANSPARENCY_LEVELS = (0, 15, 30, 45)


def config_dir() -> Path:
    path = Path.home() / ".config" / "usage-dock"
    path.mkdir(parents=True, exist_ok=True)
    return path


def settings_path() -> Path:
    return config_dir() / "settings.json"


@dataclass
class Settings:
    usage_show_used: bool = True
    density: str = "compact"
    expanded: bool = False
    refresh_seconds: int = 15
    autostart: bool = False
    hidden: list[str] | None = None
    x: int | None = None
    y: int | None = None
    user_placed: bool = False
    width: int = 320
    height: int = 460
    order: list[str] | None = None
    user_sized: bool = False
    hide_empty: bool = True
    budgets: dict[str, float] | None = None
    language: str = "zh"
    palette: str = "apricot"
    transparency: int = 15
    mini_scale: int = 100
    mini_columns: int = 0
    ring_size: list[int] | None = None
    strip_size: list[int] | None = None
    summary_keys: dict[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not isinstance(self.summary_keys, dict):
            self.summary_keys = {}
        self.summary_keys = {ident: key for ident, key in self.summary_keys.items()
                             if isinstance(ident, str) and isinstance(key, str) and key}
        for name in ("ring_size", "strip_size"):
            size = getattr(self, name)
            if not (isinstance(size, list) and len(size) == 2
                    and all(type(n) is int and 0 < n <= 32768 for n in size)):
                setattr(self, name, None)
        if type(self.mini_columns) is not int or self.mini_columns < 0:
            self.mini_columns = 0
        if type(self.mini_scale) is not int or not MINI_SCALE_MIN <= self.mini_scale <= MINI_SCALE_MAX:
            self.mini_scale = 100
        if type(self.transparency) is not int or self.transparency not in TRANSPARENCY_LEVELS:
            self.transparency = 15
        if not isinstance(self.palette, str) or self.palette not in PALETTES:
            self.palette = "apricot"
        if self.language not in ("zh", "en"):
            self.language = "zh"
        if not isinstance(self.hide_empty, bool):
            self.hide_empty = True
        if not isinstance(self.budgets, dict):
            self.budgets = {}
        else:
            cleaned: dict[str, float] = {}
            for key, val in self.budgets.items():
                if not isinstance(key, str) or isinstance(val, bool):
                    continue
                try:
                    num = float(val)
                except (TypeError, ValueError):
                    continue
                if num > 0 and num == num:
                    cleaned[key] = num
            self.budgets = cleaned
        if self.density not in {"compact", "detailed"}:
            self.density = "compact"
        if self.hidden is None:
            self.hidden = []
        if self.order is None:
            self.order = []
        elif not isinstance(self.order, list):
            self.order = []
        else:
            self.order = [str(item) for item in self.order if isinstance(item, str)]
        try:
            self.refresh_seconds = int(self.refresh_seconds)
        except (TypeError, ValueError):
            self.refresh_seconds = 15
        self.refresh_seconds = max(5, min(300, self.refresh_seconds))
        try:
            self.width = int(self.width)
        except (TypeError, ValueError):
            self.width = 320
        try:
            self.height = int(self.height)
        except (TypeError, ValueError):
            self.height = 460
        self.width = max(220, min(640, self.width))
        self.height = max(180, min(900, self.height))


def load_settings() -> Settings:
    path = settings_path()
    if not path.exists():
        return Settings()
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return Settings()
    if not isinstance(raw, dict):
        return Settings()
    known = {field for field in Settings.__dataclass_fields__}
    data = {key: value for key, value in raw.items() if key in known}
    if "usage_show_used" in data and not isinstance(data["usage_show_used"], bool):
        data["usage_show_used"] = True
    if "hide_empty" in data and not isinstance(data["hide_empty"], bool):
        data["hide_empty"] = True
    try:
        return Settings(**data)
    except TypeError:
        return Settings()


def save_settings(settings: Settings) -> None:
    path = settings_path()
    path.write_text(
        json.dumps(asdict(settings), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
