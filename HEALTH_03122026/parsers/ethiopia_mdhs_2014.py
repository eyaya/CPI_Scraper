"""Ethiopia Mini DHS 2014 report (CSA) -> tidy health rows.

Official name: "Ethiopia Mini Demographic and Health Survey 2014" (2014
EMDHS). Conducted under the aegis of the Ministry of Health and implemented
by the Central Statistical Agency (CSA, now the Ethiopian Statistics
Service); technical assistance from experts hired by the World Bank (no ICF
role, not in the DHS Program catalogue). Source: CSA's own file on
statsethiopia.gov.et (Wayback `id_` capture of /wp-content/uploads/2019/06/
Ethiopia-Demographic-Health-Survey-Report-2014.pdf; see
sources/ethiopia_mdhs_2014.yaml). Fieldwork 10 January - end of April 2014,
so period = reference_period = 2014.

A reduced DHS questionnaire: chapters on family planning, maternal health and
child nutrition only. GEOGRAPHY: 9 regional states and 2 city
administrations, heading "Region" -> breakdown `region` (11 rows). The
report also prints PSNP (Productive Safety Nets Programme) household status
-> breakdown `psnp`.

SPECIAL CASES: ANC 4+ by residence only (Table 6.2, read by `_anc4`).
Anthropometry uses the 2006 WHO Child Growth Standards; mean Z-scores are
printed negative-in-parentheses (not read).

NOT IN THIS ROUND (not collected in the mini survey): demand satisfied by
modern methods, neonatal mortality (no birth-history mortality chapter),
vaccination, ARI, diarrhoea treatment, low birth weight, breastfeeding,
anaemia, ITN, HIV, maternal mortality, health insurance, newborn PNC.

Column positions were read off each printed header and checked against a
data row; indices are 0-based among the row's numeric columns.
"""
from __future__ import annotations

import re

from .dhs_report import Col, TableSpec, _group_lines, parse_table, read_pdf_lines, to_frame

SURVEY = "Ethiopia Mini DHS 2014"
REFERENCE_PERIOD = "2014"
PERIOD = "2014"

HEADINGS = {
    "psnp": "psnp",
    "psnp household": "psnp",
    "psnp households": "psnp",
    "productive safety net programme": "psnp",
    "safety net program households": "psnp",
    "productive safety net program households": "psnp",
    "birth interval in months": "birth_interval",
    "mother's nutritional status": "mother_nutritional_status",
    "birth size": "size_at_birth",
}
WRAPPED = {"benishangul-", "not interviewed", "not interviewed,", "normal (bmi 18.5-",
           "overweight/obese", "thin (bmi"}

_CMW = "Currently married women age 15-49"
_WOMEN_5Y = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_WOMEN_2Y = "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)"
_BIRTHS_5Y = "Live births in the 5 years preceding the survey"
_NUT = "Children under age 5 (de facto, measured)"

_F = dict(sex="female", age_group="15-49")

SPECS = [
    # Any, Any modern, F.ster, Pill, IUD, Inj, Implants, M.condom, Other, Any trad, Rhythm,
    # Withdrawal, Other, Not using, Total, wN, uN
    TableSpec("5.3", "Current use of contraceptive methods by background", 17,
              [Col(0, "contraceptive_prevalence_any", 15),
               Col(1, "contraceptive_prevalence_modern", 15)], population=_CMW, **_F),
    # Doctor, Nurse/midwife, Other HW, HEW, TBA, VCHW, Other, Missing, No ANC, Total,
    # % skilled, wN, uN
    TableSpec("6.1", "Antenatal care", 13, [Col(10, "anc_skilled_provider", 11)],
              population=_WOMEN_5Y, **_F),
    # Public, Private, Home, Other, Missing, Total, % facility, wN, uN
    TableSpec("6.6", "Place of delivery", 9, [Col(6, "facility_delivery", 7)], population=_BIRTHS_5Y),
    # Doctor, Nurse/midwife, HEW, TBA, VCHW/other, Relative/other, No one, Missing, Total,
    # % skilled, % C-section, wN, uN
    TableSpec("6.7", "Assistance during delivery", 13, [Col(9, "skilled_birth_attendance", 11)],
              population=_BIRTHS_5Y),
    # <4h, 4-23h, 1-2d, 3-6d, 7-41d, DK, No PNC, Total, % in 2 days, wN, uN
    TableSpec("6.9", "Timing of first postnatal checkup for the mother", 11,
              [Col(8, "postnatal_check_mother_2days", 9)], population=_WOMEN_2Y, **_F),
    # HAZ <-3, <-2, mean | WHZ <-3, <-2, >+2, mean | WAZ <-3, <-2, >+2, mean | wN, uN
    TableSpec("7.1", "Nutritional status of children", 13,
              [Col(1, "stunting", 11), Col(4, "wasting", 11), Col(5, "overweight", 11),
               Col(8, "underweight", 11)], population=_NUT, age_group="0-59 months"),
]


