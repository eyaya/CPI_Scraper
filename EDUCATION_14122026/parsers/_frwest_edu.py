"""Shared helper for the FRANCOPHONE WEST AFRICA education rounds.

A helper (leading "_"), not a round: it defines no PARSERS. It builds the
French DHS-8 education table specs (the same five tables Ghana DHS 2022 prints,
see ghana_dhs_2022_edu.py) and reads a report through the HEALTH module's own
page reader, so every page clean-up the health round already needs (re-joined
labels, margin bullets, "À suivre", ...) is reused unchanged.

Category labels: the DHS standard categories are the same quantity whatever the
report language ("Aucun" = "No education", "Peut lire une phrase entière" =
"Can read a whole sentence"), so `category` carries the English DHS name, as
`population` does in health; the breakdown labels and values (`characteristic`)
stay exactly as printed in French.
"""
from __future__ import annotations

import importlib
import re

from ._survey_edu import (OMITTED_A, TableSpec, _apply_subs, _records, _relabel, ecol,  # noqa: F401
                          to_education)

ATT_CATS = ["No education", "Some primary", "Completed primary", "Some secondary",
            "Completed secondary", "More than secondary"]
LIT_CATS = ["Higher than secondary schooling", "Can read a whole sentence",
            "Can read part of a sentence", "Cannot read at all",
            "No card with required language", "Blind/visually impaired"]

ECE = ("Children age 5 at the beginning of the school year "
       "(1 year younger than the official primary school entry age)")

FR_HEADINGS = {
    "groupe d'âges": "age", "groupe d'âge": "age", "âge": "age", "age": "age",
    "sexe": "sex", "milieu de résidence": "residence", "région": "region",
    "quintile de bien-être économique": "wealth_quintile",
    "niveau d'instruction": "education",
    # MICS (French) group headings
    "difficultés fonctionnelles (18-49 ans)": "functional_difficulty",
    "difficultés fonctionnelles (âge 18-49 ans)": "functional_difficulty",
    "difficultés fonctionnelles de l'enfant": "child_functional_difficulty",
    "difficultés fonctionnelles de l'enfant (5-17 ans)": "child_functional_difficulty",
    "difficultés fonctionnelles de la mère": "mother_functional_difficulty",
    "religion du chef de ménage": "religion",
    "ethnie du chef de ménage": "ethnicity",
    "ethnicité du chef de ménage": "ethnicity",
    "niveau d'instruction de la mère": "education",
    "instruction de la mère": "education",
    "âge (en mois)": "age",
    "âge au début de l'année scolaire": "age",
    "age au début de l'année scolaire": "age",
    "âge au début de l’année scolaire": "age",
    "indice de bien-être économique": "wealth_quintile",
    "quintile de l'indice de bien-être économique": "wealth_quintile",
    "milieu de résidence": "residence",
    "département": "region",
    "wilaya": "region",
    "niveau d'instruction de l'homme": "education",
    "instruction": "education",
    "région administrative": "region",
    "région naturelle": "natural_region",
    "niveau d'instruction de la femme": "education",
    "niveau d'instruction du chef de ménage": "household_head_education",
    "langue du chef de ménage": "language",
    "niveau d’instruction": "education",
    "niveau d’instruction de la mère": "education",
    "niveau scolaire": "grade",
    "classe": "grade",
    "fréquentation scolaire": "school_attendance",
    "a fréquenté l'éducation préscolaire l'année précédente": "ece_previous_year",
}

# men's tables: "Ensemble 15–49" is the Total, then "50–59" and "Ensemble 15–59"
# for the extended men's sample (read as population "Men age 15-59").
MEN_SUBS = [
    (r"^Ensemble 15[–-]49 ", "Ensemble "),
    (r"^(50[–-]59 [\d.]+ )", r"EXTENDED MEN SAMPLE\nÂge\n\1"),
    (r"^Ensemble 15[–-]59 ", "Ensemble "),
]


# "1 A achevé 6 classes du niveau primaire" / "1 C’est-à-dire ...": footnotes whose
# second word the engine's footnote rule ("1 Word") misses; "a = non calculé ...".
FOOTNOTE_A = (r"^\d (?:A achevé|C[’']est-à-dire)|^a = [Nn]on calculé", r"Note : \g<0>")


