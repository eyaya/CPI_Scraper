"""Canonical tidy schema + validation for HEALTH.

Health indicators PRODUCED BY THE NSO: its own surveys (DHS and MICS rounds the
NSO implements, malaria/AIDS indicator surveys, household budget / living-
standards surveys) and its census. Ministry-of-Health administrative series
(HMIS case counts, health workforce, facilities) and modelled estimates (UN
IGME, UNAIDS, WHO) are deliberately OUT of scope. Water, sanitation, hygiene and
cooking fuel are also out of scope (decided 2026-11-25).

Each row is one published percentage or rate for one population, broken down
by one background characteristic, exactly as the NSO's report prints it.
Nothing is derived: ANC 1+ is never computed as 100 - "No ANC".

--- WHAT MAKES A HEALTH FIGURE A DIFFERENT QUANTITY ----------------------

* `topic`: the indicator (TOPICS below).
* `population`: the denominator as published: "live births in the 2 years
  preceding the survey", "currently married women age 15-49", "children age
  12-23 months". Two rows for one topic can differ only in population (live
  births vs live births AND stillbirths in DHS-8 delivery tables) and are
  different quantities, so population is in the merge key.
* `breakdown` / `breakdown_label` / `characteristic`: the background
  characteristic. `breakdown` is a canonical slug (residence, region,
  wealth_quintile, education, age, sex, ...); `breakdown_label` is the
  table's group heading as printed ("Mother's education"); `characteristic`
  is the row label as printed ("More than secondary"), the same column name
  labour, poverty and MPI use. The national figure has breakdown = "total".
  Residence rows also fill `locality` / `locality_label` (urban | rural |
  other, and the label as printed), as the other survey indicators do.

Standardised columns (breakdown_code, sex_code, age_code, geography_level,
unit_std, value_std, series_id, series_name, is_preferred) are appended by
`standardise.py`, as for every other indicator.
* `survey`: DHS/MICS rounds are 3-8 years apart and are never chained.

`base_n` carries the table's own (weighted) "Number of ..." for the row, and
`flag` carries the report's caution for a figure in parentheses (e.g. "based on
25-49 unweighted cases"). Suppressed figures ("*") are not emitted.
"""
from __future__ import annotations
import re
import pandas as pd

from core.schema_base import ValidationError

HEALTH_COLUMNS = [
    "country", "iso3", "indicator",   # indicator = "Health"
    "survey",            # e.g. "Ghana DHS 2022"
    "survey_type",       # dhs | mics | mis | ais | household_survey | census
    "topic",             # see TOPICS
    "population",        # the denominator as published
    "sex",               # male | female | total
    "age_group",         # the population's age band, or the row's band when breakdown = age
    "breakdown",         # canonical slug of the cut, "total" for the national row
    "breakdown_label",   # the group heading as printed, "Total" for the national row
    "characteristic",    # the row label as printed, "Total" for the national row
    "geography",         # "Total country" or the region (breakdown = region)
    "locality",          # all | urban | rural | other   (set from breakdown = residence)
    "locality_label",    # the residence row as printed ("Urbain", "Bamako"), else "Total"
    "period",            # YYYY: first year of fieldwork
    "reference_period",  # fieldwork span as published, e.g. "2022/23"
    "frequency",         # ad_hoc
    "value",
    "unit",              # percent | per_1000_live_births | per_100000_live_births
    "ci_low", "ci_high", # 95% confidence interval where the report prints one
    "base_n",            # the table's weighted "Number of ..." for this row
    "flag",              # caution printed for parenthesised figures, else blank
    "table_ref",         # e.g. "Table 9.7"
    "series_code",
    "source_type", "source_url", "source_file", "extracted_at",
]

TOPICS = {
    # A. maternal and reproductive health
    "maternal_mortality_ratio",
    "skilled_birth_attendance",
    "anc_skilled_provider",          # ANC from a skilled provider (DHS-8 "ANC 1+ skilled")
    "anc_4plus_visits",
    "anc_8plus_visits",
    "facility_delivery",
    "postnatal_check_mother_2days",
    "postnatal_check_newborn_2days",
    "contraceptive_prevalence_any",
    "contraceptive_prevalence_modern",
    "fp_demand_satisfied_modern",    # SDG 3.7.1
    "neonatal_mortality_rate",       # SDG 3.2.2
    # B. child health and immunisation
    "vaccination_dtp3",
    "vaccination_mcv1",
    "fully_vaccinated_basic",
    "fully_vaccinated_national",
    "diarrhoea_ors",
    "diarrhoea_zinc",
    "diarrhoea_ors_zinc",
    "ari_care_sought",
    "low_birth_weight",
    # C. nutrition
    "stunting",
    "wasting",
    "overweight",
    "underweight",
    "exclusive_breastfeeding",
    "anaemia_children",
    "anaemia_women",
    # D. infectious disease
    "hiv_prevalence",
    "itn_household_ownership",
    "itn_use_children",
    # E. health system
    "health_insurance_coverage",
    # household surveys / census
    "illness_reported",
    "illness_consulted",
    "disability_prevalence",
    "catastrophic_health_spending",
}

