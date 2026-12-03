"""Mozambique MICS 2008 final report (INE) -> tidy health rows.

Official name: "Moçambique - Inquérito de Indicadores Múltiplos 2008"
(MICS3, final report). Conducted by the Instituto Nacional de Estatística
(INE) with technical and financial support from UNICEF. Source: UNICEF's MICS
copy (Portuguese) via its Wayback `id_` capture - the UNICEF MICS FALLBACK
(INE's portal no longer carries it); see sources/mozambique_mics_2008.yaml.
Fieldwork 2008 -> period 2008, survey_type mics.

Layout: Total printed FIRST, group headings on their own lines (sometimes
wrapped: "Área de" / "Residência"), row labels sometimes wrapped ("Maputo" /
"Província 5.4 ..."), thousands with a point ("11.419") and decimals with a
comma (turned into points by the shared reader, lang="pt"). The rows are
rebuilt with parsers/_mics_rows.py (printed rows paired in order with ROWS,
every label word checked); "11.419" is read as 11419 (a percentage is never
printed with three decimals); a cell printed "(74.4" without its closing
bracket gets it back. Rows with no figures at all ("SR/NS * 3 , , , , 0")
are not data rows and are skipped by the reader.

Geography: the 11 provinces (incl. Maputo Cidade) -> breakdown `region`.

Topic notes: DPT3, Sarampo (MCV1), "Todas" (all vaccinations of the table)
-> fully_vaccinated_basic (Quadro 6.2, by card or mother's report). ARI care
sought = children with suspected pneumonia taken to an appropriate provider
(Quadro 6.6, MICS indicator 23). ITN: households WITH CHILDREN UNDER 5
owning at least one ITN (Quadro 6.10b - the report's own population; 6.10a
prints any net only), children 0-59 months who slept under an ITN (6.11).
Facility delivery = "Partos institucionais" (8.3).

NOT IN THIS ROUND: ANC from a skilled provider (8.2a prints ANC at least
once from any provider, and content of care), ANC 4+, ORS (6.4 prints packet
and pre-packaged fluid separately), zinc, low birth weight (5.8 is an
estimate for all births), NMR (indirect), PNC, insurance, anaemia, HIV, MMR.
"""
from __future__ import annotations

import re

from ._mics_rows import rebuild, table_lines
from .mics_report import Col, TableSpec, parse_table, read_mics_pages, to_frame

SURVEY = "Mozambique MICS 2008"
REFERENCE_PERIOD = "2008"
PERIOD = "2008"

_RES = ("Área de Residência", ["Urbano", "Rural"])
_PROV = ("Província", ["Niassa", "Cabo Delgado", "Nampula", "Zambézia", "Tete", "Manica", "Sofala",
                       "Inhambane", "Gaza", "Maputo Província", "Maputo Cidade"])
_SEX = ("Sexo", ["Masculino", "Feminino"])
_AGE_C = ("Idade", ["< 6 meses", "6-11 meses", "12-23 meses", "24-35 meses", "36-47 meses",
                    "48-59 meses"])
_AGE_C11 = ("Idade", ["0-11 meses", "12-23 meses", "24-35 meses", "36-47 meses", "48-59 meses"])
_AGE_W = ("Idade", ["15-19", "20-24", "25-29", "30-34", "35-39", "40-44", "45-49"])
_EDU3 = ["Nunca foi à escola", "Primário", "Secundário +"]
_EDU4 = _EDU3 + ["SR/NS"]
_WQ = ("Quintil de Riqueza", ["Mais baixo", "Segundo", "Médio", "Quarto", "Mais elevado"])

ROWS = {
    "5.1": [_RES, _PROV, _SEX, _AGE_C, ("Educação da Mãe", _EDU4), _WQ],
    "5.3a": [_RES, _PROV, _SEX, ("Educação da Mãe", _EDU3), _WQ],
    "6.2": [_RES, _PROV, _SEX, ("Educação da Mãe", _EDU3), _WQ],
    "6.6": [_RES, _PROV, _SEX, _AGE_C11, ("Educação da Mãe", _EDU3), _WQ],
    "6.10b": [_RES, _PROV, ("Educação do Chefe do AF", _EDU4), _WQ],
    "6.11": [_RES, _PROV, ("Sexo", ["Masculino", "Feminino", "Sem info"]), _AGE_C11, _WQ],
    "8.1": [_RES, _PROV, _AGE_W, ("Número de Filhos ainda Vivos", ["0", "1", "2", "3", "4+"]),
            ("Nível de Educação", _EDU4), _WQ],
    "8.3": [_RES, _PROV, _AGE_W, ("Nível de Educação", _EDU4), _WQ],
}

HEADINGS = {
    "área de residência": "residence",
    "província": "region",
    "sexo": "sex",
    "idade": "age",
    "educação da mãe": "education",
    "nível de educação": "education",
    "educação do chefe do af": "household_head_education",
    "quintil de riqueza": "wealth_quintile",
    "número de filhos ainda vivos": "living_children",
}

