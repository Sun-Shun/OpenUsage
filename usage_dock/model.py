"""Shared usage snapshot types.

Meters follow Orca's usage settings:

- ``usage_show_used`` chooses the number (used or remaining).
- Bar fill follows that same choice.
- Color always follows consumption: green below 80, yellow from 80, red from 90.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class UsageWindow:
    key: str
    label: str
    used_percent: float | None = None
    resets_at: float | None = None
    detail: str | None = None


@dataclass
class ProviderSnapshot:
    id: str
    name: str
    mark: str
    plan: str | None = None
    windows: list[UsageWindow] = field(default_factory=list)
    source: str = ""
    note: str | None = None
    error: str | None = None
    account: str | None = None
    auth_status: str | None = None
    auth_hint: str | None = None

    def tightest(self) -> UsageWindow | None:
        ranked = [w for w in self.windows if w.used_percent is not None]
        if not ranked:
            return self.windows[0] if self.windows else None
        return max(ranked, key=lambda w: w.used_percent or 0)

    def worst_percent(self) -> float:
        vals = [w.used_percent for w in self.windows if w.used_percent is not None]
        return max(vals) if vals else -1.0
