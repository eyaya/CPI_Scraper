"""Guinea-Bissau MICS 2006 final report (INE) -> tidy health rows.

Official name: "Inquérito aos Indicadores Múltiplos (MICS3) Guiné-Bissau 2006
/ Enquête par grappes à indicateurs multiples, Rapport final" (French),
Ministère de l'Economie / Institut National de la Statistique et du
Recensement (INEC, now INE), Global MICS Programme with UNICEF support.
Source: INE's own copy, stat-guinebissau.com/Menu_principal/Pubicações/MICS/
MICS-2006.pdf (259 pages, text layer present). Fieldwork 2006 -> period
2006, reference_period "2006", survey_type "mics".

LAYOUT. The MICS3 tables print each group heading ("Sexe", "Région",
"Quintiles de l'indice de richesse", ...) as a block of short lines centred
VERTICALLY beside its rows, so heading fragments land between, before or on
the same line as the rows ("Région NORD (...) 18.5 ...", "richesse Moyen
...", "mère 21.4 (29)"), and wide rows wrap their last cells onto the next
line. The shared reader cannot locate such groups, so each table is rebuilt
here before it is handed to it:

* the table's lines run from its title to its Total row (TABLE_PAGES);
* a row starts at a KNOWN row label (GROUPS below; anything printed before
  the label on that line is heading debris and must consist only of heading
  words, else it raises); the numbers that follow, on that line and on the
  next numbers-only lines, are its cells until the table's column count is
  reached - a row with more or fewer cells raises;
* a numbers-only line with one cell too many, where no row is open, is a row
  of "Nombre d'enfants vivants" whose label is the digit printed first;
* each row's group (and so its heading line) comes from its label; the
  heading printed for the group is the report's own text, joined.

Typography: "." is no case (na). An N printed with "*" (fewer than 25
unweighted cases) makes the figure(s) computed on that N suppressed, and an
N in parentheses (25-49 cases) carries the report's caution onto the
figure(s) computed on it - per panel, through each column's own N. No figure is changed.

Geography: the 4 regions as printed ("SAB Capital", "EST (Bafata e Gabu)",
"NORD (Biombo, Cacheu e Oio)", "SUD (Bolama, Quinara e Tombali)") -> region.

CH.2 "Tous" = BCG, DTC3, Polio3 and measles (MICS3 fully immunized; it is
below each of the four). CH.6 is care sought from an appropriate provider for
suspected pneumonia (MICS3 wording), kept with its own population.

NOT IN THIS ROUND: neonatal mortality (CM.1 prints only indirect IMR and
U5MR), ORS (CH.4 prints two ORS-type columns and ORT use, but no "any ORS"
figure), low birth weight (NU.8 is an estimate for all births), demand
satisfied by modern methods (RH.2 is any method), ANC 4+ (not tabulated),
postnatal care, insurance, anaemia, HIV, and maternal mortality (RH.6 prints
the indirect sisterhood estimate 405 without a unit).
"""
from __future__ import annotations

import re

from .mics_report import Col, TableSpec, parse_table, read_mics_pages, to_frame

SURVEY = "Guinea-Bissau MICS 2006"
REFERENCE_PERIOD = "2006"
PERIOD = "2006"

_AGE = re.compile(r"^(?:< 6|\d{1,2}-\d{2}) mois$|^\d{2}-\d{2}$")
GROUPS = {
    "sex": ("Sexe", ["Masculin", "Féminin"]),
    "region": ("Région", ["SAB Capital", "EST (Bafata e Gabu)", "NORD (Biombo, Cacheu e Oio)",
                          "SUD (Bolama, Quinara e Tombali)", "EST", "NORD", "SUD"]),
    "residence": ("Milieu", ["Urbain", "Rural"]),
    "education": (None, ["Sans niveau", "Primaire", "Secondaire & +", "Programme non formel",
                         "Programme non forme", "Prog. non formel", "Manquant/NSP"]),
    "wealth_quintile": ("Quintiles de l'indice de richesse",
                        ["Le plus pauvre", "Pauvre", "Moyen", "Riche", "Le plus riche"]),
    "language": ("Langue maternelle du chef de ménage", ["Balante", "Fula/Mandinga", "Brames", "Autres langues"]),
    "living_children": ("Nombre d'enfants vivants", ["4+"]),
    "total": (None, ["Total"]),
}
EDU_HEADING = {"CH.10": ("Niveau d'instruction du chef de ménage", "household_head_education"),
               "RH.1": ("Niveau d'instruction de la femme", "education"),
               "RH.3": ("Niveau d'instruction de la femme", "education"),
               "RH.5": ("Niveau d'instruction de la femme", "education")}
_EDU_DEFAULT = ("Niveau d'instruction de la mère", "education")
_HEAD_WORDS = {"sexe", "région", "milieu", "âge", "niveau", "d'instruction", "de", "la", "du", "mère",
               "femme", "quintiles", "l'indice", "richesse", "langue", "maternelle", "chef", "ménage",
               "nombre", "d'enfants", "vivants", "résidence"}
