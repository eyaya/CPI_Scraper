"""Mali, INSTAT EMOP 2021 passage 1 report -> education rows (gross and net
enrolment rates of fondamental 1 and 2 by region, milieu and sex), read
through _ml_emop (see there for layouts and withheld cells).
"""
from __future__ import annotations

import pandas as pd

from indicators.education.parsers import _ml_emop as M


def parse(local_path: str) -> pd.DataFrame:
    return pd.DataFrame(M.parse_report(local_path))


PARSERS = {"mali_emop_2021_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Mali/mali_emop_2021_passage1.pdf"
CHECKS = {
    ("gross_enrolment_ratio", "primary", M.POP["primary"], "total", "Total", "2021"): 71.5,
    ("gross_enrolment_ratio", "lower_secondary", M.POP["lower_secondary"], "total", "Total", "2021"): 46.0,
}
