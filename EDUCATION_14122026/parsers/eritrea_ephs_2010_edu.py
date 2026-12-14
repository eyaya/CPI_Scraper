"""Eritrea Population and Health Survey 2010 final report (NSO, with Fafo) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Eritrea/
eritrea_ephs_2010_final_report.pdf -- the copy posted by Fafo, the NSO's named
technical partner and co-publisher, a labelled FALLBACK: no Eritrean
government host resolves), read in place through `discover: shared_copy`.
Pages are read in the text's own orientation with the reader the health module
uses (indicators.health.parsers.gambia_dhs_2013._read_pages). Fieldwork January
- July 2010 -> period 2010. DHS-model survey -> survey_type "dhs".

School system as the report defines it: primary age 7-11, middle 12-14,
secondary 15-18 -> levels primary / lower_secondary (middle) / upper_secondary
(secondary), the printed names kept in each population.

Tables (DHS-5 layout, all background characteristics as printed: 6 zobas as
`region`; residence Total urban / Asmara / Other Town / Rural):
  2-6 / 2-7  attainment of the de facto female / male household population age
             6+: 9-category distribution + median years completed + the
             published LITERACY RATE of that population
  2-9        net and gross attendance ratios by sex for PRIMARY, MIDDLE and
             SECONDARY school + the gender parity index (of the GARs: the one
             GPI column reproduces female/male GAR, e.g. 82.7/86.0 = 0.96)
  3-2 / 3-3  attainment of women / men 15-49: distribution + median years
             (the men's table also prints 50-59 and "Total men 15-59" rows,
             kept under population "Men age 15-59")

PRINTED AS-IS, flagged: Tables 2-6 and 2-7 print a median of 0.0 for "Total
urban" while Asmara (6.0 / 6.9) and Other Town (2.8 / 3.7) are higher -- the
printed value is kept. A median printed "-" is not emitted.
NOT IN THIS ROUND: literacy of women/men (not tabulated in this report), reasons
for not attending school (Tables 3-4/3-5, no schema topic).
"""
from __future__ import annotations

from indicators.health.parsers.gambia_dhs_2013 import _read_pages
from indicators.health.parsers import eritrea_ephs_2010 as _h

from . import _survey_edu as _se
from ._survey_edu import TableSpec, ecol

SURVEY = "Eritrea EPHS 2010"
PERIOD = "2010"
REFERENCE_PERIOD = "2010"

HEADINGS = {**_h.HEADINGS, "zoba": "region", "wealth quintile": "wealth_quintile"}
WRAPPED = set(_h.WRAPPED) | {"wealth"}

_ATT_CATS = ["No education", "Some primary", "Completed primary", "Some middle", "Completed middle",
             "Some secondary", "Completed secondary", "More than secondary"]
_PRI = "De facto household population of primary school age (7-11 years)"
_MID = "De facto household population of middle school age (12-14 years)"
_SEC = "De facto household population of secondary school age (15-18 years)"
_GPI = "Ratio of female to male GAR, {lvl} school-age population ({ages} years)"


def _hh_attainment(table, sex, title, pop):
    # 8 categories, Don't know/missing, Total, Number, Median, Literacy rate
    cols = [ecol(i, "attainment", category=c, base=10) for i, c in enumerate(_ATT_CATS)]
    cols += [ecol(8, "attainment", category="Don't know/missing", base=10),
             ecol(11, "median_years_schooling", base=10),
             ecol(12, "literacy_rate", base=10)]
    return TableSpec(table, title, 13, cols, population=pop, sex=sex, age_group="6+")


def _attendance(section, skips, pop, lvl, lvl_name, ages):
    cols = [ecol(0, "net_attendance_ratio", lvl, sex="male"),
            ecol(1, "net_attendance_ratio", lvl, sex="female"),
            ecol(2, "net_attendance_ratio", lvl),
            ecol(3, "gross_attendance_ratio", lvl, sex="male"),
            ecol(4, "gross_attendance_ratio", lvl, sex="female"),
            ecol(5, "gross_attendance_ratio", lvl),
            ecol(6, "gender_parity_index", lvl, population=_GPI.format(lvl=lvl_name, ages=ages))]
    return TableSpec("2-9", "School attendance ratios", 7, cols, sections={section: pop},
                     skip_sections=skips, age_group=ages)


