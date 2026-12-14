"""Niger ENAFEME 2021 final report (INS, with Utica International) -> education rows.

ENAFEME (Enquête Nationale sur la Fécondité et la Mortalité des Enfants de
moins de 5 ans) is INS Niger's DHS-style survey of 2021, Niger's most recent
DHS-type round (the health indicator files it as survey_type dhs). Same
retained PDF as the health round (indicators/health/source_data/Niger/
niger_enafeme_2021_final_report.pdf, INS's own file), read in place through
`discover: shared_copy` with the health module's page reader. Fieldwork
April - August 2021 -> period 2021.

Non-ICF DHS-8-style layout, French, every background characteristic as printed:
  2.12.1 / 2.12.2  attainment of the de facto household population age 6+
                   (female / male): 7-category distribution + median years
  2.13             NAR / GAR by sex + GPIs, NIVEAU PRIMAIRE (7-12) and NIVEAU
                   SECONDAIRE (13-19)
  3.2.1 / 3.2.2    attainment of women / men 15-49: FIVE categories (this report
                   prints no "higher" column) + median years (+ men 15-59 rows)
  3.3.1 / 3.3.2    literacy of women / men 15-49, reading ability of those with no
                   education or primary only (no "higher" column; the men's table
                   also prints no "no card" column) + % literate (+ men 15-59)

Typography handled in SUBS (no figure changed): the indented sub-band labels
"..15-19" / "..20-24" lose their leading dots; "Ensemble 15-49" is the Total of
the men's tables, "50-59" and "Total 15-59" are read as population "Men age
15-59". "-" (median not applicable) is not emitted. The secondary section of
2.13 prints its urban total as "Total Urbain": kept as printed (a residence row).

`category` carries the English DHS category name (see _frwest_edu).

NOT IN THIS ROUND: organised learning, out-of-school, completion and learning
outcomes (not tabulated).
"""
from __future__ import annotations

from ._frwest_edu import (FOOTNOTE_A, LIT_CATS, TableSpec, attendance, ecol, health_pages,
                          hh_attainment, parse_pages, pri, sec)

SURVEY = "Niger ENAFEME 2021"
PERIOD = "2021"
REFERENCE_PERIOD = "2021"
_PRI, _SEC = pri("7-12"), sec("13-19")
_ATT5 = ["No education", "Some primary", "Completed primary", "Some secondary", "Completed secondary"]
_EXT = {"EXTENDED MEN SAMPLE": "Men age 15-59"}


def _resp(table, title, sex, pop):
    # 5 categories, Total, median, N
    cols = [ecol(i, "attainment", category=c, base=7) for i, c in enumerate(_ATT5)]
    cols.append(ecol(6, "median_years_schooling", base=7))
    return TableSpec(table, title, 8, cols, population=pop, sex=sex, age_group="15-49",
                     sections=_EXT if sex == "male" else None)


def _literacy(table, title, sex, pop, cats):
    n = len(cats)                        # categories, Total, % literate, N
    cols = [ecol(i, "literacy_status", category=c, base=n + 2) for i, c in enumerate(cats)]
    cols.append(ecol(n + 1, "literacy_rate", base=n + 2))
    return TableSpec(table, title, n + 3, cols, population=pop, sex=sex, age_group="15-49",
                     sections=_EXT if sex == "male" else None)


_HH = "Niveau d’instruction de la population des ménages: "
_LIT_W = LIT_CATS[1:]                                   # whole, part, cannot, no card, blind
_LIT_M = [LIT_CATS[1], LIT_CATS[2], LIT_CATS[3], LIT_CATS[5]]   # no "no card" column
SPECS = [
    hh_attainment("2.12.1", "female", _HH + "Femme", "De facto female household population age 6 and over"),
    hh_attainment("2.12.2", "male", _HH + "Homme", "De facto male household population age 6 and over"),
    attendance("2.13", "Taux de fréquentation scolaire", "NIVEAU PRIMAIRE", "NIVEAU SECONDAIRE",
               _PRI, "primary", "7-12"),
    attendance("2.13", "Taux de fréquentation scolaire", "NIVEAU SECONDAIRE", "NIVEAU PRIMAIRE",
               _SEC, "secondary", "13-19"),
    _resp("3.2.1", "Niveau d’instruction : Femmes", "female", "Women age 15-49"),
    _resp("3.2.2", "Niveau d’instruction : Hommes", "male", "Men age 15-49"),
    _literacy("3.3.1", "Alphabétisation : Femmes", "female", "Women age 15-49", _LIT_W),
    _literacy("3.3.2", "Alphabétisation : Hommes", "male", "Men age 15-49", _LIT_M),
]
SUBS = [FOOTNOTE_A,
        (r"^\.\.(?=\d)", ""),
        (r"^Ensemble 15-49 ", "Total "),
        (r"^(50-59 [\d.]+ )", r"EXTENDED MEN SAMPLE\nGroupe d’âges\n\1"),
        (r"^Total 15-59 ", "Total "),
        # the age row "Ne sait / pas/manquant" wraps BELOW its (all-suppressed) numbers;
        # its second label line is blanked (the row emits nothing: every cell is "*")
        (r"^pas/manquant$", ""),
        # "-" in the median column (not applicable) -> the engine's missing token
        (r"(?<= 100\.0) - (?=\d+$)", " na ")]


HEADINGS = {"quintile de bien- être économique": "wealth_quintile", "quintile de bien-être": "wealth_quintile"}


def parse(local_path: str):
    pages, mod = health_pages("niger_enafeme_2021", local_path)
    df = parse_pages(pages, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, subs=SUBS,
                     headings={**mod.HEADINGS, **HEADINGS}, wrapped=mod.WRAPPED)
    ext = df["population"] == "Men age 15-59"
    df.loc[ext & (df["breakdown"] == "total"), "age_group"] = "15-59"
    return df


PARSERS = {"niger_enafeme_2021_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Niger/niger_enafeme_2021_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 45.9,
    ("gross_attendance_ratio", "primary", _PRI): 58.6,
    ("net_attendance_ratio", "secondary", _SEC): 20.2,
    ("gross_attendance_ratio", "secondary", _SEC): 27.0,
    ("attainment", "all", "De facto female household population age 6 and over", "female", "No education"): 64.2,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 69.8,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 58.3,
    ("attainment", "all", "Men age 15-59", "male", "No education"): 60.5,
    ("literacy_rate", "all", "Women age 15-49", "female"): 17.0,
    ("literacy_rate", "all", "Men age 15-49", "male"): 35.0,
    ("literacy_rate", "all", "Men age 15-59", "male"): 33.8,
}
