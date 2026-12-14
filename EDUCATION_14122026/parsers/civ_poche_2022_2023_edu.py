"""Côte d'Ivoire, MENA/DESPS "Statistiques scolaires de poche" edition 2022-2023
-> education rows (read through _ci_poche; see there for the documented
ministry-data exception and the tables read).
"""
from __future__ import annotations

import pandas as pd

from indicators.education.parsers import _ci_poche as C

EDITION = "MENA/DESPS statistiques de poche 2022-2023"


def parse(local_path: str) -> pd.DataFrame:
    return pd.DataFrame(C.parse_edition(local_path, EDITION, **{'sec': False, 'ratio_max': 2021}))


PARSERS = {"civ_poche_2022_2023_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Cote_dIvoire/civ_poche_20222023.pdf"
CHECKS = {
    ("new_entrants_first_grade", "primary", C.POP[("new_entrants_first_grade", "primary")], "total", "Total", "2022"): 852926,
    ("exam_pass_rate", "all", "Candidates sitting the BAC", "total", "BAC", "2022"): 30.78,
    ("pupils_per_classroom", "pre_primary", C.POP[("pupils_per_classroom", "pre_primary")], "total", "Total", "2021"): 32.0,
    ("gross_enrolment_ratio", "primary", C.POP[("gross_enrolment_ratio", "primary")], "total", "Total", "2022"): 104.76,

}
