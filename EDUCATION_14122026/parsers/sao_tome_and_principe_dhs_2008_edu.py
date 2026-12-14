"""São Tomé and Príncipe IDS 2008-09 final report (INE, with MS and ICF Macro) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/
Sao_Tome_and_Principe/sao_tome_and_principe_dhs_2008_final_report.pdf, INE's own
file on ine.st), read in place through `discover: shared_copy`. Fieldwork
2008-2009 -> period 2008, reference_period "2008/09". Portuguese DHS-5 report
with rotated landscape tables: pages are read with the health module's own
reader (read_pages, imported unchanged from
indicators/health/parsers/sao_tome_and_principe_dhs_2008.py), which turns rotated
text upright and converts decimal commas.

Tables (all background characteristics as printed: age, residence, 4 regions,
wealth quintile):
  2.4.1 / 2.4.2  attainment of the de facto female / male household population
                 age 6+: 6 levels + "Não sabe/sem informação" + median years.
                 The column headings extract out of order ("Sem instrução" lands
                 last); the first column is "Sem instrução", as the rows sum
                 (13.6 + 54.4 + 9.4 + 21.8 + 0.2 + 0.5 + 0.1 = 100) and the
                 report's own text (no schooling, women 14%) confirm.
  2.5            net (TLFE) and gross (TBFE) attendance ratios by sex + GPIs,
                 NÍVEL PRIMÁRIO (age 6-11) and NÍVEL SECUNDÁRIO (age 12-17)
  3.2.1 / 3.2.2  attainment of women / men 15-49: 6 levels + median years
  3.3.1 / 3.3.2  literacy of women / men 15-49: distribution + % literate

The men's tables close with "Total 15-49", "Homens 50-59" and "Total dos
homens 15-59": the two extension rows are read as their own population ("Men
age 15-59") through an inserted section line (SUBS); no figure is changed.

NOT IN THIS ROUND: organised-learning participation, out-of-school and
completion rates (DHS-5 does not tabulate them).
"""
from __future__ import annotations

from indicators.health.parsers.sao_tome_and_principe_dhs_2008 import HEADINGS as _ST_HEADINGS
from indicators.health.parsers.sao_tome_and_principe_dhs_2008 import WRAPPED as _ST_WRAPPED
from indicators.health.parsers.sao_tome_and_principe_dhs_2008 import read_pages

from . import _survey_edu as E
from ._survey_edu import TableSpec, ecol

SURVEY = "Sao Tome and Principe DHS 2008"
PERIOD = "2008"
REFERENCE_PERIOD = "2008/09"

_HDR = r"^sociodemogr"
_HH_CATS = ["Sem instrução", "Primário incompleto", "Primário completo", "Secundário incompleto",
            "Secundário completo", "Superior"]
_RESP_CATS = ["Nenhum"] + _HH_CATS[1:]
_LIT_CATS = ["Nível secundário ou mais", "Pode ler a frase inteira", "Pode ler uma parte da frase",
             "Não sabe ler", "Cega/problemas de visão", "Sem informação"]

_PRI = "De facto household population of primary school age (6-11 years)"
_SEC = "De facto household population of secondary school age (12-17 years)"
_GPI = "Ratio of female to male {r}, {lvl} school-age population ({ages} years)"
_EXT = "Men age 15-59"


def _hh(table, sex, pop):
    # 6 levels, Não sabe/sem informação, Total, N, Median
    cols = [ecol(i, "attainment", category=c, base=8) for i, c in enumerate(_HH_CATS)]
    cols += [ecol(6, "attainment", category="Não sabe/sem informação", base=8),
             ecol(9, "median_years_schooling", base=8)]
    return TableSpec(table, "Nível de instrução da população dos agregados familiares", 10,
                     cols, population=pop, sex=sex, age_group="6+", header_end=_HDR)


def _attendance(section, skip, pop, lvl, ages):
    cols = []
    for off, topic, r in ((0, "net_attendance_ratio", "NAR"), (4, "gross_attendance_ratio", "GAR")):
        cols += [ecol(off, topic, lvl, sex="male"), ecol(off + 1, topic, lvl, sex="female"),
                 ecol(off + 2, topic, lvl),
                 ecol(off + 3, "gender_parity_index", lvl,
                      population=_GPI.format(r=r, lvl=lvl, ages=ages))]
    return TableSpec("2.5", "Taxa de frequência escolar", 8, cols, sections={section: pop},
                     skip_sections=(skip,), age_group=ages, header_end=_HDR)


