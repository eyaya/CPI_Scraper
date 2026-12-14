"""Offline tests for the education package.

    python -W ignore -m indicators.education.tests.test_offline

House pattern: no pytest, a FAILURES list, main() -> 0/1. Four legs:
  1. validator guards (schema.validate_education rejects what it must, and the
     legacy-census backfill moves `characteristic` into `category`);
  2. the survey helper (_survey_edu): column packing, line substitutions that
     must be used, relabels that must be used, verbatim DHS fixture;
  3. REPLAY of every round module that declares SOURCE_FILE + CHECKS against
     its retained file (DHS/MICS PDFs under indicators/health/source_data/,
     read in place) and the report's printed national totals;
  4. CORPUS INVARIANTS over every out/*_education.csv: no duplicate merge keys,
     a series_id on every row with a standard cut, census count categories
     summing to their published Total.
"""
from __future__ import annotations

import glob
import os

import pandas as pd

from core.schema_base import ValidationError
from indicators.education import schema
from indicators.education.parsers import _survey_edu as H
from indicators.health.parsers.dhs_report import parse_table

FAILURES: list[str] = []
HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
REPO = os.path.dirname(os.path.dirname(PKG))
_ID = dict(country="Ghana", iso3="GHA", indicator="Education", source_type="pdf",
           source_url="", source_file="", extracted_at="")


def check(cond, msg):
    if not cond:
        FAILURES.append(msg)


def _row(**kw):
    base = dict(survey="Ghana DHS 2022", survey_type="dhs", data_owner="nso",
                topic="net_attendance_ratio", level="primary", category="Total",
                population="Children of primary school age", sex="total", age_group="7-12",
                breakdown="total", breakdown_label="Total", characteristic="Total",
                geography="Total country", locality="all", period="2022",
                reference_period="2022/23", frequency="ad_hoc", measure="rate", value=81.7,
                unit="percent", base_n="", flag="", table_ref="Table 2.12", series_code="")
    base.update(kw)
    return {**base, **_ID}


def _rejects(rows, what):
    try:
        schema.validate_education(pd.DataFrame(rows), {})
        check(False, f"validator must reject {what}")
    except ValidationError:
        pass


# ------------------------------------------------------------------ 1. schema
def test_validator_guards():
    ok = pd.DataFrame([_row()])
    check(len(schema.validate_education(ok, {})) == 1, "a clean row must validate")
    _rejects([_row(topic="enrolment_rate")], "an unknown topic")
    _rejects([_row(level="grade_7")], "an unknown level")
    _rejects([_row(data_owner="unesco")], "an unknown data_owner")
    _rejects([_row(value=301.0)], "a rate above 300")
    _rejects([_row(measure="median", unit="years", value=30)], "a median above 25 years")
    _rejects([_row(measure="count", unit="percent", value=10)], "a count not in persons")
    _rejects([_row(period="2022/23")], "an academic-year period (YYYY only)")
    _rejects([_row(), _row()], "duplicate merge keys")
    # (an ALL-empty column is the legacy-census case and is backfilled; one
    # empty cell among filled ones is a parser bug)
    _rejects([_row(), _row(sex="male", population="")], "an empty population cell")
    # Gross ratios legitimately exceed 100 (over-age pupils).
    check(len(schema.validate_education(pd.DataFrame([_row(value=121.7)]), {})) == 1,
          "a GAR of 121.7 must validate")


def test_legacy_backfill():
    legacy = pd.DataFrame([
        {"topic": "literacy_status", "characteristic": "Literate", "sex": "total",
         "age_group": "Total", "geography": "Northern", "locality": "all", "period": "2018",
         "frequency": "annual", "measure": "count", "value": 10.0, "unit": "persons",
         "series_code": "", **_ID},
        {"topic": "literacy_status", "characteristic": "Literate", "sex": "male",
         "age_group": "15-19", "geography": "Total country", "locality": "all",
         "period": "2018", "frequency": "annual", "measure": "count", "value": 5.0,
         "unit": "persons", "series_code": "", **_ID},
    ])
    for col in schema.EDUCATION_COLUMNS:          # as core.run does before validating
        if col not in legacy:
            legacy[col] = pd.NA
    out = schema.validate_education(legacy, {"country": "Malawi", "survey": "Malawi PHC 2018"})
    check(out["category"].tolist() == ["Literate", "Literate"], "legacy characteristic -> category")
    check(out["breakdown"].tolist() == ["region", "age"], f"legacy breakdown: {out['breakdown'].tolist()}")
    check(out["characteristic"].tolist() == ["Northern", "15-19"], "legacy row label")
    check(set(out["survey"]) == {"Malawi PHC 2018"}, "survey from the descriptor")


