"""Tanzania DHS 2010 final report (NBS, with ICF Macro) -> tidy health rows.

Official name: "Tanzania Demographic and Health Survey 2010" (2010 TDHS,
report April 2011). Source: NBS's own file
(nbs.go.tz/nbs/takwimu/references/2010TDHS.pdf; see
sources/tanzania_dhs_2009.yaml). Fieldwork 19 December 2009 - 23 May 2010;
the survey is named for 2010 and its births/fieldwork fall almost entirely in
2010, but by the house convention (first fieldwork year) SURVEY = "Tanzania
DHS 2009", period = "2009", reference_period = "2009/10".

Geography: Mainland/Zanzibar -> `mainland_zanzibar` (Mainland's nested
Urban / Rural relabelled "Mainland urban" / "Mainland rural"), Zone -> `zone`
(7 Mainland zones), Region -> `region` (26 regions: 21 Mainland + 5 Zanzibar,
the pre-2012 boundaries).

DHS-6 layout: ANC and delivery for births in the 5 years before the survey,
neonatal mortality by background for 10 years (8.3, 8.4), MMR for 10 years.

NOT IN THIS ROUND: HIV prevalence (no testing; see THMIS 2007-08 / 2011-12),
ANC 8+, postnatal check within 2 days for mother (Table 9.7 prints the timing
distribution only; "within 2 days" would have to be summed) and newborn (not
tabulated), fp demand satisfied by MODERN methods (Table 7.3 prints demand
satisfied by any method only), fully vaccinated by national schedule, ARI care
seeking (Table 10.5 prints symptoms only), ORS+zinc, health insurance.

Workarounds kept inside this module (the shared engine is unchanged):
* Lines are rebuilt from PyMuPDF words as the engine does, plus one step: a
  lone number printed a few points off its row's baseline (Table 11.12 Total,
  "10.1") is put back into that row.
* Table 9.2 (ANC visits) is printed by residence only: the "4+" row is read
  with a regex into mainland_zanzibar / total rows.
* Table 11.3 (breastfeeding by age): only the 0-1 / 2-3 / 4-5 rows are kept,
  and the printed 0-5 row is the total.
* Table 8.1 row labels carry the calendar years ("0-4 2006 - 2010"): trimmed
  to the years-preceding band.
* MMR (Table 15.3) is a one-line summary, read with a regex.
"""
from __future__ import annotations

import re

from .dhs_report import Col, TableSpec, parse_table, to_frame

SURVEY = "Tanzania DHS 2009"
REFERENCE_PERIOD = "2009/10"
PERIOD = "2009"

HEADINGS = {
    "mainland/zanzibar": "mainland_zanzibar",
    "mainland/ zanzibar": "mainland_zanzibar",
    "zone": "zone",
    "age in years": "age",
    "birth size": "size_at_birth",
    "type of diarrhoea": "diarrhoea_type",
}
WRAPPED = {"kaskazini", "southern", "south west", "primary", "religious/", "average or",
           "dar es", "not interviewed, and", "not interviewed, but",
           "normal (bmi", "overweight/obese"}

_WOMEN_5Y = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_BIRTHS_5Y = "Live births in the 5 years preceding the survey"
_EBF_POP = "Youngest children age 0-5 months living with their mother"

