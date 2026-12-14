"""Eswatini (Swaziland) DHS 2006-07 final report (CSO, with Macro International) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Eswatini/
eswatini_dhs_2006_final_report.pdf, the DHS Program's copy FR202 -- the
labelled fallback, as health: no copy survives on the CSO's own domain), read
in place through `discover: shared_copy`. Fieldwork July 2006 - February 2007
-> period 2006, reference_period "2006/07". The four regions are breakdown
`region`.

Tables (DHS-5 layout, every background characteristic as printed):
  2.3.1 / 2.3.2  attainment of the de facto household population age 6+ (female /
                 male): distribution over 7 categories (the top one printed
                 "Tertiary") + median years completed
  2.4            NAR / GAR by sex + GPIs, PRIMARY (6-12) and SECONDARY (13-17)
  3.2.1 / 3.2.2  attainment of women / men 15-49 in the NATIONAL categories (No
                 education, Lower primary, Higher primary, Secondary, High school,
                 Tertiary -- highest level attended) + median years
  3.3.1 / 3.3.2  literacy of women / men 15-49: distribution + % literate
  3.3.3          literacy of girls / boys age 12-14 (GIRLS / BOYS sections)
  3.3.4          literacy of women / men age 50+ (WOMEN / MEN sections)
  17.3           % of de jure children 10-14 attending school, by survivorship of
                 parents (both dead / both alive and living with a parent) and by
                 OVC status (OVC / non-OVC); the two ratio columns are not schema
                 topics and are not emitted

Typography in SUBS: national rows printed "Total 15-49" / "Total 12-14" /
"Total 50+" are the Total; the age-banded section banners are renamed. No
figure is changed.

NOT IN THIS ROUND: out-of-school, completion and learning outcomes (not
tabulated in DHS-5).
"""
from __future__ import annotations

from ._survey_edu import TableSpec, ecol, parse_dhs

SURVEY = "Eswatini DHS 2006"
PERIOD = "2006"
REFERENCE_PERIOD = "2006/07"

_HH_CATS = ["No education", "Some primary", "Completed primary", "Some secondary",
            "Completed secondary", "Tertiary"]
_RESP_CATS = ["No education", "Lower primary", "Higher primary", "Secondary", "High school",
              "Tertiary"]
_PRI = "De facto household population of primary school age (6-12 years)"
_SEC = "De facto household population of secondary school age (13-17 years)"
_GPI = "Ratio of female to male {r}, {lvl} school-age population ({ages} years)"


def _hh_attainment(table, sex, title, pop):
    cols = [ecol(i, "attainment", category=c, base=8) for i, c in enumerate(_HH_CATS)]
    cols += [ecol(6, "attainment", category="Don't know/missing", base=8),
             ecol(9, "median_years_schooling", base=8)]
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


def _resp_attainment(table, sex, who, pop):
    cols = [ecol(i, "attainment", category=c, base=8) for i, c in enumerate(_RESP_CATS)]
    cols.append(ecol(7, "median_years_schooling", base=8))
    return TableSpec(table, f"Educational attainment by background characteristics: {who} 15-49",
                     9, cols, population=pop, sex=sex, age_group="15-49")


def _literacy(table, title, cats, sex, pop, age, sections=None, skip=()):
    n = len(cats)
    cols = [ecol(i, "literacy_status", category=c, base=n + 2) for i, c in enumerate(cats)]
    cols.append(ecol(n + 1, "literacy_rate", base=n + 2))
    return TableSpec(table, title, n + 3, cols, population=pop, sex=sex, age_group=age,
                     sections=sections, skip_sections=skip)


_W15 = ["Secondary school or higher", "Can read a whole sentence", "Can read part of a sentence",
        "Cannot read at all", "Blind/visually impaired", "Missing"]
_M15 = ["Secondary school or higher", "Can read a whole sentence", "Can read part of a sentence",
        "Cannot read at all", "No card with required language", "Blind/visually impaired", "Missing"]
_Y12 = ["Secondary school or higher", "Can read a whole sentence", "Can read part of a sentence",
        "Cannot read at all", "No card with required language", "Missing"]
_A50 = _M15

_ORPH = "De jure children age 10-14 whose parents are both dead"
_NONORPH = ("De jure children age 10-14 with both parents alive and living with at "
            "least one parent")
_OVC = "De jure children age 10-14 who are orphaned or vulnerable (OVC)"
_NONOVC = "De jure children age 10-14 who are neither orphaned nor vulnerable (non-OVC)"

