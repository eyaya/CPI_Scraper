"""Malawi MICS 2006 final report (NSO) -> tidy health rows.

Official name: "Malawi Multiple Indicator Cluster Survey 2006, Final
Report" (MICS3). Carried out by the National Statistical Office (NSO) of
Malawi in collaboration with UNICEF, as part of the third round of the
global MICS programme. Source: NSO's own file (nsomalawi.mw .../demography/
mics/MICS3_Malawi_FinalReport_2006_eng.pdf, via its Wayback `id_` capture;
see sources/malawi_mics_2006.yaml). Fieldwork mid-July - mid-November 2006
-> period 2006, reference_period "2006", survey_type "mics".

Geography: each topic is printed as a pair of tables: "a" by geography
(national Total, urban / rural, the 3 regions -> `region`, the 26 districts
-> `district`) and "b" by the other background characteristics (sex, age,
mother's education, wealth quintile, ...; no Total row).

Layout: this report numbers tables by chapter ("Table 6.1a") and prints
the id on a line of its own with the title on the next line. _pages joins
the two into the reader's "Table 6.1a: Child malnourishment" form; the
urban / rural rows follow the national Total under a "Malawi" heading
(-> residence). Running footers ("NUTRITION 47", "48 NUTRITION") end a
table. MICS3 prints the Total row FIRST here.

Topic notes: neonatal mortality is a DIRECT 5-year estimate (5.2a/b); the
district rates (5.3) are for the 10-year period (own population). "All"
vaccinations (7.2) is the MICS3 full-immunisation measure (BCG, DPT/Penta 3,
Polio 3, measles) -> fully_vaccinated_basic; DTP3 = Pentavalent 3. ORS =
"fluid from ORS packet" (7.4). ARI care is "children with suspected
pneumonia taken to an appropriate provider" (7.6). The maternal mortality
ratio (13.3a) is the national direct estimate for the 0-6 years before the
survey, no confidence interval printed.

NOT IN THIS ROUND: zinc, ORS+zinc, demand satisfied, ANC 4+ / 8+, PNC
checks, health insurance (not tabulated); low birth weight (6.13 prints an
estimate for ALL live births, not the share of weighed births below 2,500
g); anaemia, HIV prevalence (not measured).
"""
from __future__ import annotations

import re

from . import mics_report as mr
from .mics_report import Col, TableSpec, to_frame

SURVEY = "Malawi MICS 2006"
REFERENCE_PERIOD = "2006"
PERIOD = "2006"

HEADINGS = {
    "malawi": "residence",
    "district": "district",
    "child's sex": "sex",
    "mother's age at birth": "mother_age",
    "birth order": "birth_order",
    "previous birth interval": "birth_interval",
    "wealth index quintile": "wealth_quintile",
    "woman's education": "education",
}
WRAPPED: set = set()

_W2 = "Women age 15-49 with a live birth in the last 2 years"
_F = dict(sex="female", age_group="15-49")
_MARRIED = "Currently married women age 15-49"
_U5 = "Children under age 5"
_MORT = "Births in the 5-year period preceding the survey"
_MORT10 = "Births in the 10-year period preceding the survey"
_MMR = "Live births in the 7 years preceding the survey"
_DIA = "Children under age 5 with diarrhoea in the last 2 weeks"
_ARI = "Children under age 5 with suspected pneumonia in the last 2 weeks"
_NET = "Children under age 5 who stayed in the household the night before the survey"
_C12 = "Children age 12-23 months"
_EBF = "Living children age 0-5 months"


def _pair(tid, title, ncols, cols, **kw):
    """The geographic ("a") and other-characteristics ("b") tables of one topic."""
    return [TableSpec(f"{tid}a", title, ncols, cols, **kw), TableSpec(f"{tid}b", title, ncols, cols, **kw)]


