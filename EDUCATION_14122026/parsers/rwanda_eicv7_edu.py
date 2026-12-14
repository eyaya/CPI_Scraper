"""Rwanda EICV7 Poverty Profile tables (NISR, workbook) -> education rows for
TWO rounds: EICV5 2016/17 and EICV7 2023/24 (period 2016 / 2023).

Same workbook the poverty indicator retains (indicators/poverty/source_data/
Rwanda/EICV7_Tables_Rwanda_Poverty_Profile.xlsx), read in place.
  Table 4.1  literacy rate ages 15-24, net attendance rate primary and
             secondary -- EICV5 and EICV7 columns; Rwanda, province,
             urban/rural, consumption quintile
  Table 6.4  EICV7 only, "Total" column (the non-poor / poor columns are a
             poverty-status cut, not read): gross primary / secondary rate,
             primary promotion rate, computer literacy ages 15-24, share of
             persons 6+ who ever attended school. Its "Net Enrollment Rate"
             lines equal Table 4.1's EICV7 net attendance rates and are
             asserted, not emitted twice.
See _rw_eicv for naming (household attendance measures) and quintile rules.
"""
from __future__ import annotations

import pandas as pd

from indicators.education.parsers import _eaf_edu as E
from indicators.education.parsers import _rw_eicv as W

_ROUNDS = (("Rwanda EICV5 2016/17", "2016", "2016/17"), ("Rwanda EICV7 2023/24", "2023", "2023/24"))
_KEYS = ("lit_1524", "nar_pri", "nar_sec")
_QUINT = ("Lower", "Mid-lower", "Mid", "Mid-upper", "Upper")


def _f(v):
    return float(str(v).strip())


def parse(local_path: str) -> pd.DataFrame:
    x = pd.ExcelFile(local_path)
    d = x.parse("Table 4.1.", header=None)
    hdr = [str(v).strip() for v in d.iloc[3].tolist()]
    if hdr[1:7] != ["EICV5", "EICV7"] * 3:
        raise ValueError(f"Table 4.1 header {hdr}")
    rows, head, nat = [], None, {}
    for r in range(4, len(d)):
        lab = str(d.iat[r, 0]).strip()
        if lab in ("Province", "Residence area", "Quintile"):
            head = lab
            continue
        if lab.startswith("Sources") or lab == "nan":
            continue
        vals = [_f(d.iat[r, c]) for c in range(1, 7)]
        for k, key in enumerate(_KEYS):
            for j, (sv, per, ref) in enumerate(_ROUNDS):
                v = vals[2 * k + j]
                if lab == "Rwanda":
                    nat[(key, per)] = v
                    rows.append(W.rec(sv, per, ref, key, v, "Table 4.1"))
                elif head == "Province":
                    rows.append(W.rec(sv, per, ref, key, v, "Table 4.1", "region", lab))
                elif head == "Residence area":
                    rows.append(W.rec(sv, per, ref, key, v, "Table 4.1", "residence", lab))
                elif head == "Quintile":
                    if lab not in _QUINT:
                        raise ValueError(f"quintile label {lab}")
                    rows.append(W.rec(sv, per, ref, key, v, "Table 4.1", "consumption_quintile", lab))

    d = x.parse("Table 6.4. ", header=None)
    if str(d.iat[1, 5]).strip() != "Total":
        raise ValueError("Table 6.4: Total column moved")
    got = {str(d.iat[r, 0]).strip().rstrip(","): _f(d.iat[r, 5]) for r in range(4, 12)}
    if got["Net Enrollment Rate (Primary)"] != nat[("nar_pri", "2023")] or \
            got["Net Enrollment Rate (Secondary)"] != nat[("nar_sec", "2023")] or \
            got["Literacy rate, ages 15-24"] != nat[("lit_1524", "2023")]:
        raise ValueError("Table 6.4 disagrees with Table 4.1")
    sv, per, ref = _ROUNDS[1]
    rows.append(W.rec(sv, per, ref, "gar_pri", got["Gross Enrollment Rate (Primary)"], "Table 6.4"))
    rows.append(W.rec(sv, per, ref, "gar_sec", got["Gross Enrollment Rate (Secondary)"], "Table 6.4"))
    for topic, pop, age, cat, v in (
            ("promotion_rate", "Pupils in primary school (household survey)", "Total", "Total",
             got["Promotion Rate (Primary)"]),
            ("ict_skills", "Persons aged 15-24 (computer literacy)", "15-24", "Total",
             got["Computer literacy, 15-24 years"]),
            ("school_attendance", "Persons aged 6 and above", "6+", "Ever attended school",
             got["Individuals (6+) who have ever attended school"])):
        lvl = "primary" if topic == "promotion_rate" else "all"
        rows.append(E.rec(sv, topic, lvl, pop, "total", per, ref,
                          "share" if topic == "school_attendance" else "rate", v, "percent", "Table 6.4",
                          survey_type="household_survey", age=age, category=cat, frequency="ad_hoc"))
    return pd.DataFrame(rows)


PARSERS = {"rwanda_eicv7_edu": parse}
SOURCE_FILE = "indicators/poverty/source_data/Rwanda/EICV7_Tables_Rwanda_Poverty_Profile.xlsx"
CHECKS = {
    ("net_attendance_ratio", "primary", W.POP["nar_pri"], "total", "Total", "2016"): 87.6,
    ("net_attendance_ratio", "secondary", W.POP["nar_sec"], "total", "Total", "2023"): 33.7,
    ("literacy_rate", "all", W.POP["lit_1524"], "total", "Total", "2023"): 87.7,
    ("gross_attendance_ratio", "primary", W.POP["gar_pri"], "total", "Total", "2023"): 139.7,
    ("promotion_rate", "primary", "Pupils in primary school (household survey)", "total", "Total", "2023"): 72.8,
}
