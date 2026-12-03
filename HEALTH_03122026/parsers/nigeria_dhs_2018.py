"""Nigeria DHS 2018 final report (NPC, with ICF) -> tidy health rows.

Official name: "Nigeria Demographic and Health Survey 2018" (2018 NDHS, DHS-7).
Implemented by the National Population Commission (NPC) in collaboration with
the National Malaria Elimination Programme (NMEP) of the Federal Ministry of
Health, with technical assistance from ICF (The DHS Program). The National
Bureau of Statistics (NBS) sat on the survey's steering committee but is not
an implementing partner. Fieldwork 14 August - 29 December 2018, so period =
2018, reference_period = "2018".

SOURCE: the DHS Program (ICF) copy, FR359 -- FALLBACK. NPC's site never hosted
the PDF itself: its NDHS dataset page linked the DHS Program files, and its
"NDHS 2018 key findings" page linked a Google Drive zip ("2018 Nigeria DHS
Final Report.zip"), not a file on NPC's domain (see sources/nigeria_dhs_2018.yaml).

GEOGRAPHY: six geopolitical zones under "Zone" -> breakdown `zone`; the 36
states + FCT-Abuja under "State" (each block introduced by its zone name) ->
breakdown `region`, breakdown_label "State".

NOT IN THIS ROUND: HIV prevalence (no HIV testing), ANC 8+ visits (DHS-7
recommendation was 4+), fully vaccinated by national schedule is read from
"all age-appropriate vaccinations" (as in other DHS-7 modules). ANC 4+ is
printed only by residence (Table 9.2 is transposed: residence as columns) and
is read with a small custom reader. Breastfeeding (Table 11.3) is by age only:
the "0-5" months row is the national exclusive-breastfeeding figure and is
emitted as the total for "Youngest children age 0-5 months living with their
mother", with the 0-1 / 2-3 / 4-5 / 0-3 rows as the age breakdown.

Workarounds kept inside this module (the shared engine is unchanged):
* Table 10.3's Total row prints the 12-23 month child count on the next line;
  it is put back in place before parsing;
* in the men's insurance table, "Total 15-49" is the national total; men 50-59
  and "Total 15-59" (another population) are dropped;
* MMR (Table 14.4) is a summary line, read with a regex.

Column positions were read off each printed header and checked against the
Total row. Indices are 0-based among the row's numeric columns.
"""
from __future__ import annotations

import re

from .dhs_report import Col, TableSpec, parse_table, read_pdf_lines, to_frame

SURVEY = "Nigeria DHS 2018"
REFERENCE_PERIOD = "2018"
PERIOD = "2018"

_ZONES = ("north central", "north east", "north west", "south east", "south south", "south west")
HEADINGS = {"zone": "zone", "state": "region", **{z: "region" for z in _ZONES},
            "age at birth": "mother_age", "birth size": "size_at_birth", "cigarette use": "smoking_status"}
WRAPPED = {"not interviewed and not in the", "not seen or no", "does not smoke", "primary", "secondary",
           "more than", "smokes cigarettes/"}

