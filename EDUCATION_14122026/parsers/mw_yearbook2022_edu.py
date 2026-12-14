"""Malawi National Statistical Office, 2022 Malawi Statistical Yearbook,
chapter 4 Education -> education rows. The NSO publishes the yearbook; the
education figures come from the Ministry of Education EMIS (source line).
data_owner nso, survey_type admin. Years as printed (2018-2021).

Read (national):
  4.2 Trends in Primary Education Indicators: enrolment (total), GER and NER
      (national average / boys / girls), PTR and pupil-qualified teacher
      ratio, survival to standard 5 and 8, completion rate (average / boys /
      girls), enrolment GPI;
  4.3 Trends in some Secondary Education Indicators: enrolment (total), GER
      and NER (national / boys / girls), GPI.
  4.2 / 4.3 pupil permanent classroom ratio (PpCR), primary 2018-2021 and
      secondary national 2018, 2020, 2021 -> pupils_per_classroom (population
      says "permanent classroom"; the plain pupil-classroom ratio row prints
      only "…");
  4.1 "at a glance", ONLY: new entrants into standard 1 (total / boys /
      girls) -> new_entrants_first_grade, and the gross / net intake rates
      by sex -> gross_intake_ratio_first_grade / net_intake_rate_first_grade.
      4.1 labels years 2018/19, 2019/20, 2020/21 while 4.2 labels the same
      values 2019, 2020, 2021 (e.g. primary GER 128 / 131 / 126, PpCR 119.5 /
      115.0 / 102.3 vs 120 / 115 / 102), so 4.1 rows take 4.2's year as
      period and keep "2018/19" etc. as reference_period.
"…" cells are skipped. Every average / boys / girls triple must have the
average within the boys-girls range (+-1 for whole-number rounding), or the
year is withheld; new entrants must have boys + girls = total.
NOT READ: the rest of 4.1 "at a glance" (prints identical boys and girls
primary enrolment for 2018/19), 4.4
repetition / drop-out by district (its "Malawi" repetition for 2018/19,
23.0, contradicts 4.1's 24.1), 4.5 universities (one year, by institution),
secondary pupil-qualified teacher and classroom ratios (2019 missing, mixed
public / private bases).
"""
from __future__ import annotations

import re

import pdfplumber
import pandas as pd

SURVEY = "Malawi Education Statistics (NSO Statistical Yearbook)"
_NUM = r"(?:\d[\d ,]*\d|\d|…|\.\.)"


def _rec(topic, level, pop, sex, year, measure, value, unit):
    return {
        "survey": SURVEY, "survey_type": "admin", "data_owner": "nso",
        "topic": topic, "level": level, "category": "Total", "population": pop, "sex": sex,
        "age_group": "Total", "breakdown": "total", "breakdown_label": "Total",
        "characteristic": "Total", "geography": "Total country", "locality": "all",
        "period": year, "reference_period": year, "frequency": "annual", "measure": measure,
        "value": value, "unit": unit, "base_n": "", "flag": "",
        "table_ref": "2022 Statistical Yearbook, " + ("Table 4.2" if level == "primary" else "Table 4.3"),
        "series_code": "",
    }


def _vals(line, label, n=4, counts=False):
    """n values after `label`. Rates are space-separated; enrolment COUNTS are
    space-grouped (5 187 634), so a count is a 1-2 digit lead group + two
    3-digit groups (millions) or a 3-digit lead group + one 3-digit group
    (hundreds of thousands); "3,87,553" style commas are dropped first."""
    rest = line[len(label):].strip().replace(",", "")
    toks = rest.split()
    out = []
    if not counts:
        for t in toks:
            t = t.rstrip("…")
            if t in ("", "..") or not re.fullmatch(r"\d+(?:\.\d+)?", t):
                out.append(None)
                continue
            out.append(float(t) if "." in t else int(t))
        return out if len(out) == n else None
    i = 0
    while i < len(toks):
        t = toks[i]
        if t in ("…", ".."):
            out.append(None); i += 1; continue
        if len(t) >= 6:
            out.append(int(t)); i += 1; continue
        k = 3 if len(t) <= 2 else 2
        grp = toks[i:i + k]
        if len(grp) != k or not all(re.fullmatch(r"\d{3}", g) for g in grp[1:]):
            return None
        out.append(int("".join(grp)))
        i += k
    return out if len(out) == n else None


def _section(lines, head):
    i = next(k for k, l in enumerate(lines) if l.startswith(head))
    return lines[i + 1:i + 5]


