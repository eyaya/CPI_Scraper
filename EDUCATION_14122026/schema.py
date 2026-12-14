"""Canonical tidy schema + validation for EDUCATION.

Extended 2026-12-10 from a census-count schema into the roadmap's education
block (indicators 7-16): enrolment, attendance, out-of-school, completion,
literacy, dropout/repetition, TVET, NEET, skills. Every figure is emitted
exactly as published -- nothing is derived (an out-of-school rate is never
computed as 100 - attendance).

SOURCES, in order of preference:
* the NSO's census and its own surveys (DHS, MICS, LSMS/household budget
  surveys the NSO runs or co-implements) -- many already retained by the health
  indicator, read in place through `discover: shared_copy`;
* the NSO's statistical abstract / yearbook;
* the Ministry of Education's own statistics (school census, EMIS yearbook)
  ONLY where the NSO publishes none -- a documented exception to the NSO rule
  (user decision 2026-12-10), always flagged in `data_owner`.

--- WHAT MAKES AN EDUCATION FIGURE A DIFFERENT QUANTITY ------------------

* `topic`: the indicator (TOPICS below).
* `level`: the education level the figure is for (LEVELS), "all" when none.
* `category`: for a COUNT/SHARE distribution (census attainment, literacy
  status, attendance status), the published category ("JHS", "Literate",
  "Never attended") incl. its own "Total"; "Total" for a plain rate.
* `population`: the denominator as published ("Children of primary school
  age (6-11)", "Women age 15-24", "Population 5 years and older").
* `breakdown` / `breakdown_label` / `characteristic`: the background cut, as in
  health: a canonical slug (total, region, residence, wealth_quintile, sex,
  age, ...), the group heading as printed, and the row label as printed. The
  national figure has breakdown "total" and characteristic "Total".
* `survey`: one census or survey round, or one administrative series ("Ghana
  PHC 2021", "Kenya DHS 2022", "Ghana EMIS (GSS StatsBank)"); rounds are never
  chained, and the survey is in the merge key so rounds accumulate.

`period` is YYYY: the first year of fieldwork, or the first calendar year of an
academic year; `reference_period` keeps the published form ("2022/23").
"""
from __future__ import annotations
import re
import pandas as pd

from core.schema_base import ValidationError

EDUCATION_COLUMNS = [
    "country", "iso3", "indicator",   # indicator = "Education"
    "survey",            # e.g. "Ghana PHC 2021", "Kenya DHS 2022"
    "survey_type",       # census | dhs | mics | household_survey | admin | abstract
    "data_owner",        # nso | ministry_of_education | other (named in notes)
    "topic",             # see TOPICS
    "level",             # see LEVELS
    "category",          # category within a distribution topic, else "Total"
    "population",        # the denominator as published
    "sex",               # male | female | total
    "age_group",         # the population's age band, or the row's band when breakdown = age
    "breakdown",         # canonical slug of the cut, "total" for the national row
    "breakdown_label",   # the group heading as printed, "Total" for the national row
    "characteristic",    # the row label as printed, "Total" for the national row
    "geography",         # "Total country" or a sub-national unit
    "locality",          # all | urban | rural | other
    "period",            # YYYY
    "reference_period",  # as published: "2022", "2022/23", "2019-20"
    "frequency",         # annual | ad_hoc
    "measure",           # count | rate | share | ratio | index | median | mean
    "value",
    "unit",              # persons | percent | ratio | index | years
    "base_n",            # the table's weighted "Number of ..." for this row
    "flag",              # caution printed for parenthesised figures, else blank
    "table_ref",         # e.g. "Table 2.12", "LN.2.3"
    "series_code",
    "source_type", "source_url", "source_file", "extracted_at",
]

KEY_COLS = ["survey", "topic", "level", "category", "population", "sex", "age_group",
            "breakdown", "characteristic", "geography", "locality", "measure", "period"]

