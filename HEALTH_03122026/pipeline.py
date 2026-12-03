"""Health pipeline entry point.

    python -m indicators.health.pipeline ghana
    python -m indicators.health.pipeline --all
"""
from __future__ import annotations
import os

from core.run import Pipeline, run_cli
from . import parsers
from . import schema
from .standardise import standardise

HERE = os.path.dirname(os.path.abspath(__file__))

CONFIG = Pipeline(
    sources_dir=os.path.join(HERE, "sources"),
    source_data_dir=os.path.join(HERE, "source_data"),
    out_dir=os.path.join(HERE, "out"),
    registry=parsers.REGISTRY,
    columns=schema.HEALTH_COLUMNS,
    sort_cols=["topic", "population", "breakdown", "characteristic", "period"],
    validate=schema.validate_health,
    # One observation = survey x topic x population x group. The SURVEY is in
    # the key, so each DHS/MICS round (and each vintage descriptor, e.g. a
    # future ghana_dhs_2014.yaml) accumulates beside the others.
    merge_keys=schema.KEY_COLS,
    # breakdown_code, sex/age codes, series_id/name, is_preferred: appended
    # after merge-on-write, derived only from the published columns.
    standardise=standardise,
)

if __name__ == "__main__":
    raise SystemExit(run_cli(CONFIG))
