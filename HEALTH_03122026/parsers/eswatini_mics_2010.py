"""Eswatini (Swaziland) MICS 2010 final report (CSO) -> tidy health rows.

Official name: "Swaziland Multiple Indicator Cluster Survey 2010, Final
Report" (MICS4). Carried out in 2010 by the Central Statistical Office (CSO)
in collaboration with the Ministry of Health and other partners, as part of
the global MICS programme, with technical and financial support from UNICEF.
Source: CSO's own file (swazistats.org.sz/images/reports/2010 SWAZILAND
MICS4 REPORT.pdf, via its Wayback `id_` capture; see
sources/eswatini_mics_2010.yaml). Survey year 2010 -> period 2010,
reference_period "2010", survey_type "mics".

Geography: the 4 regions (Hhohho, Manzini, Shiselweni, Lubombo) -> breakdown
`region`.

PARTIAL ROUND - reader limitation: in this PDF most tables of the child
mortality, nutrition and child health chapters (CM, NU, CH) carry a broken
text layer (glyphs stored under a private, shifted or Type-3 encoding: the
extracted text reads "7 D E O H" for "Table"), so they cannot be read
without OCR, which is out of scope. The reproductive health tables (RH.4A,
RH.6, RH.7, RH.9, RH.10) have a clean text layer and are read. MICS4 prints
the Total row LAST.

NOT IN THIS ROUND: neonatal mortality, nutrition (stunting, wasting,
overweight, underweight), breastfeeding, vaccination, diarrhoea treatment,
ARI care, ITN (text layer unreadable, see above); demand satisfied by
modern methods (RH.5 prints demand satisfied by any method only); PNC checks
and ANC 8+ (not tabulated); anaemia, HIV prevalence, health insurance (not
measured).
"""
from __future__ import annotations

import re

from . import mics_report as mr
from .mics_report import Col, TableSpec, to_frame

SURVEY = "Eswatini MICS 2010"
REFERENCE_PERIOD = "2010"
PERIOD = "2010"

HEADINGS = {
    "age of woman": "age",
    "mother's age at birth": "mother_age",
    "wealth index quintiles": "wealth_quintile",
    "number of anc visits": "anc_visits",
}
WRAPPED: set = set()

_W2 = "Women age 15-49 with a live birth in the last 2 years"
_F = dict(sex="female", age_group="15-49")
_MARRIED = "Currently married women age 15-49"

SPECS = [
    # Not using, F.ster, M.ster, IUCD, Inj, Implants, Pill, M.condom, F.condom, Diaphragm, LAM,
    # Periodic abst., Withdrawal, Other, Any modern, Any traditional, Any, N
    TableSpec("RH.4A", "Use of contraception: women currently married or in union", 18,
              [Col(16, "contraceptive_prevalence_any", 17),
               Col(14, "contraceptive_prevalence_modern", 17)], population=_MARRIED, **_F),
    # Doctor, Nurse/midwife, Other/missing, No ANC, Total, % skilled, N
    TableSpec("RH.6", "Antenatal care provider", 7,
              [Col(5, "anc_skilled_provider", 6)], population=_W2, **_F),
    # None, 1, 2, 3, 4+, Missing/DK, Total, N
    TableSpec("RH.7", "Number of ANC visits", 8,
              [Col(4, "anc_4plus_visits", 7)], population=_W2, **_F),
    # Doctor, Nurse/midwife, TBA, CHW/RHM, Relative/friend, Other/missing, No attendant, Total,
    # % skilled, % C-section, N
    TableSpec("RH.9", "Assistance during delivery", 11,
              [Col(8, "skilled_birth_attendance", 10)], population=_W2, **_F),
    # Public, Private, Home, Other, Missing, Total, % health facility, N
    TableSpec("RH.10", "Place of delivery", 8,
              [Col(6, "facility_delivery", 7)], population=_W2, **_F),
]

# Misprinted cell as extracted -> as meant: "(0.00" for "(0.0)" (traditional methods, 15-19)
FIXES = {
    "RH.4A": {
        "15–19 (45.8) (0.0) (0.0) (0.0) (24.2) (0.0) (10.5) (19.5) (0.0) (0.0) (0.0) (0.0) (0.0) (0.0) "
        "(54.2) (0.00 (54.2) 47":
            "15–19 (45.8) (0.0) (0.0) (0.0) (24.2) (0.0) (10.5) (19.5) (0.0) (0.0) (0.0) (0.0) (0.0) (0.0) "
            "(54.2) (0.0) (54.2) 47",
    },
}
END_PATTERNS = [r"^\d{1,3}$"]          # the page number printed under a table


def _pages(path: str) -> list[list[str]]:
    """Report pages; a continuation page printed WITHOUT a title (RH.4A
    continues on the next page with only the page number above its rows) is
    given the reader's untitled-continuation line "Table <id> (cont'd)"."""
    pages = mr.read_mics_pages(path)
    ids = {s.table for s in SPECS}
    for k in range(1, len(pages)):
        prev = next((re.match(r"^Table (\S+): ", l) for l in pages[k - 1][:6]
                     if re.match(r"^Table (\S+): ", l)), None)
        if (prev and prev.group(1) in ids and not any(l.startswith("Table") for l in pages[k][:6])
                and any(re.match(r"^Total [\d(.]", l) for l in pages[k])
                and not any(re.match(r"^Total [\d(.]", l) for l in pages[k - 1])):
            pages[k] = [f"Table {prev.group(1)} (cont'd)"] + pages[k]
    return pages


def parse(local_path: str):
    pages = _pages(local_path)
    recs = []
    for spec in SPECS:
        recs.extend(mr.parse_table(pages, spec, HEADINGS, WRAPPED, FIXES.get(spec.table), END_PATTERNS))
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type="mics")


PARSERS = {"eswatini_mics_2010": parse}
SOURCE_FILE = ("Eswatini", "eswatini_mics_2010_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_any", _MARRIED): 65.2,
    ("contraceptive_prevalence_modern", _MARRIED): 63.0,
    ("anc_skilled_provider", _W2): 96.8,
    ("anc_4plus_visits", _W2): 76.6,
    ("skilled_birth_attendance", _W2): 82.0,
    ("facility_delivery", _W2): 80.4,
}
