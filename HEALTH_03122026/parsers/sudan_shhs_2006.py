"""Sudan Household Health Survey 2006 national report (FMoH / CBS) -> tidy health rows.

Official name: "Sudan Household Health Survey (SHHS) 2006, National Report"
(December 2007). Carried out by the Federal Ministry of Health (FMoH) and
the Central Bureau of Statistics (CBS) for the Government of National Unity,
with the Ministry of Health and the Southern Sudan Commission for Census,
Statistics and Evaluation (SSCCSE) for the Government of Southern Sudan;
survey tools based on the global MICS (third round) and PAPFAM models, with
UNICEF, PAPFAM, WFP, UNFPA, WHO and USAID support. CBS is a named
implementing agency, so the round qualifies. Source: no CBS-hosted copy
survives (the Wayback index of cbs.gov.sd holds no SHHS report), so the
report is read from UNICEF's MICS copy (childinfo.org/files/
MICS3_Sudan_2006_FinalReport_En.pdf, via its Wayback `id_` capture) - the
UNICEF MICS FALLBACK; see sources/sudan_shhs_2006.yaml. Fieldwork 2006 ->
period 2006, reference_period "2006", survey_type "mics".

GEOGRAPHY - READ BEFORE COMPARING: the survey covers Sudan as it was in
2006, i.e. all 25 states INCLUDING the ten southern states that became
South Sudan in 2011. The national ("SUDAN") figure is therefore the
pre-secession country, and the state rows include Jonglei, Upper Nile,
Unity, Warap, NBG, WBG, Lakes and the three Equatorias, exactly as printed.
States -> breakdown `region` (abbreviations as printed: "N. Kordofan",
"NBG", ...).

Layout: tables use chapter numbers ("Table 7.2"), print the national row
"SUDAN" BETWEEN the state rows and the next group, and give weighted
(population-scaled) numbers as bases. The module moves the "SUDAN" row to
the top of the table body as the Total row (_pages); no figure is changed.
The breastfeeding table is printed as "Table 5.2" although it sits in
chapter 6 (text calls it Table 6.2): read under its printed number.

Topic notes: "All (DPT1-3, OPV1-3, BCG & measles)" (7.2) ->
fully_vaccinated_basic. "ORS packet" (7.4) -> diarrhoea_ors. Care sought
for suspected pneumonia from "Any appropriate health provider" (7.6) ->
ari_care_sought (population: children with suspected pneumonia). "Any
health personnel" (doctor, nurse/midwife, auxiliary midwife; 10.4) ->
anc_skilled_provider; "Any skilled personnel" and "Delivered in health
facility" (10.7) -> skilled_birth_attendance, facility_delivery.

PRINTED AS-IS: Tables 10.1, 10.4 and 10.7 label the 40-44 band "40-49
years" (between 35-39 and 45-49): label kept, age_group corrected to 40-44.

NOT IN THIS ROUND: ITN use by children (Table 7.10's subtitle says
insecticide-treated net but its columns say any "bednets", so the measure
is ambiguous); maternal mortality (Table 10.15 counts deaths during
pregnancy or within 42 days, a pregnancy-related ratio, not the MMR);
zinc, ORS+zinc, ANC 4+ / 8+, PNC, demand satisfied (not tabulated); low
birth weight; anaemia, HIV prevalence, health insurance (not measured).
"""
from __future__ import annotations

import re

from . import mics_report as mr
from .mics_report import Col, TableSpec, to_frame

SURVEY = "Sudan SHHS 2006"
REFERENCE_PERIOD = "2006"
PERIOD = "2006"

HEADINGS = {
    "state": "region",
    "mother' education": "education",
    "mother's education": "education",
    "education of household head": "household_head_education",
    "number of living children": "living_children",
}
WRAPPED: set = set()

_W2 = "Women age 15-49 with a live birth in the last 2 years"
_F = dict(sex="female", age_group="15-49")
_MARRIED = "Women age 15-49 currently married or in union"
_U5 = "Children under age 5"
_MORT = "Births in the 5-year period preceding the survey"
_DIA = "Children under age 5 with diarrhoea in the last 2 weeks"
_ARI = "Children under age 5 with suspected pneumonia in the last 2 weeks"
_C12 = "Children age 12-23 months"

