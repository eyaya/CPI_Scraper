"""Equatorial Guinea EDSGE-I 2011 final report -> education rows.

Same retained PDF as the health round (indicators/health/source_data/
Equatorial_Guinea/equatorial_guinea_dhs_2011_final_report.pdf, the copy served
from INEGE's own domain via its Wayback `id_` capture), read in place through
`discover: shared_copy`. Fieldwork 2011 -> period 2011. Spanish report: pages
are read with the health module's own reader and preparation (read_pages,
imported unchanged from indicators/health/parsers/equatorial_guinea_dhs_2011.py),
which rewrites "Cuadro" as "Quadro", converts decimal commas / point-thousands
and normalises the Spanish typography.

Tables (DHS-6 layout, all background characteristics as printed: age,
residence, region (Insular / Continental), wealth quintile):
  2.11.1 / 2.11.2  attainment of the de facto female / male household population
                   age 6+: 6 levels + "No sabe o sin información" + median years
  2.12             net (TNA) and gross (TBA) attendance ratios by sex + GPIs,
                   ESCUELA PRIMARIA (age 6-11) and ESCUELA SECUNDARIA (age 12-16)
  3.2.1 / 3.2.2    attainment of women / men 15-49: 6 levels + median years
  3.3.1 / 3.3.2    literacy of women / men 15-49: distribution + % literate

The men's tables close with "Total 15-49", "50-59" and "Total 15-59": the two
extension rows are read as their own population ("Men age 15-59") through an
inserted section line (SUBS), so "50-59" is an age row, not a wealth quintile;
no figure is changed. Suppressed cells ("*",
fewer than 25 unweighted cases) are not emitted. Category labels stay in
Spanish as printed.

NOT IN THIS ROUND: organised-learning participation, out-of-school and
completion rates (DHS-6 does not tabulate them).
"""
from __future__ import annotations

from indicators.health.parsers.equatorial_guinea_dhs_2011 import HEADINGS as _GQ_HEADINGS
from indicators.health.parsers.equatorial_guinea_dhs_2011 import WRAPPED as _GQ_WRAPPED
from indicators.health.parsers.equatorial_guinea_dhs_2011 import read_pages

from . import _survey_edu as E
from ._survey_edu import TableSpec, ecol

SURVEY = "Equatorial Guinea DHS 2011"
PERIOD = "2011"
REFERENCE_PERIOD = "2011"

_CATS = ["Sin educación", "Primaria incompleta", "Primaria completa", "Secundaria incompleta",
         "Secundaria completa", "Superior"]
_LIT_CATS = ["Escuela secundaria o superior", "Puede leer la frase completa",
             "Puede leer parte de la frase", "No puede leer",
             "Sin tarjeta para el idioma requerido", "Ciega/o o visualmente impedida/o",
             "Sin información"]

_PRI = "De facto household population of primary school age (6-11 years)"
_SEC = "De facto household population of secondary school age (12-16 years)"
_GPI = "Ratio of female to male {r}, {lvl} school-age population ({ages} years)"
_EXT = "Men age 15-59"


def _hh(table, sex, title, pop):
    # 6 levels, No sabe o sin información, Total, N, Median
    cols = [ecol(i, "attainment", category=c, base=8) for i, c in enumerate(_CATS)]
    cols += [ecol(6, "attainment", category="No sabe o sin información", base=8),
             ecol(9, "median_years_schooling", base=8)]
    return TableSpec(table, title, 10, cols, population=pop, sex=sex, age_group="6+")


def _attendance(section, skip, pop, lvl, ages):
    # TNA: H, M, T, IPG | TBA: H, M, T, IPG
    cols = []
    for off, topic, r in ((0, "net_attendance_ratio", "NAR"), (4, "gross_attendance_ratio", "GAR")):
        cols += [ecol(off, topic, lvl, sex="male"), ecol(off + 1, topic, lvl, sex="female"),
                 ecol(off + 2, topic, lvl),
                 ecol(off + 3, "gender_parity_index", lvl,
                      population=_GPI.format(r=r, lvl=lvl, ages=ages))]
    return TableSpec("2.12", "Tasas de asistencia escolar", 8, cols, sections={section: pop},
                     skip_sections=(skip,), age_group=ages)


