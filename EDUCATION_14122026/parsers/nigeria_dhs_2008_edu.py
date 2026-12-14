"""Nigeria DHS 2008 final report (NPC, with ICF Macro) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Nigeria/
nigeria_dhs_2008_final_report.pdf -- the DHS Program copy, labelled as the
fallback in the health round), read in place through `discover: shared_copy`.
Fieldwork Jun-Oct 2008 -> period 2008. NPC is the source of record for
Nigeria's DHS rounds (user decision 2026-11-27, see health).

Tables (DHS-5 layout, all background characteristics as printed):
  2.3.1 / 2.3.2  attainment of the de facto female / male household population
                 age 6+: 7-category distribution (incl. "Don't know/missing")
                 + median years completed
  2.4            NAR and GAR by sex + gender parity indices, PRIMARY SCHOOL and
                 SECONDARY SCHOOL sections. The school ages are 6-12 and 13-17
                 as the chapter text states; the table footnote misprints both
                 as "(1-6 years)".
  3.2.1 / 3.2.2  attainment of women / men 15-49: distribution + median years
  3.3.1 / 3.3.2  literacy of women / men 15-49: 7-category distribution (incl.
                 "Missing") + % literate
The men's tables close with "Total 15-49", "50-59", "Total men 15-59": the
first is the Total; the two extension rows are their own population "Men age
15-59" (as in Nigeria DHS 2018).

GEOGRAPHY: residence, the six zones (breakdown `zone`) and wealth quintiles;
this round prints no state rows in its education tables.

NOT IN THIS ROUND: Table 2.5 (grade repetition and drop-out rates by grade) is
printed side by side with running text, its lines interleaved with the prose,
so it is not read. No organised-learning, out-of-school or completion tables.
"""
from __future__ import annotations

from indicators.education.parsers._survey_edu import OMITTED_A, TableSpec, ecol, parse_dhs

SURVEY = "Nigeria DHS 2008"
PERIOD = "2008"
REFERENCE_PERIOD = "2008"

HEADINGS = {"zone": "zone"}

_HH_CATS = ["No education", "Some primary", "Completed primary", "Some secondary",
            "Completed secondary", "More than secondary", "Don't know/missing"]
_ATT_CATS = _HH_CATS[:6]
_LIT_CATS = ["Secondary school or higher", "Can read a whole sentence",
             "Can read part of a sentence", "Cannot read at all",
             "No card with required language", "Blind/visually impaired", "Missing"]

_PRI = "De facto household population of primary school age (6-12 years)"
_SEC = "De facto household population of secondary school age (13-17 years)"
_GPI = "Ratio of female to male {r}, {lvl} school-age population ({ages} years)"
_HH_F = "De facto female household population age 6 and over"
_HH_M = "De facto male household population age 6 and over"
_EXT = "Men age 15-59"


def _hh_attainment(table, sex, title, pop):
    # 7 categories, Total, Number, Median
    cols = [ecol(i, "attainment", category=c, base=8) for i, c in enumerate(_HH_CATS)]
    cols.append(ecol(9, "median_years_schooling", base=8))
    return TableSpec(table, title, 10, cols, population=pop, sex=sex, age_group="6+")


def _attendance(section, skip, pop, lvl, ages):
    cols = []
    for off, topic, r in ((0, "net_attendance_ratio", "NAR"), (4, "gross_attendance_ratio", "GAR")):
        cols += [ecol(off, topic, lvl, sex="male"), ecol(off + 1, topic, lvl, sex="female"),
                 ecol(off + 2, topic, lvl),
                 ecol(off + 3, "gender_parity_index", lvl,
                      population=_GPI.format(r=r, lvl=lvl, ages=ages))]
    return TableSpec("2.4", "School attendance ratios", 8, cols, sections={section: pop},
                     skip_sections=(skip,), age_group=ages)


def _ext(sex):
    return {"EXTENDED MEN SAMPLE": _EXT} if sex == "male" else None


def _resp_attainment(table, sex, who, pop):
    # 6 categories, Total, Median, Number
    cols = [ecol(i, "attainment", category=c, base=8) for i, c in enumerate(_ATT_CATS)]
    cols.append(ecol(7, "median_years_schooling", base=8))
    return TableSpec(table, f"Educational attainment: {who}", 9, cols, population=pop,
                     sex=sex, age_group="15-49", sections=_ext(sex))


def _literacy(table, sex, who, pop):
    # 7 categories, Total, % literate, Number
    cols = [ecol(i, "literacy_status", category=c, base=9) for i, c in enumerate(_LIT_CATS)]
    cols.append(ecol(8, "literacy_rate", base=9))
    return TableSpec(table, f"Literacy: {who}", 10, cols, population=pop, sex=sex,
                     age_group="15-49", sections=_ext(sex))


SPECS = [
    _hh_attainment("2.3.1", "female", "Educational attainment of the female household population", _HH_F),
    _hh_attainment("2.3.2", "male", "Educational attainment of the male household population", _HH_M),
    _attendance("PRIMARY SCHOOL", "SECONDARY SCHOOL", _PRI, "primary", "6-12"),
    _attendance("SECONDARY SCHOOL", "PRIMARY SCHOOL", _SEC, "secondary", "13-17"),
    _resp_attainment("3.2.1", "female", "Women", "Women age 15-49"),
    _resp_attainment("3.2.2", "male", "Men", "Men age 15-49"),
    _literacy("3.3.1", "female", "Women", "Women age 15-49"),
    _literacy("3.3.2", "male", "Men", "Men age 15-49"),
]

SUBS = [
    OMITTED_A,
    # the "a = Omitted ..." key under the respondent tables ends the table
    (r"^(a = Omitted because)", r"Note: \1"),
    (r"^Total 15[–-]49 ", "Total "),
    (r"^(50[–-]59 (?:[\d.,]+ ){5})", r"EXTENDED MEN SAMPLE\nAge\n\1"),
    (r"^Total men 15[–-]59 ", "Total "),
]


def parse(local_path: str):
    df = parse_dhs(local_path, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, subs=SUBS,
                   headings=HEADINGS)
    ext = df["population"] == _EXT
    df.loc[ext & (df["breakdown"] == "total"), "age_group"] = "15-59"
    return df


PARSERS = {"nigeria_dhs_2008_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Nigeria/nigeria_dhs_2008_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 62.1,
    ("gross_attendance_ratio", "primary", _PRI): 84.3,
    ("net_attendance_ratio", "secondary", _SEC): 49.1,
    ("gross_attendance_ratio", "secondary", _SEC): 73.0,
    ("gender_parity_index", "secondary", _GPI.format(r="GAR", lvl="secondary", ages="13-17")): 0.82,
    ("median_years_schooling", "all", _HH_F, "female"): 2.1,
    ("median_years_schooling", "all", _HH_M, "male"): 5.1,
    ("attainment", "all", _HH_F, "female", "No education"): 39.9,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 35.8,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 18.8,
    ("median_years_schooling", "all", _EXT, "male"): 8.2,
    ("literacy_rate", "all", "Women age 15-49", "female"): 53.7,
    ("literacy_rate", "all", "Men age 15-49", "male"): 76.8,
    ("literacy_rate", "all", _EXT, "male"): 74.4,
}
