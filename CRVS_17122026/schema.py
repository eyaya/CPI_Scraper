"""Canonical tidy schema + validation for CRVS (civil registration and vital
statistics): roadmap indicators 17 (birth registration) and 18 (death
registration).

Every figure is emitted exactly as published. Nothing is derived: completeness
is never computed here as registered / estimated births, and a crude rate is
kept only where the publisher prints it.

SOURCES, in order of preference:
* the NSO's vital-statistics release, yearbook or workbook (compiled from the
  civil register);
* surveys and censuses the NSO runs (DHS, MICS, census) for the share of
  children whose birth is registered -- most are already retained by the health
  indicator and are read in place through `discover: shared_copy`;
* the civil registration authority or ministry, where the NSO publishes none:
  the roadmap's documented exception, always flagged in `data_owner`.
Modelled estimates (UN IGME, WPP, UNICEF) are out of scope.

--- WHAT MAKES A CRVS FIGURE A DIFFERENT QUANTITY -------------------------

* `survey_type`: a REGISTER count ("civil_registration") and a SURVEY share
  ("dhs", "mics") answer different questions and are never chained.
* `time_basis`: whether events are tabulated by the date they were registered
  or the date they happened. Late registration makes the two differ, so it is
  in the merge key. It is "not_stated" unless the source says which it is --
  never inferred. Survey figures carry "survey".
* `category`: the category of a distribution (cause of death, place of
  occurrence), else "Total".
* `population`: the events or denominator as published ("Live births",
  "De jure children under age 5").
* `frequency`: "annual", "ad_hoc" (survey) or "multi_year_average" -- an
  average over the years in `reference_period`, filed under its first year.
* `geography`: "Total country" only when the figure covers the whole country.
  Mauritius publishes its long series for the Island of Mauritius, without
  Rodrigues, and that is what the column says.
"""
from __future__ import annotations
import re
import pandas as pd

from core.schema_base import ValidationError

CRVS_COLUMNS = [
    "country", "iso3", "indicator",   # indicator = "CRVS"
    "survey",            # the series or survey round, e.g. "Ghana DHS 2022"
    "survey_type",       # see SURVEY_TYPES
    "data_owner",        # nso | civil_registration_authority | ministry | other
    "topic",             # see TOPICS
    "category",          # category within a distribution topic, else "Total"
    "population",        # the events / denominator as published
    "sex",               # male | female | total
    "age_group",         # band as printed, else "Total"
    "breakdown",         # canonical slug of the cut, "total" for the national row
    "breakdown_label",   # the group heading as printed
    "characteristic",    # the row label as printed, "Total" for the national row
    "geography",         # "Total country" or the area covered
    "locality",          # all | urban | rural | other
    "time_basis",        # registration | occurrence | not_stated | survey
    "period",            # YYYY
    "reference_period",  # as published: "2022/23", "1921-25 Average"
    "frequency",         # annual | ad_hoc | multi_year_average
    "measure",           # count | rate | share
    "value",
    "unit",              # events | percent | per_1000_*
    "base_n",            # the table's own "Number of ..." for this row
    "flag",              # caution or note the publisher attaches to the figure
    "table_ref",
    "series_code",
    "source_type", "source_url", "source_file", "extracted_at",
]

KEY_COLS = ["survey", "topic", "category", "population", "sex", "age_group", "breakdown",
            "characteristic", "geography", "locality", "time_basis", "frequency", "measure",
            "period"]

TOPICS = {
    # 17. birth registration
    "birth_registration_rate",           # survey: share of children registered (SDG 16.9.1)
    "birth_certificate_rate",            # registered AND has a birth certificate
    "registered_no_certificate_rate",    # registered, no certificate
    "registered_births",                 # live births in the register (count)
    "birth_registration_completeness",   # registered / estimated births, as published
    # 18. death registration
    "registered_deaths",
    "registered_infant_deaths",          # under one year
    "deaths_by_cause",                   # category = cause as printed
    "death_registration_completeness",
    "registered_still_births",
    # other vital events the same registers publish
    "registered_marriages", "registered_divorces",
    # rates the publisher computes from registered events
    "crude_birth_rate", "crude_death_rate", "age_specific_death_rate",
    "infant_mortality_rate", "still_birth_rate", "marriage_rate", "divorce_rate",
}
SURVEY_TYPES = {"civil_registration", "dhs", "mics", "mis", "ais", "census", "household_survey"}
DATA_OWNERS = {"nso", "civil_registration_authority", "ministry", "other"}
MEASURES = {"count", "rate", "share"}
UNITS = {"events", "percent", "per_1000_population", "per_1000_live_births",
         "per_1000_total_births"}
