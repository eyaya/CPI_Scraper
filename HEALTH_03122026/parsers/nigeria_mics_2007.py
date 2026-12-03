"""Nigeria MICS 2007 final report (NBS) -> tidy health rows.

Official name: "Nigeria Multiple Indicator Cluster Survey 2007, Final Report"
(MICS3). National Bureau of Statistics (NBS) with UNICEF. Source: UNICEF's
MICS copy via its Wayback `id_` capture - the UNICEF MICS FALLBACK (the
nigerianstat.gov.ng library carries the 2011 and later MICS reports, not
2007); see sources/nigeria_mics_2007.yaml. Fieldwork 2007 -> period 2007.

The tables are in the annex; group headings printed beside the first row
("Sex Male", "Wealth / index / quintiles"), Total last, thousands with a
comma ("5,990"; joined before the cells are read). Tables split over two
pages: CH.2 and RH.1 print "(Cont'd)" on the second page (states first, the
other groups and the Total second); CH.10 and CH.11 continue on an untitled
page. Rows are rebuilt with parsers/_mics_rows.rebuild_vocab (each printed
label must be declared in the vocabulary of its group; groups contiguous).

DROPPED ROW: NU.1 "Non-standard curriculum" is printed with its seven
figures split over two lines ("18.2 26.9" above, "40.7 44.1 16.8 5.6 8.8 149"
below) so the column of each figure cannot be told; the row is not emitted.

Geography: 36 states + Abuja FCT -> breakdown `region`; the 6 geopolitical
zones -> `zone`, as in the other Nigeria modules.

Topic notes: DPT3, measles, "All" -> fully_vaccinated_basic (CH.2). ARI care
sought = children with suspected pneumonia taken to an appropriate provider
(CH.6, MICS indicator 23). ITN households (CH.10), children under an ITN
(CH.11, all children 0-59 months). SBA and facility delivery (RH.5).

NOT IN THIS ROUND: ORS (CH.4 prints packet and pre-packaged separately),
zinc, ANC 4+ (not tabulated), NMR (indirect), demand satisfied, PNC,
insurance, low birth weight (estimate), anaemia, HIV, MMR.
"""
from __future__ import annotations

import re

from ._mics_rows import rebuild_vocab, table_lines, table_parts, total_cells
from .mics_report import Col, TableSpec, parse_table, read_mics_pages, to_frame

SURVEY = "Nigeria MICS 2007"
REFERENCE_PERIOD = "2007"
PERIOD = "2007"

_STATES = ["Abia", "Adamawa", "Akwa-Ibom", "Anambra", "Bauchi", "Bayelsa", "Benue", "Borno",
           "Cross-River", "Delta", "Ebonyi", "Edo", "Ekiti", "Enugu", "Gombe", "Imo", "Jigawa", "Kaduna",
           "Kano", "Katsina", "Kebbi", "Kogi", "Kwara", "Lagos", "Nasarawa", "Niger", "Ogun", "Ondo",
           "Osun", "Oyo", "Plataeu", "Rivers", "Sokoto", "Taraba", "Yobe", "Zamfara", "Abuja FCT"]
_ZONES = ["North central", "North east", "North west", "South east", "South south", "South west"]
_EDU = ["None", "Primary", "Secondary", "Secondary +", "Non-standard curriculum", "Missing/DK"]
_WQ = ["Poorest", "Second", "Middle", "Fourth", "Richest"]
_AGE_C6 = ["< 6 months", "6-11 months", "12-23 months", "24-35 months", "36-47 months", "48-59 months"]
_AGE_C11 = ["0-11 months", "12-23 months", "24-35 months", "36-47 months", "48-59 months"]
_AGE_W = ["15-19", "20-24", "25-29", "30-34", "35-39", "40-44", "45-49"]