def _resp_attainment(table, sex, who, pop):
    # 8 categories, Missing, Total, Median, Number
    cols = [ecol(i, "attainment", category=c, base=11) for i, c in enumerate(_ATT_CATS)]
    cols += [ecol(8, "attainment", category="Missing", base=11),
             ecol(10, "median_years_schooling", base=11)]
    return TableSpec(table, f"Educational attainment: {who}", 12, cols, population=pop,
                     sex=sex, age_group="15-49",
                     sections={"EXTENDED MEN SAMPLE": "Men age 15-59"} if sex == "male" else None)


SPECS = [
    _hh_attainment("2-6", "female", "Educational attainment of the female household population",
                   "De facto female household population age 6 and over"),
    _hh_attainment("2-7", "male", "Educational attainment of the male household population",
                   "De facto male household population age 6 and over"),
    _attendance("PRIMARY SCHOOL", ("MIDDLE SCHOOL", "SECONDARY SCHOOL"), _PRI, "primary",
                "primary", "7-11"),
    _attendance("MIDDLE SCHOOL", ("PRIMARY SCHOOL", "SECONDARY SCHOOL"), _MID, "lower_secondary",
                "middle", "12-14"),
    _attendance("SECONDARY SCHOOL", ("PRIMARY SCHOOL", "MIDDLE SCHOOL"), _SEC, "upper_secondary",
                "secondary", "15-18"),
    _resp_attainment("3-2", "female", "Women", "Women age 15-49"),
    _resp_attainment("3-3", "male", "Men", "Men age 15-49"),
]

# Typography only: the men's table closes with "Total 15-49" (the Total), then
# "50-59" and a wrapped "Total men / 15-59" for the extended men's sample, read
# as their own population; a median printed "-" is read as not applicable.
SUBS = [
    ("­", ""),                               # soft hyphens ("\xadcharacteristic", "\xadMedian")
    (r"(?<= )-(?= [\d,]+$)", "na"),               # a median printed "-" before the count
    (r"^Total 15-49 ", "Total "),
    (r"^(50-59 (?:[\d.,-]+ ){5})", r"EXTENDED MEN SAMPLE\nAge\n\1"),
    (r"^Total men$", "Age"),
    (r"^15-59 (18\.8 11\.9 .*)$", r"Total \1"),
]


def parse(local_path: str):
    pages = _se._apply_subs(_read_pages(local_path), SUBS)
    recs = _se._relabel(_se._records(pages, SPECS, "dhs", HEADINGS, WRAPPED, None, None), None)
    df = _se.to_education(recs, SURVEY, PERIOD, REFERENCE_PERIOD, "dhs")
    ext = df["population"] == "Men age 15-59"
    df.loc[ext & (df["breakdown"] == "total"), "age_group"] = "15-59"
    return df


PARSERS = {"eritrea_ephs_2010_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Eritrea/eritrea_ephs_2010_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 56.7,
    ("gross_attendance_ratio", "primary", _PRI): 84.4,
    ("gender_parity_index", "primary", _GPI.format(lvl="primary", ages="7-11")): 0.96,
    ("net_attendance_ratio", "lower_secondary", _MID): 40.9,
    ("gross_attendance_ratio", "lower_secondary", _MID): 75.3,
    ("net_attendance_ratio", "upper_secondary", _SEC): 30.7,
    ("gross_attendance_ratio", "upper_secondary", _SEC): 47.4,
    ("literacy_rate", "all", "De facto female household population age 6 and over", "female"): 51.9,
    ("literacy_rate", "all", "De facto male household population age 6 and over", "male"): 63.7,
    ("median_years_schooling", "all", "De facto male household population age 6 and over", "male"): 2.0,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 37.9,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 13.9,
    ("median_years_schooling", "all", "Men age 15-59", "male"): 6.3,
}
