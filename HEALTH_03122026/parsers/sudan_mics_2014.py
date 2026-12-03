"""Sudan MICS 2014 final report (CBS) -> tidy health rows.

Official name: "Sudan Multiple Indicator Cluster Survey 2014, Final Report"
(MICS5, December 2015). Carried out in 2014 by the Central Bureau of
Statistics (CBS, Ministry of Cabinet) as part of the Global MICS Programme,
with technical and financial support from UNICEF. Source: CBS's own file
(cbs.gov.sd/resources/uploads/files/<Arabic file name: "final report of the
multiple indicator survey 2014">.pdf, via its Wayback `id_` capture; see
sources/sudan_mics_2014.yaml). Despite the Arabic file name the report is
the ENGLISH edition (395 pages, text layer present). Fieldwork August -
November 2014 -> period 2014, reference_period "2014", survey_type "mics".

Geography: the 18 states -> breakdown `region` (labels as printed: the
report spells "North Darfor" in some tables and "North Darfur" in others).

CBS typeset the report itself, not in the standard MICS template, so the
module normalises the pages before the shared MICS reader sees them
(_pages): the national row is labelled "Sudan" (read as the Total row), the
group heading is printed on the SAME line as the first row of its group
("Sex Male 34.6 ...", "Wealth index Poorest ...") with the rest of a wrapped
heading on the lines in between ("index", "quintile"), continuation pages
carry no title, only the repeated column header (given the reader's
"Table <id> (cont'd)" line), and pages end in "Page | 43"; a mean z-score "-.8" is read as -0.8. No figure is
changed.

Topic notes: CH.2 prints DPT3 for children 12-23 months but measles (MCV1)
and "Full" (BCG, Polio3, DPT3 and Measles per the Sudan schedule) for
children 24-35 months, so those two carry the 24-35 month population. Any
ORS = "Any ORS" (packet or pre-packaged fluid); zinc = "Any zinc" (CH.7).
Neonatal mortality is the five-year rate of CM.2a / CM.2b (Northern model;
national kept once). Skilled attendance (RH.10, "Delivery assisted by any
skilled attendant") counts certified (village) midwives as skilled, as the
report does.

PRINTED AS-IS, flagged here: RH.10 prints skilled attendance for the
POOREST quintile as ".0" although its attendant columns sum to about 48;
the printed figure is kept (as-published rule). RH.8 prints no wealth
rows (the table ends after education).

NOT IN THIS ROUND: ORS+zinc (not tabulated: CH.8's first column repeats
any zinc), demand satisfied by modern methods (RH.6: any method only), ANC
8+ (not tabulated), low birth weight (NU.1 prints an adjusted estimate for
all last live births), ITN indicators (no malaria module tables), anaemia,
HIV prevalence, maternal mortality, health insurance (not measured).
"""
from __future__ import annotations

import re

from . import mics_report as mr
from .mics_report import Col, TableSpec, to_frame

SURVEY = "Sudan MICS 2014"
REFERENCE_PERIOD = "2014"
PERIOD = "2014"

HEADINGS = {
    "state": "region",
    "sex of child": "sex",
    "birth order": "birth_order",
    "previous birth interval": "birth_interval",
    "mother's age at birth": "mother_age",
    "place of delivery": "place_of_delivery",
    "type of delivery": "delivery_type",
    "number of living children": "living_children",
}
WRAPPED: set = set()

_W2 = "Women age 15-49 with a live birth in the last 2 years"
_F = dict(sex="female", age_group="15-49")
_MARRIED = "Currently married women age 15-49"
_U5 = "Children under age 5"
_MORT = "Births in the 5-year period preceding the survey"
_DIA = "Children under age 5 with diarrhoea in the last 2 weeks"
_ARI = "Children under age 5 with symptoms of ARI in the last 2 weeks"
_C12 = "Children age 12-23 months"
_C24 = "Children age 24-35 months"
_NB = "Last live births in the last 2 years"

