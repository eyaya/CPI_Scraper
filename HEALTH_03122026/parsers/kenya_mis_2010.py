"""Kenya MIS 2010 final report (DOMC, KNBS, with ICF Macro) -> tidy health rows.

Official name: "2010 Kenya Malaria Indicator Survey" (KMIS 2010), carried out by
the Division of Malaria Control (DOMC) of the Ministry of Public Health and
Sanitation in partnership with the Kenya National Bureau of Statistics (KNBS);
ICF Macro technical assistance. SOURCE IS THE DHS PROGRAM (ICF) COPY, MIS7 - a
fallback: KNBS's site (WordPress media library searched Nov 2026) and the
Internet Archive's index of PDFs on knbs.or.ke / www.knbs.or.ke hold no copy of
the 2010 KMIS report. See sources/kenya_mis_2010.yaml. Fieldwork July -
September 2010 -> period 2010, reference_period "2010". survey_type "mis".

Breakdowns as printed: residence, malaria endemicity zone (highland epidemic,
lake endemic, coast endemic, semi-arid seasonal, low risk ->
`malaria_endemicity`), education, wealth quintile, age, sex, ... No province
rows, so no `region` breakdown. Table titles carry a colon ("Table 4.3:") and
some zone names wrap onto the line BELOW their row ("Highland" / "epidemic"):
both are normalised in `_clean`.

In-scope topics: ITN household ownership (Table 4.3, the ITN columns),
children under an ITN (4.5), ANC from a skilled provider for the most recent
birth in the 5 years before the survey (5.6).

NOT IN THIS ROUND: anaemia (Table 6.4 prints severe / moderate / no anaemia
with an 11 g/dl cut-off for all children 6 months - 14 years, no "any
anaemia" column for children 6-59 months by the DHS definition; never
derived); no delivery, immunisation, nutrition, mortality or HIV module.
"""
from __future__ import annotations

import re

from .dhs_report import Col, TableSpec, parse_table, read_pdf_lines, to_frame

SURVEY = "Kenya MIS 2010"
SURVEY_TYPE = "mis"
REFERENCE_PERIOD = "2010"
PERIOD = "2010"

HEADINGS = {
    "malaria endemicity": "malaria_endemicity",
    "age (in years)": "age",
    "age (in months)": "age",
    "mother's age at birth": "mother_age",
}
WRAPPED = {"primary", "secondary", "secondary and"}

_HH = "Households"
_CH = "Children under age 5 who stayed in the household the night before the survey"
_W5 = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"

SPECS = [
    # any net: % >=1, % >1, avg | LLIN: % >=1, % >1, avg | ITN: % >=1, % >1, avg | N hh
    TableSpec("4.3", "Household possession of mosquito nets", 10,
              [Col(6, "itn_household_ownership", 9)], population=_HH,
              header_end=r"^hold hold one hold"),
    # % any net, % LLIN, % ITN, % ITN or IRS, N | in hh with ITN: % ITN, N
    TableSpec("4.5", "Use of mosquito nets by children", 7, [Col(2, "itn_use_children", 4)],
              population=_CH, age_group="0-59 months", header_end=r"^months\d?$"),
    # Doctor, Nurse/midwife, TBA, CHW, Missing, No one, Total, % skilled, N women
    TableSpec("5.6", "Antenatal care", 9, [Col(7, "anc_skilled_provider", 8)],
              population=_W5, sex="female", age_group="15-49",
              header_end=r"^attendant worker"),
]


def _clean(pages):
    """Rule lines dropped; "Table 4.3:" -> "Table 4.3"; a lower-case label
    fragment printed BELOW its row ("epidemic") is put back into the label."""
    out = []
    for p in pages:
        new: list[str] = []
        for s in p:
            s = s.strip()
            if not s or re.fullmatch(r"[–—�\- ]+", s):
                continue
            s = re.sub(r"^(Table \d+\.\d+)(?:,? continued)?:", lambda m: m.group(1) + (" (continued)" if "continued" in m.group(0) else ""), s)
            s = s.replace("–", "-")
            if s.startswith("Total includes "):
                s = "Note: " + s
            if (re.fullmatch(r"[a-z][a-z ,]*", s) and new
                    and re.search(r"\d$", new[-1]) and re.match(r"^[A-Z][A-Za-z ,-]*\s\d", new[-1])):
                new[-1] = re.sub(r"^([A-Za-z ,-]+?)(\s+\d)", lambda m: m.group(1) + " " + s + m.group(2),
                                 new[-1], count=1)
                continue
            new.append(s)
        out.append(new)
    return out


def parse(local_path: str):
    pages = _clean(read_pdf_lines(local_path))
    recs = []
    for spec in SPECS:
        recs.extend(parse_table(pages, spec, HEADINGS, WRAPPED))
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type=SURVEY_TYPE)


PARSERS = {"kenya_mis_2010": parse}
SOURCE_FILE = ("Kenya", "kenya_mis_2010_final_report.pdf")
CHECKS = {
    ("itn_household_ownership", _HH): 47.9,
    ("itn_use_children", _CH): 42.2,
    ("anc_skilled_provider", _W5): 85.8,
}
