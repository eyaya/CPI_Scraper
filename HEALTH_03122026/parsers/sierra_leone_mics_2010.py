"""Sierra Leone MICS 2010 final report (Statistics Sierra Leone) -> tidy health rows.

Official name: "Sierra Leone Multiple Indicator Cluster Survey 2010, Final
Report" (MICS4). Carried out by Statistics Sierra Leone (SSL) with the
Ministry of Health and Sanitation, technical and financial support from
UNICEF. Source: UNICEF's MICS copy via its Wayback `id_` capture - the
UNICEF MICS FALLBACK (no statistics.sl copy of the 2010 report found); see
sources/sierra_leone_mics_2010.yaml. Fieldwork 2010 -> period 2010.

Layout: group headings printed beside the first row of their group or
between rows ("Sex Female", "Wealth Second", "index Middle"), Total LAST.
Rows are rebuilt with parsers/_mics_rows.rebuild_vocab: every printed row's
label must be one of the labels declared in the vocabulary below (heading
words stripped from its start, or rejoined with a wrapped half), its group is
the one that declares it, and a group must be printed in one piece - else it
raises. Rows printed with "." cells (a "Missing" category with no cases) are
not data rows.

RH.4 FIXES: in seven rows of RH.4 the "Other" cell is printed on the line
below its row ("Kono 90.9 4.3 0.7 1.3 0 6.7 2.4 9.1 618" / "2.8"); the
fixes put it back in its column (the row's own "any method" = modern +
traditional confirms the place). No figure is changed. RH.4 prints some
figures without the trailing ".0" ("89", "10", "11") - kept as printed.

Geography: 4 regions -> breakdown `region`; 14 districts -> `district`.

Topic notes: DPT3, measles, "All" -> fully_vaccinated_basic (CH.2). ORS =
fluid from ORS packet or pre-packaged ORS fluid (CH.4); zinc = CH.6 "Pill or
syrup: Zinc". ARI care sought = children with suspected pneumonia taken to an
appropriate provider (CH.7). ITN: households with at least one ITN (CH.11),
children who slept under an ITN among those who spent the previous night in
the household (CH.12).

NOT IN THIS ROUND: NMR (indirect), demand satisfied modern (RH.5 any method),
ANC 8+, ORS+zinc, PNC, insurance, low birth weight (NU.11 estimate for all
births), anaemia, HIV, MMR.
"""
from __future__ import annotations

from ._mics_rows import rebuild_vocab, table_parts
from .mics_report import Col, TableSpec, parse_table, read_mics_pages, to_frame

SURVEY = "Sierra Leone MICS 2010"
REFERENCE_PERIOD = "2010"
PERIOD = "2010"

_DIST = ["Kailahun", "Kenema", "Kono", "Bombali", "Kambia", "Koinadugu", "Port Loko", "Tonkolili",
         "Bo", "Bonthe", "Moyamba", "Pujehun", "Western Rural", "Western Urban"]
_WQ = ["Poorest", "Second", "Middle", "Fourth", "Richest"]
_EDU = ["None", "Primary", "Secondary", "Secondary +", "Missing/DK", "DK/Missing", "Missing"]


def _vocab(edu: str = "Mother's education", age: list | None = None, extra: dict | None = None) -> dict:
    v = {
        "Sex": ["Male", "Female", "Missing"],
        "Region": ["East", "North", "South", "West"],
        "District": _DIST,
        "Area": ["Urban", "Rural"],
    }
    if age:
        v["Age"] = age
    v.update(extra or {})
    v[edu] = _EDU
    v["Wealth index quintiles"] = _WQ
    return v


_AGE_C6 = ["0-5", "6-11", "12-23", "24-35", "36-47", "48-59"]
_AGE_C11 = ["0-11", "12-23", "24-35", "36-47", "48-59", "Missing"]
_MAGE = {"Mother's age at birth": ["Less than 20", "20-34", "35-49", "Missing"]}