# ------------------------------------------------------------------ 2. helper
# Table 2.12 (Ghana DHS 2022 p66), verbatim lines (abridged to two regions).
T212 = [
    "Table 2.12 School attendance ratios",
    "characteristic Male Female Total index3 Male Female Total index3",
    "PRIMARY SCHOOL",
    "Region",
    "Western 90.9 90.5 90.7 1.00 122.0 121.4 121.7 1.00",
    "Greater Accra 88.8 78.5 83.5 0.88 117.5 105.1 111.1 0.89",
    "Total 81.6 81.8 81.7 1.00 109.3 107.6 108.5 0.98",
    "SECONDARY SCHOOL",
    "Region",
    "Western 51.7 55.2 53.4 1.07 64.9 66.4 65.6 1.02",
    "Total 56.0 55.1 55.6 0.98 71.2 74.9 73.0 1.05",
    "1 The NAR for primary school is the percentage of the primary school-age population.",
]


def test_column_packing_and_sections():
    from indicators.education.parsers.ghana_dhs_2022_edu import SPECS, _PRI
    recs = []
    for spec in SPECS:
        if spec.table == "2.12":
            recs += parse_table([T212], spec, H.EDU_HEADINGS)
    df = H.to_education(recs, "Ghana DHS 2022", "2022", "2022/23", "dhs")
    pri = df[(df["level"] == "primary") & (df["breakdown"] == "total")]
    got = dict(zip(zip(pri["topic"], pri["sex"]), pri["value"]))
    check(got.get(("net_attendance_ratio", "male")) == 81.6, f"NAR male: {got}")
    check(got.get(("gross_attendance_ratio", "total")) == 108.5, f"GAR total: {got}")
    gpi = pri[pri["topic"] == "gender_parity_index"]
    check(sorted(gpi["value"]) == [0.98, 1.0] and set(gpi["unit"]) == {"index"},
          f"GPIs of NAR and GAR, unit index: {gpi[['value', 'unit']].values.tolist()}")
    check(gpi["population"].nunique() == 2, "the two GPIs must be different populations")
    sec = df[(df["level"] == "secondary") & (df["topic"] == "net_attendance_ratio")
             & (df["breakdown"] == "total") & (df["sex"] == "total")]
    check(sec["value"].tolist() == [55.6], "secondary section read under its own spec")
    check(set(df.loc[df["level"] == "primary", "population"]) >= {_PRI}, "primary population")
    region = df[(df["characteristic"] == "Greater Accra")]
    check(set(region["geography"]) == {"Greater Accra"}, "wrapped region label -> geography")


def test_subs_and_relabel_must_be_used():
    pages = [["Total 1.0 a 2"]]
    check(H._apply_subs(pages, [H.OMITTED_A]) == [["Total 1.0 na 2"]], "omitted 'a' -> na")
    try:
        H._apply_subs(pages, [(r"^nothing", "x")])
        check(False, "an unused substitution must raise")
    except ValueError:
        pass
    rec = {"breakdown_value": "No informationB", "breakdown": "education", "age_group": "7-14",
           "geography": "Total country", "table_ref": "Table LN.4.1"}
    out = H._relabel([dict(rec)], None)
    check(out[0]["breakdown_value"] == "No information", "trailing footnote capital stripped")
    try:
        H._relabel([dict(rec)], {"LN.4.1": {"P": "P1"}})
        check(False, "an unused relabel must raise")
    except ValueError:
        pass


def test_helper_is_not_a_round():
    check(not hasattr(H, "PARSERS"), "_survey_edu is shared and must not define PARSERS")