SPECS = [
    _hh_attainment("2.3.1", "female", "Educational attainment of the female household population",
                   "De facto female household population age 6 and over"),
    _hh_attainment("2.3.2", "male", "Educational attainment of the male household population",
                   "De facto male household population age 6 and over"),
    _attendance("PRIMARY SCHOOL", "SECONDARY SCHOOL", _PRI, "primary", "6-12"),
    _attendance("SECONDARY SCHOOL", "PRIMARY SCHOOL", _SEC, "secondary", "13-17"),
    _resp_attainment("3.2.1", "female", "Women", "Women age 15-49"),
    _resp_attainment("3.2.2", "male", "Men", "Men age 15-49"),
    _literacy("3.3.1", "Literacy: Women 15-49", _W15, "female", "Women age 15-49", "15-49"),
    _literacy("3.3.2", "Literacy: Men 15-49", _M15, "male", "Men age 15-49", "15-49"),
    _literacy("3.3.3", "Literacy: Youth age 12-14", _Y12, "female", "Girls age 12-14", "12-14",
              sections={"GIRLS": "Girls age 12-14"}, skip=("BOYS",)),
    _literacy("3.3.3", "Literacy: Youth age 12-14", _Y12, "male", "Boys age 12-14", "12-14",
              sections={"BOYS": "Boys age 12-14"}, skip=("GIRLS",)),
    _literacy("3.3.4", "Literacy: Older adults age 50+", _A50, "female", "Women age 50 and over",
              "50+", sections={"OLDER WOMEN": "Women age 50 and over"}, skip=("OLDER MEN",)),
    _literacy("3.3.4", "Literacy: Older adults age 50+", _A50, "male", "Men age 50 and over",
              "50+", sections={"OLDER MEN": "Men age 50 and over"}, skip=("OLDER WOMEN",)),
    # Both dead %, N, Both alive %, N, Ratio, OVC %, N, Non-OVC %, N, Ratio
    TableSpec("17.3", "School attendance by survivorship of parents and by OVC status", 10,
              [ecol(0, "current_attendance", category="Attending school", base=1, population=_ORPH),
               ecol(2, "current_attendance", category="Attending school", base=3,
                    population=_NONORPH),
               ecol(5, "current_attendance", category="Attending school", base=6, population=_OVC),
               ecol(7, "current_attendance", category="Attending school", base=8,
                    population=_NONOVC)],
              population=_ORPH, age_group="10-14"),
]

# Section banners carry an age band ("GIRLS AGE 12-14", "WOMEN AGE 50+"), which
# the engine's all-capitals section rule does not accept; renamed to plain
# banners (the band is in each section's population and age_group).
SUBS = [(r"^Total (?:15[–-]49|12[–-]14|50\+) ", "Total "),
        (r"^GIRLS AGE 12-14$", "GIRLS"), (r"^BOYS AGE 12-14$", "BOYS"),
        (r"^WOMEN AGE 50\+$", "OLDER WOMEN"), (r"^MEN AGE 50\+$", "OLDER MEN")]


def parse(local_path: str):
    return parse_dhs(local_path, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, subs=SUBS)


PARSERS = {"eswatini_dhs_2006_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Eswatini/eswatini_dhs_2006_final_report.pdf"
CHECKS = {
    ("median_years_schooling", "all", "De facto female household population age 6 and over", "female"): 5.3,
    ("net_attendance_ratio", "primary", _PRI): 84.2,
    ("gross_attendance_ratio", "primary", _PRI): 119.5,
    ("net_attendance_ratio", "secondary", _SEC): 35.6,
    ("gross_attendance_ratio", "secondary", _SEC): 59.0,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 8.1,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 7.6,
    ("median_years_schooling", "all", "Women age 15-49", "female"): 8.0,
    ("median_years_schooling", "all", "Men age 15-49", "male"): 7.9,
    ("literacy_rate", "all", "Women age 15-49", "female"): 91.3,
    ("literacy_rate", "all", "Men age 15-49", "male"): 89.6,
    ("literacy_rate", "all", "Girls age 12-14", "female"): 96.7,
    ("literacy_rate", "all", "Boys age 12-14", "male"): 87.6,
    ("literacy_rate", "all", "Women age 50 and over", "female"): 51.1,
    ("literacy_rate", "all", "Men age 50 and over", "male"): 61.0,
    ("current_attendance", "all", _ORPH, "total", "Attending school"): 90.0,
    ("current_attendance", "all", _NONORPH, "total", "Attending school"): 92.7,
    ("current_attendance", "all", _OVC, "total", "Attending school"): 92.2,
    ("current_attendance", "all", _NONOVC, "total", "Attending school"): 91.6,
}
