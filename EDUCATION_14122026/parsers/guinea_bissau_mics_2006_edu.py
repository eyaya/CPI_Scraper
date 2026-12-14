"""Guinea-Bissau MICS3 2006 final report (INE) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/
Guinea_Bissau/guinea_bissau_mics_2006_final_report.pdf, INE's own copy on
stat-guinebissau.com), read in place through `discover: shared_copy`.
Fieldwork 2006 -> period 2006. French report (lang="fr").

LAYOUT. As in the health round (indicators/health/parsers/
guinea_bissau_mics_2006.py, whose label vocabulary is imported unchanged), the
MICS3 tables print each group heading as a block of short lines centred
VERTICALLY beside its rows. Each table is rebuilt here (rebuild(), an adaptation
of the health round's, which cannot be reused as is because the education
tables add single-year AGE rows -- "13 1.2 468 ...", "Age 15 8.3 ...", "7 ans"
-- and the label "Mère pas dans la maison"): a row starts at a known label; the
numbers after it, on that line and the next numbers-only lines, are its cells
until the table's column count is reached (more or fewer raises); the
group heading comes from the label. "." is no case (na), ",7" is 0.7, an N
printed with "*" suppresses the figures computed on it, an N in parentheses
carries the 25-49 caution onto them. No figure is changed.

Tables (MICS3, all background characteristics as printed: sex, 4 regions,
residence, age, mother's / woman's education, wealth quintile, mother tongue of
the household head):
  ED.1   attendance of early childhood education, children 36-59 months
  ED.3   primary NET attendance (primary-age children attending primary OR
         secondary = the MICS adjusted NAR), age 7-12, by sex
  ED.4   secondary NET attendance (adjusted NAR), age 13-17, by sex
  ED.4W  % of secondary-age children attending primary, by sex
  ED.5   % of first-grade entrants reaching the 5th grade (survival rate)
  ED.6   NET primary completion rate (children of completion age attending the
         last grade -- MICS3 indicator 59, 4.1%; not the SDG cohort rate and not
         a gross intake ratio, so its population says so) and transition rate
         to secondary
  ED.7   gender parity indices of the NARs (the NARs restate ED.3/ED.4)
  ED.8   % literate, women 15-24

NOT IN THIS ROUND: ED.1's "% of first graders who attended pre-school" and ED.2
(net intake) are not schema topics; ED.5's grade-to-grade columns.
"""
from __future__ import annotations

import re

from indicators.health.parsers.guinea_bissau_mics_2006 import GROUPS as _GB_GROUPS
from indicators.health.parsers.guinea_bissau_mics_2006 import HEADINGS as _GB_HEADINGS
from indicators.health.parsers.guinea_bissau_mics_2006 import _HEAD_WORDS
from indicators.health.parsers.mics_report import read_mics_pages

from . import _survey_edu as E
from ._survey_edu import TableSpec, ecol

SURVEY = "Guinea-Bissau MICS 2006"
PERIOD = "2006"
REFERENCE_PERIOD = "2006"

_MOTHER_AWAY = ["Mère pas dans la maison", "Mere pas dans la maison"]
GROUPS = {**_GB_GROUPS,
          "education": (None, _GB_GROUPS["education"][1] + _MOTHER_AWAY)}
EDU_HEADING = {"ED.8": "Niveau d'instruction de la femme"}
_EDU_DEFAULT = "Niveau d'instruction de la mère"
HEAD_WORDS = set(_HEAD_WORDS) | {"age", "l'enfant", "d'instruction", "instruction"}
HEADINGS = {**_GB_HEADINGS, "âge": "age"}

_AGE = re.compile(r"^(?:\d{1,2}-\d{2}) mois$|^\d{2}-\d{2}$|^\d{1,2} ans$")
_NUM = r"\(?-?\d[\d.]*\)?\*?|\(?\*\)?|\.|na"
_TAIL = re.compile(rf"((?:\s+(?:{_NUM}))+)$")

_ECE36 = "Children age 36-59 months"
_W1524 = "Women age 15-24"
_PRI = "Children of primary school age (7-12 years)"
_SEC = "Children of secondary school age (13-17 years)"
_SURV = "Children who entered the first grade of primary school (reaching the 5th grade)"
_COMPL = ("Children of primary school completion age: net rate (attending the last grade "
          "of primary school)")
_TRANS = "Children who were in the last grade of primary school the previous year"
_GPI = "Ratio of girls' to boys' net attendance ratio, {lvl} school age"
_SEXES = (("male", 0), ("female", 1), (None, 2))


