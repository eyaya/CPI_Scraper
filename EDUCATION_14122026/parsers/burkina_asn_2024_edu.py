"""Burkina Faso, INSD Annuaire statistique national 2024 (published Dec. 2025),
chapter 2.4 "Education et Formation" -> education rows.

Read through _bf_asn (see there for layouts and rules): pre-primary,
primary, post-primary + secondary gross enrolment ratios by sex; primary and
post-primary GER, secondary GER, primary and post-primary completion rates by
sex and region; primary completion rate and pupil-teacher ratio; promotion /
repetition / dropout rates for CP2, CE2, CM1; school years 2014/15 (pre-primary)
or 2015/16 to 2023/24. Literacy (15+) of the INSD household surveys EBCVM 2003,
EA-QUIBB 2005 / 2007, EICVM 2009, EMC 2014, EHCVM 2018 / 2021, nationally by
sex, by region, and by age (2009, 2014) -- each survey its own round. The
1996* / 1998 literacy columns are before the 2000 floor; Tableau 2.4.04 (2018 /
2021 by age) prints only one 2021 value per row and is not read.
This is the NEWEST edition: it is read in full (no max_period).
Added 2026-12-12 (new schema topics): gross intake ratios to CP1 and to the
first year of post-primary / secondary, by sex and region (2015/16-2023/24);
examination pass rates -- CEP (by sex and region), BEPC, Baccalauréat --
sessions 2016-2024 (category = the exam, population "Candidates sitting the
<exam>"). The pupils-per-class table (2.4.44) prints wrapped multi-line
labels per teaching system and is not read in this edition.
NOT READ: enrolment and teacher counts, establishments, non-formal education.
"""
from __future__ import annotations

import pandas as pd

from indicators.education.parsers import _bf_asn as B

EDITION = "INSD Annuaire statistique 2024"


def parse(local_path: str) -> pd.DataFrame:
    return pd.DataFrame(B.parse_edition(local_path, EDITION, max_period=None, literacy=True))


PARSERS = {"burkina_asn_2024_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Burkina_Faso/burkina_annuaire_statistique_2024.pdf"
CHECKS = {
    ("gross_enrolment_ratio", "primary", B.POP["ger_pri"][2], "total", "Total", "2023"): 78.2,
    ("gross_enrolment_ratio", "primary", B.POP["ger_pri"][2], "female", "Total", "2015"): 86.4,
    ("completion_rate", "primary", B.POP["cr_pri"][2], "total", "Total", "2015"): 58.2,
    ("pupil_teacher_ratio", "primary", B.POP["ptr_pri"][2], "total", "Total", "2020"): 43.2,
    ("literacy_rate", "all", "Population aged 15 and over", "total", "Total", "2021"): 42.0,
    ("literacy_rate", "all", "Population aged 15 and over", "female", "Total", "2003"): 15.2,
    ("gross_intake_ratio_first_grade", "primary", B.POP["gia_pri"][2], "total", "Total", "2023"): 100.5,
    ("exam_pass_rate", "all", "Candidates sitting the CEP", "total", "CEP", "2024"): 82.0,
    ("exam_pass_rate", "all", "Candidates sitting the Baccalauréat", "total", "Baccalauréat", "2016"): 39.9,
}
