"""Small JSON HTTP helper. Callers pass auth headers and must not log them."""

from __future__ import annotations

import json
import os
import ssl
import sys
import urllib.error
import urllib.request
from pathlib import Path


def _https_context() -> ssl.SSLContext | None:
    if sys.platform != "darwin":
        return None
    paths = ssl.get_default_verify_paths()
    if paths.cafile or paths.openssl_cafile_env in os.environ:
        return None
    # Some Homebrew installations have the CA keg but lack OpenSSL's cert.pem link.
    openssl_dir = Path(paths.openssl_cafile).parent
    if openssl_dir.parent.name != "etc":
        return None
    bundle = openssl_dir.parent.parent / "opt" / "ca-certificates" / "share" / "ca-certificates" / "cacert.pem"
    if not bundle.is_file():
        return None
    context = ssl.create_default_context()
    context.load_verify_locations(cafile=str(bundle))
    return context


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
        with urllib.request.urlopen(req, timeout=timeout, context=_https_context()) as resp:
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
