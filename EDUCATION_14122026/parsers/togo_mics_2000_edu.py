"""Togo MICS2 2000 final report (Direction de la Statistique, now INSEED) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Togo/
togo_mics_2000_final_report.pdf, a Wayback capture of INSEED's own copy,
byte-identical to the file INSEED now serves), read in place through
`discover: shared_copy`. Fieldwork 2000 -> period 2000. French report: read
with lang="fr" and the health round's page preparation
(indicators/health/parsers/togo_mics_2000.py _prep / ROUND_LINES, imported
unchanged: a label printed on its own line above its figures is joined to
them, "Ensemble Togo" becomes the Total row, "20 ,4" is 20.4).

Tables (MICS2, chapter 6; background characteristics as printed):
  6.1  % of children 36-59 months attending an early-childhood programme (sex,
       region, residence, age, mother's education)
  6.2  net primary attendance ("taux net de scolarisation au primaire") for TWO
       age definitions printed side by side, 5-11 and 6-14 years, by sex
       (region, residence) -- each its own population
  6.3  % of CP1 entrants reaching CM1 = survival to the 5th year (sex, region,
       residence); the grade-to-grade columns are not schema topics
  6.4  % of the population 15+ who can read and write, by sex (region,
       residence, age)

Geography: Lomé, Maritime (sans Lomé), Plateaux, Centrale, Kara, Savanes are
`region`; 6.1 also prints "Maritime (avec Lomé)" -- Lomé plus Maritime
(sans Lomé) -- which goes to breakdown `zone` (geography Total country) so the
two never share a key and Maritime is not counted twice.

NOT EMITTED: 6.4's national MALE literacy rate -- the row prints 68.5 literate
and 32.5 not literate, which sum to 101, so one of the two is misprinted and the
published row contradicts itself (every other row sums to 100); the female and
total national rates are kept.
"""
from __future__ import annotations

import re

from indicators.health.parsers.mics_report import read_mics_pages
from indicators.health.parsers.togo_mics_2000 import FR_END_PATTERNS, FR_HEADINGS
from indicators.health.parsers.togo_mics_2000 import HEADINGS as _TG_HEADINGS
from indicators.health.parsers.togo_mics_2000 import ROUND_LINES, _prep
from indicators.health.parsers.togo_mics_2000 import WRAPPED as _TG_WRAPPED

from . import _survey_edu as E
from ._survey_edu import TableSpec, ecol

SURVEY = "Togo MICS 2000"
PERIOD = "2000"
REFERENCE_PERIOD = "2000"

HEADINGS = {**FR_HEADINGS, **_TG_HEADINGS,
            "sexe de l'enfant": "sex",
            "age de l'enfant": "age"}

_ECE36 = "Children age 36-59 months"
_P511 = "Children of primary school age (5-11 years)"
_P614 = "Children age 6-14 years"
_SURV = "Children who entered the first grade of primary school (reaching the 5th year, CM1)"
_LIT = "Population age 15 and over"

SPECS = [
    TableSpec("6.1", "", 2, [ecol(0, "early_learning_participation", "pre_primary", base=1)],
              population=_ECE36, age_group="36-59 months"),
    # 5-11: M, F, T | 6-14: M, F, T
    TableSpec("6.2", "", 6,
              [ecol(0, "net_attendance_ratio", "primary", sex="male", population=_P511),
               ecol(1, "net_attendance_ratio", "primary", sex="female", population=_P511),
               ecol(2, "net_attendance_ratio", "primary", population=_P511),
               ecol(3, "net_attendance_ratio", "primary", sex="male", population=_P614),
               ecol(4, "net_attendance_ratio", "primary", sex="female", population=_P614),
               ecol(5, "net_attendance_ratio", "primary", population=_P614)],
              population="(per column)"),
    # CP1->CP2, CP2->CE1, CE1->CE2, CE2->CM1, survival to the 5th year
    TableSpec("6.3", "", 5, [ecol(4, "survival_rate", "primary")], population=_SURV),
    # M: yes, no | F: yes, no | T: yes, no
    TableSpec("6.4", "", 6,
              [ecol(0, "literacy_rate", sex="male"), ecol(2, "literacy_rate", sex="female"),
               ecol(4, "literacy_rate")],
              population=_LIT, age_group="15+"),
]


def read_raw(path: str):
    return read_mics_pages(path, lang="fr")


def _drop_running_text(lines):
    """Running text printed after a table's "Source: ..." line, up to the next
    table title, is dropped: the shared reader looks for the "caractéristiques"
    header line within 40 lines of the title, and the narrative under Table 6.2
    uses that word, which made the reader start the body below the table."""
    out, skipping = [], False
    for l in lines:
        if l.startswith("Table "):
            skipping = False
        if not skipping:
            out.append(l)
        if l.startswith("Source"):
            skipping = True
    return out


_AGE_ALONE = re.compile(r"^\d{2}-\d{2}$")
_NUMS_LINE = re.compile(r"^[\d(][\d.,()*\s-]*$")


def _join_age_alone(lines):
    """An age band printed alone above its figures ("55-64" / "42.6 57.4 ...",
    Table 6.4): ROUND_LINES does not join a label ending in a digit."""
    out, i = [], 0
    while i < len(lines):
        if (_AGE_ALONE.match(lines[i]) and i + 1 < len(lines) and _NUMS_LINE.match(lines[i + 1])):
            out.append(f"{lines[i]} {lines[i + 1]}")
            i += 2
            continue
        out.append(lines[i])
        i += 1
    return out


def parse_pages(raw):
    pages = [_join_age_alone(_drop_running_text(ROUND_LINES(p))) for p in _prep(raw)]
    recs = E._records(pages, SPECS, "mics", HEADINGS, set(_TG_WRAPPED), None, FR_END_PATTERNS)
    df = E.to_education(E._relabel(recs, None), SURVEY, PERIOD, REFERENCE_PERIOD, "mics")
    df.loc[df["population"] == _P511, "age_group"] = df.loc[df["population"] == _P511, "age_group"].where(
        df["breakdown"] == "age", "5-11")
    df.loc[df["population"] == _P614, "age_group"] = df.loc[df["population"] == _P614, "age_group"].where(
        df["breakdown"] == "age", "6-14")
    zone = (df["breakdown"] == "region") & (df["characteristic"] == "Maritime (avec Lomé)")
    df.loc[zone, "breakdown"] = "zone"
    df.loc[zone, "geography"] = "Total country"
    bad = ((df["table_ref"] == "Table 6.4") & (df["breakdown"] == "total") & (df["sex"] == "male"))
    return df.loc[~bad].reset_index(drop=True)


def parse(local_path: str):
    return parse_pages(read_raw(local_path))


PARSERS = {"togo_mics_2000_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Togo/togo_mics_2000_final_report.pdf"
CHECKS = {
    ("early_learning_participation", "pre_primary", _ECE36): 8.6,
    ("net_attendance_ratio", "primary", _P511): 63.0,
    ("net_attendance_ratio", "primary", _P511, "female"): 53.2,
    ("net_attendance_ratio", "primary", _P614): 66.9,
    ("survival_rate", "primary", _SURV): 87.7,
    ("literacy_rate", "all", _LIT): 53.0,
    ("literacy_rate", "all", _LIT, "female"): 38.3,
}