SEXES = {"male", "female", "total"}
LOCALITIES = {"all", "urban", "rural", "other"}
TIME_BASES = {"registration", "occurrence", "not_stated", "survey"}
FREQUENCIES = {"annual", "ad_hoc", "multi_year_average"}

_YEAR_RE = re.compile(r"^(?:18|19|20)\d{2}$")
_MEASURE_UNITS = {"count": {"events"}, "share": {"percent"},
                  "rate": UNITS - {"events", "percent"}}
_MAX = {"percent": 100, "per_1000_population": 1000, "per_1000_live_births": 1000,
        "per_1000_total_births": 1000, "events": 1e8}


def validate_crvs(df: pd.DataFrame, d: dict | None = None) -> pd.DataFrame:
    missing = [c for c in CRVS_COLUMNS if c not in df.columns]
    if missing:
        raise ValidationError(f"missing columns: {missing}")
    if df.empty:
        raise ValidationError("no rows produced")

    s = df["period"].astype(str)
    bad = sorted(s[~s.str.match(_YEAR_RE)].unique())[:5]
    if bad:
        raise ValidationError(f"malformed period(s): {bad}")

    for col, allowed in (("topic", TOPICS), ("survey_type", SURVEY_TYPES),
                         ("data_owner", DATA_OWNERS), ("measure", MEASURES), ("unit", UNITS),
                         ("sex", SEXES), ("locality", LOCALITIES), ("time_basis", TIME_BASES),
                         ("frequency", FREQUENCIES)):
        extra = set(df[col].fillna("").astype(str).unique()) - allowed
        if extra:
            raise ValidationError(f"unknown {col} value(s): {sorted(extra)}")
    for col in ("survey", "category", "population", "age_group", "breakdown", "breakdown_label",
                "characteristic", "geography", "reference_period", "table_ref"):
        if df[col].isna().any() or (df[col].astype(str).str.strip() == "").any():
            raise ValidationError(f"empty {col} value(s)")

    for m, u in set(zip(df["measure"], df["unit"])):
        if u not in _MEASURE_UNITS[m]:
            raise ValidationError(f"measure {m!r} cannot carry unit {u!r}")
    reg = df["survey_type"] == "civil_registration"
    if (reg == (df["time_basis"] == "survey")).any():
        raise ValidationError("time_basis 'survey' is for surveys, and only for them")

    vals = pd.to_numeric(df["value"], errors="coerce")
    if vals.isna().any():
        raise ValidationError(f"{int(vals.isna().sum())} non-numeric value(s)")
    # a completeness rate divides by ESTIMATED events, so publishers do print more than 100
    # (Kenya's counties up to 120.9); every other percentage is a true share
    est = df["topic"].str.endswith("_completeness")
    if est.any() and not vals[est].between(0, 250).all():
        raise ValidationError("completeness outside 0..250")
    for u, top in _MAX.items():
        v = vals[(df["unit"] == u) & ~est]
        if len(v) and not v.between(0, top).all():
            raise ValidationError(f"{u} outside 0..{top:g}: min={v.min()}, max={v.max()}")
    c = vals[df["measure"] == "count"]
    if len(c) and (c % 1 != 0).any():
        raise ValidationError("a count of events must be a whole number")

    dup = df.duplicated(KEY_COLS, keep=False)
    if dup.any():
        raise ValidationError(f"{int(dup.sum())} duplicate key rows, e.g. "
                              f"{df.loc[dup, KEY_COLS].head(2).to_dict('records')}")
    return df[CRVS_COLUMNS].copy()
