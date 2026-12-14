"""Zimbabwe MIMS 2009 report (ZIMSTAT, MICS3-programme round) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Zimbabwe/
zimbabwe_mics_2009_final_report.pdf, UNICEF's MICS copy via Wayback -- the
labelled fallback; provenance in the health descriptor), read in place through
`discover: shared_copy`. Fieldwork 2009 -> period 2009.

Same reading as the health round (zimbabwe_mics_2009): the Appendix A tables
print thousands with a space ("7 242") and flag small-sample Ns with "*"; the
health module's _prep joins/clears those, and each table's rows are rebuilt
with health's _mics_rows.rebuild_vocab against a declared vocabulary (every
printed label must be declared in its group; groups contiguous; Total last).

Tables read (provinces as `region`):
  A3.11  attainment of household members age 6+, both sexes (None, Pre-school,
         Primary, Secondary, Higher, DK/missing); its Sex rows are NOT emitted
         (they restate the totals of A3.12 / A3.13)
  A3.12 / A3.13  the same for females / males
  A9.1   percentage of children 36-59 months attending early childhood education
  A9.3   primary NAR (6-12) by sex (Male | Female | Total blocks)
  A9.6   secondary NAR (13-18) by sex
  A9.9   survival: percent of grade-1 entrants who reach grade 5 / grade 7 (the
         last primary grade); column positions confirmed by the printed
         products of the promotion rates
  A9.10  "net primary school completion rate" (MICS3: children of completion
         age attending the last grade) + transition rate to secondary
  A9.11  GPI of the primary / secondary NAR (GPI columns only; the header labels
         the NAR columns "girls, boys" but the figures are boys', girls' --
         they restate A9.3 / A9.6 and are not emitted)
  A9.12  literacy of women 15-24
A9.1's "6 years" row (first graders) prints "." for the not-applicable ECE cell;
read as "na".

NOT IN THIS ROUND: A9.2 net intake (not a schema topic), A9.4 (primary NAR for
the 2008 school year), A9.5 / A9.7 (reasons for not attending), A9.8
(secondary-age children in primary), A9.1's first-grader preschool column and
the grade-to-grade promotion columns of A9.9.
"""
from __future__ import annotations

from indicators.health.parsers._mics_rows import rebuild_vocab, table_parts
from indicators.health.parsers.mics_report import read_mics_pages
from indicators.health.parsers.zimbabwe_mics_2009 import _prep

from ._survey_edu import TableSpec, _records, _relabel, ecol, to_education

SURVEY = "Zimbabwe MICS 2009"
PERIOD = "2009"
REFERENCE_PERIOD = "2009"

_PROV = ["Manicaland", "Mashonaland Central", "Mashonaland East", "Mashonaland West",
         "Matabeleland North", "Matabeleland South", "Midlands", "Masvingo", "Harare", "Bulawayo"]
_MEDU = ["None", "Primary", "Secondary", "Higher", "Mother not in household", "Missing/DK"]
_WQ = ["Lowest", "Second", "Middle", "Fourth", "Highest"]
_AGE_HH = ["6-9", "10-14", "15-19", "20-24", "25-29", "30-34", "35-39", "40-44", "45-49", "50-54",
           "55-59", "60+", "60-64", "65-69", "70-74", "75-79", "80+", "65+", "70+", "Missing/DK"]


def _vocab(age=None, sex=True, edu="Mother's education", edu_labels=_MEDU, wq="Wealth quintiles",
           age_head="Age"):
    v = {}
    if sex:
        v["Sex"] = ["Male", "Female"]
    v["Province"] = _PROV
    v["Area"] = ["Urban", "Rural"]
    if age:
        v[age_head] = age
    if edu:
        v[edu] = edu_labels
    v[wq] = _WQ
    return v


HEADINGS = {
    "sex": "sex", "province": "region", "area": "residence", "age": "age",
    "age of child": "age", "mother's education": "education", "education": "education",
    "wealth quintiles": "wealth_quintile", "wealth quintile": "wealth_quintile",
}

_HHT = "Household members age 6 and over"
_HHF = "Female household members age 6 and over"
_HHM = "Male household members age 6 and over"
_ATT = ["None", "Pre-school", "Primary", "Secondary", "Higher", "DK/missing"]
_PRI = "Children of primary school age (6-12 years)"
_SEC = "Children of secondary school age (13-18 years)"
_ECE = "Children age 36-59 months"
_S5 = "Children entering grade 1 of primary school (percent who reach grade 5)"
_S7 = "Children entering grade 1 of primary school (percent who reach grade 7, the last primary grade)"
_NPC = ("Children of primary school completion age (MICS3 net primary school completion rate: "
        "attending the last grade of primary school)")
_TR = "Children who were in the last grade of primary school the previous year"


