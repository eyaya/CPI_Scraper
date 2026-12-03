"""Zimbabwe MIMS 2009 report (ZIMSTAT) -> tidy health rows.

Official name: "Zimbabwe Multiple Indicator Monitoring Survey (MIMS) 2009,
Report" - Zimbabwe's MICS3-programme round. "Prepared by the Zimbabwe
National Statistics Agency (ZIMSTAT), formerly the Central Statistical
Office (CSO), with technical and financial assistance from UNICEF." Source:
UNICEF's MICS copy via its Wayback `id_` capture - the UNICEF MICS FALLBACK
(no zimstat.co.zw copy of the 2009 report found); see
sources/zimbabwe_mics_2009.yaml. Fieldwork 2009 -> period 2009.

The tables are printed in Appendix A ("Table A5.1: ...", one per page); group
headings on their own lines, Total last, thousands with a SPACE ("7 242"),
and small-sample Ns flagged with an asterisk ("21*"). The module joins
space-thousands (an integer of 1-3 digits followed by a 3-digit integer,
neither with decimals - percentages here always carry one decimal) and
reads "21*" as 21 / "*." as a suppressed cell; the rows are then rebuilt with
parsers/_mics_rows.rebuild_vocab (each printed label must be declared in the
vocabulary of its group; groups contiguous).

Geography: the 10 provinces -> breakdown `region`.

Topic notes: anthropometry is printed for children 6-59 MONTHS (A5.1), kept
with that population. DPT3, measles, "All" -> fully_vaccinated_basic for
children 12-23 months (A6.2b; A6.2a repeats the table for 18-29 months - not
emitted twice). ARI care sought (A6.6), ITN households (A6.10), children
0-59 months under an ITN (A6.11, all children), CPR (A8.2), ANC 4+ (A8.3),
ANC skilled (A8.5), SBA and delivery in a health facility (A8.8).

NOT IN THIS ROUND: ORS (A6.4 prints packet and pre-packaged fluid
separately), zinc, NMR (indirect), demand satisfied, ANC 8+, PNC, insurance,
low birth weight (estimate), anaemia, HIV, MMR.
"""
from __future__ import annotations

import re

from ._mics_rows import rebuild_vocab, table_parts
from .mics_report import Col, TableSpec, parse_table, read_mics_pages, to_frame

SURVEY = "Zimbabwe MICS 2009"
REFERENCE_PERIOD = "2009"
PERIOD = "2009"

_PROV = ["Manicaland", "Mashonaland Central", "Mashonaland East", "Mashonaland West",
         "Matabeleland North", "Matabeleland South", "Midlands", "Masvingo", "Harare", "Bulawayo"]
_EDU = ["None", "Primary", "Secondary", "Higher", "Missing/DK", "Missing /DK"]
_WQ = ["Lowest", "Second", "Middle", "Medium", "Fourth", "Highest"]
_AGE_C = ["< 6 months", "6-11 months", "0-11 months", "12-23 months", "24-35 months", "36-47 months",
          "48-59 months"]
_AGE_W = ["15-19", "20-24", "25-29", "30-34", "35-39", "40-44", "45-49"]


def _vocab(edu: str = "Mother's education", age: list | None = None, extra: dict | None = None) -> dict:
    v = {"Sex": ["Male", "Female"], "Province": _PROV, "Area": ["Urban", "Rural"]}
    if age:
        v["Age"] = age
    v.update(extra or {})
    v[edu] = _EDU
    v["Wealth quintiles"] = _WQ
    return v


VOCAB = {
    "A5.1": _vocab(age=_AGE_C),
    "A5.4": _vocab(),
    "A6.2b": _vocab(),
    "A6.6": _vocab(age=_AGE_C),
    "A6.10": _vocab(edu="Education of household head"),
    "A6.11": _vocab(age=_AGE_C),
    "A8.2": _vocab(edu="Education", age=_AGE_W,
                   extra={"Number of living children": ["0", "1", "2", "3", "4+"]}),
    "A8.3": _vocab(edu="Education", age=_AGE_W),
    "A8.5": _vocab(edu="Education", age=_AGE_W),
    "A8.8": _vocab(edu="Education", age=_AGE_W),
}

HEADINGS = {
    "sex": "sex", "province": "region", "area": "residence", "age": "age",
    "mother's education": "education", "education": "education",
    "education of household head": "household_head_education",
    "wealth quintiles": "wealth_quintile", "number of living children": "living_children",
}

FRAG: set = set()

_U6 = "Children age 6-59 months"
_U5 = "Children under age 5"
_EBF = "Living children age 0-5 months"
_V = "Children age 12-23 months"
_PNEU = "Children under age 5 with suspected pneumonia in the last 2 weeks"
_MARRIED = "Currently married women age 15-49"
_W2 = "Women age 15-49 with a live birth in the last 2 years"
_F = dict(sex="female", age_group="15-49")