HEADINGS = {"sexe": "sex", "région": "region", "milieu": "residence", "âge": "age",
            "quintiles de l'indice de richesse": "wealth_quintile",
            "langue maternelle du chef de ménage": "language",
            "nombre d'enfants vivants": "living_children",
            "niveau d'instruction de la mère": "education",
            "niveau d'instruction de la femme": "education",
            "niveau d'instruction du chef de ménage": "household_head_education"}

_NUM = r"\(?-?\d[\d.]*\)?\*?|\(?\*\)?|\.|na"
_TAIL = re.compile(rf"((?:\s+(?:{_NUM}))+)$")

_W2 = "Women age 15-49 with a live birth in the last 2 years"
_F = dict(sex="female", age_group="15-49")
_MARRIED = "Currently married women age 15-49"
_U5 = "Children under age 5"
_PNEU = "Children under age 5 with suspected pneumonia in the last 2 weeks"
_EBF = "Living children age 0-5 months"
_V12 = dict(population="Children age 12-23 months", age_group="12-23 months")

SPECS = [
    # WAZ <-2, <-3, HAZ <-2, <-3, WHZ <-2, <-3, >+2, N
    TableSpec("NU.1", "", 8, [Col(0, "underweight", 7), Col(2, "stunting", 7), Col(4, "wasting", 7),
                              Col(6, "overweight", 7)], population=_U5, age_group="0-59 months"),
    # 0-3 m: excl, N | 0-5 m: excl, N | 6-9 m: %, N | 12-15 m: %, N | 20-23 m: %, N
    TableSpec("NU.3", "", 10, [Col(2, "exclusive_breastfeeding", 3)], population=_EBF, age_group="0-5 months"),
    # BCG, DTC 1-3, Polio 0-3, measles, all (basic), none, card, N
    TableSpec("CH.2", "", 13, [Col(3, "vaccination_dtp3", 12), Col(8, "vaccination_mcv1", 12),
                               Col(9, "fully_vaccinated_basic", 12)], **_V12),
    # % suspected pneumonia, N | 12 providers | any appropriate provider, N suspected
    TableSpec("CH.6", "", 16, [Col(14, "ari_care_sought", 15)], population=_PNEU, age_group="0-59 months"),
    # % any net, % ITN, N households
    TableSpec("CH.10", "", 3, [Col(1, "itn_household_ownership", 2)], population="Households"),
    # any net, ITN, untreated, net unknown, don't know, no net, N
    TableSpec("CH.11", "", 7, [Col(1, "itn_use_children", 6)], population=_U5, age_group="0-59 months"),
    # none, 13 methods, Total, modern, traditional, any, N
    TableSpec("RH.1", "", 19, [Col(17, "contraceptive_prevalence_any", 18),
                               Col(15, "contraceptive_prevalence_modern", 18)], population=_MARRIED, **_F),
    # doctor, midwife, aux. midwife, CHW, TBA, relative, other, none, Total, skilled, N
    TableSpec("RH.3", "", 11, [Col(9, "anc_skilled_provider", 10)], population=_W2, **_F),
    # doctor, midwife, aux. midwife, TBA, CHW, relative, other, none, Total, skilled, facility, N
    TableSpec("RH.5", "", 12, [Col(9, "skilled_birth_attendance", 11), Col(10, "facility_delivery", 11)],
              population=_W2, **_F),
]


def _label_index() -> list[tuple[str, str]]:
    out = [(lab, g) for g, (_, labs) in GROUPS.items() for lab in labs]
    return sorted(out, key=lambda x: -len(x[0]))


_LABELS = _label_index()


def _group(label: str) -> str | None:
    if _AGE.match(label):
        return "age"
    return next((g for lab, g in _LABELS if lab == label), None)


def _split(l: str) -> tuple[str, list[str]]:
    m = _TAIL.search(" " + l.strip())
    if not m:
        return l.strip(), []
    return (" " + l.strip())[:m.start()].strip(), m.group(1).split()


def _debris(text: str) -> bool:
    return all(w.lower() in _HEAD_WORDS for w in text.split())


def _find_label(text: str) -> tuple[str, str] | None:
    """(label, debris before it) when `text` ends with a known label."""
    if _AGE.match(text):
        return text, ""
    m = re.search(r"((?:< 6|\d{1,2}-\d{2}) mois|\d{2}-\d{2})$", text)
    if m and _debris(text[:m.start()]):
        return m.group(1), text[:m.start()].strip()
    for lab, _ in _LABELS:
        if text == lab or (text.endswith(" " + lab) and _debris(text[:-len(lab)])):
            return lab, text[:-len(lab)].strip()
    return None


def _join_wrapped_region(lines: list[str]) -> list[str]:
    """"SUD (Bolama, Quinara e" / numbers / "Tombali)" -> one row."""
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


