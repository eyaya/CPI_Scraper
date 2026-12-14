"""Parser registry for education sources.

AUTO-DISCOVERED (as health): every module in this package that defines
`PARSERS = {"name": parse}` is registered, so adding a survey round means adding
one module. A module may also define SOURCE_FILE = (path relative to the repo
root) and CHECKS = {(topic, level, population): printed national total};
tests/test_offline.py replays every such module against its retained file.
Modules whose name starts with "_" are shared helpers, not rounds.

The three census seed parsers predate auto-discovery and export a bare
`parse`; they are registered under their historical names below.
"""
import importlib
import pkgutil

from . import ghana_pxweb_education
from . import nbs_tanzania_education
from . import malawi_nso_education

REGISTRY = {
    "ghana_pxweb_education": ghana_pxweb_education.parse,   # GSS StatsBank PHC 2021
    "nbs_tanzania_education": nbs_tanzania_education.parse,  # NBS 2022 PHC Table 8.1
    "malawi_nso_education": malawi_nso_education.parse,     # NSO Malawi 2018 Series C
}
_LEGACY = {"ghana_pxweb_education", "nbs_tanzania_education", "malawi_nso_education"}

MODULES = {}
for _m in pkgutil.iter_modules(__path__):
    if _m.name.startswith("_") or _m.name in _LEGACY:
        continue
    _mod = importlib.import_module(f"{__name__}.{_m.name}")
    if hasattr(_mod, "PARSERS"):
        MODULES[_m.name] = _mod
        for _k, _v in _mod.PARSERS.items():
            if _k in REGISTRY:
                raise RuntimeError(f"education parser name {_k!r} defined twice")
            REGISTRY[_k] = _v
