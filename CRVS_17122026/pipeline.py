"""CRVS pipeline entry point.

    python -m indicators.crvs.pipeline mauritius
    python -m indicators.crvs.pipeline --all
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
    columns=schema.CRVS_COLUMNS,
    sort_cols=["survey", "topic", "breakdown", "characteristic", "sex", "age_group", "period"],
    validate=lambda df, d: schema.validate_crvs(df, d),
    merge_keys=schema.KEY_COLS,      # registers and survey rounds accumulate side by side
    standardise=standardise,
)

if __name__ == "__main__":
    raise SystemExit(run_cli(CONFIG))
