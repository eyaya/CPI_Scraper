"""Angola IIMS 2015-16 final report (INE, with MINSA and ICF) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Angola/
angola_dhs_2015_final_report.pdf, INE Angola's own file on ine.gov.ao), read in
place through `discover: shared_copy`. Fieldwork 2015-2016 -> period 2015,
reference_period "2015/16". Portuguese report with point-thousands: pages are read
with the health module's own reader and preparation (read_pages + _prep, imported
unchanged from indicators/health/parsers/angola_dhs_2015.py).

Tables (DHS-7 layout; age, residence, 18 provinces, socio-economic quintile):
  3.2.1 / 3.2.2  attainment of women / men 15-49 ("Frequência escolar"): 6 levels
                 + median years
  3.3.1 / 3.3.2  literacy of women / men 15-49: distribution + % literate

Typography handled in SUBS (no figure is changed): a median printed "-" (more
than half with no schooling) -> "na"; the men's tables close with "Total 15-49",
"50-54" and "Total 15-54" -- the two extension rows are read as their own
population ("Men age 15-54"). Category labels are kept in Portuguese as printed.

NOT IN THIS ROUND: this report prints no household-population attainment, no
attendance ratios and no organised-learning table (chapter 2 has none).
"""
from __future__ import annotations

from indicators.health.parsers.angola_dhs_2015 import HEADINGS as _AO_HEADINGS
from indicators.health.parsers.angola_dhs_2015 import WRAPPED as _AO_WRAPPED
from indicators.health.parsers.angola_dhs_2015 import _prep, read_pages

from . import _survey_edu as E
from ._survey_edu import TableSpec, ecol

SURVEY = "Angola DHS 2015"
PERIOD = "2015"
REFERENCE_PERIOD = "2015/16"

_HDR = r"^(caracter[íi]sticas\s+)?seleccionadas\b(?!\s*,)"
_ATT_CATS = ["Nenhum", "Primário, não completado", "Primário, completado",
             "Secundário, não completado", "Secundário, completado", "Superior"]
_LIT_CATS = ["Ensino superior", "Leu toda a frase", "Leu parte da frase", "Não conseguiu ler",
             "Não tem cartão no idioma requerido", "Cego/invisual"]
_EXT = "Men age 15-54"


def _resp(table, title, cats, topic2, sex, pop):
    # 6 categories, Total, (median | % literate), N
    dist = "attainment" if topic2 == "median_years_schooling" else "literacy_status"
    cols = [ecol(i, dist, category=c, base=8) for i, c in enumerate(cats)]
    cols.append(ecol(7, topic2, base=8))
    return TableSpec(table, title, 9, cols, population=pop, sex=sex, age_group="15-49",
                     sections={"EXTENDED MEN SAMPLE": _EXT} if sex == "male" else None,
                     header_end=_HDR)


SPECS = [
    _resp("3.2.1", "Frequência escolar: Mulheres", _ATT_CATS, "median_years_schooling",
          "female", "Women age 15-49"),
    _resp("3.2.2", "Frequência escolar: Homens", _ATT_CATS, "median_years_schooling",
          "male", "Men age 15-49"),
    _resp("3.3.1", "Alfabetismo: Mulheres", _LIT_CATS, "literacy_rate", "female",
          "Women age 15-49"),
    _resp("3.3.2", "Alfabetismo: Homens", _LIT_CATS, "literacy_rate", "male", "Men age 15-49"),
]

SUBS = [
    (r"(?<= 100\.0) - (?=\d+$)", " na "),
    (r"^Total 15[–-]49 ", "Total "),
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


PARSERS = {"angola_dhs_2015_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Angola/angola_dhs_2015_final_report.pdf"
CHECKS = {
    ("attainment", "all", "Women age 15-49", "female", "Nenhum"): 22.1,
    ("median_years_schooling", "all", "Women age 15-49", "female"): 4.9,
    ("attainment", "all", "Men age 15-49", "male", "Nenhum"): 7.5,
    ("median_years_schooling", "all", "Men age 15-49", "male"): 7.2,
    ("median_years_schooling", "all", _EXT, "male"): 7.2,
    ("literacy_rate", "all", "Women age 15-49", "female"): 58.1,
    ("literacy_rate", "all", "Men age 15-49", "male"): 83.9,
    ("literacy_rate", "all", _EXT, "male"): 84.1,
}
