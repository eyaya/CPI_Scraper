"""Angola IIMS 2023-24 final report (INE, with MINSA and ICF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Angola/
angola_dhs_2023_final_report.pdf, INE Angola's own file on ine.gov.ao), read in
place through `discover: shared_copy`. Fieldwork August 2023 - January 2024 ->
period 2023, reference_period "2023/24". Portuguese report with THOUSANDS
printed with a point ("4.589"): pages are read with the health module's own
reader and preparation (read_pages + _prep, imported unchanged from
indicators/health/parsers/angola_dhs_2023.py), which joins point-thousands
before the decimal-comma rule and drops the vertical chapter tab.

Tables (DHS-8 layout, all background characteristics as printed: age, residence,
18 provinces, wealth quintile):
  2.12.1 / 2.12.2  attainment of the de facto female / male household population
                   age 6+: 6 levels + "Não sabe" + median years completed
  2.14             net (TLF) and gross (TBF) attendance ratios by sex + GPIs, ENSINO
                   PRIMÁRIO (age 6-11) and ENSINO SECUNDÁRIO (age 12-18) sections
  2.15             participation in organised learning (adjusted TLF) at age 5 + the
                   distribution by what the child attends
  3.2.1 / 3.2.2    attainment of women / men 15-49: 6 levels + median years
  3.3.1 / 3.3.2    literacy of women / men 15-49: distribution + % literate

Typography handled in SUBS (no figure is changed): a median printed "-" (more
than half with no schooling, e.g. the poorest quintile of women) -> "na"; the
men's tables close with "Total 15–49", "50–54", "Total 15–54" -- "Total
15–49" is the Total and the two extension rows are read as their own
population ("Men age 15-54"); Quadro 2.15's footnote is marked as a note so the
table ends there. Category labels are kept in Portuguese as printed.

NOT IN THIS ROUND: Quadro 2.13 (school type and school meals -- not an
education indicator of the schema); out-of-school, completion and learning
outcomes (not tabulated).
"""
from __future__ import annotations

from indicators.health.parsers.angola_dhs_2023 import HEADINGS as _AO_HEADINGS
from indicators.health.parsers.angola_dhs_2023 import WRAPPED as _AO_WRAPPED
from indicators.health.parsers.angola_dhs_2023 import _prep, read_pages

from . import _survey_edu as E
from ._survey_edu import TableSpec, ecol

SURVEY = "Angola DHS 2023"
PERIOD = "2023"
REFERENCE_PERIOD = "2023/24"

_HDR = r"^(caracter[íi]sticas\s+)?seleccionadas\b(?!\s*,)"

_HH_CATS = ["Nenhum", "Primário não completado", "Ensino primário completado",
            "Secundário não completado", "Ensino secundário completado", "Superior"]
_RESP_CATS = ["Nenhum", "Primário não concluído", "Ensino primário concluído",
              "Secundário não concluído", "Ensino secundário concluído", "Superior"]
_LIT_CATS = ["Ensino superior", "Consegue ler uma frase inteira",
             "Consegue ler parte de uma frase", "Não sabe ler nenhuma parte da frase",
             "Sem cartão com a língua necessária", "Cego/deficiência visual"]

_PRI = "De facto household population of primary school age (6-11 years)"
_SEC = "De facto household population of secondary school age (12-18 years)"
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
    return TableSpec("2.14", "Taxas de frequência escolar", 8, cols, sections={section: pop},
                     skip_sections=(skip,), age_group=ages, header_end=_HDR)


def _resp(table, title, cats, topic2, sex, pop):
    # 6 categories, Total, (median | % literate), N
    dist = "attainment" if topic2 == "median_years_schooling" else "literacy_status"
    cols = [ecol(i, dist, category=c, base=8) for i, c in enumerate(cats)]
    cols.append(ecol(7, topic2, base=8))
    return TableSpec(table, title, 9, cols, population=pop, sex=sex, age_group="15-49",
                     sections={"EXTENDED MEN SAMPLE": _EXT} if sex == "male" else None,
                     header_end=_HDR)