# MICS group headings carry a footnote LETTER after a space ("... de la mère A").
HEADING_LETTER = (r"^([^\d]*[a-zéè)]) [A-D]$", r"\1")


def pri(ages: str) -> str:
    return f"De facto household population of primary school age ({ages} years)"


def sec(ages: str) -> str:
    return f"De facto household population of secondary school age ({ages} years)"


def _gpi(r, lvl, ages):
    return f"Ratio of female to male {r}, {lvl} school-age population ({ages} years)"


def hh_attainment(table, sex, title, pop, *, ncols=10, dk=6, n=8, median=9):
    cols = [ecol(i, "attainment", category=c, base=n) for i, c in enumerate(ATT_CATS)]
    if dk is not None:
        cols.append(ecol(dk, "attainment", category="Don't know", base=n))
    if median is not None:
        cols.append(ecol(median, "median_years_schooling", base=n))
    return TableSpec(table, title, ncols, cols, population=pop, sex=sex, age_group="6+")


def attendance(table, title, section, skip, pop, lvl, ages):
    """DHS-8 NAR | GAR blocks: Masculin, Féminin, Ensemble, GPI each."""
    cols = []
    for off, topic, r in ((0, "net_attendance_ratio", "NAR"), (4, "gross_attendance_ratio", "GAR")):
        cols += [ecol(off, topic, lvl, sex="male"), ecol(off + 1, topic, lvl, sex="female"),
                 ecol(off + 2, topic, lvl),
                 ecol(off + 3, "gender_parity_index", lvl, population=_gpi(r, lvl, ages))]
    return TableSpec(table, title, 8, cols, sections={section: pop},
                     skip_sections=(skip,), age_group=ages)


def organised_learning(table, title):
    # ECE programme, primary school, neither, Total, adjusted NAR, N
    return TableSpec(table, title, 6,
                     [ecol(0, "current_attendance", category="Early childhood education programme", base=5),
                      ecol(1, "current_attendance", category="Primary school", base=5),
                      ecol(2, "current_attendance",
                           category="Neither early childhood education nor primary school", base=5),
                      ecol(4, "early_learning_participation", "pre_primary", base=5)],
                     population=ECE, age_group="5")


def resp_attainment(table, title, sex, pop, *, ncols=9, median=7, n=8):
    cols = [ecol(i, "attainment", category=c, base=n) for i, c in enumerate(ATT_CATS)]
    if median is not None:
        cols.append(ecol(median, "median_years_schooling", base=n))
    return TableSpec(table, title, ncols, cols, population=pop, sex=sex, age_group="15-49",
                     sections={"EXTENDED MEN SAMPLE": "Men age 15-59"} if sex == "male" else None)


def literacy(table, title, sex, pop, *, ncols=9, rate=7, n=8):
    cols = [ecol(i, "literacy_status", category=c, base=n) for i, c in enumerate(LIT_CATS)]
    cols.append(ecol(rate, "literacy_rate", base=n))
    return TableSpec(table, title, ncols, cols, population=pop, sex=sex, age_group="15-49",
                     sections={"EXTENDED MEN SAMPLE": "Men age 15-59"} if sex == "male" else None)


def health_pages(health_module: str, path: str):
    """The health round's page reader (its clean-ups included), else the raw engine reader."""
    mod = importlib.import_module(f"indicators.health.parsers.{health_module}")
    if hasattr(mod, "read_pages"):
        return mod.read_pages(path), mod
    from indicators.health.parsers.dhs_report import read_pdf_lines
    return read_pdf_lines(path, lang="fr"), mod


def mics_health_pages(health_module: str, path: str):
    """A health MICS round's pages: its `_prep(read_mics_pages(path, lang, **READ_KW))`."""
    from indicators.health.parsers.mics_report import read_mics_pages
    mod = importlib.import_module(f"indicators.health.parsers.{health_module}")
    pages = read_mics_pages(path, lang=getattr(mod, "LANG", "fr"), **getattr(mod, "READ_KW", {}))
    return (mod._prep(pages) if hasattr(mod, "_prep") else pages), mod