def _resp(table, title, cats, topic2, sex, pop):
    # 6 categories, Total, (median | % literate), N
    dist = "attainment" if topic2 == "median_years_schooling" else "literacy_status"
    cols = [ecol(i, dist, category=c, base=8) for i, c in enumerate(cats)]
    cols.append(ecol(7, topic2, base=8))
    return TableSpec(table, title, 9, cols, population=pop, sex=sex, age_group="15-49",
                     header_end=_HDR,
                     sections={"EXTENDED MEN SAMPLE": _EXT} if sex == "male" else None)


SPECS = [
    _hh("2.4.1", "female", "De facto female household population age 6 and over"),
    _hh("2.4.2", "male", "De facto male household population age 6 and over"),
    _attendance("NÍVEL PRIMÁRIO", "NÍVEL SECUNDÁRIO", _PRI, "primary", "6-11"),
    _attendance("NÍVEL SECUNDÁRIO", "NÍVEL PRIMÁRIO", _SEC, "secondary", "12-17"),
    _resp("3.2.1", "Nível de instrução: Mulheres", _RESP_CATS, "median_years_schooling",
          "female", "Women age 15-49"),
    _resp("3.2.2", "Nível de instrução: Homens", _RESP_CATS, "median_years_schooling",
          "male", "Men age 15-49"),
    _resp("3.3.1", "Alfabetização: Mulheres", _LIT_CATS, "literacy_rate", "female",
          "Women age 15-49"),
    _resp("3.3.2", "Alfabetização : Homens", _LIT_CATS, "literacy_rate", "male", "Men age 15-49"),
]

SUBS = [
    # Quadro 2.5's footnote is not one the engine knows as a table end
    (r"^(1 A taxa líquida de frequência escolar \(TLFE\))", r"Nota: \1"),
    (r"^Total 15-49 ", "Total "),
    (r"^Homens (50-59 )", r"EXTENDED MEN SAMPLE\nGrupo etário\n\1"),
    (r"^Total dos homens 15-59 ", "Total "),
]


def read_edu_pages(path: str) -> list[list[str]]:
    return read_pages(path)


def parse(local_path: str):
    pages = E._apply_subs(read_edu_pages(local_path), SUBS)
    recs = E._records(pages, SPECS, "dhs", _ST_HEADINGS, _ST_WRAPPED, None, None)
    df = E.to_education(E._relabel(recs, None), SURVEY, PERIOD, REFERENCE_PERIOD, "dhs")
    ext = df["population"] == _EXT
    df.loc[ext & (df["breakdown"] == "total"), "age_group"] = "15-59"
    return df


PARSERS = {"sao_tome_and_principe_dhs_2008_edu": parse}
SOURCE_FILE = ("indicators/health/source_data/Sao_Tome_and_Principe/"
               "sao_tome_and_principe_dhs_2008_final_report.pdf")
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 85.3,
    ("gross_attendance_ratio", "primary", _PRI): 127.0,
    ("net_attendance_ratio", "secondary", _SEC): 32.9,
    ("gross_attendance_ratio", "secondary", _SEC): 56.2,
    ("gender_parity_index", "primary", _GPI.format(r="NAR", lvl="primary", ages="6-11")): 0.99,
    ("attainment", "all", "De facto female household population age 6 and over", "female",
     "Sem instrução"): 13.6,
    ("median_years_schooling", "all", "De facto female household population age 6 and over",
     "female"): 3.6,
    ("median_years_schooling", "all", "De facto male household population age 6 and over",
     "male"): 3.9,
    ("attainment", "all", "Women age 15-49", "female", "Nenhum"): 5.9,
    ("median_years_schooling", "all", "Men age 15-49", "male"): 5.5,
    ("median_years_schooling", "all", _EXT, "male"): 5.3,
    ("literacy_rate", "all", "Women age 15-49", "female"): 85.0,
    ("literacy_rate", "all", "Men age 15-49", "male"): 93.8,
    ("literacy_rate", "all", _EXT, "male"): 93.3,
}
