"""Education pipeline entry point.

    python -m indicators.education.pipeline ghana
    python -m indicators.education.pipeline --all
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
    columns=schema.EDUCATION_COLUMNS,
    sort_cols=["survey", "topic", "level", "breakdown", "characteristic", "period"],
    # validate_education backfills the 2026-12-10 columns for the legacy census
    # parsers (category, breakdown, survey metadata from the descriptor).
    validate=lambda df, d: schema.validate_education(df, d),
    # One observation = survey x topic x level x category x population x group.
    # The SURVEY is in the key, so census, DHS/MICS rounds and admin series
    # accumulate beside each other (merge-on-write since 2026-12-10).
    merge_keys=schema.KEY_COLS,
    standardise=standardise,
)

if __name__ == "__main__":
    raise SystemExit(run_cli(CONFIG))
