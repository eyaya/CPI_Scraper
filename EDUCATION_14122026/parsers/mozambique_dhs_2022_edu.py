"""Mozambique IDS 2022-23 final report (INE, with MISAU and ICF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Mozambique/
mozambique_ids_2022_23_relatorio_final.pdf, INE's own file), read in place
through `discover: shared_copy`. Fieldwork 2022-2023 -> period 2022,
reference_period "2022/23". Portuguese report: read with lang="pt" and the
health module's page preparation (drops "Continua..." markers, normalises
"Notas:"), imported unchanged from indicators/health/parsers/mozambique_dhs_2022.py.

Tables (DHS-8 layout, all background characteristics as printed):
  2.11.1 / 2.11.2  attainment of the de facto female / male household population
                   age 6+: 6 levels + "Não sabe" + median years completed
  2.12             net (TLF) and gross (TBF) attendance ratios by sex + GPIs, ENSINO
                   PRIMÁRIO (age 6-12) and ENSINO SECUNDÁRIO (age 13-17) sections
  2.13             participation in organised learning (adjusted TLF) at age 5 + the
                   distribution by what the child attends
  3.2.1 / 3.2.2    attainment of women / men 15-49: 6 levels + median years
  3.3.1 / 3.3.2    literacy of women / men 15-49: distribution + % literate

Typography handled in SUBS (no figure is changed): the men's tables close with
"Total 15–49", "50–54", "Total 15–54" -- "Total 15–49" is the Total and the
two extension rows are read as their own population ("Men age 15-54", via an
inserted section line). Category labels are kept in Portuguese as printed;
age 15-24 is printed beside 15-19 / 20-24 and kept as its own row.

NOT IN THIS ROUND: out-of-school, completion and learning-outcome rates (DHS-8
does not tabulate them).
"""
from __future__ import annotations

from indicators.health.parsers import dhs_report as _dhs
from indicators.health.parsers.mozambique_dhs_2022 import HEADINGS as _MZ_HEADINGS
from indicators.health.parsers.mozambique_dhs_2022 import WRAPPED as _MZ_WRAPPED
from indicators.health.parsers.mozambique_dhs_2022 import _HDR, _prepare

from . import _survey_edu as E
from ._survey_edu import TableSpec, ecol

SURVEY = "Mozambique DHS 2022"
PERIOD = "2022"
REFERENCE_PERIOD = "2022/23"

_HH_CATS = ["Sem instrução", "Primário não completo", "Ensino primário concluído",
            "Secundário não completo", "Ensino secundário concluído", "Superior"]
_RESP_CATS = ["Nunca frequentou", "Primário não completado", "Primário concluído",
              "Secundário não concluído", "Secundário completado", "Superior"]
_LIT_CATS = ["Ensino superior ao secundário", "Consegue ler uma frase inteira",
             "Consegue ler parte de uma frase", "Não sabe ler nenhuma parte da frase",
             "Sem cartão com a língua necessária", "Cego/com incapacidade visual"]

_PRI = "De facto household population of primary school age (6-12 years)"
_SEC = "De facto household population of secondary school age (13-17 years)"
_GPI = "Ratio of female to male {r}, {lvl} school-age population ({ages} years)"
_ECE = ("Children age 5 at the beginning of the school year "
        "(1 year younger than the official primary school entry age)")
_EXT = "Men age 15-54"


def _hh_attainment(table, sex, title, pop):
    # 6 levels, Não sabe, Total, N, Median
    cols = [ecol(i, "attainment", category=c, base=8) for i, c in enumerate(_HH_CATS)]
    cols += [ecol(6, "attainment", category="Não sabe", base=8),
             ecol(9, "median_years_schooling", base=8)]
    return TableSpec(table, title, 10, cols, population=pop, sex=sex, age_group="6+",
                     header_end=_HDR)


def _attendance(section, skip, pop, lvl, ages):
    # TLF: M, F, T, IPG | TBF: M, F, T, IPG
    cols = []
    for off, topic, r in ((0, "net_attendance_ratio", "NAR"), (4, "gross_attendance_ratio", "GAR")):
        cols += [ecol(off, topic, lvl, sex="male"), ecol(off + 1, topic, lvl, sex="female"),
                 ecol(off + 2, topic, lvl),
                 ecol(off + 3, "gender_parity_index", lvl,
                      population=_GPI.format(r=r, lvl=lvl, ages=ages))]
    return TableSpec("2.12", "Taxas de frequência escolar", 8, cols, sections={section: pop},
                     skip_sections=(skip,), age_group=ages, header_end=_HDR)


