"""Parse provider quota payloads into usage windows."""

from __future__ import annotations

from datetime import datetime

from .model import UsageWindow

_AGY_BUCKETS = (
    ("gemini-5h", "gemini-5h", "Gemini 5h"),
    ("gemini-weekly", "gemini-wk", "Gemini wk"),
    ("gemini-argon-wtu-weekly", "argon-wk", "Argon wk"),
    ("3p-5h", "3p-5h", "Claude/GPT 5h"),
    ("3p-weekly", "3p-wk", "Claude/GPT wk"),
)


def _number(value: object) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number != number:  # NaN
        return None
    return number


def parse_zhipu_quota(payload: dict) -> list[UsageWindow]:
    if payload.get("success") is False:
        return []
    data = payload.get("data") if isinstance(payload.get("data"), dict) else payload
    limits = data.get("limits") if isinstance(data, dict) else None
    if not isinstance(limits, list):
        return []
    windows: list[UsageWindow] = []
    for item in limits:
        if not isinstance(item, dict):
            continue
        kind = str(item.get("type") or "")
        if kind.upper() not in {"TOKENS_LIMIT", "CREDIT_LIMIT"}:
            continue
        unit = item.get("unit")
        if unit == 3:
            key, label = "session", "5h"
        elif unit == 6:
            key, label = "weekly", "wk"
        else:
            continue
        percent = _number(item.get("percentage"))
        if percent is None:
            continue
        reset = _number(item.get("nextResetTime"))
        windows.append(UsageWindow(key=key, label=label, used_percent=percent, resets_at=reset))
    return windows


def _amount_str(cents: float) -> str:
    dollars = cents / 100.0
    if dollars >= 100 and abs(dollars - round(dollars)) < 0.005:
        return f"{int(round(dollars)):,}"
    return f"{dollars:,.2f}"


def parse_cursor_period(payload: dict) -> list[UsageWindow]:
    plan = payload.get("planUsage")
    if not isinstance(plan, dict):
        plan = payload.get("plan_usage") if isinstance(payload.get("plan_usage"), dict) else {}
    reset = _number(payload.get("billingCycleEnd", payload.get("billing_cycle_end")))
    windows: list[UsageWindow] = []
    for key, label, *names in (
        ("api", "API", "apiPercentUsed", "api_percent_used"),
        ("auto", "Auto", "autoPercentUsed", "auto_percent_used"),
        ("total", "总", "totalPercentUsed", "total_percent_used"),
    ):
        percent = next((value for name in names if (value := _number(plan.get(name))) is not None), None)
        if percent is None:
            continue
        windows.append(UsageWindow(key=key, label=label, used_percent=percent, resets_at=reset))

    spend = payload.get("spendLimitUsage")
    if not isinstance(spend, dict):
        spend = payload.get("spend_limit_usage") if isinstance(payload.get("spend_limit_usage"), dict) else {}
    pooled_limit = _number(spend.get("pooledLimit", spend.get("pooled_limit")))
    pooled_used = _number(spend.get("pooledUsed", spend.get("pooled_used")))
    pooled_rem = _number(spend.get("pooledRemaining", spend.get("pooled_remaining")))
    if pooled_used is None and pooled_limit is not None and pooled_rem is not None:
        pooled_used = max(0.0, pooled_limit - pooled_rem)
    if pooled_limit is not None and pooled_limit > 0 and pooled_used is not None:
        pct = max(0.0, min(100.0, (pooled_used / pooled_limit) * 100.0))
        limit_type = str(spend.get("limitType") or spend.get("limit_type") or "").lower()
        label = "团队" if limit_type == "team" else "共享"
        rem_cents = pooled_rem if pooled_rem is not None else max(0.0, pooled_limit - pooled_used)
        detail = f"{_amount_str(pooled_used)} / {_amount_str(pooled_limit)}$"
        windows.append(
            UsageWindow(
                key="team" if limit_type == "team" else "pooled",
                label=label,
                used_percent=pct,
                resets_at=reset,
                detail=detail,
            )
        )
    return windows


def _iso_to_unix(value: object) -> float | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        return datetime.fromisoformat(value.strip().replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def parse_agy_summary(payload: dict) -> list[UsageWindow]:
    """Turn agy /usage buckets into consumption percents. Remaining 0.5 is 50% used."""
    found: dict[str, dict] = {}
    groups = payload.get("groups")
    for group in [payload, *(groups if isinstance(groups, list) else [])]:
        if not isinstance(group, dict) or not isinstance(group.get("buckets"), list):
            continue
        for bucket in group["buckets"]:
            if isinstance(bucket, dict):
                bucket_id = bucket.get("id") or bucket.get("bucketId") or bucket.get("bucket_id")
                if isinstance(bucket_id, str):
                    found[bucket_id.lower().replace("_", "-")] = bucket
    windows: list[UsageWindow] = []
    known = {ident for ident, _, _ in _AGY_BUCKETS}
    extra = [(ident, ident, ident.replace("-weekly", " wk").replace("-5h", " 5h"))
             for ident in found if ident not in known and ident.endswith(("-5h", "-weekly"))]
    for bucket_id, key, label in (*_AGY_BUCKETS, *extra):
        bucket = found.get(bucket_id)
        if not bucket:
            continue
        remaining = _number(bucket.get("remaining_fraction", bucket.get("remainingFraction")))
        if remaining is None:
            continue
        used = max(0.0, min(100.0, (1.0 - remaining) * 100.0))
        windows.append(
            UsageWindow(
                key=key,
                label=label,
                used_percent=used,
                resets_at=(_iso_to_unix(bucket.get("reset_time", bucket.get("resetTime"))) or None),
            )
        )
    return windows