SPECS = [
    # NMR, PNMR, IMR, CMR, U5MR (five-year period)
    *_pair("5.2", "Early childhood mortality rates", 5,
           [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")], population=_MORT),
    # WAZ <-2, <-3 | HAZ <-2, <-3 | WHZ <-2, <-3, >+2 | N children
    *_pair("6.1", "Child malnourishment", 8,
           [Col(0, "underweight", 7), Col(2, "stunting", 7), Col(4, "wasting", 7), Col(6, "overweight", 7)],
           population=_U5, age_group="0-59 months"),
    # 0-3m: excl, N | 0-5m: excl, N | 6-9m: bm + solid, N | 12-15m: bf, N | 20-23m: bf, N
    *_pair("6.4", "Breastfeeding status", 10, [Col(2, "exclusive_breastfeeding", 3)],
           population=_EBF, age_group="0-5 months"),
    # BCG, Penta1-3, Polio0-3, Measles, All, None, % with card, N
    *_pair("7.2", "Vaccinations by background characteristics", 13,
           [Col(3, "vaccination_dtp3", 12), Col(8, "vaccination_mcv1", 12),
            Col(9, "fully_vaccinated_basic", 12)], population=_C12, age_group="12-23 months"),
    # % had diarrhoea, N | ORS packet, homemade fluid, pre-packaged, no treatment, ORT rate, N
    *_pair("7.4", "Oral rehydration treatment", 8, [Col(2, "diarrhoea_ors", 7)],
           population=_DIA, age_group="0-59 months"),
    # % ARI, N | 15 providers, any appropriate provider, N with suspected pneumonia
    *_pair("7.6", "Care seeking for suspected pneumonia", 19, [Col(17, "ari_care_sought", 18)],
           population=_ARI, age_group="0-59 months"),
    # any net, >1 net, avg nets, ever-treated net, ITN, N households
    *_pair("7.11", "Availability of insecticide treated nets", 6,
           [Col(4, "itn_household_ownership", 5)], population="Households"),
    # bednet, ITN, untreated, DK treated, DK slept, did not sleep under, N
    *_pair("7.12", "Children sleeping under bednets", 7, [Col(1, "itn_use_children", 6)],
           population=_NET, age_group="0-59 months"),
    # Not using, 13 methods, Total, Any modern, Any traditional, Any, N
    TableSpec("9.1a", "Use of Contraception - Women", 19,
              [Col(17, "contraceptive_prevalence_any", 18),
               Col(15, "contraceptive_prevalence_modern", 18)], population=_MARRIED, **_F),
    TableSpec("9.1b", "Use of Contraception", 19,
              [Col(17, "contraceptive_prevalence_any", 18),
               Col(15, "contraceptive_prevalence_modern", 18)], population=_MARRIED, **_F),
    # Doctor/CO, Nurse/midwife, TBA, CHW, Relative, Other, No ANC, Total, % skilled, N
    *_pair("9.3", "Antenatal care provider", 10, [Col(8, "anc_skilled_provider", 9)],
           population=_W2, **_F),
    # Doctor, Nurse/midwife, TBA, CHW, Relative, Other, No attendant, Total, % skilled,
    # % health facility, N
    *_pair("9.7", "Assistance during delivery", 11,
           [Col(8, "skilled_birth_attendance", 10), Col(9, "facility_delivery", 10)],
           population=_W2, **_F),
]
# 5.3: rates for the TEN-year period by district (other population; national Total kept)
DISTRICT_SPECS = [
    TableSpec("5.3", "Early childhood mortality rates by district", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")], population=_MORT10),
]

FIXES: dict = {}
END_PATTERNS = [r"^[A-Z][A-Z ,&-]{3,}\s\d{1,3}$", r"^\d{1,3}\s[A-Z][A-Z ,&-]{3,}$",  # running footers
                r"^Figure\s\d",
                r"^Tables?\s\d{1,2}\.\d{1,2}[a-z]?\s+(?:and|show|present)"]   # running text after a table
_TITLE_ALONE = re.compile(r"^Table (\d{1,2}\.\d{1,2}[a-z]?)$")


def _pages(path: str) -> list[list[str]]:
    """Report pages with "Table 6.1a" + next-line title joined into the
    reader's "Table 6.1a: Child malnourishment"; "(*)" read as "*". No figure
    is changed."""
    out = []
    for lines in mr.read_mics_pages(path):
        new, k = [], 0
        while k < len(lines):
            l = lines[k].strip().replace("(*)", "*")
            m = _TITLE_ALONE.match(l)
            if m and k + 1 < len(lines):
                new.append(f"Table {m.group(1)}: {lines[k + 1].strip()}")
                k += 2
                continue
            new.append(l)
            k += 1
        out.append(new)
    return out


def _mmr(pages: list[list[str]]) -> list[dict]:
    """The national maternal mortality ratio of Table 13.3a (first, "Total", block)."""
    pi, li = mr.find_table(pages, TableSpec("13.3a", "Maternal Mortality", 1, []))[0]
    for s in pages[pi][li:]:
        m = re.match(r"^Maternal Mortality Ratio(?:\s+-)+\s+(\d{2,4})$", s)
        if m:
            return [{"topic": "maternal_mortality_ratio", "population": _MMR, "sex": "female",
                     "age_group": "15-49", "breakdown": "total", "breakdown_label": "Total",
                     "breakdown_value": "Total", "geography": "Total country",
                     "value": float(m.group(1)), "unit": "per_100000_live_births",
                     "ci_low": None, "ci_high": None, "base_n": None, "flag": "",
                     "table_ref": "Table 13.3a", "series_code": "T13.3a:mmr"}]
    raise ValueError("Table 13.3a: maternal mortality ratio row not found")


def parse(local_path: str):
    pages = _pages(local_path)
    recs = []
    for spec in SPECS + DISTRICT_SPECS:
        recs.extend(mr.parse_table(pages, spec, HEADINGS, WRAPPED, FIXES.get(spec.table), END_PATTERNS))
    recs.extend(_mmr(pages))
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type="mics")


PARSERS = {"malawi_mics_2006": parse}
SOURCE_FILE = ("Malawi", "malawi_mics_2006_final_report.pdf")
CHECKS = {
    ("neonatal_mortality_rate", _MORT): 33.0,
    ("neonatal_mortality_rate", _MORT10): 37.0,
    ("underweight", _U5): 20.5,
    ("stunting", _U5): 46.0,
    ("wasting", _U5): 3.5,
    ("overweight", _U5): 6.1,
    ("exclusive_breastfeeding", _EBF): 56.7,
    ("vaccination_dtp3", _C12): 86.4,
    ("vaccination_mcv1", _C12): 84.4,
    ("fully_vaccinated_basic", _C12): 70.4,
    ("diarrhoea_ors", _DIA): 51.4,
    ("ari_care_sought", _ARI): 51.8,
    ("itn_household_ownership", "Households"): 37.8,
    ("itn_use_children", _NET): 24.7,
    ("contraceptive_prevalence_any", _MARRIED): 41.0,
    ("contraceptive_prevalence_modern", _MARRIED): 38.4,
    ("anc_skilled_provider", _W2): 91.9,
    ("skilled_birth_attendance", _W2): 53.6,
    ("facility_delivery", _W2): 53.8,
    ("maternal_mortality_ratio", _MMR): 807.0,
}
