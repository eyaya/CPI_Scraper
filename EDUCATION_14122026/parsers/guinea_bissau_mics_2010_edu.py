"""Guinea-Bissau MICS4 2010 final report (INE) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/
Guinea_Bissau/guinea_bissau_mics_2010_final_report.pdf, INE's own copy on
stat-guinebissau.com), read in place through `discover: shared_copy`.
Fieldwork 2010 -> period 2010. Portuguese report with decimal commas in some
cells: read with lang="pt", then the health indicator's shared Guinea-Bissau
page preparation (indicators/health/parsers/guinea_bissau_mics_common.prepare,
unchanged) with the health round's TYPO rule (",5" = 0.5). Tables are titled
"QUADRO ED.4:" with the title on the next line (empty spec titles).

Tables (MICS4, all background characteristics as printed: sex, residence, 4
provinces, 9 regions, age, mother's education, wealth quintile):
  ED.1   % literate, young women 15-24 (MICS4 GB had no men's questionnaire)
  ED.4   adjusted NAR (primary, 7-12) by sex
  ED.5   adjusted NAR (secondary, 13-17) and % attending primary, by sex
  ED.6   % of first-grade entrants reaching the last (6th) grade = survival rate;
         the grade-to-grade columns are not schema topics
  ED.7   "taxa de sucesso do primário": entrants to the last grade over the
         completion-age population (12 years) -- a GROSS INTAKE RATIO TO THE
         LAST GRADE (it reaches 142.4), filed as such; transition rate to
         secondary (simple: denominator = last-grade pupils of the year before)
  ED.8   gender parity indices of the adjusted NARs (the NARs restate ED.4/ED.5)

Typography (no figure is changed): headings printed over two lines ("Nível de
instrução da mãe" / "(respectivamente da criança)") and ED.6's label "A Mãe
não está no" / numbers ... / "agregado" are joined back (JOINS).

NOT IN THIS ROUND: ED.2 (school readiness) and ED.3 (net intake) are not schema
topics; no out-of-school rate is tabulated in MICS4 GB.
"""
from __future__ import annotations

import re

from indicators.health.parsers.guinea_bissau_mics_2010 import FULL as _GB_FULL
from indicators.health.parsers.guinea_bissau_mics_2010 import HEADINGS as _GB_HEADINGS
from indicators.health.parsers.guinea_bissau_mics_2010 import LABEL_BELOW as _GB_LABEL_BELOW
from indicators.health.parsers.guinea_bissau_mics_2010 import REGIONS as _GB_REGIONS
from indicators.health.parsers.guinea_bissau_mics_2010 import TYPO as _GB_TYPO
from indicators.health.parsers.guinea_bissau_mics_common import prepare
from indicators.health.parsers.mics_report import read_mics_pages

from . import _survey_edu as E
from ._survey_edu import TableSpec, ecol

SURVEY = "Guinea-Bissau MICS 2010"
PERIOD = "2010"
REFERENCE_PERIOD = "2010"

HEADINGS = {
    **_GB_HEADINGS,
    "idade ao principio do ano lectivo": "age",
    "idade ao inicio do ano lectivo": "age",
    "nível de instrução da mãe (respectivamente da criança)": "education",
    "nível de instrução da mãe/tutora da criança": "education",
    "nível de instrução da mãe/responsável pela criança": "education",
    "nível de instrução da mãe(respectivamente da criança)": "education",   # ED.3, no space
    "quintis de bem-estar economico": "wealth_quintile",                     # ED.2 / ED.3
}
END_PATTERNS = [r"^\d{1,3}$", r"^\(\.\)|^\(\s?\)", r"^\[\d\]", r"^\* Valores"]

# (line, next line) printed apart -> joined; a numbers line between label halves
JOINS = [
    ("Nível de instrução da mãe", "(respectivamente da criança)"),
    ("Nível de instrução da", "mãe/tutora da criança"),
]
_SPLIT_LABEL = re.compile(r"^(A Mãe não está no)( [\d.() *]+)$")

_W1524 = "Women age 15-24"
_PRI = "Children of primary school age at the beginning of the school year (7-12 years)"
_SEC = "Children of secondary school age at the beginning of the school year (13-17 years)"
_SURV = "Children who entered the first grade of primary school"
_GIR = "Children of primary school completion age (12 years)"
_TRANS = "Children who were in the last grade of primary school the previous year"
_GPI = "Ratio of girls' to boys' adjusted net attendance ratio, {lvl} school age"
_SEXES = (("male", 0), ("female", 1), (None, 2))


def _by_sex(width, fields):
    cols = []
    for sex, b in _SEXES:
        for off, topic, level, cat in fields:
            cols.append(ecol(b * width + off, topic, level, cat, base=b * width + width - 1, sex=sex))
    return cols


