"""Offline tests for the health package.

    python -W ignore -m indicators.health.tests.test_offline

House pattern: no pytest, a FAILURES list, main() -> 0/1. Fixtures are
VERBATIM lines from the Ghana DHS 2022 report (PyMuPDF line output). The replay
test reads the RETAINED PDF in source_data/, so it needs no network.
"""
from __future__ import annotations

import os

import pandas as pd

from indicators.health import schema
from indicators.health.parsers import REGISTRY
from indicators.health.parsers.dhs_report import Col, TableSpec, parse_table
from core.schema_base import ValidationError

FAILURES: list[str] = []
HERE = os.path.dirname(os.path.abspath(__file__))
GHA_PDF = os.path.join(os.path.dirname(HERE), "source_data", "Ghana",
                       "ghana_dhs_2022_final_report.pdf")


def check(cond, msg):
    if not cond:
        FAILURES.append(msg)


# Table 7.15.1 (p166), verbatim: footnoted header, "More than" wrapped above
# its row, a region split over two lines.
T7151 = [
    "Table 7.15.1 Need and demand for family planning among currently married women",
    "characteristic spacing limiting Total spacing limiting Total spacing limiting Total women satisfied2 ods3",
    "Region",
    "Western",
    "North 15.1 6.1 21.2 26.7 13.2 39.9 41.8 19.3 61.1 196 65.3 57.4",
    "Education",
    "More than",
    "secondary 9.3 8.4 17.7 23.5 15.0 38.6 32.8 23.5 56.3 783 68.5 44.4",
    "Total 14.2 9.2 23.4 21.7 14.6 36.3 35.9 23.8 59.7 8,205 60.8 46.5",
    "Note: Numbers in this table correspond to the revised definition of unmet need described in Bradley et al. 2012.",
]
SPEC_7151 = TableSpec("7.15.1", "Need and demand", 12,
                      [Col(11, "fp_demand_satisfied_modern", 9)],
                      population="Currently married women age 15-49", sex="female", age_group="15-49")


def test_wrapped_labels_and_regions():
    recs = parse_table([T7151], SPEC_7151)
    got = {(r["breakdown"], r["breakdown_value"]): r for r in recs}
    check(("region", "Western North") in got, f"wrapped region not joined: {list(got)}")
    check(got.get(("region", "Western North"), {}).get("geography") == "Western North",
          "region row must carry geography")
    check(("education", "More than secondary") in got, "wrapped 'More than secondary' not joined")
    tot = got.get(("total", "Total"), {})
    check(tot.get("value") == 46.5 and tot.get("base_n") == 8205.0,
          f"Total row wrong: {tot.get('value')} / {tot.get('base_n')}")


def test_unknown_heading_raises():
    lines = list(T7151)
    lines.insert(5, "Ethnicity of household head")   # not a known heading
    try:
        parse_table([lines], SPEC_7151)
        check(False, "unknown label-only line must raise, not be glued onto a row")
    except ValueError:
        pass


def test_wrong_ncols_raises():
    bad = TableSpec("7.15.1", "Need and demand", 13, SPEC_7151.cols,
                    population="x", sex="female")
    try:
        parse_table([T7151], bad)
        check(False, "a spec with the wrong column count must raise")
    except ValueError:
        pass


# Table 8.1 (p180), verbatim: values printed with a bracketed 95% CI.
T81 = [
    "Table 8.1 Early childhood mortality rates",
    "the survey (NN) 95% CI (PNN)1 95% CI (1q0) 95% CI (4q1) 95% CI (5q0) 95% CI",
    "0–4 17 [14, 21] 11 [8, 13] 28 [24, 32] 12 [9, 15] 40 [35, 44]",
    "5–9 20 [16, 24] 11 [9, 14] 32 [27, 36] 16 [13, 20] 47 [42, 53]",
    "1 Computed as the difference between the infant and neonatal mortality rates",
]