_NUM_TOK = re.compile(r"^(?:\(?-?[\d.]+\)?|\*|-|na)$")


def _split_nums(line):
    """(leading text, trailing numeric tokens) of a line."""
    toks = line.split()
    k = len(toks)
    while k and _NUM_TOK.match(toks[k - 1]):
        k -= 1
    return " ".join(toks[:k]), toks[k:]


def join_around(pages):
    """Re-join a row label printed AROUND its numbers line (MICS6 French reports):

        A une difficulté          ->  A une difficulté fonctionnelle 87.7 0.0 ...
        87.7 0.0 12.3 315 ...
        fonctionnelle

    also with part of the label on the numbers line ("N'a aucune" / "difficulté
    16.5 ..." / "fonctionnelle") and a hyphen-broken word ("Religions endo-" /
    numbers / "gènes/vodoun" -> "Religions endogènes/vodoun"). Strict: the first
    line has no digit, the middle line ends in at least two numbers and any text
    on it starts lower-case, the third line has no digit and starts lower-case (a
    continuation). Without this the shared MICS reader ends the table silently at
    the first such row. Typography only: no figure is changed."""
    out = []
    for pg in pages:
        new, i = [], 0
        while i < len(pg):
            a = pg[i]
            if i + 2 < len(pg):
                b_txt, b_nums = _split_nums(pg[i + 1])
                c = pg[i + 2]
                if (a and not re.search(r"\d", a) and len(b_nums) >= 2
                        and (not b_txt or (b_txt[0].islower() and not re.search(r"\d", b_txt)))
                        and c and not re.search(r"\d", c) and c[0].islower()):
                    label = a[:-1] if a.endswith("-") and not b_txt else a + " "
                    label += (b_txt + " " if b_txt else "")
                    if label.endswith("-"):
                        label = label[:-1]
                    new.append(f"{label}{c} {' '.join(b_nums)}".replace("  ", " "))
                    i += 3
                    continue
            new.append(a)
            i += 1
        out.append(new)
    return out


def join_below(pages):
    """Opt-in for reports that print a row's label on the line BELOW its numbers
    (Togo MICS 2017 ethnicity rows: "10.0 63.4 26.6 100.0 73.4 409" / "Adja/Ewé"):
    a numbers-only line followed by a digit-free line that starts upper-case is
    one row. Never on by default: where labels sit ABOVE their numbers this rule
    would pair a row's numbers with the next heading."""
    out = []
    for pg in pages:
        new, i = [], 0
        while i < len(pg):
            a = pg[i]
            if i + 1 < len(pg):
                txt, nums = _split_nums(a)
                b = pg[i + 1]
                if (not txt and len(nums) >= 2 and b and not re.search(r"\d", b)
                        and b[0].isupper()):
                    new.append(f"{b} {a}")
                    i += 2
                    continue
            new.append(a)
            i += 1
        out.append(new)
    return out


def parse_pages(pages, specs, survey, period, reference_period, *, kind="dhs",
                headings=None, wrapped=None, subs=None, relabel=None, fixes=None,
                end_patterns=None, survey_type=None, rejoin=False, drop_repeats=False,
                labels_below=False):
    # a sub may blank a line (a sidebar word, a stray label fragment): drop it
    pages = [[ln for ln in pg if ln.strip()] for pg in _apply_subs(pages, subs)]
    if rejoin:                       # after the subs, so sidebar words are gone first
        pages = join_around(pages)
    if labels_below:
        pages = join_below(pages)
    hmap = {**FR_HEADINGS, **(headings or {})}
    recs = _relabel(_records(pages, specs, kind, hmap, wrapped, fixes, end_patterns), relabel)
    df = to_education(recs, survey, period, reference_period, survey_type or kind)
    if drop_repeats:
        # a continuation page that reprints the table's national row: the repeat is
        # dropped ONLY when every printed column is identical; a differing repeat
        # stays and fails the schema's duplicate-key check
        df = df.drop_duplicates(subset=[c for c in df.columns if c != "series_code"])
    ext = df["population"] == "Men age 15-59"
    df.loc[ext & (df["breakdown"] == "total"), "age_group"] = "15-59"
    return df
