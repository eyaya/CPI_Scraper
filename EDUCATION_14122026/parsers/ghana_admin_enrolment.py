"""Ghana GSS StatsBank administrative enrolment statistics -> education rows.

Folded in from the former `school_enrolment` indicator (2026-12-10): the same
StatsBank table (Education(Admin)/enrollment.px) and the same reader
(indicators/school_enrolment/parsers/ghana_pxweb_enrolment.py), mapped onto the
education schema. GSS publishes these as official statistics; they originate in
the Ministry of Education's EMIS, which the descriptor notes.

Mapping:
  metric  gross_enrolment_rate        -> topic gross_enrolment_ratio   (percent, rate)
          net_enrolment_rate          -> topic net_enrolment_ratio     (percent, rate)
          gender_parity_index         -> topic gender_parity_index     (index)
          pupil_trained_teacher_ratio -> topic pupil_trained_teacher_ratio (ratio)
  school_level Kindergarten / Preschool -> level pre_primary; Primary -> primary;
          JHS -> lower_secondary; SHS -> upper_secondary.
GSS publishes BOTH "Kindergarten" (ISCED 02) and "Preschool" (nursery + KG) with
different values, so the printed level name is kept in `population`, which is
in the merge key: the two never collapse.
period = first year of the academic year ("2001/02" -> 2001); reference_period
keeps "2001/02". Regions are a `region` breakdown.
"""
from __future__ import annotations

import pandas as pd

from indicators.school_enrolment.parsers.ghana_pxweb_enrolment import parse as _parse_enrolment

_TOPIC = {
    "gross_enrolment_rate": ("gross_enrolment_ratio", "rate", "percent"),
    "net_enrolment_rate": ("net_enrolment_ratio", "rate", "percent"),
    "gender_parity_index": ("gender_parity_index", "index", "index"),
    "pupil_trained_teacher_ratio": ("pupil_trained_teacher_ratio", "ratio", "ratio"),
}
_LEVEL = {"kindergarten": "pre_primary", "preschool": "pre_primary", "primary": "primary",
          "jhs": "lower_secondary", "shs": "upper_secondary"}
_POP = {
    "gross_enrolment_ratio": "Official school-age population, {lvl}",
    "net_enrolment_ratio": "Official school-age population, {lvl}",
    "gender_parity_index": "Gender parity index, {lvl}",
    "pupil_trained_teacher_ratio": "Pupils per trained teacher, {lvl}",
}


def parse(local_path: str) -> pd.DataFrame:
    src = _parse_enrolment(local_path)
    rows = []
    for r in src.to_dict("records"):
        topic, measure, unit = _TOPIC[r["metric"]]
        lvl = str(r["school_level"]).strip()
        level = _LEVEL.get(lvl.lower())
        if level is None:
            raise ValueError(f"unknown Ghana school level {lvl!r}")
        geo = r["geography"]
        national = geo == "Total country"
        ay = str(r["period"])
        rows.append({
            "survey": "Ghana Education Admin Statistics (GSS StatsBank)",
            "survey_type": "admin", "data_owner": "nso",
            "topic": topic, "level": level, "category": "Total",
            "population": _POP[topic].format(lvl=lvl),
            "sex": r["sex"], "age_group": "Total",
            "breakdown": "total" if national else "region",
            "breakdown_label": "Total" if national else "Region",
            "characteristic": "Total" if national else geo,
            "geography": geo, "locality": "all",
            "period": ay[:4], "reference_period": ay, "frequency": "annual",
            "measure": measure, "value": r["value"], "unit": unit,
            "base_n": "", "flag": "", "table_ref": "Education(Admin)/enrollment.px",
            "series_code": r.get("series_code", ""),
        })
    return pd.DataFrame.from_records(rows)


PARSERS = {"ghana_admin_enrolment": parse}