def test_confidence_intervals():
    spec = TableSpec("8.1", "Early childhood", 5,
                     [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
                     population="p", header_end=r"^the survey\b", ci=True,
                     default_breakdown=("years_preceding_survey", "Years preceding the survey"))
    recs = parse_table([T81], spec)
    check(len(recs) == 2, f"expected 2 rows, got {len(recs)}")
    r = recs[0]
    check((r["value"], r["ci_low"], r["ci_high"]) == (17.0, 14.0, 21.0), f"CI misread: {r}")


# Table 9.7 (p206), verbatim: sections are separate populations.
T97 = [
    "Table 9.7 Place of delivery",
    "characteristic sector medical sector sector Home Other Total health facility births",
    "LIVE BIRTHS",
    "Residence",
    "Urban 78.2 15.8 0.3 5.1 0.5 100.0 94.3 1,700",
    "Total 75.8 10.2 0.3 12.9 0.9 100.0 86.2 3,638",
    "STILLBIRTHS",
    "Total 79.2 13.9 0.0 6.9 0.0 100.0 93.1 57",
    "Note: Stillbirths are foetal deaths in pregnancies lasting 28 or more weeks.",
]


def test_sections_are_populations():
    from indicators.health.parsers.ghana_dhs import _BIRTHS_2Y
    spec = TableSpec("9.7", "Place of delivery", 8, [Col(6, "facility_delivery", 7)],
                     sections=_BIRTHS_2Y)
    recs = parse_table([T97], spec)
    pops = {(r["population"], r["breakdown_value"]): r["value"] for r in recs}
    check(pops.get((_BIRTHS_2Y["LIVE BIRTHS"], "Total")) == 86.2, "live-births total wrong")
    check(pops.get((_BIRTHS_2Y["STILLBIRTHS"], "Total")) == 93.1, "stillbirths total wrong")
    T = list(T97)
    T[6] = "MISCARRIAGES"
    try:
        parse_table([T], spec)
        check(False, "unknown section must raise")
    except ValueError:
        pass


def test_footer_like_heading_does_not_cut_table():
    """'Birth order 2' (heading + spaced footnote) matches the page-footer
    pattern; it must not end the table when rows follow (Zambia 2024 T9.1)."""
    lines = list(T97)
    lines[3:3] = ["Birth order 2", "1 80.0 10.0 0.3 9.0 0.7 100.0 90.3 800"]
    spec = TableSpec("9.7", "Place of delivery", 8, [Col(6, "facility_delivery", 7)],
                     sections={"LIVE BIRTHS": "p", "STILLBIRTHS": "q"})
    recs = parse_table([lines], spec, headings={"birth order 2": "birth_order"})
    got = {(r["population"], r["breakdown"], r["breakdown_value"]) for r in recs}
    check(("p", "total", "Total") in got, f"table cut short after footer-like heading: {got}")


def test_glued_number_raises_and_ci_forms():
    bad = TableSpec("9.7", "Place of delivery", 7, [Col(5, "facility_delivery", 6)],
                    sections={"LIVE BIRTHS": "p", "STILLBIRTHS": "q"})
    try:
        parse_table([T97], bad)
        check(False, "a number glued onto a row label (ncols too low) must raise")
    except ValueError:
        pass
    T = [T81[0], T81[1], "0–4 17 (CI: 14, 21) 11 [8, 13] 28 [24, 32] 12 [9, 15] 40 [35, 44]", T81[4]]
    spec = TableSpec("8.1", "Early childhood", 5,
                     [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
                     population="p", header_end=r"^the survey\b", ci=True,
                     default_breakdown=("years_preceding_survey", "Years preceding the survey"))
    r = parse_table([T], spec)[0]
    check((r["value"], r["ci_low"], r["ci_high"]) == (17.0, 14.0, 21.0), f"'(CI: a, b)' misread: {r}")


# Côte d'Ivoire EDS 2021 Tableau 9.19 (p246), verbatim pdfplumber words: decimal
# commas, thousands separated by a 2pt space, "Ensemble" as the total row.
def test_french_report():
    from indicators.health.parsers.dhs_report import _group_lines, _FR_DECIMAL
    # "15–19 ... 73,2 3 200": the thousands gap (2.0) is word spacing, columns 33.8+
    ws = [(0, 0, 20, 8, "15–19"), (130, 0, 145, 8, "42,3"), (180, 0, 195, 8, "73,2"),
          (228.8, 0, 233, 8, "3"), (235, 0, 248, 8, "200")]
    line = _FR_DECIMAL.sub(r"\1.\2", _group_lines(ws, merge_thousands=True)[0])
    check(line == "15–19 42.3 73.2 3200", f"French number normalisation: {line!r}")
    raw = [
        "Tableau 9.19 Problèmes d’accès aux soins de santé",
        "sociodémographique soigner soigner santé seule soins de santé femmes",
        "Groupe d’âges",
        "15–19 42,3 65,7 43,5 34,8 73,2 3200",
        "Région",
        "Bas Sassandra 49,6 71,5 59,8 38,1 81,5 1328",
        "Ensemble 37,9 64,6 43,0 28,3 71,4 14877",
        "204 • Santé des mères et des nouveau-nés",
    ]
    lines = [_FR_DECIMAL.sub(r"\1.\2", l) for l in raw]
    spec = TableSpec("9.19", "Problèmes d", 6, [Col(4, "illness_consulted", 5)],
                     population="Femmes de 15-49 ans", sex="female")
    recs = parse_table([lines], spec)
    got = {(r["breakdown"], r["breakdown_value"]): (r["value"], r["base_n"]) for r in recs}
    check(got.get(("age", "15–19")) == (73.2, 3200.0), f"French age row: {got}")
    check(got.get(("region", "Bas Sassandra")) == (81.5, 1328.0), f"French region row: {got}")
    check(got.get(("total", "Total")) == (71.4, 14877.0), f"'Ensemble' must be the total: {got}")


def test_schema_rejects_duplicates_and_bad_percent():
    row = {c: "x" for c in schema.HEALTH_COLUMNS}
    row.update(topic="stunting", sex="total", unit="percent", survey_type="dhs", locality="all",
               frequency="ad_hoc", period="2022", value=17.4, ci_low=None, ci_high=None,
               base_n=10)
    df = pd.DataFrame([row, row])
    try:
        schema.validate_health(df)
        check(False, "duplicate keys must fail validation")
    except ValidationError:
        pass
    df = pd.DataFrame([dict(row, value=117.4)])
    try:
        schema.validate_health(df)
        check(False, "percent > 100 must fail validation")
    except ValidationError:
        pass


def test_replay_all_parsers():
    """Replay every parser module that declares SOURCE_FILE + CHECKS against its
    retained NSO PDF and compare to the report's printed national totals."""
    from indicators.health.parsers import MODULES
    for name, mod in MODULES.items():
        if not (hasattr(mod, "SOURCE_FILE") and hasattr(mod, "CHECKS")):
            continue
        pdf = os.path.join(os.path.dirname(HERE), "source_data", *mod.SOURCE_FILE)
        if not os.path.exists(pdf):
            print(f"  (skip {name}: retained PDF not present)")
            continue
        for pname, parse in mod.PARSERS.items():
            df = parse(pdf)
            df = schema.validate_health(df.assign(country="x", iso3="XXX", indicator="Health",
                                                  source_type="pdf", source_url="",
                                                  source_file="", extracted_at=""))
            tot = df[df["breakdown"] == "total"]
            for (topic, pop), v in mod.CHECKS.items():
                got = tot[(tot["topic"] == topic) & (tot["population"] == pop)]["value"].tolist()
                check(got == [v], f"{pname} {topic}: expected {v}, got {got}")
            print(f"  {pname}: {len(df):,} rows, {df['topic'].nunique()} topics, "
                  f"{len(mod.CHECKS)} totals checked")


def test_ghana_shape():
    if not os.path.exists(GHA_PDF):
        return
    df = REGISTRY["ghana_dhs"](GHA_PDF)
    reg = df[(df["topic"] == "stunting") & (df["breakdown"] == "region")]
    check(len(reg) == 16, f"Ghana stunting: expected 16 regions, got {len(reg)}")
    check(df["topic"].nunique() == 30, f"expected 30 topics, got {df['topic'].nunique()}")


# ---------------------------------------------------------------- MICS reader
# Fixtures are VERBATIM lines from the Ghana MICS reports as read_mics_pages returns them.
from indicators.health.parsers import mics_report as mr

# MICS6 Table TM.4.1 (p117-118): colon title, Total FIRST, a label centred on its
# numbers ("Greater" / numbers / "Accra"), footnotes end the table; continuation
# page reprints the full title.
M6_TM41 = [[
    "THRIVE – REPRODUCTIVE AND MATERNAL HEALTH",
    "Table TM.4.1: Antenatal care coverage",
    "Percent distribution of women age 15-49 years with a live birth in the last two years by antenatal care provider during the pregnancy for",
    "Background Tradi-",
    "Characteristics",
    "health per-",
    "sonnel 1 B",
    "Total 22.3 71.3 3.5 0.1 0.1 0.1 0.1 2.6 100.0 97.1 3529",
    "Residence",
    "Urban 31.2 65.8 1.1 0.0 0.1 0.0 0.1 1.7 100.0 98.2 1491",
    "Region",
    "Greater",
    "34.4 63.0 0.0 0.0 0.0 0.0 0.3 2.4 100.0 97.4 338",
    "Accra",
    "47 WHO. WHO recommendations on antenatal care for a positive pregnancy experience.",
], [
    "THRIVE – REPRODUCTIVE AND MATERNAL HEALTH",
    "Table TM.4.1: Antenatal care coverage",
    "Characteristics ical al birth health Miss- attended at the last two years",
    "personnel 1 B",
    "Functional",
    "difficulties (age",
    "18-49 years)",
    "Has functional",
    "24.4 71.6 0.9 0.0 0.0 0.0 0.0 3.1 100.0 96.9 231",
    "difficulty",
    "Has no func-",
    "22.1 71.2 3.8 0.1 0.1 0.1 0.1 2.6 100.0 97.1 3198",
    "tional difficulty",
    "1 MICS indicator TM.5a - Antenatal care coverage",
    "* Figures that are based on fewer than 25 unweighted cases",
]]
SPEC_M6_TM41 = TableSpec("TM.4.1", "Antenatal care coverage", 11,
                         [Col(9, "anc_skilled_provider", 10)],
                         population="Women age 15-49 with a live birth in the last 2 years",
                         sex="female", age_group="15-49")


def test_mics6_layout():
    recs = mr.parse_table(M6_TM41, SPEC_M6_TM41)
    got = {(r["breakdown"], r["breakdown_value"]): (r["value"], r["base_n"]) for r in recs}
    check(got.get(("total", "Total")) == (97.1, 3529.0), f"MICS Total-first row: {got}")
    check(got.get(("region", "Greater Accra")) == (97.4, 338.0), f"centred label not rejoined: {got}")
    check(got.get(("functional_difficulty", "Has no functional difficulty")) == (97.1, 3198.0),
          f"hyphen-broken centred label / 3-line heading: {got}")
    check(all(r["table_ref"] == "Table TM.4.1" for r in recs), "table_ref must drop the colon")


def test_mics_unknown_heading_and_ncols_raise():
    bad = [list(M6_TM41[0]), M6_TM41[1]]
    bad[0].insert(10, "Ethnicity of the cook")          # unknown label-only line before a row
    for pages, spec in ((bad, SPEC_M6_TM41),
                        (M6_TM41, TableSpec("TM.4.1", "Antenatal care coverage", 10,
                                            [Col(8, "anc_skilled_provider", 9)], population="p"))):
        try:
            mr.parse_table(pages, spec)
            check(False, "MICS reader must raise on an unknown heading / wrong ncols")
        except ValueError:
            pass


# MICS4 Table CH.2 (spread half, p52): Total LAST, followed by running text
# with no footnote; "Table CH.2 (cont'd)" continues a table (here as a test page).
M4_CH2 = [[
    "Table CH.2: Vaccinations by background characteristics",
    "Background Percentage of children who received:",
    "Characteristics",
    "Region",
    "Western 99.1 74.2 99.1 99.1 95.1 99.1 99.1 98.1 96.4 96.4 0.9 91.4 87.1 151",
    "Brong Ahafo 99.4 79.4 100.0 97.9 95.6 100.0 100.0 97.5 99.6 99.6 0.0 94.9 92.7 122",
], [
    "Table CH.2 (cont’d)",
    "Background Percentage of children who received:",
    "Characteristics",
    "Residence",
    "Urban 98.2 94.3 98.5 96.2 87.7 98.7 97.7 91.6 96.6 96.6 0.1 81.7 82.9 619",
    "Total 98.1 80.5 98.6 97.0 91.2 98.4 97.4 92.9 93.7 93.8 0.5 84.4 88.6 1453",
    "Neonatal Tetanus Protection",
    "One of the MDGs is to reduce by three quarters the maternal mortality ratio, with one strategy to eliminate",
]]


def test_mics4_total_last_and_contd():
    spec = TableSpec("CH.2", "Vaccinations by background characteristics", 14,
                     [Col(7, "vaccination_dtp3", 13)], population="Children age 12-23 months")
    recs = mr.parse_table(M4_CH2, spec)
    got = {(r["breakdown"], r["breakdown_value"]): r["value"] for r in recs}
    check(got == {("region", "Western"): 98.1, ("region", "Brong Ahafo"): 97.5,
                  ("residence", "Urban"): 91.6, ("total", "Total"): 92.9},
          f"MICS4 Total-last / (cont'd) page: {got}")


def test_mics_fixes():
    spec = TableSpec("CH.2", "Vaccinations by background characteristics", 14,
                     [Col(7, "vaccination_dtp3", 13)], population="p")
    pages = [list(M4_CH2[0]), M4_CH2[1]]
    pages[0][4] = pages[0][4].replace("98.1", "98.,1")     # a misprinted cell
    fix = {pages[0][4]: M4_CH2[0][4]}
    check(len(mr.parse_table(pages, spec, fixes=fix)) == 4, "line fix not applied")
    try:
        mr.parse_table(M4_CH2, spec, fixes={"no such line": "x"})
        check(False, "a fix that is never applied must raise")
    except ValueError:
        pass


def test_mics_rotated_words_turned_upright():
    # a word on a page whose text runs bottom-to-top (dir 0,-1): lower on the page =
    # earlier on the turned line; further right on the page = a later line
    W, H = 595, 842
    a = mr._upright((100, 700, 110, 740, "Total"), (0, -1), W, H)
    b = mr._upright((100, 600, 110, 640, "22.3"), (0, -1), W, H)
    c = mr._upright((120, 700, 130, 740, "Residence"), (0, -1), W, H)
    check(a[0] < b[0] and abs(a[1] - b[1]) < 1, "same rotated line must stay one line, in order")
    check(c[1] > a[1], "next rotated line must come below")


def test_mics_report_is_not_a_round():
    check(not hasattr(mr, "PARSERS"), "mics_report is shared and must not define PARSERS")


def main() -> int:
    tests = [v for k, v in globals().items() if k.startswith("test_") and callable(v)]
    for t in tests:
        print(f"- {t.__name__}")
        try:
            t()
        except Exception as e:   # a crash is a failure, reported with the rest
            FAILURES.append(f"{t.__name__} crashed: {type(e).__name__}: {e}")
    if FAILURES:
        print("\nFAILURES:")
        for f in FAILURES:
            print("  " + f)
        return 1
    print(f"\nall {len(tests)} tests passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