def _by_sex(width, fields):
    cols = []
    for sex, b in _SEXES:
        for off, topic, level, cat in fields:
            cols.append(ecol(b * width + off, topic, level, cat, base=b * width + width - 1, sex=sex))
    return cols


# (spec, title key as printed on the page)
SPECS = [
    (TableSpec("ED.1", "Éducation pendant la petite enfance", 4,
               [ecol(0, "early_learning_participation", "pre_primary", base=1)],
               population=_ECE36, age_group="36-59 months"), "Table ED. 1:"),
    (TableSpec("ED.3", "Taux de fréquentation net du cycle primaire", 6,
               _by_sex(2, [(0, "adjusted_net_attendance_rate", "primary", "Total")]),
               population=_PRI, age_group="7-12"), "Table ED. 3:"),
    (TableSpec("ED.4", "Taux de fréquentation net du cycle secondaire", 6,
               _by_sex(2, [(0, "adjusted_net_attendance_rate", "secondary", "Total")]),
               population=_SEC, age_group="13-17"), "Table ED. 4:"),
    (TableSpec("ED.4W", "Enfants d'âge secondaire fréquentant l'école primaire", 6,
               _by_sex(2, [(0, "current_attendance", "all", "École primaire")]),
               population=_SEC, age_group="13-17"), "Tableau ED.4w:"),
    (TableSpec("ED.5", "Enfants parvenus au CM2", 5,
               [ecol(4, "survival_rate", "primary")], population=_SURV), "Table ED. 5:"),
    (TableSpec("ED.6", "Achèvement du cycle primaire et passage au cycle secondaire", 4,
               [ecol(0, "completion_rate", "primary", base=1, population=_COMPL, age_group="12"),
                ecol(2, "transition_rate", "secondary", base=3, population=_TRANS)],
               population="(per column)"), "Table ED. 6:"),
    (TableSpec("ED.7", "Parité des sexes dans l'éducation", 6,
               [ecol(2, "gender_parity_index", "primary", population=_GPI.format(lvl="primary")),
                ecol(5, "gender_parity_index", "secondary",
                     population=_GPI.format(lvl="secondary"))],
               population="(per column)"), "Table ED. 7:"),
    (TableSpec("ED.8", "Alphabétisation des adultes", 3, [ecol(0, "literacy_rate", base=2)],
               population=_W1524, sex="female", age_group="15-24"), "Table ED. 8:"),
]


def _labels():
    out = [(lab, g) for g, (_, labs) in GROUPS.items() for lab in labs]
    return sorted(out, key=lambda x: -len(x[0]))


_LABELS = _labels()


def _group(label):
    if _AGE.match(label) or re.fullmatch(r"\d{1,2}", label):
        return "age"
    return next((g for lab, g in _LABELS if lab == label), None)


def _split(l):
    m = _TAIL.search(" " + l.strip())
    if not m:
        return l.strip(), []
    return (" " + l.strip())[:m.start()].strip(), m.group(1).split()


def _debris(text):
    return all(w.lower() in HEAD_WORDS for w in text.split())


def _find_label(text):
    if _AGE.match(text):
        return text, ""
    m = re.search(r"(\d{1,2}-\d{2} mois|\d{2}-\d{2}|\d{1,2} ans)$", text)
    if m and _debris(text[:m.start()]):
        return m.group(1), text[:m.start()].strip()
    for lab, _ in _LABELS:
        if text == lab or (text.endswith(" " + lab) and _debris(text[:-len(lab)])):
            return lab, text[:-len(lab)].strip()
    return None


def _join_wrapped_region(lines):
    out, i = [], 0
    while i < len(lines):
        a = lines[i]
        if re.search(r"\(\w+, \w+ e$", a) and i + 2 < len(lines) and re.fullmatch(r"\w+\)", lines[i + 2]):
            out.append(f"{a} {lines[i + 2]} {lines[i + 1]}")
            i += 3
            continue
        out.append(a)
        i += 1
    return out


