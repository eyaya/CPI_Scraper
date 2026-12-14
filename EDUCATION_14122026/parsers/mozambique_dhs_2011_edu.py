"""Mozambique IDS 2011 final report (INE, with MISAU and ICF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Mozambique/
mozambique_ids_2011_relatorio_final.pdf, a Wayback capture of INE's own file),
read in place through `discover: shared_copy`. Fieldwork 2011 -> period 2011.
Portuguese report: pages are read with the health module's own word-grouping
reader and page preparation (indicators/health/parsers/mozambique_dhs_2011.py
read_pages, imported unchanged), which converts decimal commas.

Tables (DHS-6 layout, all background characteristics as printed: age,
residence, 11 provinces, wealth quintile):
  2.12.1 / 2.12.2  attainment of the de facto female / male household population
                   age 6+: 6 levels + "Não sabe/sem informação" + median years
                   ("Média de anos completados" -- a MEDIAN: it is 0.0 wherever
                   half or more have no completed year, which a mean cannot be)
  2.13             net (TLF) and gross (TBF) attendance ratios by sex + their
                   GPIs, ENSINO PRIMÁRIO (age 6-12) and ENSINO SECUNDÁRIO (13-17)
  3.2.1 / 3.2.2    attainment of women / men 15-49: 6 levels + median years
  3.3.1 / 3.3.2    literacy of women / men 15-49: distribution + % literate

Category labels are kept in Portuguese as printed (2.12's sixth level is
printed "Secundário e mais"). The men's tables close with "Total 15-49",
"50-64", "Total 15-64": "Total 15-49" is the Total, and the two extension rows
are read under their own population ("Men age 15-64") via an inserted section.

NOT IN THIS ROUND: Quadro 2.11 (attendance by survival of parents -- an
orphanhood indicator); out-of-school and completion rates (not tabulated).
"""
from __future__ import annotations

from indicators.health.parsers.mozambique_dhs_2011 import HEADINGS as _MZ_HEADINGS
from indicators.health.parsers.mozambique_dhs_2011 import WRAPPED as _MZ_WRAPPED
from indicators.health.parsers.mozambique_dhs_2011 import _HDR, read_pages

from . import _survey_edu as E
from ._survey_edu import TableSpec, ecol

SURVEY = "Mozambique DHS 2011"
PERIOD = "2011"
REFERENCE_PERIOD = "2011"

_HH_CATS = ["Nenhum", "Primário não completo", "Primário completo", "Secundário não completo",
            "Secundário completo", "Secundário e mais"]
_RESP_CATS = ["Nenhum", "Primário não completado", "Primário completado",
              "Secundário não completado", "Secundário completado", "Superior"]
_LIT_CATS = ["Secundário ou mais", "Leu toda a frase", "Só leu parte da frase",
             "Não consegue ler", "Não tem cartão do idioma", "Cego/deficiente visual"]

_PRI = "De facto household population of primary school age (6-12 years)"
_SEC = "De facto household population of secondary school age (13-17 years)"
_GPI = "Ratio of female to male {r}, {lvl} school-age population ({ages} years)"
_EXT = "Men age 15-64"
_HH_F = "De facto female household population age 6 and over"
_HH_M = "De facto male household population age 6 and over"


def _hh(table, sex, title, pop):
    # 6 levels, Não sabe/sem informação, Total, N, median years
    cols = [ecol(i, "attainment", category=c, base=8) for i, c in enumerate(_HH_CATS)]
    cols += [ecol(6, "attainment", category="Não sabe/sem informação", base=8),
             ecol(9, "median_years_schooling", base=8)]
    return TableSpec(table, title, 10, cols, population=pop, sex=sex, age_group="6+",
                     header_end=_HDR)


def _attendance(section, skip, pop, lvl, ages):
    cols = []
    for off, topic, r in ((0, "net_attendance_ratio", "NAR"), (4, "gross_attendance_ratio", "GAR")):
        cols += [ecol(off, topic, lvl, sex="male"), ecol(off + 1, topic, lvl, sex="female"),
                 ecol(off + 2, topic, lvl),
                 ecol(off + 3, "gender_parity_index", lvl,
                      population=_GPI.format(r=r, lvl=lvl, ages=ages))]
    return TableSpec("2.13", "Taxas de frequência escolar", 8, cols, sections={section: pop},
                     skip_sections=(skip,), age_group=ages, header_end=_HDR)