SPECS = [
    _hh_attainment("2.12.1", "female", "Nível de ensino da população feminina",
                   "De facto female household population age 6 and over"),
    _hh_attainment("2.12.2", "male", "Nível de ensino da população masculina",
                   "De facto male household population age 6 and over"),
    _attendance("ENSINO PRIMÁRIO", "ENSINO SECUNDÁRIO", _PRI, "primary", "6-11"),
    _attendance("ENSINO SECUNDÁRIO", "ENSINO PRIMÁRIO", _SEC, "secondary", "12-18"),
    # ECE programme, Primary, Neither, Total, Adjusted TLF, N
    TableSpec("2.15", "Taxa de participação na aprendizagem organizada", 6,
              [ecol(0, "current_attendance", category="Um programa de educação infantil", base=5),
               ecol(1, "current_attendance", category="Ensino primário", base=5),
               ecol(2, "current_attendance",
                    category="Nem um programa de educação infantil nem o ensino primário", base=5),
               ecol(4, "early_learning_participation", "pre_primary", base=5)],
              population=_ECE, age_group="5", header_end=_HDR),
    _resp("3.2.1", "Nível de escolaridade: Mulheres", _RESP_CATS, "median_years_schooling",
          "female", "Women age 15-49"),
    _resp("3.2.2", "Nível de escolaridade: Homens", _RESP_CATS, "median_years_schooling",
          "male", "Men age 15-49"),
    _resp("3.3.1", "Alfabetismo: Mulheres", _LIT_CATS, "literacy_rate", "female",
          "Women age 15-49"),
    _resp("3.3.2", "Alfabetismo: Homens", _LIT_CATS, "literacy_rate", "male", "Men age 15-49"),
]

SUBS = [
    # median omitted (printed "-": more than half completed no schooling)
    (r"(?<= 100\.0) - (?=\d+$)", " na "),
    (r"^(1 A taxa líquida de frequência escolar \(TAL\) ajustada)", r"Nota: \1"),
    (r"^Total 15[–-]49 ", "Total "),
    # the men's extension row has 9 numbers (the 2.12 age rows have 10)
    (r"^(50[–-]54(?: [\d.]+){9})$", r"EXTENDED MEN SAMPLE\nIdade\n\1"),
    (r"^Total 15[–-]54 ", "Total "),
]


def read_edu_pages(path: str) -> list[list[str]]:
    return _prep(read_pages(path))


def parse(local_path: str):
    pages = E._apply_subs(read_edu_pages(local_path), SUBS)
    recs = E._records(pages, SPECS, "dhs", _AO_HEADINGS, _AO_WRAPPED, None, None)
    df = E.to_education(E._relabel(recs, None), SURVEY, PERIOD, REFERENCE_PERIOD, "dhs")
    ext = df["population"] == _EXT
    df.loc[ext & (df["breakdown"] == "total"), "age_group"] = "15-54"
    return df


PARSERS = {"angola_dhs_2023_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Angola/angola_dhs_2023_final_report.pdf"
CHECKS = {
    ("net_attendance_ratio", "primary", _PRI): 66.2,
    ("gross_attendance_ratio", "primary", _PRI): 105.1,
    ("net_attendance_ratio", "secondary", _SEC): 39.7,
    ("gross_attendance_ratio", "secondary", _SEC): 54.7,
    ("net_attendance_ratio", "primary", _PRI, "male"): 66.3,
    ("early_learning_participation", "pre_primary", _ECE): 32.9,
    ("median_years_schooling", "all", "De facto female household population age 6 and over", "female"): 3.3,
    ("median_years_schooling", "all", "De facto male household population age 6 and over", "male"): 4.8,
    ("attainment", "all", "Women age 15-49", "female", "Nenhum"): 18.2,
    ("attainment", "all", "Men age 15-49", "male", "Nenhum"): 8.0,
    ("literacy_rate", "all", "Women age 15-49", "female"): 64.6,
    ("literacy_rate", "all", "Men age 15-49", "male"): 86.7,
    ("literacy_rate", "all", _EXT, "male"): 86.4,
}
