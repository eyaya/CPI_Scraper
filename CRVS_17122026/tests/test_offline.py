"""Offline tests for the CRVS package (house pattern: no pytest).

    python -m indicators.crvs.tests.test_offline [--only ghana]
"""
from __future__ import annotations

import argparse
import glob
import os

import pandas as pd

from core.schema_base import ValidationError
from indicators.crvs import schema
from indicators.crvs.parsers import MODULES, _common
from indicators.crvs.standardise import standardise

FAILURES: list[str] = []
ONLY = ""
PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = os.path.dirname(os.path.dirname(PKG))
_ID = dict(country="Ghana", iso3="GHA", indicator="CRVS", source_type="pdf", source_url="",
           source_file="", extracted_at="")


def check(cond, msg):
    if not cond:
        FAILURES.append(msg)


def _row(**kw):
    return {**_common.row(survey="S", topic="registered_births", population="Live births",
                          period="2020", measure="count", unit="events", value=10,
                          table_ref="T1"), **_ID, **kw}


def test_validator_guards():
    check(len(schema.validate_crvs(pd.DataFrame([_row()]))) == 1, "a clean row must validate")
    for what, rows in {
        "an unknown topic": [_row(topic="births")],
        "a fractional count": [_row(value=10.5)],
        "a negative count": [_row(value=-1)],
        "a count in percent": [_row(unit="percent")],
        "a share above 100": [_row(topic="birth_registration_rate", measure="share",
                                   unit="percent", value=101)],
        "a missing time basis": [_row(time_basis="")],
        "a register row on a survey basis": [_row(time_basis="survey")],
        "a survey row on a register basis": [_row(survey_type="dhs")],
        "a period that is not a year": [_row(period="2020/21")],
        "duplicate keys": [_row(), _row()],
    }.items():
        try:
            schema.validate_crvs(pd.DataFrame(rows))
            check(False, f"validator must reject {what}")
        except ValidationError:
            pass


def test_time_basis_is_in_the_series_id():
    d = standardise(pd.DataFrame([_row(time_basis="registration"),
                                  _row(time_basis="occurrence", value=12), _row()]))
    check(d["series_id"].nunique() == 3, f"one ID per time basis: {d['series_id'].tolist()}")
    check(bool(d["is_preferred"].all()), "different time bases must not compete")


def test_replay():
    jobs = [(n, p) for n, m in MODULES.items() for p in m.PARSERS if ONLY in n or ONLY in p]
    check(bool(jobs), f"no module or parser matches {ONLY!r}")
    for n, pname in jobs:
        mod = MODULES[n]
        file = mod.SOURCE_FILE[pname] if isinstance(mod.SOURCE_FILE, dict) else mod.SOURCE_FILE
        path = os.path.join(REPO, file)
        if not os.path.exists(path):
            check(False, f"{pname}: retained file missing: {file}")
            continue
        try:
            df = schema.validate_crvs(mod.PARSERS[pname](path).assign(**_ID))
        except Exception as e:                                  # noqa: BLE001 -- report, go on
            check(False, f"{pname}: {type(e).__name__}: {str(e)[:300]}")
            continue
        checks = _common.checks(mod, pname)
        check(bool(checks), f"{pname}: no printed value to check")
        for key, want in checks:
            got = _common.pick(df, key)
            check(got == ([] if want is None else [want]),
                  f"{pname} {key}: expected {want}, got {got}")
        print(f"  {pname}: {len(df):,} rows, {len(checks)} printed values checked", flush=True)


def test_corpus():
    files = sorted(glob.glob(os.path.join(PKG, "out", "*_crvs.csv")))
    check(bool(files), "no outputs found")
    for p in files:
        n = os.path.basename(p)
        d = pd.read_csv(p, dtype=str, keep_default_na=False)
        check(not d.duplicated(schema.KEY_COLS).any(), f"{n}: duplicate merge keys")
        blank = int((d["series_id"] == "").sum())
        check(blank == 0, f"{n}: {blank} rows without a series_id")
        pref = d[d["is_preferred"] == "True"]
        check(not pref.duplicated(["series_id", "geography", "locality", "period"]).any(),
              f"{n}: more than one preferred row")
        check(d.groupby("series_id")["series_name"].nunique().max() == 1, f"{n}: one name per ID")
        check(d.groupby("series_name")["series_id"].nunique().max() == 1, f"{n}: one ID per name")
        # male + female = total, for every count published by sex; a table that does not add up
        # as printed carries a flag saying so
        c = d[(d["measure"] == "count") & ~d["flag"].str.contains("not add up|sex unknown")].assign(v=lambda x: x["value"].astype(float))
        w = c.pivot_table(index=["survey", "topic", "category", "population", "age_group",
                                 "breakdown", "characteristic", "geography", "locality",
                                 "time_basis", "period", "table_ref"], columns="sex", values="v")
        if {"male", "female", "total"} <= set(w):
            w = w.dropna()
            bad = w[w["male"] + w["female"] != w["total"]]
            check(bad.empty, f"{n}: male + female != total in {len(bad)} row(s), "
                             f"e.g. {bad.index[:2].tolist()}")


def main() -> int:
    global ONLY
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="")
    ONLY = ap.parse_args().only
    tests = [v for k, v in globals().items() if k.startswith("test_") and callable(v)]
    for t in tests:
        print(f"- {t.__name__}")
        try:
            t()
        except Exception as e:
            FAILURES.append(f"{t.__name__} crashed: {type(e).__name__}: {e}")
    for f in FAILURES:
        print("  FAIL", f)
    print("FAILED" if FAILURES else f"all {len(tests)} tests passed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    raise SystemExit(main())
