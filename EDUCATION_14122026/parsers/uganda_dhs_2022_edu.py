"""Uganda DHS 2022 (UDHS-7) final report (UBOS) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Uganda/
uganda_dhs_2022_final_report.pdf, UBOS's own file), read in place through
`discover: shared_copy`. Period 2022.

UBOS typeset this report itself (not ICF): the tables are numbered "2. 8" etc.,
totals print as "100", medians as whole years, and several headers wrap AFTER
the "characteristic" line, so those specs end their header on the last header
line instead (`header_end`). Tables, every background characteristic as printed:
  2. 8 / 2. 9   attainment of the household population age 6+ (6 categories + Don't
                know/missing) + median years (the "Average years" column is a mean,
                not emitted)
  2. 10         NAR / GAR by sex + GPIs, primary (6-12) and secondary (13-18)
  3. 2 / 3. 3   attainment of women / men 15-49 (+ men 15-54 extension) + median
                years (the "Mean years" column is not emitted)
  3. 4 / 3. 5   literacy of women / men 15-49 (7 categories incl. Missing)

PDF ERROR, documented not repaired: in Table 3. 5 the men's extension rows
("50-54", "Total 15-54") repeat the ATTAINMENT distribution of Table 3. 3
(11.1 51.6 13.1 15.3 0.1 8.7 ...) under the literacy headings, so neither their
distribution nor their % literate can be trusted; those two literacy rows are
dropped. The 15-49 men's literacy rows are unaffected.

NOT IN THIS ROUND: organised-learning participation (UDHS 2022 prints no such
table), out-of-school, completion and learning outcomes.
"""
from __future__ import annotations

import dataclasses

from indicators.health.parsers.uganda_dhs_2022 import HEADINGS, WRAPPED

from ._dhs8_edu import STD_ATT, attendance, parse_dhs8
from ._survey_edu import TableSpec, ecol

SURVEY = "Uganda DHS 2022"
PERIOD = "2022"
REFERENCE_PERIOD = "2022"

_HHF = "De facto female household population age 6 and over"
_HHM = "De facto male household population age 6 and over"
_PRI = "De facto household population of primary school age (6-12 years)"
_SEC = "De facto household population of secondary school age (13-18 years)"
_LIT = ["Higher than secondary schooling", "Can read a whole sentence",
        "Can read part of a sentence", "Cannot read at all",
        "No card with required language", "Blind/visually impaired", "Missing"]


def _hh(table, sex, pop):
    # 6 cats, Don't know/missing, Total, Number, Median, Average
    cols = [ecol(i, "attainment", category=c, base=8) for i, c in enumerate(STD_ATT)]
    cols += [ecol(6, "attainment", category="Don't know/missing", base=8),
             ecol(9, "median_years_schooling", base=8)]
    title = f"Educational attainment of the {sex} household population"
    return TableSpec(table, title, 11, cols, population=pop, sex=sex, age_group="6+")


def _resp(table, sex, pop, ncats_extra, ext_pop=None):
    # 6 cats [+ Missing], Total, Median, Mean, Number
    cats = STD_ATT + (["Missing"] if ncats_extra else [])
    n = len(cats)
    cols = [ecol(i, "attainment", category=c, base=n + 3) for i, c in enumerate(cats)]
    cols.append(ecol(n + 1, "median_years_schooling", base=n + 3))
    who = "Women" if sex == "female" else "Men"
    return TableSpec(table, f"Educational attainment: {who}", n + 4, cols, population=pop,
                     sex=sex, age_group="15-49",
                     sections={"EXTENDED MEN SAMPLE": ext_pop} if ext_pop else None)


def _lit(table, sex, pop, ext_pop=None):
    # 7 cats, Total, % literate, Number
    cols = [ecol(i, "literacy_status", category=c, base=9) for i, c in enumerate(_LIT)]
    cols.append(ecol(8, "literacy_rate", base=9))
    who = "Women" if sex == "female" else "Men"
    return TableSpec(table, f"Literacy: {who}", 10, cols, population=pop, sex=sex,
                     age_group="15-49", header_end=r"^language\s*$",
                     sections={"EXTENDED MEN SAMPLE": ext_pop} if ext_pop else None)


SPECS = [
    _hh("2. 8", "female", _HHF),
    _hh("2. 9", "male", _HHM),
    *[dataclasses.replace(s, header_end=r"^Index3\b")
      for s in attendance("2. 10", "6-12", "13-18", pri_pop=_PRI, sec_pop=_SEC)],
    _resp("3. 2", "female", "Women age 15-49", True),
    _resp("3. 3", "male", "Men age 15-49", False, ext_pop="Men age 15-54"),
    _lit("3. 4", "female", "Women age 15-49"),
    _lit("3. 5", "male", "Men age 15-49", ext_pop="Men age 15-54"),
]


def parse(local_path: str):
    df = parse_dhs8(local_path, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD,
                    men_tables=("3. 3", "3. 5"), ext_hi="54",
                    headings=HEADINGS, wrapped=WRAPPED,
                    # Table 2. 9 prints a dash for Elgon's and Karamoja's Don't
                    # know/missing cell (the only two dashes in these tables)
                    subs=[(r"^((?:Elgon|Karamoja) (?:[\d.]+ ){6})- ", r"\1na ")])
    bad = (df["table_ref"] == "Table 3. 5") & (df["population"] == "Men age 15-54")
    return df.loc[~bad].reset_index(drop=True)


PARSERS = {"uganda_dhs_2022_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Uganda/uganda_dhs_2022_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 71.2,
    ("gross_attendance_ratio", "primary", _PRI): 106.2,
    ("net_attendance_ratio", "secondary", _SEC): 14.5,
    ("gross_attendance_ratio", "secondary", _SEC): 20.0,
    ("median_years_schooling", "all", _HHF, "female"): 4.0,
    ("attainment", "all", _HHF, "female", "No education"): 19.6,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 9.2,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 3.9,
    ("median_years_schooling", "all", "Men age 15-54", "male"): 7.0,
    ("literacy_rate", "all", "Women age 15-49", "female"): 75.6,
    ("literacy_rate", "all", "Men age 15-49", "male"): 77.6,
}
