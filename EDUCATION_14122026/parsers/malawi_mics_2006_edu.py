"""Malawi MICS 2006 final report (NSO, MICS3) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Malawi/
malawi_mics_2006_final_report.pdf, NSO's own file via Wayback; provenance in
the health descriptor), read in place through `discover: shared_copy`.
Fieldwork Jul - Nov 2006 -> period 2006. Pages are read with the health
module's normaliser (malawi_mics_2006._pages: "Table 10.2a" + next-line title
joined), and its END_PATTERNS / HEADINGS ("Malawi" -> residence, "District").

Each topic is printed as a pair: "a" by geography (national Total, urban/rural,
3 regions, 26 districts) and "b" by other characteristics (sex, age, mother's
education, wealth; no Total row). Chapter 10 tables read:
  10.2a/b  primary NAR / GAR by sex (6-13) + GPI (of the GAR, footnote *)
  10.3a/b  secondary NAR / GAR by sex (14-17) + GPI (of the GAR)
  10.5a/b  survival: percent of grade-1 entrants who reach grade 5 / grade 8
  10.6a/b  "net primary school completion rate" (MICS3: children of primary
           completion age attending the last grade; filed as completion_rate
           with that definition in the population) + transition rate to
           secondary education
  10.7a/b  GPI of the primary / secondary NAR (GPI columns only; the girls' /
           boys' NARs restate 10.2 / 10.3)
  10.8a/b  literacy of women / men / both sexes age 15-24
10.2b prints an age row "6-11" (the international primary age range) inside the
6-13 table: kept as an age row.

WITHHELD: in Table 10.3b the Age and Mother's education rows print GARs BELOW
their own NARs (e.g. mother with secondary+: NAR 58.6, GAR 38.1), which is
impossible by definition; the NARs agree with Table 10.7b, so the NARs are kept
and those rows' GAR and GPI are not emitted. The wealth rows are consistent
and emitted in full.

NOT IN THIS ROUND: 10.4 (secondary-age children attending primary: not a
schema topic), the grade-to-grade promotion columns of 10.5, 12.20 (attendance
of orphans: not a schema breakdown).
"""
from __future__ import annotations

from indicators.health.parsers.malawi_mics_2006 import END_PATTERNS, HEADINGS, WRAPPED, _pages

from ._survey_edu import TableSpec, _records, _relabel, ecol, to_education

SURVEY = "Malawi MICS 2006"
PERIOD = "2006"
REFERENCE_PERIOD = "2006"

_PRI = "Children of primary school age (6-13 years)"
_SEC = "Children of secondary school age (14-17 years)"
_S5 = "Children entering grade 1 of primary school (percent who reach grade 5)"
_S8 = "Children entering grade 1 of primary school (percent who reach grade 8)"
_NPC = ("Children of primary school completion age (MICS3 net primary school completion rate: "
        "attending the last grade of primary school)")
_TR = "Children who were in the last grade of primary school the previous year"


def _pair(tid, title, ncols, cols, **kw):
    return [TableSpec(f"{tid}a", title, ncols, cols, **kw),
            TableSpec(f"{tid}b", title, ncols, cols, **kw)]


def _nar_gar(lvl, ages):
    return [ecol(0, "net_attendance_ratio", lvl, sex="male"),
            ecol(1, "net_attendance_ratio", lvl, sex="female"),
            ecol(2, "net_attendance_ratio", lvl),
            ecol(3, "gross_attendance_ratio", lvl, sex="male"),
            ecol(4, "gross_attendance_ratio", lvl, sex="female"),
            ecol(5, "gross_attendance_ratio", lvl),
            ecol(6, "gender_parity_index", lvl,
                 population=f"Ratio of girls' to boys' GAR, {lvl} school ({ages} years)")]


SPECS = [
    *_pair("10.2", "Primary school (6–13 years) attendance ratios", 7,
           _nar_gar("primary", "6-13"), population=_PRI, age_group="6-13"),
    *_pair("10.3", "Secondary school (14–17 years) attendance ratios", 7,
           _nar_gar("secondary", "14-17"), population=_SEC, age_group="14-17"),
    *_pair("10.5", "Children reaching grade 5 and grade 8", 6,
           [ecol(4, "survival_rate", "primary", population=_S5),
            ecol(5, "survival_rate", "primary", population=_S8)], population="(per column)"),
    *_pair("10.6", "Primary school completion and transition to secondary education", 4,
           [ecol(0, "completion_rate", "primary", base=1, population=_NPC),
            ecol(2, "transition_rate", "secondary", base=3, population=_TR)],
           population="(per column)"),
    *_pair("10.7", "Education gender parity", 6,
           [ecol(2, "gender_parity_index", "primary",
                 population="Ratio of girls' to boys' NAR, primary school (6-13 years)"),
            ecol(5, "gender_parity_index", "secondary",
                 population="Ratio of girls' to boys' NAR, secondary school (14-17 years)")],
           population="(per column)"),
    *_pair("10.8", "Adult literacy", 6,
           [ecol(0, "literacy_rate", base=1, sex="female", population="Women age 15-24"),
            ecol(2, "literacy_rate", base=3, sex="male", population="Men age 15-24"),
            ecol(4, "literacy_rate", base=5, population="Women and men age 15-24")],
           population="(per column)", age_group="15-24"),
]


# the GPI footnote "* : Ratio of the ... GAR for girls ..." ends a table
_END = END_PATTERNS + [r"^\*\s?:\s",
                       # running text printed directly under Table 10.6b
                       r"^The ratio of girls to boys attending primary and secondary"]


def parse(local_path: str):
    pages = _pages(local_path)
    recs = _records(pages, SPECS, "mics", HEADINGS, WRAPPED, None, _END)
    # 10.3b: GAR below NAR in the Age / Mother's education rows (see docstring)
    recs = [r for r in recs if not (
        r["table_ref"] == "Table 10.3b" and r["breakdown"] in ("age", "education")
        and r["topic"].split("\x1f")[0] in ("gross_attendance_ratio", "gender_parity_index"))]
    recs = _relabel(recs, None)
    return to_education(recs, SURVEY, PERIOD, REFERENCE_PERIOD, "mics")


PARSERS = {"malawi_mics_2006_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Malawi/malawi_mics_2006_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 86.2,
    ("gross_attendance_ratio", "primary", _PRI): 111.2,
    ("net_attendance_ratio", "primary", _PRI, "female"): 86.9,
    ("net_attendance_ratio", "secondary", _SEC): 13.1,
    ("gross_attendance_ratio", "secondary", _SEC): 26.1,
    ("survival_rate", "primary", _S5): 86.0,
    ("survival_rate", "primary", _S8): 71.0,
    ("completion_rate", "primary", _NPC): 9.1,
    ("transition_rate", "secondary", _TR): 40.0,
    ("gender_parity_index", "primary", "Ratio of girls' to boys' NAR, primary school (6-13 years)"): 1.02,
    ("literacy_rate", "all", "Women age 15-24", "female"): 67.3,
    ("literacy_rate", "all", "Men age 15-24", "male"): 76.5,
    ("literacy_rate", "all", "Women and men age 15-24"): 69.2,
}
