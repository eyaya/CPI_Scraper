"""Statistics Mauritius, "Demographic Statistics - Island of Mauritius" workbook.

Read: T2 live births, T3 deaths, T4 infant deaths, T5 still births (by sex),
T6 marriages, T7 vital rates, T8 deaths by age and sex, T9 death rates by age
and sex. Compiled from the Civil Status Division (workbook "Explanations").

TIME BASIS: only T2's title says "registered", so births (and the crude birth
rate, defined in T7 note 2 on births "registered in a year") carry
"registration". The workbook does not say which date the other events follow.

T8's "All ages" row is the same figure as T3. It is compared with T3 and not
emitted twice; a mismatch raises. T4 prints "n.a" for 1963: no row.
Not read: population (population indicator), fertility rates and life
expectancy (T10-T12: fertility / mortality indicators).
"""
from __future__ import annotations

import re

import pandas as pd

from ._common import row

SURVEY = "Mauritius Demographic Statistics (Island of Mauritius)"
GEO = "Island of Mauritius"
_NA = {"n.a", "n.a.", "na", ""}
_SEXES = ("male", "female", "total")


def _v(x):
    s = re.sub(r"\s+", " ", str(x)).strip()
    return None if pd.isna(x) or s.lower() in _NA else s


def _title(d: pd.DataFrame, sheet: str, want: str) -> None:
    if want.lower() not in re.sub(r"\s+", " ", str(d.iat[1, 0])).lower():
        raise ValueError(f"{sheet}: expected a title with {want!r}, got {d.iat[1, 0]!r}")


def _year(x) -> str | None:
    s = re.sub(r"\.0$", "", str(x).strip())
    return s if re.fullmatch(r"(?:19|20)\d{2}", s) else None