def parse(local_path: str) -> pd.DataFrame:
    with pdfplumber.open(local_path) as pdf:
        pages = {n: re.sub(r"[ \t]+", " ", pdf.pages[n].extract_text() or "") for n in range(25, 40)}
    p42 = next(t for t in pages.values() if "4.2 Trends in Primary Education Indicators" in t)
    p43 = next(t for t in pages.values() if "4.3 Trends in some Secondary Education Indicators" in t)
    out, withheld = [], []
    for text, level in ((p42, "primary"), (p43, "secondary")):
        lines = [l.strip() for l in text.splitlines()]
        years = re.search(r"^Indicator ((?:20\d\d ?){4})$", text, re.M).group(1).split()

        def triple(head, labels, topic, pop, measure="rate", unit="percent"):
            sec = _section(lines, head)
            got = {}
            for lab, sex in labels:
                l = next((x for x in sec if x.startswith(lab + " ")), None)
                v = _vals(l, lab) if l else None
                if v is None:
                    raise ValueError(f"{head} / {lab}: not parsed")
                got[sex] = v
            for k, y in enumerate(years):
                t, m, f = got["total"][k], got["male"][k], got["female"][k]
                if None in (t, m, f):
                    continue
                if not (min(m, f) - 1 <= t <= max(m, f) + 1):
                    withheld.append((head, y))
                    continue
                for sex in ("total", "male", "female"):
                    out.append(_rec(topic, level, pop, sex, y, measure, got[sex][k], unit))

        if level == "primary":
            nat = ("National average", "total")
            triple("Gross primary enrolment rate (GER)", [nat, ("Boys", "male"), ("Girls", "female")],
                   "gross_enrolment_ratio", "Official primary school-age population (6-13)")
            triple("Net primary enrolment rate (NER)", [nat, ("Boys", "male"), ("Girls", "female")],
                   "net_enrolment_ratio", "Official primary school-age population (6-13)")
            triple("Survival Rates for Standard Five", [("Average", "total"), ("Boys", "male"), ("Girls", "female")],
                   "survival_rate", "Pupils entering standard 1 (survival to standard 5)")
            triple("Survival Rates for Standard Eight", [("Average", "total"), ("Boys", "male"), ("Girls", "female")],
                   "survival_rate", "Pupils entering standard 1 (survival to standard 8)")
            triple("Primary School Completion Rates", [("Average", "total"), ("Boys", "male"), ("Girls", "female")],
                   "completion_rate", "Primary school completion")
            for lab, topic, pop in (("Pupil Teacher Ratio (PTR)", "pupil_teacher_ratio", "Pupils per teacher, primary schools"),
                                    ("Pupil Qualified Teacher Ratio (PqTR)", "pupil_trained_teacher_ratio",
                                     "Pupils per qualified teacher, primary schools")):
                l = next(x for x in lines if x.startswith(lab + " "))
                for y, v in zip(years, _vals(l, lab)):
                    if v is not None:
                        out.append(_rec(topic, level, pop, "total", y, "ratio", v, "ratio"))
            enr_head, gpi_head = "Primary School enrolment by proprietorship", "Primary school Gender Parity Index"
            pop_e = "Pupils enrolled in primary schools"
        else:
            nat = ("National average", "total")
            triple("Gross secondary enrolment rate (GER)", [nat, ("Boys", "male"), ("Girls", "female")],
                   "gross_enrolment_ratio", "Official secondary school-age population (14-17)")
            triple("Net secondary enrolment rate (NER)", [nat, ("Boys", "male"), ("Girls", "female")],
                   "net_enrolment_ratio", "Official secondary school-age population (14-17)")
            enr_head, gpi_head = "Secondary School enrolment by proprietorship", "Secondary school Gender Parity Index"
            pop_e = "Students enrolled in secondary schools"
        l = next(x for x in _section(lines, enr_head) if x.startswith("Total "))
        for y, v in zip(years, _vals(l, "Total", counts=True)):
            if v is not None:
                out.append(_rec("enrolment", level, pop_e, "total", y, "count", v, "persons"))
        g = next(x for x in lines[lines.index(next(x for x in lines if x.startswith(gpi_head))):] if x.startswith("GPI "))
        for y, v in zip(years, _vals(g, "GPI")):
            if v is not None:
                out.append(_rec("gender_parity_index", level, f"Gender parity index of {level} enrolment", "total",
                                y, "index", v, "index"))
        # pupil permanent classroom ratio
        lab = "Pupil permanent Classroom Ratio (PpCR)" if level == "primary" else "National PpCR"
        l = next(x for x in lines if x.startswith(lab + " "))
        vals = _vals(l.replace("…", " … "), lab)
        if vals is None:
            raise ValueError(f"{lab}: not parsed")
        for y, v in zip(years, vals):
            if v is not None:
                r = _rec("pupils_per_classroom", level, f"Pupils per permanent classroom, {level} schools", "total",
                         y, "ratio", v, "ratio")
                out.append(r)
    # 4.1 at a glance: new entrants and intake rates (period = 4.2's year)
    p41 = next(t for t in pages.values() if "4.1 Education Statistics at a glance" in t)
    gl = [l.strip() for l in p41.splitlines()]
    gyears = {"2018/19": "2019", "2019/20": "2020", "2020/21": "2021"}

    def lead(line, label, counts):
        toks = line[len(label):].split()
        nums = []
        for t in toks:
            if re.fullmatch(r"\d+(?:\.\d+)?", t):
                nums.append(t)
            else:
                break
        return _vals(label + " " + " ".join(nums), label, n=3, counts=counts)

    def block(head, counts):
        i = next(k for k, x in enumerate(gl) if x.startswith(head + " "))
        if not (gl[i + 1].startswith("Boys ") and gl[i + 2].startswith("Girls ")):
            raise ValueError(f"4.1 {head}: Boys / Girls lines not found")
        got = {"total": lead(gl[i], head, counts), "male": lead(gl[i + 1], "Boys", counts),
               "female": lead(gl[i + 2], "Girls", counts)}
        if None in got.values():
            raise ValueError(f"4.1 {head}: values not parsed {got}")
        return got

    ne = block("New Entrants into Primary (standard 1)", True)
    for k, ref in enumerate(gyears):
        if ne["male"][k] + ne["female"][k] != ne["total"][k]:
            raise ValueError(f"4.1 new entrants {ref}: boys + girls != total")
        for sex in ("total", "male", "female"):
            r = _rec("new_entrants_first_grade", "primary", "New entrants into primary (standard 1)", sex,
                     gyears[ref], "count", ne[sex][k], "persons")
            r.update(reference_period=ref, table_ref="2022 Statistical Yearbook, Table 4.1")
            out.append(r)
    for head, topic in (("Gross Intake rate Primary", "gross_intake_ratio_first_grade"),
                        ("Net Intake rate Primary", "net_intake_rate_first_grade")):
        g = block(head, False)
        for k, ref in enumerate(gyears):
            t, m, f = g["total"][k], g["male"][k], g["female"][k]
            if not (min(m, f) - 1 <= t <= max(m, f) + 1):
                withheld.append((head, ref))
                continue
            for sex in ("total", "male", "female"):
                r = _rec(topic, "primary", "Population of official primary entry age (6)", sex, gyears[ref], "rate",
                         g[sex][k], "percent")
                r.update(reference_period=ref, table_ref="2022 Statistical Yearbook, Table 4.1")
                out.append(r)
    df = pd.DataFrame(out)
    df.attrs["withheld"] = withheld
    return df


PARSERS = {"mw_yearbook2022_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Malawi/malawi_statistical_yearbook_2022.pdf"
CHECKS = {
    ("gross_enrolment_ratio", "primary", "Official primary school-age population (6-13)", "total", "Total", "2021"): 126,
    ("net_enrolment_ratio", "primary", "Official primary school-age population (6-13)", "female", "Total", "2018"): 92,
    ("enrolment", "primary", "Pupils enrolled in primary schools", "total", "Total", "2020"): 5419637,
    ("gross_enrolment_ratio", "secondary", "Official secondary school-age population (14-17)", "total", "Total", "2021"): 22.1,
    ("pupil_teacher_ratio", "primary", "Pupils per teacher, primary schools", "total", "Total", "2021"): 59,
    ("new_entrants_first_grade", "primary", "New entrants into primary (standard 1)", "total", "Total", "2019"): 693313,
    ("gross_intake_ratio_first_grade", "primary", "Population of official primary entry age (6)", "female", "Total", "2019"): 119,
    ("net_intake_rate_first_grade", "primary", "Population of official primary entry age (6)", "total", "Total", "2021"): 76,
    ("pupils_per_classroom", "primary", "Pupils per permanent classroom, primary schools", "total", "Total", "2018"): 121,
}
