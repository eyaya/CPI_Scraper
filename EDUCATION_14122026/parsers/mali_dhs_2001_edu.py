"""Mali DHS 2001 (EDSM-III, CPS/MS and DNSI with ORC Macro) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Mali/
mali_dhs_2001_final_report.pdf, INSTAT's own file), read in place through
`discover: shared_copy` with the health module's page reader (lang fr).
Fieldwork 2001 -> period 2001.

DHS-4 layout, French, every background characteristic as printed:
  2.5.1 / 2.5.2  attainment of the de facto household population age 6+ (male /
                 female): Aucun, Primaire incomplet, Primaire complet, Secondaire,
                 Supérieur, NSP/ND; no median
  2.6            NAR (M/F/total) and GAR (M/F/total) of the DE JURE household
                 population, ÉCOLE PRIMAIRE (7-12) and ÉCOLE SECONDAIRE (13-18) as
                 the notes print them, + an "Index de parité sexuelle" printed
                 x100 (70.3 = female GAR / male GAR: 43.1 / 61.3); kept as printed,
                 the population label says "x100"
  3.2            attainment of women 15-49: no education, primary incomplete,
                 primary complete, secondary, higher
  12.2           attainment of men 15-59: no education, primary incomplete,
                 primary complete, secondary incomplete, "secondary complete or
                 higher" (the header prints "Secondaire / ou plus"; the chapter
                 text confirms the column: "39 % ont un niveau secondaire complet
                 ou plus" at Bamako = 38.7)
  3.3 / 12.3     literacy of women 15-49 / men 15-59: secondary+, whole sentence,
                 part, cannot read at all, no card in the language (+ ND for
                 women); Total, N, % able to read
National rows are printed "Ensemble", "Ensemble des femmes", "Ensemble des hommes".

NOT IN THIS ROUND: median years (not printed), early learning, out-of-school,
completion, learning outcomes.
"""
from __future__ import annotations

from indicators.education.parsers._frwest_edu import TableSpec, ecol, health_pages, parse_pages
from indicators.education.parsers._senmali_edu import NO_CARD, attain

SURVEY = "Mali DHS 2001"
PERIOD = "2001"
REFERENCE_PERIOD = "2001"
_PRI = "De jure household population of primary school age (7-12 years)"
_SEC = "De jure household population of secondary school age (13-18 years)"

_HH = ["No education", "Some primary", "Completed primary", "Secondary", "More than secondary"]
_W = ["No education", "Some primary", "Completed primary", "Secondary", "More than secondary"]
_M = ["No education", "Some primary", "Completed primary", "Some secondary",
      "Completed secondary or higher"]
_LIT = ["Higher than secondary schooling", "Can read a whole sentence",
        "Can read part of a sentence", "Cannot read at all", NO_CARD]


def _attendance4(section, skip, pop, lvl, ages):
    cols = [ecol(0, "net_attendance_ratio", lvl, sex="male"),
            ecol(1, "net_attendance_ratio", lvl, sex="female"),
            ecol(2, "net_attendance_ratio", lvl),
            ecol(3, "gross_attendance_ratio", lvl, sex="male"),
            ecol(4, "gross_attendance_ratio", lvl, sex="female"),
            ecol(5, "gross_attendance_ratio", lvl),
            ecol(6, "gender_parity_index", lvl,
                 population=f"Ratio of female to male GAR x100, {lvl} school-age population ({ages} years)")]
    return TableSpec("2.6", "Taux de fréquentation scolaire", 7, cols, sections={section: pop},
                     skip_sections=(skip,), age_group=ages)


def _lit(table, title, sex, pop, ages, nd):
    cats = _LIT + (["Missing"] if nd else [])
    k = len(cats)                                   # ... cats, Total, N, % able to read
    cols = [ecol(i, "literacy_status", category=c, base=k + 1) for i, c in enumerate(cats)]
    cols.append(ecol(k + 2, "literacy_rate", base=k + 1))
    return TableSpec(table, title, k + 3, cols, population=pop, sex=sex, age_group=ages)


SPECS = [
    attain("2.5.1", "Niveau d'instruction de la population des hommes", "male",
           "De facto male household population age 6 and over", _HH, extra=("Don't know",),
           age_group="6+", ext_sections=False),
    attain("2.5.2", "Niveau d'instruction de la population des femmes", "female",
           "De facto female household population age 6 and over", _HH, extra=("Don't know",),
           age_group="6+"),
    _attendance4("ÉCOLE PRIMAIRE", "ÉCOLE SECONDAIRE", _PRI, "primary", "7-12"),
    _attendance4("ÉCOLE SECONDAIRE", "ÉCOLE PRIMAIRE", _SEC, "secondary", "13-18"),
    attain("3.2", "Niveau d’instruction par caractéristiques socio-démographiques", "female",
           "Women age 15-49", _W),
    attain("12.2", "Niveau d’instruction par caractéristiques socio-démographiques", "male",
           "Men age 15-59", _M, age_group="15-59", ext_sections=False),
    _lit("3.3", "Alphabétisation", "female", "Women age 15-49", "15-49", nd=True),
    _lit("12.3", "Alphabétisation", "male", "Men age 15-59", "15-59", nd=False),
]
for _s in SPECS:      # last header line starts "Caractéristique ..." on its own
    _s.header_end = _s.header_end + r"|^caract[ée]ristique\b"

SUBS = [(r"^Ensemble des (?:femmes|hommes) ", "Ensemble ")]


def _drop_mid_table_end(pages):
    """The reader's end marker also sits between 2.6's two level blocks (right
    before "ÉCOLE SECONDAIRE"); drop only that occurrence."""
    out = []
    for pg in pages:
        new = []
        for i, ln in enumerate(pg):
            nxt = pg[i + 1] if i + 1 < len(pg) else ""
            if ln.startswith("Note : (fin du tableau)") and nxt.startswith("ÉCOLE SECONDAIRE"):
                continue
            # "Kidal/Gao/ 77.3 ..." with "Tombouctou" printed on the line BELOW
            if ln == "Tombouctou" and new and new[-1].startswith("Kidal/Gao/ "):
                new[-1] = "Kidal/Gao/Tombouctou " + new[-1][len("Kidal/Gao/ "):]
                continue
            new.append(ln)
        out.append(new)
    return out


def parse(local_path: str):
    pages, mod = health_pages("mali_dhs_2001", local_path)
    return parse_pages(_drop_mid_table_end(pages), SPECS, SURVEY, PERIOD, REFERENCE_PERIOD,
                       subs=SUBS, headings=dict(mod.HEADINGS), wrapped=set(mod.WRAPPED) | {"kidal/gao/"})


PARSERS = {"mali_dhs_2001_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Mali/mali_dhs_2001_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 38.3,
    ("gross_attendance_ratio", "primary", _PRI): 52.0,
    ("net_attendance_ratio", "secondary", _SEC): 10.4,
    ("gross_attendance_ratio", "secondary", _SEC): 12.7,
    ("attainment", "all", "De facto male household population age 6 and over", "male", "No education"): 66.0,
    ("attainment", "all", "De facto female household population age 6 and over", "female", "No education"): 77.0,
    ("attainment", "all", "Women age 15-49", "female", "No education"): 80.0,
    ("attainment", "all", "Men age 15-59", "male", "No education"): 65.7,
    ("literacy_rate", "all", "Women age 15-49", "female"): 10.5,
    ("literacy_rate", "all", "Men age 15-59", "male"): 23.2,
}
