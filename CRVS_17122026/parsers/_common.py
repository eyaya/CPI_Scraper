"""Shared helpers for CRVS parsers (no PARSERS: not a source)."""
from __future__ import annotations

import pandas as pd

from indicators.health.parsers import dhs_report as _dhs
from indicators.health.parsers import mics_report as _mics
from indicators.health.parsers.dhs_report import Col, TableSpec  # noqa: F401  (re-exported)


def row(**kw) -> dict:
    """One register row, with the defaults of a national annual total."""
    base = dict(survey_type="civil_registration", data_owner="nso", category="Total",
                sex="total", age_group="Total", breakdown="total", breakdown_label="Total",
                characteristic="Total", geography="Total country", locality="all",
                time_basis="not_stated", frequency="annual", base_n="", flag="", series_code="")
    out = {**base, **kw}
    out.setdefault("reference_period", out["period"])
    return out


def pick(df: pd.DataFrame, key: dict) -> list[float]:
    """Values of the rows matching every column in `key`; columns not named
    default to the national total, so a check reads like the printed table."""
    want = {"sex": "total", "age_group": "Total", "breakdown": "total", "category": "Total",
            **key}
    m = pd.Series(True, index=df.index)
    for c, v in want.items():
        m &= df[c].astype(str) == str(v)
    return pd.to_numeric(df.loc[m, "value"]).tolist()


def checks(mod, parser: str) -> list:
    """The printed values a module pins for one of its parsers, as [(key, value)]. CHECKS is that list,
    or a dict {parser: list}, or {(topic, period): value} for the total of the published area."""
    c = mod.CHECKS
    if isinstance(c, dict) and parser in c:
        c = c[parser]
    if isinstance(c, dict):
        c = [(dict(topic=t, period=p, locality="all"), v) for (t, p), v in c.items()]
    return c


def survey_frame(path: str, specs: list, survey: str, period: str, reference_period: str, *,
                 kind: str = "dhs", lang: str = "en", headings: dict | None = None,
                 wrapped: set | None = None, data_owner: str = "nso") -> pd.DataFrame:
    """Birth-registration tables of a DHS / MICS report, read with the health
    indicator's table engines unchanged (they fail loudly on unknown lines)."""
    if kind == "dhs":
        recs = _dhs.parse_report(path, specs, headings, wrapped, lang=lang)
    else:
        pages = _mics.read_mics_pages(path, lang=lang)
        recs = [r for sp in specs for r in _mics.parse_table(pages, sp, headings, wrapped)]
    rows = []
    for r in recs:
        res = r["breakdown"] == "residence"
        rows.append(dict(
            survey=survey, survey_type=kind, data_owner=data_owner, topic=r["topic"],
            category="Total", population=r["population"], sex=r["sex"],
            age_group=r["age_group"], breakdown=r["breakdown"],
            breakdown_label=r["breakdown_label"], characteristic=r["breakdown_value"],
            geography=r["geography"],
            locality=_dhs._locality(r["breakdown_value"]) if res else "all",
            time_basis="survey", period=period, reference_period=reference_period,
            frequency="ad_hoc", measure="share", value=r["value"], unit=r["unit"],
            base_n="" if r["base_n"] is None else r["base_n"], flag=r["flag"],
            table_ref=r["table_ref"], series_code=r["series_code"]))
    return pd.DataFrame(rows)