VOCAB = {
    "NU.1": _vocab(age=_AGE_C6),
    "NU.3": _vocab(),
    "CH.2": _vocab(),
    "CH.4": _vocab(age=_AGE_C11),
    "CH.6": _vocab(age=_AGE_C11),
    "CH.7": _vocab(age=_AGE_C11),
    "CH.11": _vocab(edu="Education of household head"),
    "CH.12": _vocab(age=_AGE_C11),
    "RH.4": _vocab(edu="Education", age=["15-19", "20-24", "25-29", "30-34", "35-39", "40-44", "45-49"],
                   extra={"Number of living children": ["0", "1", "2", "3", "4+"]}),
    "RH.6": _vocab(edu="Education", extra=_MAGE),
    "RH.7": _vocab(edu="Education", extra=_MAGE),
    "RH.9": _vocab(edu="Education", extra={**_MAGE, "Place of delivery": [
        "Public H facility", "Private H facility", "Home", "Other", "Missing/DK"]}),
    "RH.10": _vocab(edu="Education", extra={**_MAGE, "Percent of women who had": [
        "None", "1-3 visits", "4+ visits", "Missing/DK"]}),
}

HEADINGS = {
    "sex": "sex", "region": "region", "district": "district", "area": "residence", "age": "age",
    "mother's education": "education", "education": "education",
    "education of household head": "household_head_education",
    "wealth index quintiles": "wealth_quintile", "number of living children": "living_children",
    "mother's age at birth": "mother_age", "place of delivery": "place_of_delivery",
    "percent of women who had": "anc_visits",
}

FRAG = set("""Sex Region District Area Age in months Mother's mother's education educatio n Wealth
wealth index quintiles Education Place of delivery Number living children Percent age at birth
women who had:
""".split())

_U5 = "Children under age 5"
_EBF = "Living children age 0-5 months"
_V = "Children age 12-23 months"
_DIA = "Children under age 5 with diarrhoea in the last 2 weeks"
_PNEU = "Children under age 5 with suspected pneumonia in the last 2 weeks"
_ITNC = "Children under age 5 who stayed in the household the night before the survey"
_MARRIED = "Currently married women age 15-49"
_W2 = "Women age 15-49 with a live birth in the last 2 years"
_F = dict(sex="female", age_group="15-49")

SPECS = [
    TableSpec("NU.1", "Nutritional status of children", 13,
              [Col(0, "underweight", 3), Col(4, "stunting", 7), Col(8, "wasting", 12),
               Col(10, "overweight", 12)], population=_U5, age_group="0-59 months"),
    TableSpec("NU.3", "Breastfeeding", 7, [Col(0, "exclusive_breastfeeding", 2)],
              population=_EBF, age_group="0-5 months"),
    # BCG, Polio 0-3, DPT 1-3, Measles, HepB/Hib 1-3, Yellow fever, None, All, card, N
    TableSpec("CH.2", "Vaccinations by background characteristics", 17,
              [Col(7, "vaccination_dtp3", 16), Col(8, "vaccination_mcv1", 16),
               Col(14, "fully_vaccinated_basic", 16)], population=_V, age_group="12-23 months"),
    # % diarrhoea, N | ORS [packet or pre-packaged], homemade fluids x3, ORS or RHF, N
    TableSpec("CH.4", "Oral rehydration solutions", 8, [Col(2, "diarrhoea_ors", 7)],
              population=_DIA, age_group="0-59 months"),
    # ORS or fluids, ORT or fluids, ORT + feeding | pill: antibiotic, antimotility, zinc,
    # other, unknown | inj: antibiotic, non-antibiotic, unknown | IV, home remedy, other,
    # none, N
    TableSpec("CH.6", "Oral rehydration therapy with continued feeding", 16,
              [Col(5, "diarrhoea_zinc", 15)], population=_DIA, age_group="0-59 months"),
    # % suspected pneumonia, N | 15 sources | any appropriate provider [1], antibiotics [2], N
    TableSpec("CH.7", "Care seeking for suspected pneumonia", 20,
              [Col(17, "ari_care_sought", 19)], population=_PNEU, age_group="0-59 months"),
    # any net, LLIN, ITN [1], ITN or IRS [2], N households
    TableSpec("CH.11", "Household availability of insecticide treated nets", 5,
              [Col(2, "itn_household_ownership", 4)], population="Households"),
    # % stayed, N | any net, ITN, N | in hh with ITN: % ITN, N
    TableSpec("CH.12", "Children sleeping under mosquito nets", 7,
              [Col(3, "itn_use_children", 4)], population=_ITNC, age_group="0-59 months"),
    # not using, injectables, implants, pill, male condom, other, any modern, any trad., any [1], N
    TableSpec("RH.4", "Use of contraception", 10,
              [Col(8, "contraceptive_prevalence_any", 9),
               Col(6, "contraceptive_prevalence_modern", 9)], population=_MARRIED, **_F),
    # doctor, nurse/midwife, MCH aide, TBA, CHW, other, no ANC, Total, skilled [1], N
    TableSpec("RH.6", "Antenatal Care provider", 10, [Col(8, "anc_skilled_provider", 9)],
              population=_W2, **_F),
    # none, 1, 2, 3, 4+ [1], missing, Total, N
    TableSpec("RH.7", "Number of antenatal care visits", 8, [Col(4, "anc_4plus_visits", 7)],
              population=_W2, **_F),
    # doctor, nurse/midwife, MCH aide, TBA, CHW, relative, other, none, Total, skilled [1],
    # C-section, N
    TableSpec("RH.9", "Assistance during delivery", 12, [Col(9, "skilled_birth_attendance", 11)],
              population=_W2, **_F),
    # public, private, home, other, missing, Total, health facility [1], N
    TableSpec("RH.10", "Place of delivery", 8, [Col(6, "facility_delivery", 7)],
              population=_W2, **_F),
]

