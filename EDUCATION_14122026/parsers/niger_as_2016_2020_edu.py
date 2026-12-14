"""Niger, INS Annuaire statistique 2016-2020, education chapter 14 -> education
rows for school years up to 2019-2020 (the 2021-2025 edition starts 2020-2021).

Read through _ne_as: primary indicators (14.09 -- only 2015-2016 and
2019-2020 are printed), secondary enrolment by cycle (14.10, 2014-2015 to
2019-2020; this edition revises 2014-2015, so it wins that year over the
2011-2015 edition), lower-secondary indicators (14.16: GER, NER, completion,
survival) and upper-secondary indicators (14.17: GER, NER, completion; its
survival rate is not read -- 101.5 % in 2017-2018 cannot be a survival rate).
Added 2026-12-12: gross intake rates (primary, lower and upper secondary),
pupils per class / per teacher (pre-school and primary; only 2015-2016 and
2019-2020 printed), BEPC pass rates by sex and region and baccalauréat pass
rates, sessions 2016-2020.
"""
from __future__ import annotations

import pandas as pd

from indicators.education.parsers import _ne_as as N

EDITION = "INS Annuaire statistique 2016-2020"


def parse(local_path: str) -> pd.DataFrame:
    rows, _ = N.parse_edition(local_path, EDITION, max_period=2019,
                              primary=r"Indicateursdel.Enseignementdupremierdegr",
                              secondary_counts=r"seconddegr.*Evolutiondeseffectifs",
                              lower=r"Indicateursdel.Enseignementduseconddegr.*\(1",
                              upper=r"Indicateursdel.Enseignementduseconddegr.*\(2",
    ratios=[(r"Enseignementpré-?scolaire", "pre_primary"), (r"Enseignementdupremierd[ée]gr.\(primaire\)", "primary")],
                              exam_max=2020, bac=True)
    return pd.DataFrame(rows)


PARSERS = {"niger_as_2016_2020_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Niger/niger_annuaire_statistique_2016_2020.pdf"
CHECKS = {
    ("gross_enrolment_ratio", "primary", "School-age population (primary)", "total", "Total", "2015"): 76.2,
    ("gross_intake_ratio_first_grade", "upper_secondary", "Entry-age population (upper secondary (lycée, 17-19))", "total", "Total", "2015"): 9.3,
    ("exam_pass_rate", "all", "Candidates sitting the BEPC", "total", "BEPC", "2016"): 30.2,
    ("gross_enrolment_ratio", "lower_secondary", "School-age population (lower secondary (CEG, 13-16))", "female", "Total", "2017"): 30.1,
    ("enrolment", "lower_secondary", "Pupils enrolled in secondary first cycle (CEG)", "total", "Total", "2014"): 475283,
    ("enrolment", "upper_secondary", "Pupils enrolled in secondary second cycle (lycée)", "total", "Total", "2019"): 137541,
}