def _att_cols():
    return [ecol(i, "attainment", category=c, base=7) for i, c in enumerate(_ATT)]


def _nar(lvl):
    return [ecol(0, "net_attendance_ratio", lvl, base=1, sex="male"),
            ecol(2, "net_attendance_ratio", lvl, base=3, sex="female"),
            ecol(4, "net_attendance_ratio", lvl, base=5)]


# (spec, vocab, rebuild options)
TABLES = [
    (TableSpec("A3.11", "Educational Attainment (Total)", 8, _att_cols(), population=_HHT, age_group="6+"),
     _vocab(age=_AGE_HH, edu=None), {"skip": {"Male", "Female"}}),
    (TableSpec("A3.12", "Educational Attainment (Female)", 8, _att_cols(), population=_HHF,
               sex="female", age_group="6+"),
     _vocab(age=_AGE_HH, sex=False, edu=None), {}),
    (TableSpec("A3.13", "Educational attainment (Male)", 8, _att_cols(), population=_HHM,
               sex="male", age_group="6+"),
     _vocab(age=_AGE_HH, sex=False, edu=None), {}),
    (TableSpec("A9.1", "Early Childhood Education", 4,
               [ecol(0, "early_learning_participation", "pre_primary", base=1)],
               population=_ECE, age_group="36-59 months"),
     _vocab(age=["36-47 months", "48-59 months", "6 years"], age_head="Age of child"),
     {"fixes": {"6 years . 0 74.8 894": "6 years na 0 74.8 894"}}),
    (TableSpec("A9.3", "Primary School Net Aattendance Ratio, 2009", 6, _nar("primary"),
               population=_PRI, age_group="6-12"),
     _vocab(age=[str(a) for a in range(6, 13)], sex=False), {}),
    (TableSpec("A9.6", "Secondary School Net Attendance Ratio", 6, _nar("secondary"),
               population=_SEC, age_group="13-18"),
     _vocab(age=[str(a) for a in range(13, 19)], sex=False, edu="Mother’s education",
            wq="Wealth Quintile"), {}),
    (TableSpec("A9.9", "Children Reaching Last Year of Primary School", 8,
               [ecol(4, "survival_rate", "primary", population=_S5),
                ecol(7, "survival_rate", "primary", population=_S7)], population="(per column)"),
     _vocab(), {}),
    (TableSpec("A9.10", "Primary School Completion and Transition to Secondary Education", 4,
               [ecol(0, "completion_rate", "primary", base=1, population=_NPC),
                ecol(2, "transition_rate", "secondary", base=3, population=_TR)],
               population="(per column)"),
     _vocab(), {}),
    (TableSpec("A9.11", "Education Gender Parity", 6,
               [ecol(2, "gender_parity_index", "primary",
                     population="Ratio of girls' to boys' NAR, primary school (6-12 years)"),
                ecol(5, "gender_parity_index", "secondary",
                     population="Ratio of girls' to boys' NAR, secondary school (13-18 years)")],
               population="(per column)"),
     _vocab(sex=False), {}),
    (TableSpec("A9.12", "Adult Literacy", 3, [ecol(0, "literacy_rate", base=2)],
               population="Women age 15-24", sex="female", age_group="15-24"),
     _vocab(age=["15-19", "20-24"], sex=False, edu="Education",
            edu_labels=["None", "Primary", "Secondary", "Higher"]), {}),
]
SPECS = [t[0] for t in TABLES]


def parse(local_path: str):
    raw = read_mics_pages(local_path, lang="en")
    recs = []
    for spec, vocab, opts in TABLES:
        part = [_prep(l) for l in table_parts(raw, spec.table)[0]]
        page = rebuild_vocab(part, spec.table, spec.title, spec.ncols, vocab, set(), **opts)
        recs.extend(_records([page], [spec], "mics", HEADINGS, None, None, None))
    recs = _relabel(recs, None)
    return to_education(recs, SURVEY, PERIOD, REFERENCE_PERIOD, "mics")


PARSERS = {"zimbabwe_mics_2009_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Zimbabwe/zimbabwe_mics_2009_final_report.pdf"
CHECKS = {
    ("attainment", "all", _HHT, "total", "None"): 5.5,
    ("attainment", "all", _HHF, "female", "None"): 7.1,
    ("early_learning_participation", "pre_primary", _ECE): 17.7,
    ("net_attendance_ratio", "primary", _PRI): 91.2,
    ("net_attendance_ratio", "primary", _PRI, "male"): 90.4,
    ("net_attendance_ratio", "secondary", _SEC): 44.8,
    ("survival_rate", "primary", _S5): 89.1,
    ("survival_rate", "primary", _S7): 82.4,
    ("completion_rate", "primary", _NPC): 42.6,
    ("transition_rate", "secondary", _TR): 80.7,
    ("literacy_rate", "all", "Women age 15-24", "female"): 91.0,
}