def _rotated_lines(page):
    """Lines of a page whose table is set as ROTATED TEXT on an upright page
    (no /Rotate): words of the dominant vertical direction are turned back into
    reading order; the horizontal running header/page number is dropped.
    None if the page is mostly horizontal text."""
    d = page.get_text("dict")
    dirs = {}
    for b in d["blocks"]:
        for li, l in enumerate(b.get("lines", [])):
            dirs[(b["number"], li)] = tuple(round(x) for x in l["dir"])
    up = sum(v == (0, -1) for v in dirs.values())
    dn = sum(v == (0, 1) for v in dirs.values())
    if max(up, dn) <= sum(v == (1, 0) for v in dirs.values()):
        return None
    want = (0, -1) if up >= dn else (0, 1)
    ws = []
    for w in page.get_text("words"):
        if dirs.get((w[5], w[6])) != want:
            continue
        if want == (0, -1):          # text runs bottom-to-top
            ws.append((-w[3], w[0], -w[1], w[2], w[4]))
        else:                        # text runs top-to-bottom
            ws.append((w[1], -w[2], w[3], -w[0], w[4]))
    return _group_lines(ws)


_NOTE_STARTS = ("An asterisk indicates", "Figures in parentheses are based", "PSNP = ",
                "VCHW = ", "HEW = ")


def _pages(path: str) -> list[list[str]]:
    """Engine page lines: rotated-text pages re-read in reading order; a footnote
    marker on its own line joined to its text; un-prefixed notes become "Note: ..."."""
    import pymupdf
    pymupdf.TOOLS.mupdf_display_errors(False)
    pages = read_pdf_lines(path)
    with pymupdf.open(path) as doc:
        for i, p in enumerate(doc):
            if p.rotation == 0:
                r = _rotated_lines(p)
                if r is not None:
                    pages[i] = r
    out = []
    for lines in pages:
        keep: list[str] = []
        for l in lines:
            s = l.strip()
            if keep and re.fullmatch(r"\d", keep[-1]) and re.match(r"[A-Z][a-z]", s):
                keep[-1] = f"{keep[-1]} {s}"
                continue
            if s.startswith(_NOTE_STARTS):
                s = "Note: " + s
            elif s.startswith("(Continued"):
                s = s[1:]
            keep.append(s)
        out.append(keep)
    return out


def _anc4(pages) -> list[dict]:
    """Table 6.2 prints ANC visits as ROWS by residence (Urban, Rural, Total)."""
    rx = re.compile(r"^Table 6\.2\s+Number of antenatal care visits")
    for lines in pages:
        if sum("...." in l for l in lines) >= 3 or not any(rx.match(l) for l in lines):
            continue
        n = v = None
        for l in lines:
            m = re.search(r"[Nn]umber of women\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)$", l)
            if m and n is None:
                n = [float(x.replace(",", "")) for x in m.groups()]
            m = re.match(r"^4\+\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)$", l)
            if m and v is None:
                v = [float(x) for x in m.groups()]
        if v:
            n = n or [None] * 3
            return [{"topic": "anc_4plus_visits", "population": _WOMEN_5Y, "sex": "female",
                     "age_group": "15-49", "breakdown": slug, "breakdown_label": lab,
                     "breakdown_value": val, "geography": "Total country", "value": v[k],
                     "unit": "percent", "ci_low": None, "ci_high": None, "base_n": n[k],
                     "flag": "", "table_ref": "Table 6.2", "series_code": f"T6.2:c{k}"}
                    for k, (slug, lab, val) in enumerate([("residence", "Residence", "Urban"),
                                                          ("residence", "Residence", "Rural"),
                                                          ("total", "Total", "Total")])]
    raise ValueError("Table 6.2 '4+' row not found")


def parse(local_path: str):
    pages = _pages(local_path)
    recs = [r for spec in SPECS for r in parse_table(pages, spec, HEADINGS, WRAPPED)]
    for r in recs:                           # "Benishangul-" wrapped above "Gumuz"
        if r["breakdown_value"] == "Benishangul- Gumuz":
            r["breakdown_value"] = "Benishangul-Gumuz"
            if r["breakdown"] == "region":
                r["geography"] = "Benishangul-Gumuz"
    recs += _anc4(pages)
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"ethiopia_mdhs_2014": parse}
SOURCE_FILE = ("Ethiopia", "ethiopia_mdhs_2014_report.pdf")
CHECKS = {
    ("anc_4plus_visits", _WOMEN_5Y): 32.1,
    ("contraceptive_prevalence_any", _CMW): 42.0,
    ("contraceptive_prevalence_modern", _CMW): 40.4,
    ("anc_skilled_provider", _WOMEN_5Y): 41.2,
    ("facility_delivery", _BIRTHS_5Y): 16.4,
    ("skilled_birth_attendance", _BIRTHS_5Y): 15.5,
    ("postnatal_check_mother_2days", _WOMEN_2Y): 13.2,
    ("stunting", _NUT): 40.4,
    ("wasting", _NUT): 8.7,
    ("underweight", _NUT): 25.2,
}