def rebuild(lines, spec):
    n = spec.ncols
    rows, started = [], False
    for l in _join_wrapped_region(lines):
        l = re.sub(r"(?<=\s),(\d)", r"0.\1", " " + l)            # ",7" = 0.7
        l = re.sub(r"(?<=\s)\.(?=\s|$)", "na", l).strip()
        text, cells = _split(l)
        hit = _find_label(text) if text else None
        # a single-year age row: the age is the first number ("13 1.2 468 ...",
        # "Age 15 8.3 ...")
        if (not hit and len(cells) == n + 1 and re.fullmatch(r"\d{1,2}", cells[0])
                and (not text or _debris(text))):
            hit, cells = (cells[0], text), cells[1:]
        # before the first data row a cell-less "label" is column-header text
        # ("Sexe Total" over ED.3's sex panels, an age band in the header)
        if hit and not started and not cells:
            hit = None
        if hit:
            if rows and len(rows[-1][1]) != n:
                raise ValueError(f"Table {spec.table}: row {rows[-1][0]!r} has "
                                 f"{len(rows[-1][1])} cells, want {n}")
            rows.append([hit[0], list(cells)])
            started = True
            if hit[0] == "Total" and len(cells) == n:
                break
            continue
        if not started:
            continue
        if cells and (not text or _debris(text)):
            if rows and len(rows[-1][1]) < n:
                rows[-1][1] += cells
                if rows[-1][0] == "Total" and len(rows[-1][1]) == n:
                    break
                continue
            raise ValueError(f"Table {spec.table}: unplaced cells {l!r}")
        if cells:
            raise ValueError(f"Table {spec.table}: unknown row label in {l!r}")
    if not rows or rows[-1][0] != "Total" or len(rows[-1][1]) != n:
        raise ValueError(f"Table {spec.table}: no complete Total row")
    out, cur = [], None
    for lab, cells in rows:
        g = _group(lab)
        head = (EDU_HEADING.get(spec.table, _EDU_DEFAULT) if g == "education"
                else "Âge" if g == "age" else GROUPS[g][0])
        if head and head != cur:
            out.append(head)
            cur = head
        cells = list(cells)
        for col in spec.cols:
            if col.base is None:
                continue
            nb, v = cells[col.base], cells[col.index]
            if nb.endswith("*"):
                cells[col.index] = "*"
            elif nb.startswith("(") and v not in ("*", "na") and not v.startswith("("):
                cells[col.index] = f"({v})"
        for col in spec.cols:
            if col.base is not None:
                cells[col.base] = cells[col.base].rstrip("*").strip("()")
        cells = [re.sub(r"(?<=\d)\*(?=\)?$)", "", c) for c in cells]
        out.append(f"{lab} {' '.join(cells)}")
    return out


def _table_lines(raw, key):
    # the list of tables prints the same titles with dotted leaders
    starts = [i for i, pg in enumerate(raw)
              if any(l.startswith(key) and "....." not in l for l in pg[:5])]
    if len(starts) != 1:
        raise ValueError(f"{key} title found on pages {[s + 1 for s in starts]}")
    p = starts[0]
    first = next(i for i, l in enumerate(raw[p]) if l.startswith(key))
    return raw[p][first + 1:] + (raw[p + 1] if p + 1 < len(raw) else [])


def read_raw(path: str):
    return read_mics_pages(path, lang="fr")


def parse_pages(raw):
    pages = [[f"Table {spec.table}: {spec.title}", *rebuild(_table_lines(raw, key), spec), "Note:"]
             for spec, key in SPECS]
    recs = E._records(pages, [s for s, _ in SPECS], "mics", HEADINGS, set(), None, None)
    df = E.to_education(E._relabel(recs, None), SURVEY, PERIOD, REFERENCE_PERIOD, "mics")
    age = df["breakdown"] == "age"
    df.loc[age, "age_group"] = df.loc[age, "characteristic"].str.replace(r" ans$", "", regex=True)
    return df


def parse(local_path: str):
    return parse_pages(read_raw(local_path))


PARSERS = {"guinea_bissau_mics_2006_edu": parse}
SOURCE_FILE = ("indicators/health/source_data/Guinea_Bissau/"
               "guinea_bissau_mics_2006_final_report.pdf")
CHECKS = {
    ("early_learning_participation", "pre_primary", _ECE36): 9.9,
    ("adjusted_net_attendance_rate", "primary", _PRI): 53.7,
    ("adjusted_net_attendance_rate", "primary", _PRI, "male"): 54.4,
    ("adjusted_net_attendance_rate", "secondary", _SEC): 7.7,
    ("current_attendance", "all", _SEC, "total", "École primaire"): 57.2,
    ("survival_rate", "primary", _SURV): 79.7,
    ("completion_rate", "primary", _COMPL): 4.1,
    ("transition_rate", "secondary", _TRANS): 18.9,
    ("gender_parity_index", "primary", _GPI.format(lvl="primary")): 0.97,
    ("gender_parity_index", "secondary", _GPI.format(lvl="secondary")): 0.88,
    ("literacy_rate", "all", _W1524, "female"): 28.6,
}