def _attain(table, sex, who, pop):
    # 6 levels, Total, Median, N
    cols = [ecol(i, "attainment", category=c, base=8) for i, c in enumerate(_CATS)]
    cols.append(ecol(7, "median_years_schooling", base=8))
    return TableSpec(table, f"Educación alcanzada: {who}", 9, cols, population=pop, sex=sex,
                     age_group="15-49",
                     sections={"EXTENDED MEN SAMPLE": _EXT} if sex == "male" else None)


def _literacy(table, sex, who, pop):
    # 7 categories, Total, % literate, N
    cols = [ecol(i, "literacy_status", category=c, base=9) for i, c in enumerate(_LIT_CATS)]
    cols.append(ecol(8, "literacy_rate", base=9))
    return TableSpec(table, f"Alfabetismo: {who}", 10, cols, population=pop, sex=sex,
                     age_group="15-49",
                     sections={"EXTENDED MEN SAMPLE": _EXT} if sex == "male" else None)


SPECS = [
    _hh("2.11.1", "female", "Nivel de educación de la población femenina",
        "De facto female household population age 6 and over"),
    _hh("2.11.2", "male", "Nivel de educación de la población masculina",
        "De facto male household population age 6 and over"),
    _attendance("ESCUELA PRIMARIA", "ESCUELA SECUNDARIA", _PRI, "primary", "6-11"),
    _attendance("ESCUELA SECUNDARIA", "ESCUELA PRIMARIA", _SEC, "secondary", "12-16"),
    _attain("3.2.1", "female", "Mujeres", "Women age 15-49"),
    _attain("3.2.2", "male", "Hombres", "Men age 15-49"),
    _literacy("3.3.1", "female", "Mujeres", "Women age 15-49"),
    _literacy("3.3.2", "male", "Hombres", "Men age 15-49"),
]

SUBS = [
    (r"^Total 15-49 ", "Total "),
    # the men's extension rows: "50-59" then "Total 15-59" (2.11.x prints 50-54 / 55-59)
    (r"^(50-59(?: [\d.]+){9,10})$", r"EXTENDED MEN SAMPLE\nEdad\n\1"),
    (r"^Total 15-59 ", "Total "),
]


def read_edu_pages(path: str) -> list[list[str]]:
    return read_pages(path)


def parse(local_path: str):
    pages = E._apply_subs(read_edu_pages(local_path), SUBS)
    recs = E._records(pages, SPECS, "dhs", _GQ_HEADINGS, _GQ_WRAPPED, None, None)
    df = E.to_education(E._relabel(recs, None), SURVEY, PERIOD, REFERENCE_PERIOD, "dhs")
    ext = df["population"] == _EXT
    df.loc[ext & (df["breakdown"] == "total"), "age_group"] = "15-59"
    return df


PARSERS = {"equatorial_guinea_dhs_2011_edu": parse}
SOURCE_FILE = ("indicators/health/source_data/Equatorial_Guinea/"
               "equatorial_guinea_dhs_2011_final_report.pdf")
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 86.6,
    ("gross_attendance_ratio", "primary", _PRI): 136.8,
    ("net_attendance_ratio", "secondary", _SEC): 43.6,
    ("gross_attendance_ratio", "secondary", _SEC): 72.9,
    ("net_attendance_ratio", "secondary", _SEC, "female"): 45.9,
    ("median_years_schooling", "all", "De facto female household population age 6 and over", "female"): 3.6,
    ("attainment", "all", "De facto female household population age 6 and over", "female", "Sin educación"): 21.2,
    ("attainment", "all", "Women age 15-49", "female", "Sin educación"): 7.8,
    ("median_years_schooling", "all", "Women age 15-49", "female"): 7.0,
    ("attainment", "all", "Men age 15-49", "male", "Sin educación"): 3.8,
    ("median_years_schooling", "all", _EXT, "male"): 8.6,
    ("literacy_rate", "all", "Women age 15-49", "female"): 87.7,
    ("literacy_rate", "all", "Men age 15-49", "male"): 95.0,
    ("literacy_rate", "all", _EXT, "male"): 94.9,
}