def _resp(table, sex, who, pop):
    # 6 levels, Total, median years, N
    cols = [ecol(i, "attainment", category=c, base=8) for i, c in enumerate(_RESP_CATS)]
    cols.append(ecol(7, "median_years_schooling", base=8))
    return TableSpec(table, f"Frequência escolar: {who}", 9, cols, population=pop, sex=sex,
                     age_group="15-49", header_end=_HDR,
                     sections={"EXTENDED MEN SAMPLE": _EXT} if sex == "male" else None)


def _lit(table, sex, who, pop):
    # 6 categories, Total, % literate, N
    cols = [ecol(i, "literacy_status", category=c, base=8) for i, c in enumerate(_LIT_CATS)]
    cols.append(ecol(7, "literacy_rate", base=8))
    return TableSpec(table, f"Alfabetismo: {who}", 9, cols, population=pop, sex=sex,
                     age_group="15-49", header_end=_HDR,
                     sections={"EXTENDED MEN SAMPLE": _EXT} if sex == "male" else None)


SPECS = [
    _hh("2.12.1", "female", "Atendimento escolar da população feminina", _HH_F),
    _hh("2.12.2", "male", "Atendimento escolar da população masculina", _HH_M),
    _attendance("ENSINO PRIMÁRIO", "ENSINO SECUNDÁRIO", _PRI, "primary", "6-12"),
    _attendance("ENSINO SECUNDÁRIO", "ENSINO PRIMÁRIO", _SEC, "secondary", "13-17"),
    _resp("3.2.1", "female", "Mulheres", "Women age 15-49"),
    _resp("3.2.2", "male", "Homens", "Men age 15-49"),
    _lit("3.3.1", "female", "Mulher", "Women age 15-49"),
    _lit("3.3.2", "male", "Homens", "Men age 15-49"),
]

SUBS = [
    (r"^Total 15-49 ", "Total "),
    (r"^(50-64(?: \S+){9})$", r"EXTENDED MEN SAMPLE\nIdade\n\1"),
    (r"^Total 15-64 ", "Total "),
]


def parse(local_path: str):
    pages = E._apply_subs(read_pages(local_path), SUBS)
    recs = E._records(pages, SPECS, "dhs", _MZ_HEADINGS, _MZ_WRAPPED, None, None)
    df = E.to_education(E._relabel(recs, None), SURVEY, PERIOD, REFERENCE_PERIOD, "dhs")
    ext = df["population"] == _EXT
    df.loc[ext & (df["breakdown"] == "total"), "age_group"] = "15-64"
    return df


PARSERS = {"mozambique_dhs_2011_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Mozambique/mozambique_ids_2011_relatorio_final.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 77.1,
    ("gross_attendance_ratio", "primary", _PRI): 121.0,
    ("net_attendance_ratio", "secondary", _SEC): 23.7,
    ("gross_attendance_ratio", "secondary", _SEC): 34.5,
    ("net_attendance_ratio", "primary", _PRI, "female"): 77.1,
    ("gender_parity_index", "secondary", _GPI.format(r="NAR", lvl="secondary", ages="13-17")): 0.9,
    ("attainment", "all", _HH_F, "female", "Nenhum"): 32.8,
    ("median_years_schooling", "all", _HH_F, "female"): 1.2,
    ("median_years_schooling", "all", _HH_M, "male"): 2.8,
    ("attainment", "all", "Women age 15-49", "female", "Nenhum"): 31.2,
    ("median_years_schooling", "all", "Women age 15-49", "female"): 2.8,
    ("attainment", "all", "Men age 15-49", "male", "Nenhum"): 12.8,
    ("literacy_rate", "all", "Women age 15-49", "female"): 40.2,
    ("literacy_rate", "all", "Men age 15-49", "male"): 69.9,
    ("literacy_rate", "all", _EXT, "male"): 67.8,
}