SPECS = [
    # NMR, PNMR, IMR, CMR, U5MR (five-year period, Northern model)
    TableSpec("CM.2a", "Early Childhood Mortality", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")], population=_MORT),
    TableSpec("CM.2b", "Early Childhood Mortality", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")], population=_MORT),
    # WAZ <-2, <-3, mean, N | HAZ <-2, <-3, mean, N | WHZ <-2, <-3, >+2, mean, N
    TableSpec("NU.2", "Nutritional status of children", 13,
              [Col(0, "underweight", 3), Col(4, "stunting", 7), Col(8, "wasting", 12),
               Col(10, "overweight", 12)], population=_U5, age_group="0-59 months"),
    # 0-5m: exclusive, predominant, N | 12-15m: bf, N | 20-23m: bf, N
    TableSpec("NU.4", "Breastfeeding", 7, [Col(0, "exclusive_breastfeeding", 2)],
              population="Living children age 0-5 months", age_group="0-5 months"),
    # 12-23m: BCG, Polio 0-3, DPT 1-3, card seen, N | 24-35m: Measles 1, 2, Full, card seen, N
    TableSpec("CH.2", "Vaccinations by background characteristics", 15,
              [Col(7, "vaccination_dtp3", 9)], population=_C12, age_group="12-23 months"),
    TableSpec("CH.2", "Vaccinations by background characteristics", 15,
              [Col(10, "vaccination_mcv1", 14), Col(12, "fully_vaccinated_basic", 14)],
              population=_C24, age_group="24-35 months"),
    # ORS: packet, pre-packaged, any | RHF: juice, rice water, water, any | ORS or RHF |
    # zinc: tablet, syrup, any | N
    TableSpec("CH.7", "Oral rehydration solutions, recommended homemade fluids, and zinc", 12,
              [Col(2, "diarrhoea_ors", 11), Col(10, "diarrhoea_zinc", 11)],
              population=_DIA, age_group="0-59 months"),
    # Public, Private, Community provider, Other source, Health facilities or providers [1],
    # No advice sought, % antibiotics [2], N
    TableSpec("CH.10", "Care-seeking for and antibiotic treatment of symptoms of acute respiratory "
              "infection (ARI)", 8,
              [Col(4, "ari_care_sought", 7)], population=_ARI, age_group="0-59 months"),
    # Not using, 12 methods, Any modern, Any traditional, Any, N
    TableSpec("RH.5", "Use of contraception", 17,
              [Col(15, "contraceptive_prevalence_any", 16),
               Col(13, "contraceptive_prevalence_modern", 16)], population=_MARRIED, **_F),
    # 8 provider columns, No ANC, Any skilled provider, N
    TableSpec("RH.7", "Antenatal care coverage", 11,
              [Col(9, "anc_skilled_provider", 10)], population=_W2, **_F),
    # No ANC, 1, 2, 3, 4+, Missing | timing x6 | N women, median, N with ANC
    TableSpec("RH.8", "Number of antenatal care visits", 15,
              [Col(4, "anc_4plus_visits", 12)], population=_W2, **_F),
    # 8 attendant columns, any skilled, C-section (before, after, total), N
    TableSpec("RH.10", "Assistance during delivery", 13,
              [Col(8, "skilled_birth_attendance", 12)], population=_W2, **_F),
    # Public, Private, Home, Other, Missing, Delivered in health facility, N
    TableSpec("RH.11", "Place of delivery", 7,
              [Col(5, "facility_delivery", 6)], population=_W2, **_F),
    # Check in facility, PNC visit x5, No PNC, Missing, PNC check for the newborn, N
    TableSpec("RH.13", "Post-natal health checks for new-borns", 10,
              [Col(8, "postnatal_check_newborn_2days", 9)], population=_NB),
    TableSpec("RH.15", "Post-natal health checks for mothers", 10,
              [Col(8, "postnatal_check_mother_2days", 9)], population=_W2, **_F),
]

FIXES: dict = {}

END_PATTERNS = [r"^Page\s*\|",          # running footer "Page | 43"
                r"^\[[a-z*\d]\]",       # footnotes "[a] Includes ...", "[*] Based on ..."
                r"^\d{1,3}$"]           # the page number printed under a table

# A group heading printed on the line of its group's first row -> (heading line).
_HEAD_ON_ROW = [
    (r"^Sex (?=(?:Male|Female|Boys|Girls)\b)", "Sex"),
    (r"^State (?=\S)", "State"),
    (r"^Area (?=(?:Urban|Rural)\b)", "Area"),
    (r"^Age (?=\d|Less\b)", "Age"),
    (r"^Mother'?s age at birth (?=\d|Less\b)", "Mother's age at birth"),
    (r"^Mother'?s age at (?=\d|Less\b)", "Mother's age at birth"),
    (r"^Mother'?s age (?=\d|Less\b)", "Mother's age at birth"),
    (r"^Mother'?s (?=Less\b)", "Mother's age at birth"),
    (r"^Mother'?s (?=None\b)", "Mother's education"),
    (r"^Education (?=None\b)", "Education"),
    (r"^Wealth [Ii]ndex (?=Poorest\b)", "Wealth index quintile"),
    (r"^Wealth (?=Poorest\b)", "Wealth index quintile"),
    (r"^Number of (?=0 )", "Number of living children"),
    (r"^Place of (?=Home\b)", "Place of delivery"),
    (r"^Type of (?=Vaginal\b)", "Type of delivery"),
]
_HEAD_ON_ROW = [(re.compile(p), h) for p, h in _HEAD_ON_ROW]
# The rest of a wrapped heading, printed on its own line or before a row label.
_FRAG_LINE = re.compile(r"^(?:education|index|Index|quintile|index quintile|Index quintile|age at|"
                        r"age at birth|at birth|birth|delivery|living|children)$")
_FRAG_ROW = re.compile(r"^(?:age at|birth|delivery|quintile|Index quintile|index|Index|living)\s+(?=\S)")
_TITLE = re.compile(r"^Table\s+([A-Z]{2}\.\d+[ab]?)\s*:")


def _is_row(l: str) -> bool:
    """A printed row: a label followed by at least three figures."""
    return len(re.findall(r"(?:(?<=\s)|^)\(?[-\d.,*]+\)?(?=\s|$)", l)) >= 3


def _pages(path: str) -> list[list[str]]:
    ids = {s.table for s in SPECS}
    pages = mr.read_mics_pages(path)
    out, prev_head, prev_id = [], None, None
    for lines in pages:
        lines = [l.replace("�", "'").replace("’", "'") for l in lines]
        tid = next((m.group(1) for m in (_TITLE.match(l) for l in lines) if m), None)
        if tid is None and prev_id and prev_head and lines and lines[0].strip() in prev_head:
            lines = [f"Table {prev_id} (cont'd)"] + lines        # untitled continuation page
            cur = prev_id
        else:
            cur = tid if tid in ids else None
        new = []
        for l in lines:
            if cur and _is_row(l):
                l = re.sub(r"(?<=\s)-\.(?=\d)", "-0.", l)      # NU.2 mean z-scores "-.8"
                l = re.sub(r"^Sudan(?= [\d(.*-])", "Total", l)
                l = _FRAG_ROW.sub("", l)
                for rx, head in _HEAD_ON_ROW:
                    if rx.match(l):
                        new.append(head)
                        l = rx.sub("", l)
                        break
            elif cur and _FRAG_LINE.match(l.strip()):
                continue
            new.append(l)
        out.append(new)
        if cur:
            if cur != prev_id or tid:
                k = next((i for i, l in enumerate(lines) if _TITLE.match(l) or "(cont'd)" in l), 0)
                prev_head = {l.strip() for l in lines[k + 1:k + 14] if not _is_row(l)}
            prev_id = cur
        else:
            prev_id, prev_head = None, None
    return out


def parse(local_path: str):
    pages = _pages(local_path)
    recs = []
    for spec in SPECS:
        recs.extend(mr.parse_table(pages, spec, HEADINGS, WRAPPED, FIXES.get(spec.table), END_PATTERNS))
    # CM.2a and CM.2b both print the same national rate: keep it once (from CM.2a)
    recs = [r for r in recs if not (r["table_ref"] == "Table CM.2b" and r["breakdown"] == "total")]
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type="mics")


PARSERS = {"sudan_mics_2014": parse}
SOURCE_FILE = ("Sudan", "sudan_mics_2014_final_report.pdf")
CHECKS = {
    ("neonatal_mortality_rate", _MORT): 32.6,
    ("underweight", _U5): 33.0,
    ("stunting", _U5): 38.2,
    ("wasting", _U5): 16.3,
    ("overweight", _U5): 3.0,
    ("exclusive_breastfeeding", "Living children age 0-5 months"): 55.4,
    ("vaccination_dtp3", _C12): 73.9,
    ("vaccination_mcv1", _C24): 80.8,
    ("fully_vaccinated_basic", _C24): 62.7,
    ("diarrhoea_ors", _DIA): 19.6,
    ("diarrhoea_zinc", _DIA): 15.2,
    ("ari_care_sought", _ARI): 48.3,
    ("contraceptive_prevalence_any", _MARRIED): 12.2,
    ("contraceptive_prevalence_modern", _MARRIED): 11.7,
    ("anc_skilled_provider", _W2): 79.1,
    ("anc_4plus_visits", _W2): 50.7,
    ("skilled_birth_attendance", _W2): 77.5,
    ("facility_delivery", _W2): 27.7,
    ("postnatal_check_newborn_2days", _NB): 27.7,
    ("postnatal_check_mother_2days", _W2): 26.6,
}
