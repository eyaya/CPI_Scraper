"""Rwanda DHS 2014-15 final report (NISR, with MoH and ICF) -> tidy health rows.

Source: "Rwanda Demographic and Health Survey 2014-15" final report (RDHS-V,
2015), NISR's own file
(statistics.gov.rw/sites/default/files/documents/2025-01/Demographic and Health Survey 20142015 - Final report.pdf;
see sources/rwanda_dhs_2014.yaml). Fieldwork 9 November 2014 - 8 April 2015,
so period = 2014, reference_period = "2014/15". DHS-6 layout.

Geography: 5 provinces printed under "Province" (City of Kigali / Kigali City,
South, West, North, East) -> breakdown `region`, labels as printed.
District tables (Appendix D) are not taken in this round: the ones carrying
our topics are printed transposed (districts across the columns).

NOT IN THIS ROUND'S REPORT: ANC 8+; zinc and ORS+zinc for diarrhoea (Table
10.8 has only "Other (including zinc)"); "fully vaccinated according to the
national schedule" (only all basic vaccinations); postnatal checks in a DHS-8
sense among stillbirths. ANC 4+ (Table 9.2) is printed by residence only.

Workarounds kept in this module (the shared engine is unchanged):
* Five pages (e.g. Table 7.4) carry text drawn rotated 90 degrees on an
  unrotated page; PyMuPDF returns them column-wise. Such pages are re-read
  here with lines grouped on x and words ordered bottom-to-top.
* Table 2.15's WOMEN / MEN section lines are renamed "... RESPONDENTS" (the
  engine treats only all-caps lines longer than 3 letters as sections).
* Table 9.2 is transposed (rows = visit counts, columns = Urban/Rural/Total):
  its "4+" line is read directly. MMR (Table 16.4) is read from its one line
  (no CI printed).
* Table 11.3 (breastfeeding by age): the 0-1, 2-3, 4-5 month rows are kept
  as age rows and the 0-5 row is the national figure.
* Tables 2.15 (MEN) and 14.5 end "Total 15-49", "50-59", "Total 15-59": the
  first is the national row; the other two are men age 15-59. In 14.5 the
  "Total" column of those two rows repeats the men's figure and is dropped.
* Table 14.4 (HIV trends by age) prints 2010 and 2014-15 side by side: only
  the 2014-15 columns are read; its national rows ("Total 15-49", "Total men
  15-59") repeat 14.5's and are dropped.
* Table 8.3's "Birth size" rows are for the 5-year period (footnote 3), not
  the table's 10-year period: dropped.

Indices are 0-based among the row's numeric columns; each comment lists the
printed header order.
"""
from __future__ import annotations

import re

from .dhs_report import Col, TableSpec, page_lines, parse_table, to_frame

SURVEY = "Rwanda DHS 2014"
REFERENCE_PERIOD = "2014/15"
PERIOD = "2014"

HEADINGS = {"province": "region", "religion": "religion",
            "employment (last 12 months)": "employment", "birth size": "size_at_birth",
            "type of diarrhea": "diarrhoea_type", "age (in years)": "age"}
WRAPPED = {"secondary and"}

_WOMEN_5Y = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_WOMEN_2Y = "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)"
_BIRTHS_5Y = "Live births in the 5 years preceding the survey"
_HIV_POP = {"female": "Women age 15-49 tested for HIV", "male": "Men age 15-49 tested for HIV",
            "total": "Women and men age 15-49 tested for HIV"}


def _hiv_specs(table, title, header_end, ncols, idx, default=None):
    """Women / men / total HIV columns of one table: one spec per sex."""
    return [TableSpec(table, title, ncols, [Col(i, "hiv_prevalence", i + 1)],
                      population=_HIV_POP[sex], sex=sex, age_group="15-49",
                      header_end=header_end, default_breakdown=default)
            for sex, i in zip(("female", "male", "total"), idx)]


