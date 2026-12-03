"""Parser registry for health sources.

AUTO-DISCOVERED: every module in this package that defines
`PARSERS = {"name": parse}` is registered, so adding a country (or a survey
round) means adding one module -- no shared file to edit. A module may also
define SOURCE_FILE = (country folder, filename) and CHECKS = {(topic,
population): printed national total}; tests/test_offline.py replays every
such module against its retained PDF.
"""
import importlib
import pkgutil

MODULES = {}
REGISTRY = {}
for _m in pkgutil.iter_modules(__path__):
    if _m.name.startswith("_") or _m.name == "dhs_report":
        continue
    _mod = importlib.import_module(f"{__name__}.{_m.name}")
    if hasattr(_mod, "PARSERS"):
        MODULES[_m.name] = _mod
        for _k, _v in _mod.PARSERS.items():
            if _k in REGISTRY:
                raise RuntimeError(f"health parser name {_k!r} defined twice")
            REGISTRY[_k] = _v