SPECS = [
    # Any, Any modern, F.ster, M.ster, Pill, IUD, Inj, Implants, Condom, LAM, Any trad,
    # Rhythm, Withdrawal, Folk, Not using, Total, N
    TableSpec("5.3", "Current use of contraception by background", 17,
              [Col(0, "contraceptive_prevalence_any", 16),
               Col(1, "contraceptive_prevalence_modern", 16)],
              population="Currently married women age 15-49", sex="female", age_group="15-49"),
    # NN, PNN, 1q0, 4q1, 5q0 (rows also print the calendar years)
    TableSpec("8.1", "Early childhood mortality rates", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 5-year period indicated",
              header_end=r"^the survey\b",
              default_breakdown=("years_preceding_survey", "Years preceding the survey")),
    TableSpec("8.3", "Early childhood mortality rates by socioeconomic", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 10-year period preceding the survey"),
    TableSpec("8.4", "Early childhood mortality rates by demographic", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 10-year period preceding the survey"),
    # Doctor/AMO, CO/ACO, Nurse/midwife, MCH aide, Trained TBA/TBA, VHW/other, No one, Missing,
    # Total, % skilled, N
    TableSpec("9.1", "Antenatal care", 11,
              [Col(9, "anc_skilled_provider", 10)],
              population=_WOMEN_5Y, sex="female", age_group="15-49"),
    # Public, Voluntary/religious, Private, Home, Other/missing, Total, % in facility, N births
    TableSpec("9.5", "Place of delivery", 8,
              [Col(6, "facility_delivery", 7)], population=_BIRTHS_5Y),
    # Doctor/AMO, CO/ACO, Nurse/midwife, MCH aide, TBA, Relative, Other, No one, DK, Total,
    # % skilled, % C-section, N births
    TableSpec("9.6", "Assistance during delivery", 13,
              [Col(10, "skilled_birth_attendance", 12)], population=_BIRTHS_5Y),
    # <2.5kg, 2.5kg+, Total, N with weight; % with reported weight; size: very small,
    # smaller, average+, DK, Total, N births
    TableSpec("10.1", "Child's weight and size at birth", 11,
              [Col(0, "low_birth_weight", 3)],
              population="Live births in the 5 years preceding the survey with a reported birth weight"),
    # BCG, DPT1-3, Polio0, Polio1-3, Measles, All basic, None, % card seen, N
    TableSpec("10.3", "Vaccinations by background characteristics", 13,
              [Col(3, "vaccination_dtp3", 12), Col(8, "vaccination_mcv1", 12),
               Col(9, "fully_vaccinated_basic", 12)],
              population="Children age 12-23 months", age_group="12-23 months"),
    # Sought, ORS packets, RHF, ORS or RHF, Increased fluids, ORT or increased, Pill/syrup,
    # Zinc, IV, Home remedy, Missing, No treatment, N with diarrhoea
    TableSpec("10.7", "Diarrhoea treatment", 13,
              [Col(1, "diarrhoea_ors", 12), Col(7, "diarrhoea_zinc", 12)],
              population="Children under age 5 with diarrhoea in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # HAZ: <-3, <-2, mean | WHZ: <-3, <-2, >+2, mean | WAZ: <-3, <-2, >+2, mean | N
    TableSpec("11.1", "Nutritional status of children", 12,
              [Col(1, "stunting", 11), Col(4, "wasting", 11), Col(5, "overweight", 11),
               Col(8, "underweight", 11)],
              population="Children under age 5 (de facto, measured)", age_group="0-59 months"),
    # Not bf, Exclusive, +water, +non-milk, +other milk, +complementary, Total, % currently bf,
    # N youngest <3, % bottle, N   (rows = age in months; filtered in _tidy)
    TableSpec("11.3", "Breastfeeding status by age", 11,
              [Col(1, "exclusive_breastfeeding", 8)],
              population=_EBF_POP, header_end=r"^months\b",
              default_breakdown=("age", "Age in months")),
    # Mild, moderate, severe, any, N
    TableSpec("11.7", "Prevalence of anaemia in children", 5,
              [Col(3, "anaemia_children", 4)],
              population="Children age 6-59 months tested for anaemia", age_group="6-59 months"),
    TableSpec("11.12", "Prevalence of anaemia in women", 5,
              [Col(3, "anaemia_women", 4)],
              population="Women age 15-49 tested for anaemia", sex="female", age_group="15-49"),
    # Any net: >=1, >1, avg | ITN: >=1, >1, avg | LLIN: >=1, >1, avg | N households
    TableSpec("12.1", "Ownership of mosquito nets", 10,
              [Col(3, "itn_household_ownership", 9)], population="Households"),
    # % any net, % ITN, % LLIN, N children | in hh with ITN: % ITN, N
    TableSpec("12.3", "Use of mosquito nets by children", 6,
              [Col(1, "itn_use_children", 3)],
              population="Children under age 5 who stayed in the household the night before the survey",
              age_group="0-59 months"),
]

_NUMS = r"([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)$"
_NUM_WORD = re.compile(r"^\(?\d[\d,]*(?:\.\d+)?\)?$")


def _page_lines(page, tol: float = 2.5, stray: float = 5.0) -> list[str]:
    """The engine's page_lines (words grouped by baseline, reading order), plus:
    a line made of ONE number whose baseline is within `stray` points of the
    previous line is that row's cell, printed slightly off the baseline."""
    ws = sorted(page.get_text("words"), key=lambda w: ((w[1] + w[3]) / 2, w[0]))
    lines: list[list] = []
    ys: list[float] = []
    for w in ws:
        yc = (w[1] + w[3]) / 2
        if lines and abs(ys[-1] - yc) <= tol:
            lines[-1].append(w)
        else:
            lines.append([w])
            ys.append(yc)
    merged: list[list] = []
    my: list[float] = []
    for l, y in zip(lines, ys):
        if (merged and len(l) == 1 and _NUM_WORD.match(l[0][4]) and abs(y - my[-1]) <= stray
                and len(merged[-1]) > 2 and _NUM_WORD.match(merged[-1][-1][4])):
            merged[-1].extend(l)
            continue
        merged.append(list(l))
        my.append(y)
    return [" ".join(w[4] for w in sorted(l, key=lambda w: w[0])) for l in merged]


def _line(line: str) -> str:
    # Abbreviation legends under a table ("AMO = Assistant Medical Officer") are
    # footnotes: marked as notes so the table ends there.
    if re.match(r"^[A-Z][A-Za-z/]{1,10} = [A-Z]", line):
        return "Note: " + line
    if re.match(r"^\(?Continued\W*\)?$", line, re.I):
        return "Continued..."
    # Table 10.3 prints damaged parentheses ("(96.9))", "96.9)", "(97.9",
    # ")100.0)"): a decimal figure carrying any parenthesis is a parenthesised
    # figure.
    return re.sub(r"(?<=\s)([()]*)(\d[\d,]*\.\d)([()]*)(?=\s|$)",
                  lambda m: f"({m.group(2)})" if m.group(1) or m.group(3) else m.group(0), line)


def _pages(path: str) -> list[list[str]]:
    import pymupdf
    pymupdf.TOOLS.mupdf_display_errors(False)
    with pymupdf.open(path) as doc:
        pages = [_page_lines(p) for p in doc]
    # footer-only pages (full-page figures) dropped so continuations follow directly
    return [[_line(l) for l in p] for p in pages if len(p) > 1]


def _table_page(pages, rx: str) -> list[str]:
    title = re.compile(rx)
    hits = [p for p in pages if any(title.search(l) for l in p) and sum("...." in l for l in p) < 3]
    if not hits:
        raise ValueError(f"{rx}: table not found")
    return hits[-1]


def _rec(topic, population, slug, label, value, unit="percent", base=None,
         table="", code="", sex="total", age_group="Total"):
    return {"topic": topic, "population": population, "sex": sex, "age_group": age_group,
            "breakdown": slug, "breakdown_label": label if slug != "total" else "Total",
            "breakdown_value": value[0], "geography": "Total country", "value": value[1],
            "unit": unit, "ci_low": None, "ci_high": None, "base_n": base, "flag": "",
            "table_ref": table, "series_code": code}


def _anc4(pages) -> list[dict]:
    """Table 9.2, printed by residence: columns Mainland urban, Mainland rural,
    Mainland total, Zanzibar, Total; the "4+" row is ANC 4+ visits."""
    p = _table_page(pages, r"^Table 9\.2\s+Number of antenatal care visits")
    rows = [m for l in p if (m := re.match(r"^4\+\s+" + _NUMS, l))]
    ns = [m for l in p if (m := re.match(r"^Number of women\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)$", l))]
    if len(rows) != 1 or len(ns) != 1:
        raise ValueError(f"Table 9.2: expected one '4+' and one 'Number of women' row, got {len(rows)}/{len(ns)}")
    vals = [float(x) for x in rows[0].groups()]
    base = [float(x.replace(",", "")) for x in ns[0].groups()]
    names = ["Mainland urban", "Mainland rural", "Mainland", "Zanzibar", "Total"]
    return [_rec("anc_4plus_visits", _WOMEN_5Y, "total" if n == "Total" else "mainland_zanzibar",
                 "Mainland/Zanzibar", (n, v), base=b, table="Table 9.2", code="T9.2:4+",
                 sex="female", age_group="15-49")
            for n, v, b in zip(names, vals, base)]


def _mmr(pages) -> list[dict]:
    """Table 15.3: 'Maternal mortality ratio2 454a' (10 years, no CI printed)."""
    p = _table_page(pages, r"Table 15\.3 Maternal mortality")
    hits = [m for l in p if (m := re.match(r"^Maternal mortality ratio\d?\s+(\d+)a?$", l))]
    if len(hits) != 1:
        raise ValueError(f"Table 15.3 MMR line: expected 1 match, got {len(hits)}")
    return [_rec("maternal_mortality_ratio", "Live births in the 10 years preceding the survey",
                 "total", "Total", ("Total", float(hits[0].group(1))),
                 unit="per_100000_live_births", table="Table 15.3", code="T15.3:mmr",
                 sex="female", age_group="15-49")]


def _tidy(recs: list[dict]) -> list[dict]:
    out, current, block = [], None, None
    for r in recs:
        if (r["table_ref"], r["population"]) != block:
            block, current = (r["table_ref"], r["population"]), None
        if r["breakdown_value"] == "Dar Es Salaam":   # spelled both ways in the report
            r["breakdown_value"] = r["geography"] = "Dar es Salaam"
        v = r["breakdown_value"]
        if r["table_ref"] == "Table 11.3":
            if v == "0-5":
                r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total",
                         age_group="0-5 months")
            elif v not in ("0-1", "2-3", "4-5"):
                continue
        elif r["table_ref"] == "Table 8.1":
            r["breakdown_value"] = re.sub(r"\s+\d{4}\s*-\s*\d{4}$", "", v)
        elif re.fullmatch(r"Total 15[–-]49", v):
            r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total",
                     geography="Total country")
        elif r["breakdown"] == "mainland_zanzibar":
            r["breakdown_label"] = r["breakdown_label"].replace("/ ", "/")
            if v in ("Mainland", "Zanzibar"):
                current = v
            elif v in ("Urban", "Rural"):
                if current is None and r["table_ref"] == "Table 10.7":
                    # the report omits the Mainland and Zanzibar rows here, so
                    # these Urban / Rural rows have no printed parent: dropped
                    continue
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


PARSERS = {"tanzania_dhs_2009": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Tanzania", "tanzania_dhs_2010_final_report.pdf")
CHECKS = {
    ("stunting", "Children under age 5 (de facto, measured)"): 42.0,
    ("wasting", "Children under age 5 (de facto, measured)"): 4.8,
    ("underweight", "Children under age 5 (de facto, measured)"): 15.8,
    ("exclusive_breastfeeding", _EBF_POP): 49.8,
    ("vaccination_dtp3", "Children age 12-23 months"): 88.0,
    ("contraceptive_prevalence_modern", "Currently married women age 15-49"): 27.4,
    ("skilled_birth_attendance", _BIRTHS_5Y): 50.6,
    ("anc_skilled_provider", _WOMEN_5Y): 95.9,
    ("low_birth_weight", "Live births in the 5 years preceding the survey with a reported birth weight"): 6.9,
    ("facility_delivery", _BIRTHS_5Y): 50.2,
    ("anc_4plus_visits", _WOMEN_5Y): 42.8,
    ("anaemia_women", "Women age 15-49 tested for anaemia"): 40.1,
    ("anaemia_children", "Children age 6-59 months tested for anaemia"): 58.6,
    ("itn_household_ownership", "Households"): 63.8,
    ("maternal_mortality_ratio", "Live births in the 10 years preceding the survey"): 454.0,
}