# ------------------------------------------------------------------ 3. replay
def test_replay_all_rounds():
    """Replay every round module with SOURCE_FILE + CHECKS against its retained
    file; compare the national Total rows to the report's printed totals."""
    from indicators.education.parsers import MODULES
    for name, mod in MODULES.items():
        if not (hasattr(mod, "SOURCE_FILE") and hasattr(mod, "CHECKS")):
            continue
        path = os.path.join(REPO, mod.SOURCE_FILE)
        if not os.path.exists(path):
            print(f"  (skip {name}: retained file not present)")
            continue
        for pname, parse in mod.PARSERS.items():
            df = schema.validate_education(parse(path).assign(**_ID), {})
            for key, v in mod.CHECKS.items():
                got = H.national(df, key)
                check(got == [v], f"{pname} {key[:2]} {key[3:]}: expected {v}, got {got}")
            print(f"  {pname}: {len(df):,} rows, {df['topic'].nunique()} topics, "
                  f"{len(mod.CHECKS)} totals checked")


# ------------------------------------------------------------------ 4. corpus
_STANDARD_CUTS = {"total", "region", "residence", "wealth_quintile", "sex"}

# Standard-cut rows that LEGITIMATELY carry no series_id (file, breakdown, label):
# * "Sem Info" is a no-information sex category -- nothing to code.
# * Guinea-Bissau MICS 2018 prints "Quarto" AND "Rico" in one quintile column, so
#   there "Rico" is the RICHEST quintile while elsewhere in Portuguese it is the
#   fourth; both readings give Q4, the IDs collide and drop_conflicts clears them.
KNOWN_BLANK_IDS = {
    ("mozambique_education.csv", "sex", "Sem Info"),
    ("guinea_bissau_education.csv", "wealth_quintile", "Quarto"),
    ("guinea_bissau_education.csv", "wealth_quintile", "Rico"),
}


def _corpus():
    for p in sorted(glob.glob(os.path.join(PKG, "out", "*_education.csv"))):
        yield os.path.basename(p), pd.read_csv(p, dtype=str, keep_default_na=False,
                                               low_memory=False)


def test_corpus_invariants():
    n = 0
    for name, d in _corpus():
        n += 1
        dup = d.duplicated(schema.KEY_COLS).sum()
        check(dup == 0, f"{name}: {dup} duplicate merge keys")
        std = d["breakdown"].isin(_STANDARD_CUTS)
        known = pd.Series([(name, b, c) in KNOWN_BLANK_IDS
                           for b, c in zip(d["breakdown"], d["characteristic"])], index=d.index)
        blank = (std & ~known & (d["series_id"] == "")).sum()
        check(blank == 0, f"{name}: {blank} rows with a standard cut but no series_id")
        pref = d[d["is_preferred"] == "True"]
        many = pref[pref["series_id"] != ""].duplicated(
            ["series_id", "geography", "locality", "period"]).sum()
        check(many == 0, f"{name}: {many} series with more than one preferred row")
        check(set(d["topic"]) <= schema.TOPICS, f"{name}: unknown topics")
    check(n >= 3, f"expected at least 3 education outputs, found {n}")


# Topic families whose categories are not meant to sum to the Total.
KNOWN_NOT_PARTITIONS: set = set()


def test_census_categories_sum_to_total():
    bad = set()
    for name, d in _corpus():
        c = d[d["measure"] == "count"].copy()
        if c.empty:
            continue
        c["v"] = pd.to_numeric(c["value"])
        grp = ["survey", "topic", "level", "population", "sex", "age_group", "breakdown",
               "characteristic", "geography", "locality", "period"]
        for k, g in c.groupby(grp):
            tot = g[g["category"] == "Total"]
            parts = g[g["category"] != "Total"]
            if len(tot) == 1 and len(parts) > 1:
                if abs(parts["v"].sum() / tot["v"].iloc[0] - 1) > 0.005:
                    bad.add((name, k[1]))
    check(sorted(bad - KNOWN_NOT_PARTITIONS) == [],
          f"count categories not summing to Total: {sorted(bad - KNOWN_NOT_PARTITIONS)}")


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