_CMW = "Currently married women age 15-49"
_NUT = "Children under age 5 (de facto, measured)"
_CH1223 = "Children age 12-23 months"
_BIRTHS_5Y = "Live births in the 5 years preceding the survey"
_WOMEN_5Y = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_WOMEN_2Y = "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)"
_EBF = "Youngest children age 0-5 months living with their mother"
_MMR_POP = "Live births in the 7 years preceding the survey"
_F = dict(sex="female", age_group="15-49")
_NMR = [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")]

SPECS = [
    # Any, Any modern, F.ster, Pill, IUD, Inj, Impl, M.condom, EC, LAM, Other, Any trad,
    # Rhythm, Withdrawal, Other, Not using, Total, N
    TableSpec("7.4", "Current use of contraception according to background", 18,
              [Col(0, "contraceptive_prevalence_any", 17),
               Col(1, "contraceptive_prevalence_modern", 17)],
              sections={"CURRENTLY MARRIED WOMEN": _CMW,
                        "SEXUALLY ACTIVE UNMARRIED WOMEN": "Sexually active unmarried women age 15-49"},
              **_F),
    # Unmet (spacing, limiting, total), Met (x3), Demand (x3), N, % satisfied, % satisfied modern
    TableSpec("7.12.1", "Need and demand for family planning among currently married", 12,
              [Col(11, "fp_demand_satisfied_modern", 9)], population=_CMW, **_F),
    # NN, PNN, 1q0, 4q1, 5q0 by 5-year period
    TableSpec("8.1", "Early childhood mortality rates", 5, _NMR,
              population="Births in the 5-year period indicated",
              header_end=r"^Years preceding the survey\b",
              default_breakdown=("years_preceding_survey", "Years preceding the survey")),
    TableSpec("8.2", "Five-year early childhood mortality rates", 5, _NMR,
              population="Births in the 5-year period preceding the survey"),
    TableSpec("8.3", "Ten-year early childhood mortality rates", 5, _NMR,
              population="Births in the 10-year period preceding the survey",
              paren_flag="based on 250-499 unweighted children"),
    # Doctor, Nurse/midwife, Aux nurse/midwife, Other HW, TBA, Other, No ANC, Total, % skilled, N
    TableSpec("9.1", "Antenatal care", 10, [Col(8, "anc_skilled_provider", 9)],
              population=_WOMEN_5Y, **_F),
    # Public, Private, Home, Other, Total, % in facility, N births
    TableSpec("9.5", "Place of delivery", 7, [Col(5, "facility_delivery", 6)], population=_BIRTHS_5Y),
    # Doctor, Nurse/midwife, Aux, CHEW, TBA, Relative/other, No one, Total, % skilled, N births,
    # % injection, N skilled
    TableSpec("9.6", "Assistance during delivery", 12,
              [Col(8, "skilled_birth_attendance", 9)], population=_BIRTHS_5Y),
    # <4h, 4-23h, 1-2d, 3-6d, 7-41d, DK, No PNC, Total, % PNC in 2 days, N women
    TableSpec("9.16", "Timing of first postnatal check for the mother", 10,
              [Col(8, "postnatal_check_mother_2days", 9)], population=_WOMEN_2Y, **_F),
    # <1h, 1-3h, 4-23h, 1-2d, 3-6d, DK, No PNC, Total, % PNC in 2 days, N births
    TableSpec("9.18", "Timing of first postnatal check for the newborn", 10,
              [Col(8, "postnatal_check_newborn_2days", 9)],
              population="Most recent live births in the 2 years preceding the survey"),
    # Size: very small, smaller, average+, DK, Total; % reported weight, N births; % <2.5 kg, N
    TableSpec("10.1", "Child", 9, [Col(7, "low_birth_weight", 8)],
              population="Live births in the 5 years preceding the survey with a reported birth weight"),
    # BCG, HepB0, DPT1-3, OPV0-3, IPV, PCV1-3, Measles1, all basic, all age-appropriate, none,
    # N(12-23m) | Measles2, all age-appropriate (24-35m), N(24-35m)
    TableSpec("10.3", "Vaccinations by background characteristics", 21,
              [Col(4, "vaccination_dtp3", 17), Col(13, "vaccination_mcv1", 17),
               Col(14, "fully_vaccinated_basic", 17), Col(15, "fully_vaccinated_national", 17)],
              population=_CH1223, age_group="12-23 months"),
    # % ARI symptoms, N children, % care sought, % same/next day, N with ARI
    TableSpec("10.5", "Prevalence and treatment of symptoms of ARI", 5, [Col(2, "ari_care_sought", 4)],
              population="Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # ORS, RHF, ORS or RHF, Zinc, ORS+zinc, ORS or fluids, ORT, CF+ORT, Antibiotic, Antimotility,
    # IV, Home remedy, No treatment, N with diarrhoea
    TableSpec("10.10", "Oral rehydration therapy, zinc", 14,
              [Col(0, "diarrhoea_ors", 13), Col(3, "diarrhoea_zinc", 13),
               Col(4, "diarrhoea_ors_zinc", 13)],
              population="Children under age 5 with diarrhoea in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # HAZ: <-3, <-2, mean, N | WHZ: <-3, <-2, >+2, mean, N | WAZ: <-3, <-2, >+2, mean, N
    TableSpec("11.1", "Nutritional status of children", 14,
              [Col(1, "stunting", 3), Col(5, "wasting", 8), Col(6, "overweight", 8),
               Col(10, "underweight", 13)], population=_NUT, age_group="0-59 months"),
    # Not bf, Exclusive, +water, +non-milk, +other milk, +complementary, Total, % currently bf,
    # N youngest, % bottle, N all  (by age in months only)
    TableSpec("11.3", "Breastfeeding status by age", 11, [Col(1, "exclusive_breastfeeding", 8)],
              population=_EBF, header_end=r"^Age in months\b",
              default_breakdown=("age", "Age in months")),
    # Any, mild, moderate, severe, N
    TableSpec("11.8", "Prevalence of anaemia in children", 5, [Col(0, "anaemia_children", 4)],
              population="Children age 6-59 months tested for anaemia", age_group="6-59 months"),
    TableSpec("11.13", "Prevalence of anaemia in women", 5, [Col(0, "anaemia_women", 4)],
              population="Women age 15-49 tested for anaemia", **_F),
    # % any net, % ITN, avg nets, avg ITNs, N hh, % 1 net/2 persons any, ITN, N hh
    TableSpec("12.1", "Household possession of mosquito nets", 8,
              [Col(1, "itn_household_ownership", 4)], population="Households"),
    # % any net, % ITN, N children | in hh with ITN: % ITN, N
    TableSpec("12.7", "Use of mosquito nets by children", 5, [Col(1, "itn_use_children", 2)],
              population="Children under age 5 who stayed in the household the night before the survey",
              age_group="0-59 months"),
    # Employer-based, MHO/community, Private commercial, Other, None, Any, N
    TableSpec("3.9.1", "Health insurance coverage: Women", 7,
              [Col(5, "health_insurance_coverage", 6)], population="Women age 15-49", **_F),
    TableSpec("3.9.2", "Health insurance coverage: Men", 7,
              [Col(5, "health_insurance_coverage", 6)],
              population="Men age 15-49", sex="male", age_group="15-49"),
]


def _line(line: str) -> str:
    if re.match(r"^CI\s*[:=]\s*confidence interval|^[A-Z][A-Za-z/]{1,10} = [A-Z]", line, re.I):
        return "Note: " + line
    return line


def _pages(path: str) -> list[list[str]]:
    pages = [[_line(l) for l in p] for p in read_pdf_lines(path)]
    for p in pages:                     # Table 10.3: N(12-23m) printed on the next line
        for i, l in enumerate(p[:-1]):
            if l == "Total 66.7 52.4 65.3 57.8 50.1 54.5 73.6 66.7 47.2 52.9 61.5 54.2 47.3 54.0 31.3 21.0 19.2 15.6 4.7 5,835" \
                    and p[i + 1] == "6,143":
                p[i] = l.replace(" 19.2 15.6 ", " 19.2 6,143 15.6 ")
                p[i + 1] = ""
    return [[l for l in p if l != ""] for p in pages]


def _rec(topic, pop, bd, label, value, base, table, code, unit="percent", lo=None, hi=None, **kw):
    r = {"topic": topic, "population": pop, "sex": "female", "age_group": "15-49",
         "breakdown": bd, "breakdown_label": label if bd != "total" else "Total",
         "breakdown_value": kw.pop("value_label", "Total"), "geography": "Total country",
         "value": value, "unit": unit, "ci_low": lo, "ci_high": hi, "base_n": base, "flag": "",
         "table_ref": f"Table {table}", "series_code": code}
    r.update(kw)
    return r


def _anc4(pages, table="9.2", pop=_WOMEN_5Y) -> list[dict]:
    """Table 9.2 is transposed (Urban, Rural, Total as columns): read the '4+'
    row and the 'Number of women' row. The table can sit beside body text, so
    the rows are matched at the END of a line."""
    title = re.compile(rf"^Table {re.escape(table)}\s+Number of antenatal care visits")
    for p in pages:
        if sum("...." in l for l in p) >= 3 or not any(title.match(l) for l in p):
            continue
        four = [m for l in p if (m := re.search(r"(?:^|\s)4\+ ([\d.]+) ([\d.]+) ([\d.]+)$", l))]
        num = [m for l in p if (m := re.search(r"Number of women ([\d,]+) ([\d,]+) ([\d,]+)$", l))]
        if len(four) == 1 and len(num) == 1:
            v = [float(x) for x in four[0].groups()]
            n = [float(x.replace(",", "")) for x in num[0].groups()]
            out = []
            for (lab, bd), val, base in zip((("Urban", "residence"), ("Rural", "residence"),
                                            ("Total", "total")), v, n):
                out.append(_rec("anc_4plus_visits", pop, bd, "Residence", val, base, table,
                                f"T{table}:4+", value_label=lab))
            return out
    raise ValueError(f"Table {table}: ANC 4+ row not found")


def _mmr(pages, table="14.4") -> list[dict]:
    """'Maternal mortality ratio (MMR)4 512 (CI: 447-578)'; lines after an
    earlier-survey caption ('2008 NDHS') are that survey's figure, not read."""
    rx = re.compile(r"^Maternal mortality ratio \(MMR\)\d?\s+(\d+)\s+\(CI\s*:\s*(\d+)\s*[-–,]\s*(\d+)\)")
    hits = []
    for p in pages:
        if any(l.startswith(f"Table {table} Maternal mortality") for l in p) and sum("...." in l for l in p) < 3:
            for l in p:
                if re.match(r"^\d{4} NDHS$", l):
                    break
                if m := rx.match(l):
                    hits.append(m)
    if len(hits) != 1:
        raise ValueError(f"Table {table} MMR line: expected 1 match, got {len(hits)}")
    v, lo, hi = (float(x) for x in hits[0].groups())
    return [_rec("maternal_mortality_ratio", _MMR_POP, "total", "Total", v, None, table,
                 f"T{table}:mmr", unit="per_100000_live_births", lo=lo, hi=hi)]


def _tidy(recs: list[dict]) -> list[dict]:
    out = []
    for r in recs:
        v = r["breakdown_value"]
        if r["table_ref"] == "Table 3.9.2":
            if re.fullmatch(r"Total 15[–-]49", v):
                r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total",
                         geography="Total country")
            elif re.fullmatch(r"Total 15[–-]59|50[–-]59", v):
                continue
        if r["table_ref"] == "Table 11.3":       # exclusive breastfeeding: under 6 months only
            if v == "0-5":
                r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total",
                         age_group="0-5 months")
            elif v not in ("0-1", "2-3", "4-5", "0-3"):
                continue
        if r["breakdown"] == "region":
            r["breakdown_label"] = "State"
        out.append(r)
    return out


def parse_pages(pages, specs=SPECS) -> list[dict]:
    out: list[dict] = []
    for spec in specs:
        out.extend(parse_table(pages, spec, HEADINGS, WRAPPED))
    return _tidy(out) + _anc4(pages) + _mmr(pages)


def parse(local_path: str):
    return to_frame(parse_pages(_pages(local_path)), SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"nigeria_dhs_2018": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Nigeria", "nigeria_dhs_2018_final_report.pdf")
CHECKS = {
    ("stunting", _NUT): 36.8,
    ("wasting", _NUT): 6.8,
    ("underweight", _NUT): 21.8,
    ("exclusive_breastfeeding", _EBF): 28.7,
    ("vaccination_dtp3", _CH1223): 50.1,
    ("vaccination_mcv1", _CH1223): 54.0,
    ("fully_vaccinated_basic", _CH1223): 31.3,
    ("contraceptive_prevalence_modern", _CMW): 12.0,
    ("fp_demand_satisfied_modern", _CMW): 33.9,
    ("skilled_birth_attendance", _BIRTHS_5Y): 43.3,
    ("facility_delivery", _BIRTHS_5Y): 39.4,
    ("anc_skilled_provider", _WOMEN_5Y): 67.0,
    ("anc_4plus_visits", _WOMEN_5Y): 56.8,
    ("low_birth_weight", "Live births in the 5 years preceding the survey with a reported birth weight"): 7.3,
    ("anaemia_women", "Women age 15-49 tested for anaemia"): 57.8,
    ("anaemia_children", "Children age 6-59 months tested for anaemia"): 67.9,
    ("itn_household_ownership", "Households"): 60.6,
    ("itn_use_children", "Children under age 5 who stayed in the household the night before the survey"): 52.2,
    ("health_insurance_coverage", "Men age 15-49"): 3.0,
    ("maternal_mortality_ratio", _MMR_POP): 512.0,
}