SPECS = [
    # % literate, % undetermined, N
    TableSpec("ED.1", "", 3, [ecol(0, "literacy_rate", base=2)],
              population=_W1524, sex="female", age_group="15-24"),
    # per sex: adjusted NAR, N
    TableSpec("ED.4", "", 6, _by_sex(2, [(0, "adjusted_net_attendance_rate", "primary", "Total")]),
              population=_PRI, age_group="7-12"),
    # per sex: adjusted NAR, % attending primary, N
    TableSpec("ED.5", "", 9,
              _by_sex(3, [(0, "adjusted_net_attendance_rate", "secondary", "Total"),
                          (1, "current_attendance", "all", "Ensino primário")]),
              population=_SEC, age_group="13-17"),
    # grade 1->2 ... 5->6, % reaching the 6th grade
    TableSpec("ED.6", "", 6, [ecol(5, "survival_rate", "primary")], population=_SURV),
    # GIR-type "sucesso", N | transition, N
    TableSpec("ED.7", "", 4,
              [ecol(0, "gross_intake_ratio_last_grade", "primary", base=1, population=_GIR,
                    age_group="12"),
               ecol(2, "transition_rate", "secondary", base=3, population=_TRANS)],
              population="(per column)"),
    # girls NAR, boys NAR, GPI (primary) | girls NAR, boys NAR, GPI (secondary)
    TableSpec("ED.8", "", 6,
              [ecol(2, "gender_parity_index", "primary", population=_GPI.format(lvl="primary")),
               ecol(5, "gender_parity_index", "secondary", population=_GPI.format(lvl="secondary"))],
              population="(per column)"),
]

# Added 2026-12-12: ED.2 school readiness and ED.3 primary entry (net intake
# rate; the N column prints the entry age, 7 years). Their titles are printed on
# the line after "Table ED.2:" / "Table ED.3:" and are rejoined in parse_pages.
_READY = "Children attending the first grade of primary school"
_ENTRY = "Children of primary school entry age (7 years)"
SPECS += [
    TableSpec("ED.2", "PREPARAÇÃO OU INSTRUÇÃO ESCOLAR", 2,
              [ecol(0, "school_readiness", "primary", base=1)], population=_READY),
    TableSpec("ED.3", "ENTRADA NO ENSINO PRIMÁRIO", 2,
              [ecol(0, "net_intake_rate_first_grade", "primary", base=1)], population=_ENTRY,
              age_group="7"),
]


def _join(pages):
    used = {a: 0 for a, _ in JOINS}
    out = []
    for pg in pages:
        lines, i = [], 0
        while i < len(pg):
            l = pg[i]
            nxt = pg[i + 1] if i + 1 < len(pg) else None
            pair = next((a for a, b in JOINS if l.strip() == a and nxt is not None
                         and nxt.strip() == b), None)
            if pair:
                lines.append(f"{l.strip()} {nxt.strip()}"); used[pair] += 1; i += 2; continue
            m = _SPLIT_LABEL.match(l.strip())
            if m and nxt is not None and nxt.strip() == "agregado":
                lines.append(f"{m.group(1)} agregado{m.group(2)}"); i += 2; continue
            lines.append(l); i += 1
        out.append(lines)
    missing = [a for a, n in used.items() if not n]
    if missing:
        raise ValueError(f"joins never applied: {missing}")
    return out


def read_raw(path: str):
    return read_mics_pages(path, lang="pt")


def _prepare(raw):
    return prepare(raw, HEADINGS, _GB_REGIONS, typo=_GB_TYPO, full=_GB_FULL,
                   label_below=_GB_LABEL_BELOW)


def _join_titles(pages):
    """'Table ED.2:' / 'Table ED.3:' printed alone with the title on the next line."""
    out = []
    for pg in pages:
        q, i = [], 0
        while i < len(pg):
            if pg[i].strip() in ("Table ED.2:", "Table ED.3:") and i + 1 < len(pg):
                q.append(pg[i].strip() + " " + pg[i + 1].strip())
                i += 2
            else:
                q.append(pg[i])
                i += 1
        out.append(q)
    return out


def parse_pages(raw):
    pages = _join_titles(_prepare(_join(raw)))
    recs = E._records(pages, SPECS, "mics", HEADINGS, None, None, END_PATTERNS)
    return E.to_education(E._relabel(recs, None), SURVEY, PERIOD, REFERENCE_PERIOD, "mics")


def parse(local_path: str):
    return parse_pages(read_raw(local_path))


PARSERS = {"guinea_bissau_mics_2010_edu": parse}
SOURCE_FILE = ("indicators/health/source_data/Guinea_Bissau/"
               "guinea_bissau_mics_2010_final_report.pdf")
CHECKS = {
    ("literacy_rate", "all", _W1524, "female"): 39.8,
    ("adjusted_net_attendance_rate", "primary", _PRI): 67.4,
    ("adjusted_net_attendance_rate", "primary", _PRI, "female"): 65.4,
    ("adjusted_net_attendance_rate", "secondary", _SEC): 23.5,
    ("adjusted_net_attendance_rate", "secondary", _SEC, "male"): 27.3,
    ("survival_rate", "primary", _SURV): 79.2,
    ("gross_intake_ratio_last_grade", "primary", _GIR): 85.5,
    ("transition_rate", "secondary", _TRANS): 86.3,
    ("gender_parity_index", "primary", _GPI.format(lvl="primary")): 0.94,
    ("gender_parity_index", "secondary", _GPI.format(lvl="secondary")): 0.73,
    ("school_readiness", "primary", _READY): 29.4,
    ("net_intake_rate_first_grade", "primary", _ENTRY): 46.2,
}