SPECS = [
    # % covered, N | Mutual, RAMA, MMI, Private, Other, DK, Total, N covered
    TableSpec("2.15", "Health insurance among adult women and men", 10,
              [Col(0, "health_insurance_coverage", 1)],
              sections={"WOMEN RESPONDENTS": "Women age 15-49"}, skip_sections=("MEN RESPONDENTS",),
              sex="female", age_group="15-49"),
    TableSpec("2.15", "Health insurance among adult women and men", 10,
              [Col(0, "health_insurance_coverage", 1)],
              sections={"MEN RESPONDENTS": "Men age 15-49"}, skip_sections=("WOMEN RESPONDENTS",),
              sex="male", age_group="15-49"),
    # Any, Any modern, F.ster, M.ster, Pill, IUD, Inj, Impl, M.condom, F.condom, SDM, LAM,
    # Any trad, Rhythm, Withdrawal, Not using, Total, N
    TableSpec("7.4", "Current use of contraception by background", 18,
              [Col(0, "contraceptive_prevalence_any", 17),
               Col(1, "contraceptive_prevalence_modern", 17)],
              population="Currently married women age 15-49", sex="female", age_group="15-49"),
    # Unmet (spacing, limiting, total), Met (x3), Demand (x3), % satisfied, % satisfied modern, N
    TableSpec("7.12.1", "Need and demand for family planning among currently married", 12,
              [Col(10, "fp_demand_satisfied_modern", 11)],
              population="Currently married women age 15-49", sex="female", age_group="15-49"),
    # NN, PNN, 1q0, 4q1, 5q0
    TableSpec("8.1", "Early childhood mortality rates", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 5-year period indicated",
              header_end=r"^years preceding the survey\b",
              default_breakdown=("years_preceding_survey", "Years preceding the survey")),
    TableSpec("8.2", "Early childhood mortality rates by socioeconomic", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 10-year period preceding the survey"),
    TableSpec("8.3", "Early childhood mortality rates by demographic", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 10-year period preceding the survey",
              header_end=r"^(demographic\s+)?characteristic\b",
              paren_flag="based on 250-499 unweighted person-years of exposure"),
    # Doctor, Nurse/medical assistant, Midwife, TBA, Other, Missing, No ANC, Total, % skilled, N
    TableSpec("9.1", "Antenatal care", 10,
              [Col(8, "anc_skilled_provider", 9)],
              population=_WOMEN_5Y, sex="female", age_group="15-49"),
    # Public, Private, Home, Other, Missing, Total, % in facility, N births
    TableSpec("9.5", "Place of delivery", 8,
              [Col(6, "facility_delivery", 7)], population=_BIRTHS_5Y),
    # Doctor, Nurse/med.asst, Midwife, Other HW, TBA, Relative, No one, DK, Total, % skilled,
    # % C-section, N births
    TableSpec("9.6", "Assistance during delivery", 12,
              [Col(9, "skilled_birth_attendance", 11)], population=_BIRTHS_5Y),
    # <4h, 4-23h, 1-2d, 3-6d, 7-41d, DK, No PNC, Total, % PNC in 2 days, N women
    TableSpec("9.7", "Timing of first postnatal checkup", 10,
              [Col(8, "postnatal_check_mother_2days", 9)],
              population=_WOMEN_2Y, sex="female", age_group="15-49"),
    # <1h, 1-3h, 4-23h, 1-2d, 3-6d, DK, No PNC, Total, % PNC in 2 days, N births
    TableSpec("9.9", "Timing of first postnatal checkup for the newborn", 10,
              [Col(8, "postnatal_check_newborn_2days", 9)],
              population="Most recent live births in the 2 years preceding the survey"),
    # % with reported weight, <2.5 kg, 2.5+, Total, N with weight | size: very small, smaller,
    # average+, DK, Total, N births
    TableSpec("10.1", "Child", 11,
              [Col(1, "low_birth_weight", 4)],
              population="Live births in the 5 years preceding the survey with a reported birth weight"),
    # BCG, Penta 1-3, Polio 0-3, Measles, All basic, None, % card seen, N
    TableSpec("10.3", "Vaccinations by background characteristics", 13,
              [Col(3, "vaccination_dtp3", 12), Col(8, "vaccination_mcv1", 12),
               Col(9, "fully_vaccinated_basic", 12)],
              population="Children age 12-23 months", age_group="12-23 months"),
    # % ARI, N children | among ARI: % sought from CHW, % from health facility/provider,
    # % antibiotics, N with ARI
    TableSpec("10.5", "Prevalence and treatment of symptoms of ARI", 6,
              [Col(3, "ari_care_sought", 5)],
              population="Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # Sought: facility, CHW | ORS, RHF, ORS or RHF (ORT), Increased, ORT or increased,
    # Antibiotic, Antimotility, Other (incl. zinc), IV, Home remedy, Missing, No treatment, N
    TableSpec("10.8", "Diarrhea treatment", 15,
              [Col(2, "diarrhoea_ors", 14)],
              population="Children under age 5 with diarrhoea in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # HAZ: <-3, <-2, mean | WHZ: <-3, <-2, >+2, mean | WAZ: <-3, <-2, >+2, mean | N
    TableSpec("11.1", "Nutritional status of children", 12,
              [Col(1, "stunting", 11), Col(4, "wasting", 11), Col(5, "overweight", 11),
               Col(8, "underweight", 11)],
              population="Children under age 5 (de facto, measured)", age_group="0-59 months"),
    # Not bf, Exclusive, +water, +non-milk, +other milk, +complementary, Total, % currently bf,
    # N youngest living with mother, % bottle, N all children
    TableSpec("11.3", "Breastfeeding status by age", 11,
              [Col(1, "exclusive_breastfeeding", 8)],
              population="Youngest children age 0-5 months living with their mother",
              header_end=r"^months\b", default_breakdown=("age", "Age in months")),
    # Any, mild, moderate, severe, N
    TableSpec("11.7", "Prevalence of anemia in children", 5,
              [Col(0, "anaemia_children", 4)],
              population="Children age 6-59 months tested for anaemia", age_group="6-59 months"),
    TableSpec("11.11", "Prevalence of anemia in women", 5,
              [Col(0, "anaemia_women", 4)],
              population="Women age 15-49 tested for anaemia", sex="female", age_group="15-49"),
    # % any, ITN, LLIN | avg any, ITN, LLIN | N hh | 1 per 2: any, ITN, LLIN | N hh
    TableSpec("12.1", "Household possession of mosquito nets", 11,
              [Col(1, "itn_household_ownership", 6)], population="Households"),
    # % any, ITN, LLIN, N children | in hh with ITN: % ITN, N
    TableSpec("12.5", "Use of mosquito nets by children", 6,
              [Col(1, "itn_use_children", 3)],
              population="Children under age 5 who stayed in the household the night before the survey",
              age_group="0-59 months"),
]
# HIV: by socioeconomic characteristics (W: %, N | M: %, N | T: %, N) and by age
# (2010 and 2014-15 side by side: W10 %, N, W14 %, N, M10 .., M14 .., T10 .., T14 ..)
SPECS += _hiv_specs("14.5", "HIV prevalence by socioeconomic", r"^(background\s+)?characteristic\b",
                    6, (0, 2, 4))
SPECS += _hiv_specs("14.4", "Trends in HIV prevalence by age", r"^age\b", 12, (2, 6, 10),
                    default=("age", "Age"))

_DROP_TOTAL: set = set()
_MEN_15_59 = {"Table 2.15", "Table 14.5"}
_EBF_AGES = {"0-1", "2-3", "4-5"}

_MMR_RE = re.compile(r"^Maternal mortality ratio \(MMR\)\d?\s+(\d+)$")
_ANC4_RE = re.compile(r"^4\+ ([\d.]+) ([\d.]+) ([\d.]+)$")


def _rot_lines(page, tol: float = 2.5) -> list[str]:
    """page_lines() for text drawn rotated 90 degrees (reading bottom-to-top)."""
    ws = sorted(page.get_text("words"), key=lambda w: ((w[0] + w[2]) / 2, -w[3]))
    lines: list[list] = []
    xs: list[float] = []
    for w in ws:
        xc = (w[0] + w[2]) / 2
        if lines and abs(xs[-1] - xc) <= tol:
            lines[-1].append(w)
        else:
            lines.append([w])
            xs.append(xc)
    return [" ".join(w[4] for w in sorted(l, key=lambda w: -w[3])) for l in lines]


def _is_rotated(page) -> bool:
    up = other = 0
    for b in page.get_text("dict")["blocks"]:
        for l in b.get("lines", []):
            if tuple(round(x) for x in l["dir"]) == (0, -1):
                up += 1
            else:
                other += 1
    return up > other


def _read_pages(path: str) -> list[list[str]]:
    import pymupdf
    pymupdf.TOOLS.mupdf_display_errors(False)
    with pymupdf.open(path) as doc:
        pages = [_rot_lines(p) if _is_rotated(p) else page_lines(p) for p in doc]
    # Table 2.15's section line "MEN" is too short for the engine's section
    # test (> 3 letters): give both sections a longer name.
    for lines in pages:
        if any(l.startswith("Table 2.15") for l in lines):
            lines[:] = [l + " RESPONDENTS" if l in ("WOMEN", "MEN") else l for l in lines]
    return pages


def _rec(topic, population, value, table_ref, code, unit="percent", sex="total",
         age_group="Total", breakdown=None):
    slug, label, val = breakdown or ("total", "Total", "Total")
    return {"topic": topic, "population": population, "sex": sex, "age_group": age_group,
            "breakdown": slug, "breakdown_label": label, "breakdown_value": val,
            "geography": "Total country", "value": value, "unit": unit,
            "ci_low": None, "ci_high": None, "base_n": None, "flag": "",
            "table_ref": table_ref, "series_code": code}


def _direct(pages) -> list[dict]:
    """Read the MMR and ANC 4+ lines directly."""
    extra = []
    for lines in pages:
        table = None
        for l in lines:
            m = re.match(r"^Table (\d+\.\d+(?:\.\d+)?)\s", l)
            if m:
                table = m.group(1)
            if table == "16.4" and (m := _MMR_RE.match(l)):
                extra.append(_rec("maternal_mortality_ratio",
                                  "Live births in the 5-year period preceding the survey",
                                  float(m.group(1)), "Table 16.4", "T16.4:mmr",
                                  unit="per_100000_live_births", sex="female"))
            if table == "9.2" and (m := _ANC4_RE.match(l)):
                u, r, t = (float(x) for x in m.groups())
                for v, bd in ((u, ("residence", "Residence", "Urban")),
                              (r, ("residence", "Residence", "Rural")), (t, None)):
                    extra.append(_rec("anc_4plus_visits", _WOMEN_5Y, v, "Table 9.2", "T9.2:4+",
                                      sex="female", age_group="15-49", breakdown=bd))
    topics = sorted(r["topic"] for r in extra)
    if topics != ["anc_4plus_visits"] * 3 + ["maternal_mortality_ratio"]:
        raise ValueError(f"Table 9.2 / 16.4 direct reads failed: {topics}")
    return extra


def _men_15_59(r: dict) -> dict | None:
    v = r["breakdown_value"].replace("–", "-")
    if v not in ("Total 15-49", "50-59", "Total 15-59"):
        return r
    if v != "Total 15-49":
        if r["sex"] != "male":
            return None          # "Total" column of the men-only rows (14.5)
        r["population"] = r["population"].replace("15-49", "15-59")
    if v.startswith("Total"):
        r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total",
                 geography="Total country", age_group=v.split()[1])
    else:
        r.update(breakdown="age", breakdown_label="Age", geography="Total country",
                 age_group=r["breakdown_value"])
    return r


def parse_records(local_path: str) -> list[dict]:
    pages = _read_pages(local_path)
    recs: list[dict] = []
    for spec in SPECS:
        for r in parse_table(pages, spec, HEADINGS, WRAPPED):
            if r["table_ref"] in _MEN_15_59:
                if (r := _men_15_59(r)) is None:
                    continue
            if r["table_ref"] == "Table 11.3":
                if r["breakdown_value"] == "0-5":
                    r.update(breakdown="total", breakdown_label="Total",
                             breakdown_value="Total", age_group="0-5 months")
                elif r["breakdown_value"] not in _EBF_AGES:
                    continue
            if r["table_ref"] == "Table 8.3" and r["breakdown"] == "size_at_birth":
                continue
            if r["table_ref"] == "Table 14.4" and r["breakdown_value"].startswith("Total"):
                continue         # "Total 15-49" / "Total men 15-59" repeat Table 14.5
            if r["breakdown"] == "total" and r["table_ref"] in _DROP_TOTAL:
                continue
            recs.append(r)
    return recs + _direct(pages)


def parse(local_path: str):
    return to_frame(parse_records(local_path), SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"rwanda_dhs_2014": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Rwanda", "rwanda_dhs_2014_final_report.pdf")
CHECKS = {
    ("stunting", "Children under age 5 (de facto, measured)"): 37.9,
    ("contraceptive_prevalence_modern", "Currently married women age 15-49"): 47.5,
    ("fp_demand_satisfied_modern", "Currently married women age 15-49"): 65.8,
    ("anc_skilled_provider", _WOMEN_5Y): 99.0,
    ("anc_4plus_visits", _WOMEN_5Y): 43.9,
    ("skilled_birth_attendance", _BIRTHS_5Y): 90.7,
    ("vaccination_dtp3", "Children age 12-23 months"): 98.1,
    ("anaemia_women", "Women age 15-49 tested for anaemia"): 19.2,
    ("itn_household_ownership", "Households"): 80.6,
    ("hiv_prevalence", "Women age 15-49 tested for HIV"): 3.6,
    ("health_insurance_coverage", "Men age 15-49"): 72.8,
    ("maternal_mortality_ratio", "Live births in the 5-year period preceding the survey"): 210.0,
}
