"""Tunisia MICS 2011-12 (MDCI with INS; MICS4) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Tunisia/
tunisia_mics_2011_final_report.pdf, INS's own file via Wayback), read in place
through `discover: shared_copy`. MICS4, French. Fieldwork 2011-2012 -> period
2011, reference_period "2011-2012".

THE ROWS ARE REBUILT, as in the health module (indicators/health/parsers/
tunisia_mics_2011.py, whose docstring explains why): SPSS printed the group
headings vertically, so their words land inside the rows. For each table the
data rows (lines ending in exactly `ncols` cells) are paired IN ORDER with the
row labels printed in the report (ROWS below); every word of a row's own label
text that is not a heading fragment must belong to the expected label, and a
missing, extra or re-ordered row raises. This module's splitter also accepts
"." and "na" cells (not applicable) -- the health one does not need to.

Tables (all background characteristics as printed: 6 statistical regions with
the Centre Ouest as its 3 governorates -> breakdown `zone`, as in health):
  ED.1  % literate, women 15-24 (MICS 7.1)
  ED.2  % of first-graders who attended pre-school the previous year (MICS 7.2)
        -> early_learning_participation, pre_primary
  ED.4  adjusted NAR, primary, by sex (MICS 7.4)
  ED.5  adjusted NAR, secondary, by sex (MICS 7.5); the "% attending primary"
        columns are not an education-schema topic
  ED.6  % reaching the last primary grade (survival rate, MICS 7.6); the
        grade-to-grade rates are not read
  ED.7  "taux net d'achèvement" (MICS 7.7) and transition to secondary (7.8).
        The MICS4 completion rate is entrants to the last grade over the
        graduation-age population (it exceeds 100: 116.2), i.e. a gross intake
        ratio to the last grade -> gross_intake_ratio_last_grade, as for the
        other MICS4/5 rounds
  ED.8  gender parity indices of the adjusted NAR, primary and secondary (the
        NAR columns repeat ED.4/ED.5 and are not re-emitted)

NOT READ: ED.3 (net intake rate, not an education-schema topic).
"""
from __future__ import annotations

import re

from indicators.health.parsers import tunisia_mics_2011 as _h
from indicators.health.parsers.mics_report import read_mics_pages

from ._survey_edu import TableSpec, _records, _relabel, ecol, to_education

SURVEY = "Tunisia MICS 2011"
PERIOD = "2011"
REFERENCE_PERIOD = "2011-2012"

_SEX = ("Sexe", ["Masculin", "Féminin"])
_ZONE = ("Région", ["District Tunis", "Nord Est", "Nord Ouest", "Centre Est", "Kasserine",
                    "Kairouan", "Sidi Bouzid", "Sud Est", "Sud Ouest"])
_RES = ("Milieu", ["Urbain", "Rural"])
_EDU = ["Néant", "Primaire et 1er cycle", "Secondaire et 2ème cycle", "Supérieur"]
_EDU_M = ("Education de la mère", _EDU)
_EDU_MX = ("Education de la mère", _EDU + ["Mère décédée ou ne fait pas partie du ménage"])
_EDU_MX2 = ("Education de la mère", _EDU + ["Mère décédée ou ne faisant pas partie du ménage"])
_WQ = ("Quintile du bien-être économique",
       ["Le plus pauvre", "Second", "Moyen", "Quatrième", "Le plus riche"])

ROWS = {
    "ED.1": [_ZONE, _RES, ("Education de la femme", _EDU), ("Age (années)", ["15-19", "20-24"]),
             _WQ],
    "ED.2": [_SEX, _ZONE, _RES, _EDU_M, _WQ],
    "ED.4": [_ZONE, _RES, ("Age d'entrée à l'école (ans)", [str(a) for a in range(6, 12)]),
             _EDU_M, _WQ],
    "ED.5": [_ZONE, _RES, ("Age d'entrée à l'école (ans)", [str(a) for a in range(12, 19)]),
             _EDU_MX, _WQ],
    "ED.6": [_SEX, _ZONE, _RES, _EDU_MX, _WQ],
    "ED.7": [_SEX, _ZONE, _RES, _EDU_MX2, _WQ],
    "ED.8": [_ZONE, _RES, _EDU_MX2, _WQ],
}

HEADINGS = {**_h.HEADINGS,
            "education de la femme": "education", "education de la mère": "education",
            "age (années)": "age", "age d'entrée à l'école (ans)": "age"}

_FRAG = set(_h._FRAG) | {w.lower() for w in """
Age d'entrée à l'école (ans) Education de la mère femme Mère Quintile du bien- être
bien-être économique Région Milieu Sexe (années) 2 ème
""".split()}

_W24 = "Women age 15-24"
_G1 = "Children attending the first grade of primary school"
_PRI = "Children of primary school age"
_SEC = "Children of secondary school age"
_SURV = "Children entering the first grade of primary school"
_GIR = "Children of primary school completion age (entrants to the last grade, MICS4 definition)"
_TRANS = "Children who were in the last grade of primary school the previous year"
_GPI_P = "Ratio of girls' to boys' adjusted NAR, primary school-age population"
_GPI_S = "Ratio of girls' to boys' adjusted NAR, secondary school-age population"

