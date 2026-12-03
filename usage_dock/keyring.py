"""Read this user's existing keyring items. Values stay in memory."""

from __future__ import annotations

import json


def read_secret_json(service: str, username: str | None = None) -> dict | None:
    try:
        import secretstorage
    except ImportError:
        return None
    try:
        bus = secretstorage.dbus_init()
        collection = secretstorage.get_default_collection(bus)
        if collection.is_locked():
            return None
        for item in collection.get_all_items():
            attrs = item.get_attributes()
            if attrs.get("service") != service:
                continue
            if username is not None and attrs.get("username") != username and attrs.get("account") != username:
                continue
            raw = item.get_secret().decode("utf-8", "replace")
            data = json.loads(raw)
            return data if isinstance(data, dict) else None
    except Exception:
        return None
    return None