SPECS = [
    # WAZ <-2, <-3, N | HAZ <-2, <-3, N | WHZ <-2, <-3, >+2, N
    TableSpec("A5.1", "Child malnourishment", 10,
              [Col(0, "underweight", 2), Col(3, "stunting", 5), Col(6, "wasting", 9),
               Col(8, "overweight", 9)], population=_U6, age_group="6-59 months"),
    # 0-3 m: excl., N | 0-5 m: excl., N | 6-9 m, N | 12-15 m, N | 20-23 m, N
    TableSpec("A5.4", "Breastfeeding", 10, [Col(2, "exclusive_breastfeeding", 3)],
              population=_EBF, age_group="0-5 months"),
    # BCG, DPT1-3, Polio1-3, Measles, All, None, % card, N
    TableSpec("A6.2b", "Vaccinations by Background Characteristics", 12,
              [Col(3, "vaccination_dtp3", 11), Col(7, "vaccination_mcv1", 11),
               Col(8, "fully_vaccinated_basic", 11)], population=_V, age_group="12-23 months"),
    # % ARI, N | 12 sources | any appropriate provider, N
    TableSpec("A6.6", "Care Seeking for Suspected Pneumonia", 16,
              [Col(14, "ari_care_sought", 15)], population=_PNEU, age_group="0-59 months"),
    # any net, ITN*, N households
    TableSpec("A6.10", "Availability of Insecticide Treated Nets", 3,
              [Col(1, "itn_household_ownership", 2)], population="Households"),
    # net*, ITN**, untreated, unknown, DK, no net, N
    TableSpec("A6.11", "Children Sleeping Under Bednets", 7,
              [Col(1, "itn_use_children", 6)], population=_U5, age_group="0-59 months"),
    # none, F.ster, M.ster, pill, IUD, inj, implants, condom, F.condom, diaphragm, LAM,
    # periodic, withdrawal, other, Total, any modern, any trad., any*, N
    TableSpec("A8.2", "Use of Contraception", 19,
              [Col(17, "contraceptive_prevalence_any", 18),
               Col(15, "contraceptive_prevalence_modern", 18)], population=_MARRIED, **_F),
    # one, two, three, four or more, DK, no ANC, Total, N
    TableSpec("A8.3", "Number of Antenatal Care Visits", 8, [Col(3, "anc_4plus_visits", 7)],
              population=_W2, **_F),
    # doctor, nurse/midwife, trained TBA, untrained TBA, CHW, other, no ANC, Total, skilled, N
    TableSpec("A8.5", "Antenatal Care Provider", 10, [Col(8, "anc_skilled_provider", 9)],
              population=_W2, **_F),
    # doctor, nurse/midwife, untrained TBA, CHW, relative, other, none, Total, skilled*,
    # health facility**, N
    TableSpec("A8.8", "Assistance During Delivery", 11,
              [Col(8, "skilled_birth_attendance", 10), Col(9, "facility_delivery", 10)],
              population=_W2, **_F),
]

_THOUSANDS = re.compile(r"(?<![\d.(])(\d{1,3}) (\d{3})(?![\d.])")
_FLAGGED = re.compile(r"(?<!\S)(\(?\d+\)?)\*(?=\s|$)")
_SUPP = re.compile(r"(?<!\S)(?:\*\.|\.\*)(?=\s|$)")


def _prep(l: str) -> str:
    l = _SUPP.sub("*", l)
    l = _FLAGGED.sub(r"\1", l)
    while True:
        n = _THOUSANDS.sub(r"\1\2", l, count=1)
        if n == l:
            return l
        l = n


def parse(local_path: str):
    raw = read_mics_pages(local_path, lang="en")
    recs: list[dict] = []
    for spec in SPECS:
        part = [_prep(l) for l in table_parts(raw, spec.table)[0]]
        page = rebuild_vocab(part, spec.table, spec.title, spec.ncols, VOCAB[spec.table], FRAG)
        recs.extend(parse_table([page], spec, HEADINGS))
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type="mics")


PARSERS = {"zimbabwe_mics_2009": parse}
SOURCE_FILE = ("Zimbabwe", "zimbabwe_mics_2009_final_report.pdf")
CHECKS = {
    ("underweight", _U6): 11.8,
    ("stunting", _U6): 35.2,
    ("wasting", _U6): 2.4,
    ("overweight", _U6): 3.4,
    ("exclusive_breastfeeding", _EBF): 25.9,
    ("vaccination_dtp3", _V): 66.6,
    ("vaccination_mcv1", _V): 76.8,
    ("fully_vaccinated_basic", _V): 48.6,
    ("ari_care_sought", _PNEU): 42.6,
    ("itn_household_ownership", "Households"): 27.4,
    ("itn_use_children", _U5): 17.3,
    ("contraceptive_prevalence_any", _MARRIED): 64.9,
    ("contraceptive_prevalence_modern", _MARRIED): 63.0,
    ("anc_4plus_visits", _W2): 56.8,
    ("anc_skilled_provider", _W2): 88.4,
    ("skilled_birth_attendance", _W2): 60.2,
    ("facility_delivery", _W2): 58.5,
}