def _vocab(edu: str = "Mother's education", age: list | None = None, sex: bool = True,
           extra: dict | None = None, edu_list: list | None = None) -> dict:
    v = {"Sex": ["Male", "Female"]} if sex else {}
    v.update({"State": _STATES, "Area: Sector": ["Rural", "Urban"], "Geopolitical zones": _ZONES})
    if age:
        v["Age"] = age
    v.update(extra or {})
    v[edu] = edu_list or _EDU
    v["Wealth index quintiles"] = _WQ
    return v


VOCAB = {
    "NU.1": _vocab(age=_AGE_C6, edu_list=[x for x in _EDU if x != "Non-standard curriculum"]),
    "NU.3": _vocab(),
    "CH.2": _vocab(),
    "CH.6": _vocab(age=_AGE_C11),
    "CH.10": _vocab(edu="Education of household head", sex=False),
    "CH.11": _vocab(age=_AGE_C11),
    "RH.1": _vocab(edu="Education", age=_AGE_W, sex=False,
                   extra={"Number of living children": ["0", "1", "2", "3", "4+"]}),
    "RH.3": _vocab(edu="Education", age=_AGE_W, sex=False),
    "RH.5": _vocab(edu="Education", age=_AGE_W, sex=False),
}

HEADINGS = {
    "sex": "sex", "state": "region", "area: sector": "residence", "geopolitical zones": "zone",
    "age": "age", "mother's education": "education", "education": "education",
    "education of household head": "household_head_education",
    "wealth index quintiles": "wealth_quintile", "number of living children": "living_children",
}

FRAG = set("""Sex State Area: Area:Sector Sector Geopolitical Geopolitic Geopolitica al l zones Age
Mother's education Education Wealth index quintiles Number of living children household head""".split())

_U5 = "Children under age 5"
_EBF = "Living children age 0-5 months"
_V = "Children age 12-23 months"
_PNEU = "Children under age 5 with suspected pneumonia in the last 2 weeks"
_MARRIED = "Currently married women age 15-49"
_W2 = "Women age 15-49 with a live birth in the last 2 years"
_F = dict(sex="female", age_group="15-49")

SPECS = [
    # WAZ <-2, <-3 | HAZ <-2, <-3 | WHZ <-2, <-3, >+2 | N
    TableSpec("NU.1", "Child malnourishment", 8,
              [Col(0, "underweight", 7), Col(2, "stunting", 7), Col(4, "wasting", 7),
               Col(6, "overweight", 7)], population=_U5, age_group="0-59 months"),
    # 0-3 m: excl., N | 0-5 m: excl., N | 6-9 m, N | 12-15 m, N | 20-23 m, N
    TableSpec("NU.3", "Breastfeeding", 10, [Col(2, "exclusive_breastfeeding", 3)],
              population=_EBF, age_group="0-5 months"),
    # BCG, DPT1-3, Polio 0-3, Measles, All, None, % card, N
    TableSpec("CH.2", "Vaccinations by background characteristics", 13,
              [Col(3, "vaccination_dtp3", 12), Col(8, "vaccination_mcv1", 12),
               Col(9, "fully_vaccinated_basic", 12)], population=_V, age_group="12-23 months"),
    # % suspected pneumonia, N | 16 sources | any appropriate provider*, N
    TableSpec("CH.6", "Care seeking for suspected pneumonia", 20,
              [Col(18, "ari_care_sought", 19)], population=_PNEU, age_group="0-59 months"),
    # any net, ITN*, N households
    TableSpec("CH.10", "Availability of insecticide treated nets", 3,
              [Col(1, "itn_household_ownership", 2)], population="Households"),
    # net*, ITN**, untreated, unknown, DK, no net, N
    TableSpec("CH.11", "Children sleeping under bednets", 7,
              [Col(1, "itn_use_children", 6)], population=_U5, age_group="0-59 months"),
    # none, F.ster, M.ster, pill, IUD, inj, implants, condom, F.condom, diaphragm, LAM,
    # periodic, withdrawal, other, Total, any modern, any trad., any*, N
    TableSpec("RH.1", "Use of contraception", 19,
              [Col(17, "contraceptive_prevalence_any", 18),
               Col(15, "contraceptive_prevalence_modern", 18)], population=_MARRIED, **_F),
    # doctor, nurse/midwife, aux. midwife, TBA, CHW, relative, other, no ANC, Total, skilled*, N
    TableSpec("RH.3", "Antenatal care provider", 11, [Col(9, "anc_skilled_provider", 10)],
              population=_W2, **_F),
    # doctor, nurse/midwife, aux. midwife, TBA, CHW, relative, other, none, Total, skilled*,
    # health facility**, N
    TableSpec("RH.5", "Assistance during delivery", 12,
              [Col(9, "skilled_birth_attendance", 11), Col(10, "facility_delivery", 11)],
              population=_W2, **_F),
]