SPECS = [
    TableSpec("ED.1", "Alphabétisme chez les jeunes femmes", 2,
              [ecol(0, "literacy_rate", base=1)], population=_W24, sex="female",
              age_group="15-24"),
    TableSpec("ED.2", "Préparation à l’école", 2,
              [ecol(0, "early_learning_participation", "pre_primary", base=1)],
              population=_G1),
    TableSpec("ED.4", "Taux nets de fréquentation de l’école primaire", 6,
              [ecol(0, "adjusted_net_attendance_rate", "primary", base=1, sex="male"),
               ecol(2, "adjusted_net_attendance_rate", "primary", base=3, sex="female"),
               ecol(4, "adjusted_net_attendance_rate", "primary", base=5)],
              population=_PRI, age_group="6-11"),
    TableSpec("ED.5", "Taux nets de fréquentation de l’enseignement secondaire", 9,
              [ecol(0, "adjusted_net_attendance_rate", "secondary", base=2, sex="male"),
               ecol(3, "adjusted_net_attendance_rate", "secondary", base=5, sex="female"),
               ecol(6, "adjusted_net_attendance_rate", "secondary", base=8)],
              population=_SEC, age_group="12-18"),
    TableSpec("ED.6", "Enfants atteignant la dernière classe d’école primaire", 6,
              [ecol(5, "survival_rate", "primary")], population=_SURV),
    TableSpec("ED.7", "Achèvement de l’école primaire et passage à l’enseignement secondaire", 4,
              [ecol(0, "gross_intake_ratio_last_grade", "primary", base=1),
               ecol(2, "transition_rate", "secondary", base=3, population=_TRANS)],
              population=_GIR),
    TableSpec("ED.8", "Parité entre les deux sexes en matière de fréquentation scolaire", 6,
              [ecol(2, "gender_parity_index", "primary", population=_GPI_P),
               ecol(5, "gender_parity_index", "secondary", population=_GPI_S)],
              population=_GPI_P),
]

_NUM = re.compile(r"^\(?(?:-?\d+(?:\.\d+)?|-?,\d+|\*|\.|na)\)?$")


def _split(line: str, ncols: int):
    toks = line.split()
    n = 0
    while n < len(toks) and _NUM.match(toks[-1 - n]):
        n += 1
    if n < ncols:
        return None
    cells = [_h._cell(t) for t in toks[len(toks) - ncols:]]
    cells = ["na" if c in (".", "na") else c for c in cells]   # not applicable
    return " ".join(toks[:len(toks) - ncols]), cells


def _rebuild(pages, spec):
    lines = _h._table_lines(pages, spec.table)
    rows = []
    for line in lines[1:]:
        got = _split(line, spec.ncols)
        if got:
            rows.append(got)
            if len(rows) == sum(len(l) for _, l in ROWS[spec.table]) + 1:
                break
    expected = [(h, lab) for h, labs in ROWS[spec.table] for lab in labs] + [(None, "Total")]
    if len(rows) != len(expected):
        raise ValueError(f"Table {spec.table}: {len(rows)} rows printed, {len(expected)} expected")
    out = [f"Table {spec.table}: {spec.title}", "Caractéristiques"]
    prev = None
    for (label, cells), (head, want) in zip(rows, expected):
        want_w = set(_h._words(want.replace("-", " - "))) | set(_h._words(want))
        stray = [w for w in _h._words(label) if w not in _FRAG and w not in want_w
                 and not any(w.rstrip("-") and x.startswith(w.rstrip("-")) for x in want_w)]
        if stray:
            raise ValueError(f"Table {spec.table}: row {label!r} does not match {want!r} ({stray})")
        if head and head != prev:
            out.append(head)
            prev = head
        out.append(f"{want} {' '.join(cells)}")
    return out


def read_pages(local_path: str):
    return read_mics_pages(local_path, lang="fr")


def parse(local_path: str):
    raw = read_pages(local_path)
    recs = []
    for spec in SPECS:
        recs.extend(_records([_rebuild(raw, spec)], [spec], "mics", HEADINGS, None, None, None))
    return to_education(_relabel(recs, None), SURVEY, PERIOD, REFERENCE_PERIOD, "mics")


PARSERS = {"tunisia_mics_2011_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Tunisia/tunisia_mics_2011_final_report.pdf"
CHECKS = {
    ("literacy_rate", "all", _W24, "female"): 94.1,
    ("early_learning_participation", "pre_primary", _G1): 79.5,
    ("adjusted_net_attendance_rate", "primary", _PRI): 98.0,
    ("adjusted_net_attendance_rate", "primary", _PRI, "female"): 97.7,
    ("adjusted_net_attendance_rate", "secondary", _SEC): 72.8,
    ("adjusted_net_attendance_rate", "secondary", _SEC, "male"): 69.2,
    ("survival_rate", "primary", _SURV): 96.6,
    ("gross_intake_ratio_last_grade", "primary", _GIR): 99.1,
    ("transition_rate", "secondary", _TRANS): 88.0,
    ("gender_parity_index", "primary", _GPI_P): 0.99,
    ("gender_parity_index", "secondary", _GPI_S): 1.11,
}