SURVEY_TYPES = {"dhs", "mics", "mis", "ais", "household_survey", "census"}
UNITS = {"percent", "per_1000_live_births", "per_100000_live_births"}
SEXES = {"male", "female", "total"}
FREQUENCIES = {"ad_hoc", "annual"}

_YEAR_RE = re.compile(r"^\d{4}$")
LOCALITIES = {"all", "urban", "rural", "other"}
_TEXT_COLS = ("survey", "topic", "population", "age_group", "breakdown",
              "breakdown_label", "characteristic", "geography", "locality_label",
              "reference_period", "table_ref")

KEY_COLS = ["survey", "topic", "population", "sex", "age_group", "breakdown",
            "breakdown_label", "characteristic", "geography", "period"]


def validate_health(df: pd.DataFrame, descriptor: dict | None = None) -> pd.DataFrame:
    """Fail loudly on garbage before it can reach a CSV.

    `expect_topics` / `expect_rows` in the descriptor (if set) assert a minimum:
    the early warning that a table moved or a layout stopped matching.
    """
    missing = [c for c in HEALTH_COLUMNS if c not in df.columns]
    if missing:
        raise ValidationError(f"missing columns: {missing}")
    if df.empty:
        raise ValidationError("no rows produced")

    s = df["period"].astype(str)
    bad = sorted(s[~s.str.match(_YEAR_RE)].unique())[:5]
    if bad:
        raise ValidationError(f"malformed period(s): {bad}")

    for col, allowed in (("topic", TOPICS), ("unit", UNITS), ("sex", SEXES),
                         ("survey_type", SURVEY_TYPES), ("frequency", FREQUENCIES),
                         ("locality", LOCALITIES)):
        extra = set(df[col].dropna().astype(str).unique()) - allowed
        if extra:
            raise ValidationError(f"unknown {col} value(s): {sorted(extra)}")
    for col in _TEXT_COLS:
        v = df[col]
        if v.isna().any() or (v.astype(str).str.strip() == "").any():
            raise ValidationError(f"empty {col} value(s)")

    vals = pd.to_numeric(df["value"], errors="coerce")
    if vals.isna().any():
        raise ValidationError(f"{int(vals.isna().sum())} non-numeric value(s)")
    u = df["unit"].astype(str)
    pct = vals[u == "percent"]
    if len(pct) and not pct.between(0, 100).all():
        raise ValidationError(f"percent outside 0..100: min={pct.min()}, max={pct.max()}")
    p1k = vals[u == "per_1000_live_births"]
    if len(p1k) and not p1k.between(0, 300).all():
        raise ValidationError("per-1,000 rate outside 0..300")
    p100k = vals[u == "per_100000_live_births"]
    if len(p100k) and not p100k.between(0, 3000).all():
        raise ValidationError("per-100,000 ratio outside 0..3000")

    for lo, hi in (("ci_low", "value"), ("value", "ci_high")):
        a = pd.to_numeric(df[lo], errors="coerce")
        b = pd.to_numeric(df[hi], errors="coerce")
        m = a.notna() & b.notna()
        if (a[m] > b[m]).any():
            raise ValidationError(f"{lo} > {hi} in {int((a[m] > b[m]).sum())} row(s)")

    n = pd.to_numeric(df["base_n"], errors="coerce")
    if (n < 0).any():
        raise ValidationError("negative base_n")

    key = df[KEY_COLS].astype(str)
    dup = key.duplicated(keep=False)
    if dup.any():
        first = key[dup].iloc[0].to_dict()
        raise ValidationError(f"{int(dup.sum())} rows share a key, e.g. {first}")

    d = descriptor or {}
    if d.get("expect_topics") and df["topic"].nunique() < int(d["expect_topics"]):
        raise ValidationError(
            f"only {df['topic'].nunique()} topics, expected >= {d['expect_topics']}")
    if d.get("expect_rows") and len(df) < int(d["expect_rows"]):
        raise ValidationError(f"only {len(df)} rows, expected >= {d['expect_rows']}")

    return df[HEALTH_COLUMNS].copy()