TOPICS = {
    # census / survey distributions (counts or shares of a population)
    "attainment",                 # highest level attained / completed / diploma held
    "school_attendance",          # never / ever / currently attended
    "current_attendance",         # currently attending, by level
    "literacy_status",            # literate / illiterate
    # inclusion and access
    "enrolment",                  # pupils enrolled (count), admin school census
    "age_specific_enrolment_rate",  # share of an age band in school, any level (census)
    "net_attendance_ratio", "gross_attendance_ratio", "adjusted_net_attendance_rate",
    "gross_enrolment_ratio", "net_enrolment_ratio", "adjusted_net_enrolment_rate",
    "out_of_school_rate",
    "early_learning_participation",   # SDG 4.2.2 / ECE attendance
    "gender_parity_index",
    # progression
    "completion_rate", "gross_intake_ratio_last_grade", "transition_rate",
    "gross_intake_ratio_first_grade",   # new entrants to grade 1 / population of entry age (TBA)
    "net_intake_rate_first_grade",      # new entrants of entry age / population of entry age (TNA)
    "new_entrants_first_grade",         # count of new entrants to grade 1
    "school_readiness",                 # MICS: grade-1 pupils who attended ECE the year before
    "dropout_rate", "repetition_rate", "promotion_rate", "survival_rate",
    # learning
    "literacy_rate", "foundational_reading", "foundational_numeracy",
    "median_years_schooling", "mean_years_schooling", "school_life_expectancy",
    "no_education_share", "illiteracy_rate",   # illiteracy only where printed as such
    # system
    "pupil_teacher_ratio", "pupil_trained_teacher_ratio",
    "pupils_per_class",          # pupils / pedagogical groups (classes, "groupes pédagogiques")
    "pupils_per_classroom",      # pupils / physical classrooms ("salles de classe")
    "exam_pass_rate",            # category = the exam as printed (CEP, BEPC, BAC, PSLE, WASSCE...)
    # post-school relevance
    "tvet_participation", "neet_rate", "formal_nonformal_participation", "ict_skills",
}

LEVELS = {"all", "pre_primary", "primary", "lower_secondary", "secondary",
          "upper_secondary", "post_secondary", "tertiary", "basic", "tvet", "other"}
SURVEY_TYPES = {"census", "dhs", "mics", "mis", "ais", "household_survey", "admin", "abstract"}
DATA_OWNERS = {"nso", "ministry_of_education", "other"}
MEASURES = {"count", "rate", "share", "ratio", "index", "median", "mean"}
UNITS = {"persons", "percent", "ratio", "index", "years"}
SEXES = {"male", "female", "total"}
LOCALITIES = {"all", "rural", "urban", "other"}
FREQUENCIES = {"annual", "ad_hoc"}

_YEAR_RE = re.compile(r"^\d{4}$")


def backfill(df: pd.DataFrame, d: dict | None = None) -> pd.DataFrame:
    """Fill the 2026-12-10 columns for parsers written to the old census schema.

    A legacy parser emits `characteristic` as the CATEGORY ("JHS", "Literate")
    and no `category` column: that value moves to `category`, and the breakdown
    is read off the cross-tab itself (a sub-national row is a region cut, an
    age-banded row an age cut). Survey/abstract metadata comes from the
    descriptor (`survey`, `survey_type`, `data_owner`, `population`). Columns a
    parser already fills are never overwritten.
    """
    d = d or {}
    out = df.copy()

    def _absent(col):
        # core.run adds every schema column as NA before validating, so an
        # all-empty column is as absent as a missing one.
        return col not in out.columns or out[col].isna().all() or \
            (out[col].astype(str).str.strip() == "").all()

    if _absent("category"):
        out["category"] = out["characteristic"] if "characteristic" in out else "Total"
        geo = (out["geography"] if "geography" in out
               else pd.Series("Total country", index=out.index)).astype(str)
        age = (out["age_group"] if "age_group" in out
               else pd.Series("Total", index=out.index)).astype(str)
        sub = geo.ne("Total country")
        aged = ~sub & age.ne("Total")
        out["breakdown"] = "total"
        out.loc[sub, "breakdown"] = "region"
        out.loc[aged, "breakdown"] = "age"
        out["breakdown_label"] = "Total"
        out.loc[sub, "breakdown_label"] = "Region"
        out.loc[aged, "breakdown_label"] = "Age"
        out["characteristic"] = "Total"
        out.loc[sub, "characteristic"] = geo[sub]
        out.loc[aged, "characteristic"] = age[aged]
    country = str(d.get("country", "")).replace("_", " ")
    defaults = {
        "survey": d.get("survey") or f"{country} {d.get('publication_code', '')}".strip(),
        "survey_type": d.get("survey_type", "census"),
        "data_owner": d.get("data_owner", "nso"),
        "level": "all",
        "population": d.get("population", "Population as published"),
        "base_n": "", "flag": "", "table_ref": "",
    }
    for col, val in defaults.items():
        if _absent(col):
            out[col] = val
    per = out["period"].astype(str)
    if _absent("reference_period"):
        out["reference_period"] = per
    else:
        rp = out["reference_period"]
        out["reference_period"] = rp.where(rp.notna() & (rp.astype(str) != ""), per)
    if _absent("breakdown"):
        out["breakdown"] = "total"
    for col in ("breakdown_label", "characteristic"):
        if _absent(col):
            out[col] = "Total"
    if _absent("frequency"):
        out["frequency"] = "ad_hoc"
    return out