def _resp_attainment(table, sex, who, pop):
    # 6 levels, Total, Median, N
    cols = [ecol(i, "attainment", category=c, base=8) for i, c in enumerate(_RESP_CATS)]
    cols.append(ecol(7, "median_years_schooling", base=8))
    return TableSpec(table, f"Nível de escolaridade: {who}", 9, cols, population=pop,
                     sex=sex, age_group="15-49",
                     sections={"EXTENDED MEN SAMPLE": _EXT} if sex == "male" else None,
                     header_end=_HDR)


def _literacy(table, sex, who, pop):
    # 6 categories, Total, % literate, N
    cols = [ecol(i, "literacy_status", category=c, base=8) for i, c in enumerate(_LIT_CATS)]
    cols.append(ecol(7, "literacy_rate", base=8))
    return TableSpec(table, f"Alfabetismo: {who}", 9, cols, population=pop, sex=sex,
                     age_group="15-49",
                     sections={"EXTENDED MEN SAMPLE": _EXT} if sex == "male" else None,
                     header_end=_HDR)


SPECS = [
    _hh_attainment("2.11.1", "female", "Nível de ensino da população feminina",
                   "De facto female household population age 6 and over"),
    _hh_attainment("2.11.2", "male", "Nível de ensino da população masculina",
                   "De facto male household population age 6 and over"),
    _attendance("ENSINO PRIMÁRIO", "ENSINO SECUNDÁRIO", _PRI, "primary", "6-12"),
    _attendance("ENSINO SECUNDÁRIO", "ENSINO PRIMÁRIO", _SEC, "secondary", "13-17"),
    # ECE programme, Primary, Neither, Total, Adjusted TLF, N
    TableSpec("2.13", "Taxa de participação na aprendizagem organizada", 6,
              [ecol(0, "current_attendance", category="Um programa de educação infantil", base=5),
               ecol(1, "current_attendance", category="Ensino primário", base=5),
               ecol(2, "current_attendance",
                    category="Nenhum programa de educação infantil nem o ensino primário", base=5),
               ecol(4, "early_learning_participation", "pre_primary", base=5)],
              population=_ECE, age_group="5", header_end=_HDR),
    _resp_attainment("3.2.1", "female", "Mulheres", "Women age 15-49"),
    _resp_attainment("3.2.2", "male", "Homens", "Men age 15-49"),
    _literacy("3.3.1", "female", "Mulheres", "Women age 15-49"),
    _literacy("3.3.2", "male", "Homens", "Men age 15-49"),
]

SUBS = [
    # Quadro 2.13's footnote is not one the engine knows as a table end
    (r"^(1 A taxa líquida de frequência escolar \(TLF\) ajustada)", r"Nota: \1"),
    (r"^Total 15[–-]49 ", "Total "),
    # the men's extension row has 9 numbers (the 2.11 age rows have 10)
    (r"^(50[–-]54(?: [\d.]+){9})$", r"EXTENDED MEN SAMPLE\nGrupo de idade\n\1"),
    (r"^Total 15[–-]54 ", "Total "),
]


def parse(local_path: str):
    pages = [_prepare(p) for p in _dhs.read_pdf_lines(local_path, lang="pt")]
    pages = E._apply_subs(pages, SUBS)
    recs = E._records(pages, SPECS, "dhs", _MZ_HEADINGS, _MZ_WRAPPED, None, None)
    df = E.to_education(E._relabel(recs, None), SURVEY, PERIOD, REFERENCE_PERIOD, "dhs")
    ext = df["population"] == _EXT
    df.loc[ext & (df["breakdown"] == "total"), "age_group"] = "15-54"
    return df


PARSERS = {"mozambique_dhs_2022_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Mozambique/mozambique_ids_2022_23_relatorio_final.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 70.0,
    ("gross_attendance_ratio", "primary", _PRI): 92.5,
    ("net_attendance_ratio", "secondary", _SEC): 30.9,
    ("gross_attendance_ratio", "secondary", _SEC): 45.7,
    ("net_attendance_ratio", "primary", _PRI, "female"): 70.5,
    ("early_learning_participation", "pre_primary", _ECE): 32.3,
    ("median_years_schooling", "all", "De facto female household population age 6 and over", "female"): 2.4,
    ("median_years_schooling", "all", "De facto male household population age 6 and over", "male"): 3.4,
    ("attainment", "all", "Women age 15-49", "female", "Nunca frequentou"): 26.7,
    ("attainment", "all", "Men age 15-49", "male", "Nunca frequentou"): 10.6,
    ("literacy_rate", "all", "Women age 15-49", "female"): 46.6,
    ("literacy_rate", "all", "Men age 15-49", "male"): 68.5,
    ("literacy_rate", "all", _EXT, "male"): 68.1,
}
