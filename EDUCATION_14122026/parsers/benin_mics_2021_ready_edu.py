"""Benin MICS 2021 report -> school readiness (MICS "Préparation à l'école",
Tableau LN.2.1), read through _mics_ready from the copy the health indicator retains.
Same survey label as the round's other education rows (benin_mics_2021_edu); added
2026-12-12 as its own module so the existing round module is untouched.
"""
from __future__ import annotations

import pandas as pd

from indicators.education.parsers import _mics_ready as R

SURVEY, PERIOD = 'Benin MICS 2021', "2021"


def parse(local_path: str) -> pd.DataFrame:
    return pd.DataFrame(R.parse_report(local_path, SURVEY, PERIOD, "Tableau LN.2.1"))


PARSERS = {"benin_mics_2021_ready_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Benin/benin_mics_2021_final_report.pdf"
CHECKS = {
    ("school_readiness", "primary", R.POP): 17.4,
}
