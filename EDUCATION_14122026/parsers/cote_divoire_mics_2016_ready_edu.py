"""Côte d'Ivoire MICS 2016 report -> school readiness (MICS "Préparation à l'école",
Tableau ED.2), read through _mics_ready from the copy the health indicator retains.
Same survey label as the round's other education rows (cote_divoire_mics_2016_edu); added
2026-12-12 as its own module so the existing round module is untouched.
"""
from __future__ import annotations

import pandas as pd

from indicators.education.parsers import _mics_ready as R

SURVEY, PERIOD = "Côte d'Ivoire MICS 2016", "2016"


def parse(local_path: str) -> pd.DataFrame:
    return pd.DataFrame(R.parse_report(local_path, SURVEY, PERIOD, "Tableau ED.2"))


PARSERS = {"cote_divoire_mics_2016_ready_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Cote_dIvoire/cote_divoire_mics_2016_final_report.pdf"
CHECKS = {
    ("school_readiness", "primary", R.POP): 16.4,
}
