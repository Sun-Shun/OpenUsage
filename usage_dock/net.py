"""Small JSON HTTP helper. Callers pass auth headers and must not log them."""

from __future__ import annotations

import json
import urllib.error
import urllib.request


def request_json(
    url: str,
    *,
    method: str = "GET",
    headers: dict[str, str] | None = None,
    body: dict | None = None,
    timeout: float = 6,
) -> tuple[int, dict | list | None, str]:
    data = None if body is None else json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
            status = resp.status
    except urllib.error.HTTPError as exc:
        raw = exc.read()
        status = exc.code
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        return 0, None, exc.__class__.__name__
    try:
        parsed = json.loads(raw.decode("utf-8", "replace")) if raw else None
    except json.JSONDecodeError:
        return status, None, "响应不是 JSON"
    return status, parsed, ""
