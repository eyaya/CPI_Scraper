"""Tanzania DHS-MIS 2015-16 final report (MoHCDGEC, MoH Zanzibar, NBS, OCGS, ICF) -> tidy health rows.

Official name: "Tanzania Demographic and Health Survey and Malaria Indicator
Survey (TDHS-MIS) 2015-16" (report December 2016). Fieldwork August 2015 -
February 2016, so period = 2015, reference_period = "2015/16".

SOURCE: NBS hosts the full report on its own domain
(nbs.go.tz/nbs/takwimu/dhs/Tanzania_Demographic_and_Health_and_Malaria_Indicators_Survey_2015-16_Report.pdf,
145 MB), but that file has NO TEXT LAYER: it was re-written by a PDF
split/merge tool that turned every glyph into vector outlines, so no text can
be extracted from it without OCR. The parser therefore reads the DHS Program
(ICF) copy of the same report, FR321 (see sources/tanzania_dhs_2015.yaml).
The NBS-hosted Key Indicators Report has text but only national/zone tables.

Geography as in the 2022 module: Mainland/Zanzibar -> `mainland_zanzibar`
(Mainland's nested Urban / Rural relabelled "Mainland urban" / "Mainland
rural"), Zone -> `zone`, Region -> `region` (30 regions: 25 Mainland + 5
Zanzibar; Songwe was created in 2016, after fieldwork).

DIFFERENT FROM 2022: DHS-7 windows (ANC and delivery for births in the 5
years before the survey; postnatal checks in 2 years), no stillbirth blocks,
neonatal mortality by background for 10 years (8.2, 8.3), MMR for the 10
years before the survey.

NOT IN THIS ROUND: HIV prevalence (no testing; see THMIS 2016-17), ANC 8+
(not a DHS-7 indicator), health insurance "any" (Tables 3.9.1/3.9.2 print
insurance by type and "None" only; "any" would have to be derived),
fp demand satisfied among unmarried women not taken (married women only, as Ghana).

Workarounds kept inside this module (the shared engine is unchanged):
* Table 9.2 (ANC visits) is printed by residence only, with categories as
  rows: the "4+" row is read with a regex into mainland_zanzibar / total rows.
* Table 11.3.1 (breastfeeding by age) also lists ages 6-23 months; only the
  0-1 / 2-3 / 4-5 rows are kept, and the printed 0-5 row is the total.
* MMR (Table 14.5) is a one-line summary, read with a regex.
* "Total 15-49" in the men's tables is the national total row.
"""
from __future__ import annotations

import re

from .dhs_report import Col, TableSpec, parse_table, read_pdf_lines, to_frame

SURVEY = "Tanzania DHS 2015"
REFERENCE_PERIOD = "2015/16"
PERIOD = "2015"

HEADINGS = {
    "mainland/zanzibar": "mainland_zanzibar",
    "mainland/ zanzibar": "mainland_zanzibar",
    "tanznaia mainland/ zanzibar": "mainland_zanzibar",   # sic, Table 11.3.2
    "tanzania mainland/ zanzibar": "mainland_zanzibar",
    "tanzania mainland/zanzibar": "mainland_zanzibar",
    "zone": "zone",
    "birth size": "size_at_birth",
    "mothers' education": "education",
}
WRAPPED = {"kaskazini", "southern", "south west", "primary", "religious/", "average or",
           "normal (bmi", "overweight/"}

_WOMEN_5Y = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_BIRTHS_5Y = "Live births in the 5 years preceding the survey"
_EBF_POP = "Youngest children age 0-5 months living with their mother"

