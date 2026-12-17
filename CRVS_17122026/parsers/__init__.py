"""Parser registry for CRVS sources, AUTO-DISCOVERED as in health/education:
a module defining PARSERS = {"name": parse} is registered. It should also give
SOURCE_FILE (repo-relative path, or {parser: path}) and CHECKS (printed
values, see _common.checks and _common.pick), which tests/test_offline.py replays. Modules starting with "_"
are helpers."""
import importlib
import pkgutil

REGISTRY, MODULES = {}, {}
for _m in pkgutil.iter_modules(__path__):
    if _m.name.startswith("_"):
        continue
    _mod = importlib.import_module(f"{__name__}.{_m.name}")
    if hasattr(_mod, "PARSERS"):
        MODULES[_m.name] = _mod
        for _k, _v in _mod.PARSERS.items():
            if _k in REGISTRY:
                raise RuntimeError(f"crvs parser name {_k!r} defined twice")
            REGISTRY[_k] = _v