FIXES = {
    "RH.4": {
        "Kono 90.9 4.3 0.7 1.3 0 6.7 2.4 9.1 618": "Kono 90.9 4.3 0.7 1.3 0 2.8 6.7 2.4 9.1 618",
        "Kambia 94.9 3.3 0.1 0.7 0.1 5.1 0 5.1 429": "Kambia 94.9 3.3 0.1 0.7 0.1 1 5.1 0 5.1 429",
        "85.4 5.5 1.6 5.7 0 13.6 1 14.6 248": "Western Rural 85.4 5.5 1.6 5.7 0 1.7 13.6 1 14.6 248",
        "78.2 11.7 0.7 6.9 0.3 20.8 1 21.8 810": "Western Urban 78.2 11.7 0.7 6.9 0.3 2.2 20.8 1 21.8 810",
        "75.5 10.3 1.4 10.2 0.3 23.1 1.3 24.5 1193": "Secondary + 75.5 10.3 1.4 10.2 0.3 2.3 23.1 1.3 24.5 1193",
        "Richest 77.7 9.9 1.3 8.5 0.2 21 1.2 22.3 1525": "Richest 77.7 9.9 1.3 8.5 0.2 2.3 21 1.2 22.3 1525",
        "Total 89 4.6 0.6 4 0.1 10 1 11 9012": "Total 89 4.6 0.6 4 0.1 1.8 10 1 11 9012",
    },
}


def parse(local_path: str):
    raw = read_mics_pages(local_path, lang="en")
    recs: list[dict] = []
    for spec in SPECS:
        parts = table_parts(raw, spec.table)
        page = rebuild_vocab(parts[0], spec.table, spec.title, spec.ncols, VOCAB[spec.table], FRAG,
                             fixes=FIXES.get(spec.table))
        recs.extend(parse_table([page], spec, HEADINGS))
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type="mics")


PARSERS = {"sierra_leone_mics_2010": parse}
SOURCE_FILE = ("Sierra_Leone", "sierra_leone_mics_2010_final_report.pdf")
CHECKS = {
    ("underweight", _U5): 21.7,
    ("stunting", _U5): 44.4,
    ("wasting", _U5): 8.5,
    ("overweight", _U5): 9.6,
    ("exclusive_breastfeeding", _EBF): 31.6,
    ("vaccination_dtp3", _V): 71.8,
    ("vaccination_mcv1", _V): 81.8,
    ("fully_vaccinated_basic", _V): 46.2,
    ("diarrhoea_ors", _DIA): 72.6,
    ("diarrhoea_zinc", _DIA): 1.3,
    ("ari_care_sought", _PNEU): 73.7,
    ("itn_household_ownership", "Households"): 35.9,
    ("itn_use_children", _ITNC): 30.3,
    ("contraceptive_prevalence_any", _MARRIED): 11.0,
    ("contraceptive_prevalence_modern", _MARRIED): 10.0,
    ("anc_skilled_provider", _W2): 93.0,
    ("anc_4plus_visits", _W2): 74.7,
    ("skilled_birth_attendance", _W2): 62.5,
    ("facility_delivery", _W2): 50.1,
}