SPECS = [
    # Any, Any modern, F.ster, M.ster, Pill, IUCD, Inj, Implants, M.condom, LAM, Any trad,
    # Rhythm, Withdrawal, Other, Not using, Total, N
    TableSpec("7.4.2", "Current use of contraception by background", 17,
              [Col(0, "contraceptive_prevalence_any", 16),
               Col(1, "contraceptive_prevalence_modern", 16)],
              population="Currently married women age 15-49", sex="female", age_group="15-49"),
    # Unmet (spacing, limiting, total), Met (x3), Demand (x3), % satisfied, % satisfied modern, N
    TableSpec("7.12.1", "Need and demand for family planning among currently married", 12,
              [Col(10, "fp_demand_satisfied_modern", 11)],
              population="Currently married women age 15-49", sex="female", age_group="15-49"),
    # NN, PNN, 1q0, 4q1, 5q0 (no CI printed in this round)
    TableSpec("8.1", "Early childhood mortality rates", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 5-year period indicated",
              header_end=r"^the survey\b",
              default_breakdown=("years_preceding_survey", "Years preceding the survey")),
    TableSpec("8.2", "Early childhood mortality rates by socioeconomic", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 10-year period preceding the survey"),
    TableSpec("8.3", "Early childhood mortality rates by demographic", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 10-year period preceding the survey"),
    # Doctor/AMO, CO/ACO, Nurse/midwife/asst nurse, MCH aide, No ANC, Total, % skilled, N
    TableSpec("9.1", "Antenatal care", 8,
              [Col(6, "anc_skilled_provider", 7)],
              population=_WOMEN_5Y, sex="female", age_group="15-49"),
    # Public, Private, Religious/voluntary, Home, Other, Total, % in facility, N births
    TableSpec("9.5", "Place of delivery", 8,
              [Col(6, "facility_delivery", 7)], population=_BIRTHS_5Y),
    # Doctor/AMO, CO, Nurse/midwife, MCH aide, TBA, Relative, CHW, Other, No one, Total,
    # % skilled, N births
    TableSpec("9.6", "Assistance during delivery", 12,
              [Col(10, "skilled_birth_attendance", 11)], population=_BIRTHS_5Y),
    # <4h, 4-23h, 1-2d, 3-6d, 7-41d, DK, No PNC, Total, % PNC in 2 days, N women
    TableSpec("9.8", "Timing of first postnatal checkup", 10,
              [Col(8, "postnatal_check_mother_2days", 9)],
              population="Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)",
              sex="female", age_group="15-49"),
    # <1h, 1-3h, 4-23h, 1-2d, 3-6d, DK, No PNC, Total, % PNC in 2 days, N births
    TableSpec("9.10", "Timing of first postnatal checkup for the newborn", 10,
              [Col(8, "postnatal_check_newborn_2days", 9)],
              population="Most recent live births in the 2 years preceding the survey"),
    # Size: very small, smaller, average+, DK, Total; % with reported weight, N births;
    # % < 2.5 kg, N births with reported weight
    TableSpec("10.1", "Child", 9,
              [Col(7, "low_birth_weight", 8)],
              population="Live births in the 5 years preceding the survey with a reported birth weight"),
    # BCG, Penta1-3, OPV0, OPV1-3, PCV1-3, Rota1-2, Measles1, all basic, all age-appropriate,
    # none, N(12-23m) | Measles2, all age-appropriate(24-35m), N(24-35m)
    TableSpec("10.3", "Vaccinations by background characteristics", 21,
              [Col(3, "vaccination_dtp3", 17), Col(13, "vaccination_mcv1", 17),
               Col(14, "fully_vaccinated_basic", 17), Col(15, "fully_vaccinated_national", 17)],
              population="Children age 12-23 months", age_group="12-23 months"),
    # % ARI symptoms, N children, % care sought, % same/next day, % antibiotics, N with ARI
    TableSpec("10.5", "Prevalence and treatment of symptoms of ARI", 6,
              [Col(2, "ari_care_sought", 5)],
              population="Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # Sought, ORS, RHF, ORS or RHF, Zinc, ORS+zinc, ORS or incr., ORT, CF+ORT, Antibiotic,
    # Antimotility, IV, Home remedy, Missing, No treatment, N with diarrhoea
    TableSpec("10.8", "Diarrhoea treatment", 16,
              [Col(1, "diarrhoea_ors", 15), Col(4, "diarrhoea_zinc", 15),
               Col(5, "diarrhoea_ors_zinc", 15)],
              population="Children under age 5 with diarrhoea in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # HAZ: <-3, <-2, mean, N | WHZ: <-3, <-2, >+2, mean, N | WAZ: <-3, <-2, >+2, mean, N
    TableSpec("11.1", "Nutritional status of children", 14,
              [Col(1, "stunting", 3), Col(5, "wasting", 8), Col(6, "overweight", 8),
               Col(10, "underweight", 13)],
              population="Children under age 5 (de facto, measured)", age_group="0-59 months"),
    # Not bf, Exclusive, +water, +non-milk, +other milk, +complementary, Total, % currently bf,
    # N youngest <2, % bottle, N all <2   (rows = age in months; filtered in _tidy)
    TableSpec("11.3.1", "Breastfeeding status by age", 11,
              [Col(1, "exclusive_breastfeeding", 8)],
              population=_EBF_POP, header_end=r"^months\b",
              default_breakdown=("age", "Age in months")),
    # Any, mild, moderate, severe, N
    TableSpec("11.7", "Prevalence of anaemia in children", 5,
              [Col(0, "anaemia_children", 4)],
              population="Children age 6-59 months tested for anaemia", age_group="6-59 months"),
    TableSpec("11.9", "Prevalence of anaemia in women", 5,
              [Col(0, "anaemia_women", 4)],
              population="Women age 15-49 tested for anaemia", sex="female", age_group="15-49"),
    # % any net, % ITN, % LLIN, avg nets, avg ITNs, avg LLINs, N hh, % 1 net/2 persons any,
    # ITN, LLIN, N hh
    TableSpec("12.1", "Household possession of mosquito nets", 11,
              [Col(1, "itn_household_ownership", 6)], population="Households"),
    # % any net, % ITN, % LLIN, % ITN or IRS, N children | in hh with ITN: % ITN, N
    TableSpec("12.8", "Use of mosquito nets by children", 7,
              [Col(1, "itn_use_children", 4)],
              population="Children under age 5 who stayed in the household the night before the survey",
              age_group="0-59 months"),
]

_MMR = re.compile(r"^Maternal mortality ratio \(MMR\)\d?\s+(\d+)\s+\((\d+)\s*[–-]\s*(\d+)\)")
_NUMS = r"([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)$"


def _line(line: str) -> str:
    # Abbreviation legends printed under a table ("CI = Confidence interval",
    # "AMO = Assistant Medical Officer") are footnotes: marked as notes so the
    # table ends there.
    if re.match(r"^[A-Z][A-Za-z/]{1,10} = [A-Z]", line):
        return "Note: " + line
    # "(Continued...)" at a page foot: the engine stops on "Continued..."
    if re.match(r"^\(Continued\W*\)?$", line, re.I):
        return "Continued..."
    return line


_GLUED = re.compile(r"^(Kaskazini|Kusini|Mjini)(?=[A-Z])")


def _page(lines: list[str]) -> list[str]:
    """Zanzibar region names lose their space in this PDF ("KaskaziniUnguja",
    "MjiniMagharibi"), and once split mid-word over two lines ("KaskaziniUng" /
    "uja 19.6 ..."). Rejoin and respace them; nothing else is touched."""
    out: list[str] = []
    for line in lines:
        if (out and re.fullmatch(r"(Kaskazini|Kusini|Mjini) ?[A-Z][a-z]*", out[-1])
                and re.match(r"^[a-z]+\s", line)):
            line = out.pop().replace(" ", "") + line
        out.append(_GLUED.sub(r"\1 ", _line(line)))
    return out


def _pages(path: str) -> list[list[str]]:
    # Pages carrying nothing but a running footer (full-page figures) sit
    # between some tables and their continuation (Table 9.6): dropped, so the
    # engine sees the continuation page directly after the first page.
    return [_page(p) for p in read_pdf_lines(path) if len(p) > 1]


def _table_page(pages, rx: str) -> list[str]:
    title = re.compile(rx)
    hits = [p for p in pages if any(title.match(l) for l in p) and sum("...." in l for l in p) < 3]
    if not hits:
        raise ValueError(f"{rx}: table not found")
    return hits[-1]


def _rec(topic, population, slug, label, value, unit="percent", base=None, ci=(None, None),
         table="", code="", sex="total", age_group="Total"):
    return {"topic": topic, "population": population, "sex": sex, "age_group": age_group,
            "breakdown": slug, "breakdown_label": label if slug != "total" else "Total",
            "breakdown_value": value[0], "geography": "Total country", "value": value[1],
            "unit": unit, "ci_low": ci[0], "ci_high": ci[1], "base_n": base, "flag": "",
            "table_ref": table, "series_code": code}


def _anc4(pages) -> list[dict]:
    """Table 9.2, printed by residence: columns Mainland urban, Mainland rural,
    Mainland total, Zanzibar, Tanzania; the "4+" row is ANC 4+ visits."""
    p = _table_page(pages, r"^Table 9\.2\s+Number of antenatal care visits")
    rows = [m for l in p if (m := re.match(r"^4\+\s+" + _NUMS, l))]
    ns = [m for l in p if (m := re.match(r"^Number of women\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)$", l))]
    if len(rows) != 1 or len(ns) != 1:
        raise ValueError(f"Table 9.2: expected one '4+' and one 'Number of women' row, got {len(rows)}/{len(ns)}")
    vals = [float(x) for x in rows[0].groups()]
    base = [float(x.replace(",", "")) for x in ns[0].groups()]
    names = ["Mainland urban", "Mainland rural", "Mainland", "Zanzibar", "Total"]
    out = []
    for i, (name, v) in enumerate(zip(names, vals)):
        slug = "total" if name == "Total" else "mainland_zanzibar"
        out.append(_rec("anc_4plus_visits", _WOMEN_5Y, slug, "Mainland/Zanzibar", (name, v),
                        base=base[i], table="Table 9.2", code="T9.2:4+", sex="female",
                        age_group="15-49"))
    return out


def _mmr(pages) -> list[dict]:
    """Table 14.5: 'Maternal mortality ratio (MMR)3 556 (446 – 666)', 10 years."""
    p = _table_page(pages, r"^Table 14\.5\s+Maternal mortality")
    hits = [m for l in p if (m := _MMR.match(l))]
    if len(hits) != 1:
        raise ValueError(f"Table 14.5 MMR line: expected 1 match, got {len(hits)}")
    v, lo, hi = (float(x) for x in hits[0].groups())
    return [_rec("maternal_mortality_ratio", "Live births in the 10 years preceding the survey",
                 "total", "Total", ("Total", v), unit="per_100000_live_births", ci=(lo, hi),
                 table="Table 14.5", code="T14.5:mmr", sex="female", age_group="15-49")]


def _tidy(recs: list[dict]) -> list[dict]:
    out, current, block = [], None, None
    for r in recs:
        if (r["table_ref"], r["population"]) != block:   # Mainland/Zanzibar state per table block
            block, current = (r["table_ref"], r["population"]), None
        if r["breakdown"] == "mainland_zanzibar":
            # "Tanzania Mainland/ Zanzibar" heading and "Tanzania Mainland" row in some tables
            r["breakdown_label"] = r["breakdown_label"].replace("/ ", "/")
            if r["breakdown_value"] == "Tanzania Mainland":
                r["breakdown_value"] = "Mainland"
        v = r["breakdown_value"]
        if r["table_ref"] == "Table 11.3.1":
            # only the 0-5 month rows describe the 0-5 month population
            if v == "0-5":
                r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total",
                         age_group="0-5 months")
            elif v not in ("0-1", "2-3", "4-5"):
                continue
            out.append(r)
            continue
        if re.fullmatch(r"Total 15[–-]49", v):
            r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total",
                     geography="Total country")
        elif r["breakdown"] == "mainland_zanzibar":
            if v in ("Mainland", "Zanzibar"):
                current = v
            elif v in ("Urban", "Rural"):
                if current is None:
                    raise ValueError(f"{r['table_ref']}: {v} before Mainland/Zanzibar")
                r["breakdown_value"] = f"{current} {v.lower()}"
        out.append(r)
    return out


def parse_pages(pages, specs=SPECS) -> list[dict]:
    out: list[dict] = []
    for spec in specs:
        out.extend(parse_table(pages, spec, HEADINGS, WRAPPED))
    return _tidy(out)


def parse(local_path: str):
    pages = _pages(local_path)
    recs = parse_pages(pages) + _anc4(pages) + _mmr(pages)
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"tanzania_dhs_2015": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Tanzania", "tanzania_dhs_mis_2015_16_final_report_FR321.pdf")
CHECKS = {
    ("stunting", "Children under age 5 (de facto, measured)"): 34.4,
    ("wasting", "Children under age 5 (de facto, measured)"): 4.5,
    ("underweight", "Children under age 5 (de facto, measured)"): 13.7,
    ("exclusive_breastfeeding", _EBF_POP): 59.2,
    ("vaccination_dtp3", "Children age 12-23 months"): 89.0,
    ("contraceptive_prevalence_modern", "Currently married women age 15-49"): 32.0,
    ("fp_demand_satisfied_modern", "Currently married women age 15-49"): 52.9,
    ("skilled_birth_attendance", _BIRTHS_5Y): 63.7,
    ("facility_delivery", _BIRTHS_5Y): 62.6,
    ("anc_4plus_visits", _WOMEN_5Y): 50.7,
    ("anaemia_women", "Women age 15-49 tested for anaemia"): 44.8,
    ("anaemia_children", "Children age 6-59 months tested for anaemia"): 57.7,
    ("itn_household_ownership", "Households"): 65.6,
    ("maternal_mortality_ratio", "Live births in the 10 years preceding the survey"): 556.0,
}
