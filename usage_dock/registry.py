"""Load built-in and user-dropped provider modules."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
import importlib
import importlib.util
import logging
import pkgutil
import sys
from typing import Callable

from .model import ProviderSnapshot
from .providers._claude_accounts import claude_account_providers
from .providers._codex_accounts import account_providers
from .providers.base import UsageProvider
from .settings import config_dir


def _load_user_module(path, module_name: str):
    spec = importlib.util.spec_from_file_location(module_name, path)
    if spec is None or spec.loader is None:
        return None
    module = importlib.util.module_from_spec(spec)
    previous = sys.modules.get(module_name)
    sys.modules[module_name] = module
    try:
        spec.loader.exec_module(module)
    except Exception as exc:
        if previous is None:
            sys.modules.pop(module_name, None)
        else:
            sys.modules[module_name] = previous
        logging.getLogger(__name__).warning("无法加载用量模块 %s（%s）", path.name, type(exc).__name__)
        return None
    return module


def _builtin_providers() -> list[UsageProvider]:
    import usage_dock.providers as package

    found: list[UsageProvider] = []
    for info in pkgutil.iter_modules(package.__path__):
        if info.name.startswith("_") or info.name == "base":
            continue
        module = importlib.import_module(f"usage_dock.providers.{info.name}")
        provider = getattr(module, "PROVIDER", None)
        if isinstance(provider, UsageProvider):
            found.append(provider)
    return found


def _user_providers() -> list[UsageProvider]:
    directory = config_dir() / "providers"
    if not directory.exists():
        return []
    found: list[UsageProvider] = []
    for path in sorted(directory.glob("*.py")):
        if path.name.startswith("_"):
            continue
        module = _load_user_module(path, f"usage_dock_user_{path.stem}")
        if module is None:
            continue
        provider = getattr(module, "PROVIDER", None)
        if isinstance(provider, UsageProvider):
            found.append(provider)
    return found


def iter_providers() -> list[UsageProvider]:
    return _builtin_providers() + account_providers() + claude_account_providers() + _user_providers()


def read_provider(provider: UsageProvider) -> list[ProviderSnapshot]:
    try:
        if hasattr(provider, "collect"):
            return list(provider.collect())
        if provider.detect():
            return [provider.read()]
        return []
    except Exception as exc:  # a bad plugin should not take down the dock
        return [
            ProviderSnapshot(
                id=getattr(provider, "id", provider.__class__.__name__),
                name=getattr(provider, "name", "Provider"),
                mark=getattr(provider, "mark", "!"),
                error=exc.__class__.__name__,
                source="模块读取失败",
            )
        ]


def collect_snapshots(
    hidden: set[str] | None = None,
    on_batch: Callable[[list[ProviderSnapshot]], None] | None = None,
) -> list[ProviderSnapshot]:
    hidden = hidden or set()
    providers = iter_providers()
    if not providers:
        return []
    results: list[list[ProviderSnapshot]] = [[] for _ in providers]
    workers = min(8, len(providers))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        future_map = {pool.submit(read_provider, provider): idx for idx, provider in enumerate(providers)}
        for future in as_completed(future_map):
            idx = future_map[future]
            batch = [snap for snap in future.result() if snap.id not in hidden]
            results[idx] = batch
            if on_batch is not None and batch:
                on_batch(batch)
    snaps: list[ProviderSnapshot] = []
    for batch in results:
        snaps.extend(batch)
    return snaps