FRAG = set("Área de Residência Educação da Mãe Quintil Riqueza".split())

_U5 = "Children under age 5"
_EBF = "Living children age 0-5 months"
_V = "Children age 12-23 months"
_PNEU = "Children under age 5 with suspected pneumonia in the last 2 weeks"
_HH5 = "Households with children under age 5"
_MARRIED = "Currently married women age 15-49"
_W2 = "Women age 15-49 with a live birth in the last 2 years"
_F = dict(sex="female", age_group="15-49")

SPECS = [
    # WAZ <-2, <-3, N | HAZ <-2, <-3, N | WHZ <-2, <-3, >+2, N
    TableSpec("5.1", "Crianças malnutridas", 10,
              [Col(0, "underweight", 2), Col(3, "stunting", 5), Col(6, "wasting", 9),
               Col(8, "overweight", 9)], population=_U5, age_group="0-59 months"),
    # 0-3 m: excl., N | 0-5 m: excl.*, N | 6-9 m: complementary, N | 12-15 m, N | 20-23 m, N
    TableSpec("5.3a", "Amamentação", 10, [Col(2, "exclusive_breastfeeding", 3)],
              population=_EBF, age_group="0-5 months"),
    # BCG, DPT1-3, Polio 0-3, Sarampo, Todas, Nenhuma, % cartão, N
    TableSpec("6.2", "Vacinação no primeiro ano de vida", 13,
              [Col(3, "vaccination_dtp3", 12), Col(8, "vaccination_mcv1", 12),
               Col(9, "fully_vaccinated_basic", 12)], population=_V, age_group="12-23 months"),
    # % ARI, N | 16 sources | any appropriate provider*, N
    TableSpec("6.6", "Procura de cuidados para suspeitas de pneumonia", 20,
              [Col(18, "ari_care_sought", 19)], population=_PNEU, age_group="0-59 months"),
    # % any net, % ITN*, N households with children under 5
    TableSpec("6.10b", "Disponibilidade de redes mosquiteiras tratadas", 3,
              [Col(1, "itn_household_ownership", 2)], population=_HH5),
    # net, ITN**, untreated, unknown, DK, no net, N
    TableSpec("6.11", "Crianças dormindo sob redes mosquiteiras", 7,
              [Col(1, "itn_use_children", 6)], population=_U5, age_group="0-59 months"),
    # none, F.ster, M.ster, pill, IUD, inj, implants, M.condom, F.condom, diaphragm, LAM,
    # periodic abst., withdrawal, other, Total, any modern, any trad., any*, N
    TableSpec("8.1", "Uso de métodos contraceptivos", 19,
              [Col(17, "contraceptive_prevalence_any", 18),
               Col(15, "contraceptive_prevalence_modern", 18)], population=_MARRIED, **_F),
    # doctor, nurse, midwife, TBA, CHW, relative, other, none, Total, skilled*,
    # institutional**, N
    TableSpec("8.3", "Assistência durante o parto", 12,
              [Col(9, "skilled_birth_attendance", 11), Col(10, "facility_delivery", 11)],
              population=_W2, **_F),
]

_THOUSANDS = re.compile(r"(?<!\S)(\(?\d{1,3})\.(\d{3}\)?)(?!\S)")
_OPEN = re.compile(r"(?<!\S)(\(\d+\.\d)(?=\s|$)")


def _prep(lines: list[str]) -> list[str]:
    return [_OPEN.sub(r"\1)", _THOUSANDS.sub(r"\1\2", l)) for l in lines]


def parse(local_path: str):
    raw = read_mics_pages(local_path, lang="pt")
    recs: list[dict] = []
    for spec in SPECS:
        lines = _prep(table_lines(raw, spec.table, rf"^Quadro\s+{re.escape(spec.table)}\s*:\s*\S"))
        page = rebuild(lines, spec.table, spec.title, spec.ncols, ROWS[spec.table], FRAG,
                       total_first=True)
        recs.extend(parse_table([page], spec, HEADINGS))
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type="mics")


PARSERS = {"mozambique_mics_2008": parse}
SOURCE_FILE = ("Mozambique", "mozambique_mics_2008_final_report.pdf")
CHECKS = {
    ("underweight", _U5): 18.3,
    ("stunting", _U5): 43.7,
    ("wasting", _U5): 4.2,
    ("overweight", _U5): 3.6,
    ("exclusive_breastfeeding", _EBF): 36.8,
    ("vaccination_dtp3", _V): 74.1,
    ("vaccination_mcv1", _V): 74.1,
    ("fully_vaccinated_basic", _V): 60.3,
    ("ari_care_sought", _PNEU): 65.4,
    ("itn_household_ownership", _HH5): 30.7,
    ("itn_use_children", _U5): 22.8,
    ("contraceptive_prevalence_any", _MARRIED): 16.2,
    ("contraceptive_prevalence_modern", _MARRIED): 12.2,
    ("skilled_birth_attendance", _W2): 55.3,
    ("facility_delivery", _W2): 58.0,
}