SPECS = [
    # NMR, PNMR, IMR, CMR, U5MR (five years preceding the survey)
    TableSpec("5.1", "Child mortality", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")], population=_MORT),
    # WAZ <-2, <-3 | HAZ <-2, <-3 | WHZ <-2, <-3 | WHZ >+2 | N
    TableSpec("6.1", "Child malnourishment", 8,
              [Col(0, "underweight", 7), Col(2, "stunting", 7), Col(4, "wasting", 7),
               Col(6, "overweight", 7)], population=_U5, age_group="0-59 months"),
    # exclusive 0-3m, N | exclusive 0-5m, N | complementary 6-9m, N | bf 12-15m, N | bf 20-23m, N
    TableSpec("5.2", "Breastfeeding", 10, [Col(2, "exclusive_breastfeeding", 3)],
              population="Living children age 0-5 months", age_group="0-5 months"),
    # BCG, DPT1-3, Polio0-3, Measles, All, None, % with card, N
    TableSpec("7.2", "Vaccinations by background characteristics", 13,
              [Col(3, "vaccination_dtp3", 12), Col(8, "vaccination_mcv1", 12),
               Col(9, "fully_vaccinated_basic", 12)], population=_C12, age_group="12-23 months"),
    # % had diarrhoea, N children | ORS packet, homemade fluid, no ORT, ORT rate, N with diarrhoea
    TableSpec("7.4", "Oral rehydration treatment", 7,
              [Col(2, "diarrhoea_ors", 6)], population=_DIA, age_group="0-59 months"),
    # % had ARI, N children | 6 public, 5 private, 5 other sources | any appropriate provider, N
    TableSpec("7.6", "Care seeking for suspected pneumonia", 20,
              [Col(18, "ari_care_sought", 19)], population=_ARI, age_group="0-59 months"),
    # % with any mosquito net, % with an ITN, N households
    TableSpec("7.9", "Availability of insecticide treated nets", 3,
              [Col(1, "itn_household_ownership", 2)], population="Households"),
    # Not using, 10 methods, Total, Any modern, Any traditional, Any, N
    TableSpec("10.1", "Use of contraception", 16,
              [Col(14, "contraceptive_prevalence_any", 15),
               Col(12, "contraceptive_prevalence_modern", 15)], population=_MARRIED, **_F),
    # Doctor, Nurse/midwife, Auxiliary midwife, TBA, CHW, Others, No ANC, Any health personnel, N
    TableSpec("10.4", "Antenatal care provider", 9,
              [Col(7, "anc_skilled_provider", 8)], population=_W2, **_F),
    # 8 attendant columns, Total, Any skilled, Delivered in health facility, N
    TableSpec("10.7", "Assistance during delivery", 12,
              [Col(9, "skilled_birth_attendance", 11), Col(10, "facility_delivery", 11)],
              population=_W2, **_F),
]

FIXES: dict = {}

END_PATTERNS = [r"^\d{1,3}$",                                  # page number under the table
                r"^(?:Table|Figure)\s+[A-Z]{0,3}\.?\s?\d",      # next table / figure, numeric ids
                r"^[A-Z][a-z]+(?: [a-z]+)* prevalence$",        # a section heading below a table
                r"^\S+(?:\s+\S+){7,}$"]                         # running text below a table (no footnote)
_TITLE = re.compile(r"^Table\s+(\d+\.\d+)\s*:")
_NATIONAL = re.compile(r"^SUDAN(?= [\d(.*-])")
_HMAP = {**mr.HEADINGS, **mr.MICS_HEADINGS, **HEADINGS}


def _pages(path: str) -> list[list[str]]:
    """Report pages normalised for the reader: on a page of a table read here,
    the national "SUDAN" row (printed between the states and the next group)
    is moved to the top of the body as "Total", just above the first group
    heading. Curly apostrophes are straightened. No figure is changed."""
    ids = {s.table for s in SPECS}
    out = []
    for lines in mr.read_mics_pages(path):
        lines = [l.replace("’", "'").replace("‘", "'") for l in lines]
        tid = next((m.group(1) for m in (_TITLE.match(l) for l in lines) if m), None)
        if tid in ids:
            nat = [i for i, l in enumerate(lines) if _NATIONAL.match(l)]
            if len(nat) == 1:
                row = _NATIONAL.sub("Total", lines.pop(nat[0]))
                start = next(i for i, l in enumerate(lines) if _TITLE.match(l))
                head = next((i for i in range(start + 1, len(lines))
                             if mr._norm_heading(lines[i]) in _HMAP), None)
                if head is None or head > nat[0]:
                    raise ValueError(f"Table {tid}: no group heading above the national row")
                lines.insert(head, row)
            elif nat:
                raise ValueError(f"Table {tid}: {len(nat)} national rows on one page")
        out.append(lines)
    return out


def parse(local_path: str):
    pages = _pages(local_path)
    recs = []
    for spec in SPECS:
        recs.extend(mr.parse_table(pages, spec, HEADINGS, WRAPPED, FIXES.get(spec.table), END_PATTERNS))
    for r in recs:
        # 10.1 / 10.4 / 10.7 print the 40-44 band as "40-49 years" (the row sits between
        # 35-39 and 45-49): label kept as printed, age_group corrected
        if r["table_ref"] in ("Table 10.1", "Table 10.4", "Table 10.7") and r["age_group"] == "40-49 years":
            r["age_group"] = "40-44 years"
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type="mics")


PARSERS = {"sudan_shhs_2006": parse}
SOURCE_FILE = ("Sudan", "sudan_shhs_2006_final_report.pdf")
CHECKS = {
    ("neonatal_mortality_rate", _MORT): 41.0,
    ("underweight", _U5): 31.0,
    ("stunting", _U5): 32.5,
    ("wasting", _U5): 14.8,
    ("overweight", _U5): 3.6,
    ("exclusive_breastfeeding", "Living children age 0-5 months"): 33.7,
    ("vaccination_dtp3", _C12): 54.8,
    ("vaccination_mcv1", _C12): 66.4,
    ("fully_vaccinated_basic", _C12): 41.4,
    ("diarrhoea_ors", _DIA): 31.3,
    ("ari_care_sought", _ARI): 90.1,
    ("itn_household_ownership", "Households"): 18.4,
    ("contraceptive_prevalence_any", _MARRIED): 7.6,
    ("contraceptive_prevalence_modern", _MARRIED): 5.7,
    ("anc_skilled_provider", _W2): 63.7,
    ("skilled_birth_attendance", _W2): 49.2,
    ("facility_delivery", _W2): 19.4,
}