# One spelling per region, so one region is one geography across rounds.
# The NSO's own reports spell the same wilaya several ways (RGPH 2013 alone
# prints "Guidimakha" and "Guidimagha", "Hodh Charghi" and "Hodh El Charghi").
# Canonical = the latest NSO spelling (ANSADE/DHS 2019). Only the label is
# changed; the region is the same one the report names (Nouakchott Nord/
# Ouest/Sud, split in 2014, stay apart from the old single Nouakchott).
# Same practice as indicators/poverty/parsers/mauritania_poverty.py label_map.
GEO_ALIASES = {
    "Mauritania": {
        "Hodh Echargui": ["Hodh Charghi", "Hodh El Charghi", "Hodh Chargui", "Hodh El Chargui",
                          "Hodh Ech Chargui", "Hodh Charghy"],
        "Hodh Gharbi": ["Hodh El Gharbi", "Hodh Gharby"],
        "Dakhlet Nouadhibou": ["D. Nouadhibou", "Dakhlett Nouadhibou", "Nouadhibou",
                               "Dakhlet Nouâdhibou"],
        "Guidimagha": ["Guidimakha", "Guidimaka"],
        "Tiris Zemmour": ["Tiris Zemour", "Tiris-Zemmour", "Tirs Zemmour", "Tiris Zemmour"],
        "Tiris Zemmour et Inchiri": ["Tiris Zemour et Inchiri"],
        "Inchiri": ["lnchiri"],
    },
}


def _norm_label(s: str) -> str:
    return re.sub(r"\s+", " ", str(s)).strip().casefold()


def canonical_geography(df: pd.DataFrame) -> pd.DataFrame:
    """Respell region labels in `geography` and `characteristic` per GEO_ALIASES."""
    if df.empty or "country" not in df.columns:
        return df
    for country, groups in GEO_ALIASES.items():
        rows = df["country"] == country
        if not rows.any():
            continue
        lut = {_norm_label(v): canon for canon, vs in groups.items() for v in [canon, *vs]}
        for col in ("geography", "characteristic"):
            if col in df.columns:
                cur = df.loc[rows, col]
                df.loc[rows, col] = cur.map(lambda x: lut.get(_norm_label(x), x))
    return df


def validate_education(df: pd.DataFrame, d: dict | None = None) -> pd.DataFrame:
    df = canonical_geography(backfill(df, d))
    missing = [c for c in EDUCATION_COLUMNS if c not in df.columns]
    if missing:
        raise ValidationError(f"missing columns: {missing}")
    if df.empty:
        raise ValidationError("no rows produced")

    s = df["period"].astype(str)
    bad = sorted(s[~s.str.match(_YEAR_RE)].unique())[:5]
    if bad:
        raise ValidationError(f"malformed period(s): {bad}")

    for col, allowed in (("topic", TOPICS), ("level", LEVELS), ("survey_type", SURVEY_TYPES),
                         ("data_owner", DATA_OWNERS), ("measure", MEASURES), ("unit", UNITS),
                         ("sex", SEXES), ("locality", LOCALITIES), ("frequency", FREQUENCIES)):
        extra = set(df[col].dropna().unique()) - allowed
        if extra:
            raise ValidationError(f"unknown {col} value(s): {extra}")
    for col in ("survey", "topic", "category", "population", "breakdown", "characteristic",
                "geography", "age_group"):
        if df[col].isna().any() or (df[col].astype(str).str.strip() == "").any():
            raise ValidationError(f"empty {col} value(s)")

    vals = pd.to_numeric(df["value"], errors="coerce")
    if vals.isna().any():
        raise ValidationError(f"{int(vals.isna().sum())} non-numeric value(s)")
    m = df["measure"].astype(str)
    counts = vals[m == "count"]
    if len(counts):
        if (counts < 0).any():
            raise ValidationError("negative count(s)")
        if not counts.lt(5e9).all():
            raise ValidationError(f"count out of range: max={float(counts.max()):.3g}")
        if (df.loc[m == "count", "unit"] != "persons").any():
            raise ValidationError("count rows must carry unit 'persons'")
    # Gross ratios legitimately exceed 100 (over-age pupils); 300 is the ceiling
    # the school_enrolment schema used for GER.
    pct = vals[m.isin(["rate", "share"])]
    if len(pct) and not pct.between(0, 300).all():
        raise ValidationError("rate/share out of plausible percent range (0-300)")
    ratio = vals[m.isin(["ratio", "index"])]
    if len(ratio) and not ratio.between(0, 1000).all():
        raise ValidationError("ratio/index value(s) implausible")
    yrs = vals[m.isin(["median", "mean"])]
    if len(yrs) and not yrs.between(0, 25).all():
        raise ValidationError("median/mean years out of range (0-25)")

    dup = df.duplicated(KEY_COLS, keep=False)
    if dup.any():
        ex = df.loc[dup, KEY_COLS].head(3).to_dict("records")
        raise ValidationError(f"{int(dup.sum())} duplicate key rows, e.g. {ex}")

    return df[EDUCATION_COLUMNS].copy()
