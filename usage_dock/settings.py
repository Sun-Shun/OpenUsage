"""Persisted dock settings. Invalid values fall back to Orca's current defaults."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path


# Stable settings key, localized name and accent.
PALETTES = {
    "apricot": ("杏橙", "#edaa7b"),
    "jade": ("青玉", "#83d7bd"),
    "sky": ("雾蓝", "#90bef4"),
    "iris": ("藤紫", "#bca7ee"),
    "rose": ("蔷薇", "#eca5bf"),
}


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

    def __post_init__(self) -> None:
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