def parse(path: str) -> pd.DataFrame:
    X = pd.read_excel(path, sheet_name=None, header=None)
    out: list[dict] = []

    def add(**kw):
        out.append(row(survey=SURVEY, geography=GEO, **kw))

    totals = {}
    for sh, title, topic, pop, tb in (
            ("T2", "Live Births registered by sex", "registered_births", "Live births", "registration"),
            ("T3", "Deaths by sex", "registered_deaths", "Deaths", "not_stated"),
            ("T4", "Infant deaths", "registered_infant_deaths", "Deaths under one year of age", "not_stated"),
            ("T5", "Still births", "registered_still_births", "Still births", "not_stated")):
        d = X[sh]
        _title(d, sh, title)
        if [str(x).strip().lower() for x in d.iloc[4, 1:4]] != ["male", "female", "b.sexes"]:
            raise ValueError(f"{sh}: column headings moved: {d.iloc[4].tolist()}")
        for r in d.iloc[5:].itertuples(index=False):
            y = _year(r[0])
            if not y:
                continue
            for sex, x in zip(_SEXES, r[1:4]):
                if _v(x) is not None:
                    totals[topic, y, sex] = float(x)
                    add(topic=topic, population=pop, sex=sex, period=y, time_basis=tb,
                        measure="count", unit="events", value=float(x),
                        table_ref=f"Table {sh[1:]}")

    d = X["T6"]
    _title(d, "T6", "Marriages")
    for r in d.iloc[5:].itertuples(index=False):
        for yc, vc in ((0, 1), (3, 4)):       # two year/value pairs side by side
            if _year(r[yc]):
                add(topic="registered_marriages", population="Marriages", period=_year(r[yc]),
                    measure="count", unit="events", value=float(r[vc]), table_ref="Table 6")

    d = X["T7"]
    _title(d, "T7", "Vital statistics rates")
    heads = []
    for c in range(1, 6):                     # a heading runs over three rows, with note digits
        words = [str(d.iat[i, c]) for i in (3, 4, 5) if pd.notna(d.iat[i, c])]
        heads.append(re.sub(r"[\d\s]+", " ", " ".join(words)).strip().lower())
    if heads != ["crude birth rate", "crude death rate", "infant mortality rate",
                 "still birth rate", "marriage rate"]:
        raise ValueError(f"T7: column headings moved: {heads}")
    rates = (("crude_birth_rate", "Mid-year population", "per_1000_population", "registration"),
             ("crude_death_rate", "Mid-year population", "per_1000_population", "not_stated"),
             ("infant_mortality_rate", "Live births", "per_1000_live_births", "not_stated"),
             ("still_birth_rate", "Live births and still births", "per_1000_total_births", "not_stated"),
             ("marriage_rate", "Mid-year population (persons married)", "per_1000_population", "not_stated"))
    notes = {}
    for x in d[0].dropna().astype(str):
        m = re.match(r"^\s*([78])\s+(The rate reached .+)$", x)
        if m:
            notes[m.group(1)] = re.sub(r"\s+", " ", m.group(2)).strip()
    for r in d.iloc[6:].itertuples(index=False):
        avg = re.fullmatch(r"((?:19|20)\d{2})-\d{2} Average", str(r[0]).strip())
        y = avg.group(1) if avg else _year(r[0])
        if not y:
            continue
        for (topic, pop, unit, tb), x in zip(rates, r[1:6]):
            v = _v(x)
            if v is None:
                continue
            m = re.fullmatch(r"(\d+(?:\.\d+)?)(?: (\d))?", v)   # "154.3 7": footnote 7
            if not m or (m.group(2) and m.group(2) not in notes):
                raise ValueError(f"T7 {r[0]}: cannot read {x!r}")
            add(topic=topic, population=pop, period=y, time_basis=tb,
                reference_period=str(r[0]).strip() if avg else y,
                frequency="multi_year_average" if avg else "annual",
                measure="rate", unit=unit, value=float(m.group(1)),
                flag=notes.get(m.group(2), ""), table_ref="Table 7")

    for sh, title, topic, pop, measure, unit in (
            ("T8", "Deaths by age group", "registered_deaths", "Deaths", "count", "events"),
            ("T9", "Death rates by age group", "age_specific_death_rate",
             "Mid-year population of the age group", "rate", "per_1000_population")):
        d = X[sh]
        _title(d, sh, title)
        n = 0
        for c in range(1, d.shape[1], 3):
            y = _year(d.iat[3, c])
            if not y:
                if d.iloc[3:, c].notna().any():
                    raise ValueError(f"{sh}: column {c} has data but no year")
                continue
            if [str(x).strip().lower() for x in d.iloc[4, c:c + 3]] != ["male", "female", "both sexes"]:
                raise ValueError(f"{sh} {y}: sex headings moved")
            n += 1
            for i in range(5, len(d)):
                lab = re.sub(r"\s+", " ", str(d.iat[i, 0])).strip()
                if lab in ("nan", "Note:") or lab.startswith("("):
                    continue
                total = lab == "All ages"
                for sex, x in zip(_SEXES, d.iloc[i, c:c + 3]):
                    if total and sh == "T8":
                        if float(x) != totals["registered_deaths", y, sex]:
                            raise ValueError(f"T8 {y} {sex}: all ages {x} differs from Table 3")
                        continue
                    if _v(x) is None:
                        continue
                    add(topic=topic, population=pop, sex=sex, period=y,
                        age_group="Total" if total else lab,
                        breakdown="total" if total else "age",
                        breakdown_label="Total" if total else "Age at death (years)",
                        characteristic="Total" if total else lab,
                        measure=measure, unit=unit, value=float(x), table_ref=f"Table {sh[1:]}")
        if not n:
            raise ValueError(f"{sh}: no years read")
    return pd.DataFrame(out)


PARSERS = {"mauritius_vital": parse}
SOURCE_FILE = "indicators/population/source_data/Mauritius/mauritius_demography.xls"
CHECKS = [
    (dict(topic="registered_births", period="1900"), 14490),
    (dict(topic="registered_births", period="2024"), 12088),
    (dict(topic="registered_births", period="2024", sex="male"), 6099),
    (dict(topic="registered_deaths", period="1900"), 13695),
    (dict(topic="registered_deaths", period="2024"), 12164),
    (dict(topic="registered_infant_deaths", period="2024"), 173),
    (dict(topic="registered_infant_deaths", period="1963"), None),       # printed n.a
    (dict(topic="registered_still_births", period="1932"), 995),
    (dict(topic="registered_marriages", period="1971"), 4346),
    (dict(topic="registered_marriages", period="2024"), 8036),
    (dict(topic="infant_mortality_rate", period="1941", frequency="multi_year_average"), 154.3),
    (dict(topic="registered_deaths", period="1975", breakdown="age", age_group="85 and over"), 338),
    (dict(topic="age_specific_death_rate", period="1990", breakdown="age", age_group="Under 1"), 21.3),
]