FIXES = {
    "NU.1": {"education Non-standard 18.2 26.9": None, "40.7 44.1 16.8 5.6 8.8 149": None},
    # (fixes are matched after "(*)" is read as "*")
    "CH.6": {"standard 1.8 291" + " *" * 17 + " 5": "Non-standard curriculum 1.8 291" + " *" * 17 + " 5"},
}
TWO_PAGE_UNTITLED = {"CH.10", "CH.11"}

_COMMA = re.compile(r"(?<=\d),(?=\d{3}(?!\d))")
_SUPP = re.compile(r"(?<!\S)\(\*\)(?=\s|$)")


def _prep(lines: list[str]) -> list[str]:
    return [_SUPP.sub("*", _COMMA.sub("", l)) for l in lines]


def parse(local_path: str):
    raw = read_mics_pages(local_path, lang="en")
    recs: list[dict] = []
    for spec in SPECS:
        fx = FIXES.get(spec.table)
        if spec.table in TWO_PAGE_UNTITLED:
            parts = [_prep(table_lines(raw, spec.table))]
        else:
            parts = [_prep(p) for p in table_parts(raw, spec.table)]
        pages = []
        if len(parts) == 1:
            pages.append(rebuild_vocab(parts[0], spec.table, spec.title, spec.ncols, VOCAB[spec.table],
                                       FRAG, fixes=fx))
        else:
            # first page: states only, no Total; second page: the other groups + Total
            first = rebuild_vocab(parts[0], spec.table, spec.title, spec.ncols, VOCAB[spec.table], FRAG,
                                  require_total=False)
            second = rebuild_vocab(parts[1], spec.table, spec.title, spec.ncols, VOCAB[spec.table], FRAG)
            if any(l.startswith("Total ") for l in first):
                raise ValueError(f"Table {spec.table}: unexpected Total on the first page")
            total_cells(second, spec.ncols)
            pages.append(first + second[2:])
        for page in pages:
            recs.extend(parse_table([page], spec, HEADINGS))
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type="mics")


PARSERS = {"nigeria_mics_2007": parse}
SOURCE_FILE = ("Nigeria", "nigeria_mics_2007_final_report.pdf")
CHECKS = {
    ("underweight", _U5): 25.3,
    ("stunting", _U5): 34.3,
    ("wasting", _U5): 10.8,
    ("overweight", _U5): 7.9,
    ("exclusive_breastfeeding", _EBF): 11.7,
    ("vaccination_dtp3", _V): 29.6,
    ("vaccination_mcv1", _V): 44.0,
    ("fully_vaccinated_basic", _V): 16.4,
    ("ari_care_sought", _PNEU): 41.0,
    ("itn_household_ownership", "Households"): 4.0,
    ("itn_use_children", _U5): 3.5,
    ("contraceptive_prevalence_any", _MARRIED): 14.7,
    ("contraceptive_prevalence_modern", _MARRIED): 9.1,
    ("anc_skilled_provider", _W2): 61.4,
    ("skilled_birth_attendance", _W2): 44.3,
    ("facility_delivery", _W2): 40.5,
}
