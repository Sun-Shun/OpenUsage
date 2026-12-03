"""Shared freshness gate so the dock interval is how often numbers are read."""

from __future__ import annotations

_ttl = 15
_generation = 0


def set_ttl(seconds: int) -> None:
    global _ttl
    _ttl = max(5, min(300, int(seconds)))


def ttl() -> int:
    return _ttl


def invalidate() -> None:
    global _generation
    _generation += 1


def generation() -> int:
    return _generation