def rebuild(lines: list[str], spec: TableSpec) -> list[str]:
    """Clean rows with heading lines in front of each group (see module doc)."""
    n = spec.ncols
    rows: list[list] = []          # [label, cells]
    started = False
    for l in _join_wrapped_region(lines):
        l = re.sub(r"(?<=\s)\.(?=\s|$)", "na", " " + l).strip()
        text, cells = _split(l)
        hit = _find_label(text) if text else None
        if hit and not started and not cells and _group(hit[0]) == "age":
            hit = None                           # an age band inside the column header ("de 12-23")
        if hit:
            if rows and len(rows[-1][1]) != n:
                raise ValueError(f"Table {spec.table}: row {rows[-1][0]!r} has {len(rows[-1][1])} cells, want {n}")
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
            if len(cells) == n + 1 and re.fullmatch(r"\d", cells[0]):     # "Nombre d'enfants vivants" 0-3
                rows.append([cells[0], cells[1:]])
                continue
            raise ValueError(f"Table {spec.table}: unplaced cells {l!r}")
        if cells:
            raise ValueError(f"Table {spec.table}: unknown row label in {l!r}")
        # a text-only line that is no known label (repeated column header on a
        # continuation page, footnote) is skipped: were it a row label, its
        # cells would arrive with no open row and raise above.
    if not rows or rows[-1][0] != "Total" or len(rows[-1][1]) != n:
        raise ValueError(f"Table {spec.table}: no complete Total row")
    out, cur = [], None
    for lab, cells in rows:
        g = "living_children" if re.fullmatch(r"\d", lab) else _group(lab)
        if g == "education":
            head = EDU_HEADING.get(spec.table, _EDU_DEFAULT)[0]
        elif g == "age":
            head = "Âge"
        else:
            head = GROUPS[g][0]
        if head and head != cur:
            out.append(head)
            cur = head
        cells = list(cells)
        for col in spec.cols:                    # the caution printed on a figure's own N
            nb, v = cells[col.base], cells[col.index]
            if nb.endswith("*"):                 # fewer than 25 unweighted cases -> suppressed
                cells[col.index] = "*"
            elif nb.startswith("(") and v not in ("*", "na") and not v.startswith("("):
                cells[col.index] = f"({v})"      # 25-49 unweighted cases
        for col in spec.cols:
            cells[col.base] = cells[col.base].rstrip("*").strip("()")
        cells = [re.sub(r"(?<=\d)\*(?=\)?$)", "", c) for c in cells]   # other panels' starred N
        out.append(f"{lab} {' '.join(cells)}")
    return out


TITLES = {"NU.1": "NU. 1:", "NU.3": "NU. 3:", "CH.2": "CH. 2:", "CH.6": "CH. 6:", "CH.10": "CH. 10:",
          "CH.11": "CH. 11:", "RH.1": "RH. 1:", "RH.3": "RH. 3:", "RH.5": "RH. 5:"}


def _table_lines(raw: list[list[str]], tid: str) -> tuple[str, list[str]]:
    key = "Tableau " + TITLES[tid]
    starts = [i for i, pg in enumerate(raw) if any(l.startswith(key) for l in pg[:5])]
    if len(starts) != 1:
        raise ValueError(f"Table {tid}: title found on pages {[s + 1 for s in starts]}")
    p = starts[0]
    first = next(i for i, l in enumerate(raw[p]) if l.startswith(key))
    lines = raw[p][first + 1:] + (raw[p + 1] if p + 1 < len(raw) else [])
    return raw[p][first], lines


def _prepare_pages(raw):
    pages = []
    for spec in SPECS:
        title, lines = _table_lines(raw, spec.table)
        pages.append([f"Table {spec.table}: {title.split(':', 1)[1].strip()}", *rebuild(lines, spec), "Note:"])
    return pages


def _read(spec_list, pages):
    recs = []
    for spec in spec_list:
        recs.extend(parse_table(pages, spec, HEADINGS, set()))
    return recs


def parse(local_path: str):
    pages = _prepare_pages(read_mics_pages(local_path, lang="fr"))
    recs = _read(SPECS, pages)
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type="mics")


PARSERS = {"guinea_bissau_mics_2006": parse}
SOURCE_FILE = ("Guinea_Bissau", "guinea_bissau_mics_2006_final_report.pdf")
CHECKS = {
    ("underweight", _U5): 19.4,
    ("stunting", _U5): 40.9,
    ("wasting", _U5): 7.2,
    ("overweight", _U5): 8.5,
    ("exclusive_breastfeeding", _EBF): 16.1,
    ("vaccination_dtp3", "Children age 12-23 months"): 62.1,
    ("vaccination_mcv1", "Children age 12-23 months"): 75.1,
    ("fully_vaccinated_basic", "Children age 12-23 months"): 50.0,
    ("ari_care_sought", _PNEU): 56.5,
    ("itn_household_ownership", "Households"): 43.6,
    ("itn_use_children", _U5): 39.0,
    ("contraceptive_prevalence_any", _MARRIED): 10.3,
    ("contraceptive_prevalence_modern", _MARRIED): 6.1,
    ("anc_skilled_provider", _W2): 77.9,
    ("skilled_birth_attendance", _W2): 38.8,
    ("facility_delivery", _W2): 35.9,
}
