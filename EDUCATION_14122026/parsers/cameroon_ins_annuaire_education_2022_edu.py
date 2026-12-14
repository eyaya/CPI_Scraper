"""Cameroon INS, "Annuaire statistique du secteur de l'éducation et de la
formation au Cameroun 2021/2022" (INS, VF 13.11.2023) -> education rows.

INS (the NSO) produced this sector yearbook; its figures come from the
sector's information system (SIGE, the education ministries' school census).
NSO-published: data_owner nso, survey_type admin, survey "Cameroon Education
Statistics (INS sector yearbook)". period = first year of the school year.

Read: section IV.4 "Évolution des indicateurs clés de suivi-évaluation de la
SSEF", school years 2016-2017 to 2021-2022 (six columns), national:
  IV.3.1 préscolaire   TBS 4-5 ans; gender parity index of that TBS
  IV.3.2 primaire      taux d'accès CM2 (the report's completion proxy = gross
                       intake ratio to the last grade); TBS 6-11 ans; parity
                       index of the TBS; proportion de redoublants; ratio
                       élèves/maîtres
  IV.3.4 secondaire 1er cycle  completion (taux d'accès en 3ème / form 5);
                       transition rate primary -> secondary; TBS 12-15 ans; its
                       parity index; proportion de redoublants
  IV.3.5 secondaire 2nd cycle  taux d'accès en Terminale / upper six; transition
                       1st -> 2nd cycle; gender parity index 16-18
  IV.3.6 ESTP (technical / vocational secondary)  proportion de redoublants
A row is read only when it prints exactly six cells; "..." cells are skipped.
A label wrapped over two lines with its figures on a line of their own is
matched on the line above the figures.
  plus (2026-12-12): taux d'accès SIL (gross intake ratio to the first
  primary grade), taux net d'accès SIL corrigé (net intake rate, 2021-22 only),
  taux brut d'accès 6ème / form 1 (gross intake ratio to the first secondary
  grade), Baccalauréat pass rates in the scientific series, all candidates and
  girls (category = the exam as printed). The girls' row is printed as its
  label, a line "... ..." and "scientifiques" + four cells -- rejoined.
NOT READ: indicators outside the schema (ZEP rates, canteens, infrastructure, exam pass rates, refugees, budgets).
"""
from __future__ import annotations

import re

import pdfplumber
import pandas as pd

SURVEY = "Cameroon Education Statistics (INS sector yearbook)"
_YEARS = ("2016-2017", "2017-2018", "2018-2019", "2019-2020", "2020-2021", "2021-2022")
_CELL = r"(?:\.\.\.|\d+(?: \d{3})*(?:,\d+)?%?)"

# section -> [(label prefix, topic, level, population, measure, unit)]
_ROWS = {
    "IV.3.1": [
        ("Taux Brut de scolarisation (4-5 ans)", "gross_enrolment_ratio", "pre_primary",
         "Children aged 4-5 years", "rate", "percent"),
        ("Indice de parité genre TBS 4-5 ans", "gender_parity_index", "pre_primary",
         "Ratio of girls' to boys' gross enrolment ratio, pre-school (4-5 years)", "index", "index")],
    "IV.3.2": [
        ("Taux d'accès CM2", "gross_intake_ratio_last_grade", "primary",
         "Children of the official age for CM2, the last primary grade (11 years)", "rate", "percent"),
        ("Taux d'accès SIL", "gross_intake_ratio_first_grade", "primary",
         "Children of the official entry age for SIL, the first primary grade (6 years)", "rate", "percent"),
        ("Taux net d'accès SIL corrigé", "net_intake_rate_first_grade", "primary",
         "Children of the official entry age for SIL, the first primary grade (corrected)", "rate", "percent"),
        ("Taux Brut de scolarisation (6-11 ans)", "gross_enrolment_ratio", "primary",
         "Children aged 6-11 years", "rate", "percent"),
        ("Indice de parité du TBS primaire", "gender_parity_index", "primary",
         "Ratio of girls' to boys' gross enrolment ratio, primary", "index", "index"),
        ("Proportion de redoublants", "repetition_rate", "primary",
         "Primary pupils: proportion repeating their grade", "rate", "percent"),
        ("Ratio élèves/maitres", "pupil_teacher_ratio", "primary", "Pupils per teacher, primary",
         "ratio", "ratio")],
    "IV.3.4": [
        ("Taux d'achèvement du 1er Cycle", "gross_intake_ratio_last_grade", "lower_secondary",
         "Children of the official age for the last grade of 1st-cycle secondary (3ème / form 5)",
         "rate", "percent"),
        ("Taux de transition du primaire au Secondaire", "transition_rate", "lower_secondary",
         "Pupils in the last grade of primary the previous year", "rate", "percent"),
        ("Taux Brut d'accès 6ème/From1/1ere Année", "gross_intake_ratio_first_grade", "lower_secondary",
         "Children of the official entry age for the first grade of secondary (6ème / form 1, 12 years)",
         "rate", "percent"),
        ("Taux Brut de Scolarisation (TBS) 12-15 ans", "gross_enrolment_ratio", "lower_secondary",
         "Children aged 12-15 years", "rate", "percent"),
        ("Indice de parité genre TBS 12-15 ans", "gender_parity_index", "lower_secondary",
         "Ratio of girls' to boys' gross enrolment ratio, 1st-cycle secondary (12-15 years)",
         "index", "index"),
        ("Proportion de redoublants", "repetition_rate", "lower_secondary",
         "1st-cycle secondary pupils: proportion repeating their grade", "rate", "percent")],
    "IV.3.5": [
        ("Taux d'accès en Terminale", "gross_intake_ratio_last_grade", "upper_secondary",
         "Children of the official age for Terminale / upper six, the last secondary grade",
         "rate", "percent"),
        ("Taux de transition du 1er au 2nd cycle", "transition_rate", "upper_secondary",
         "Pupils in the last grade of 1st-cycle secondary the previous year", "rate", "percent"),
        ("Indice de parité genre au 2nd cycle ESG (16-18 ans)", "gender_parity_index",
         "upper_secondary", "Gender parity index, 2nd-cycle general secondary (16-18 years)",
         "index", "index"),
        ("Taux de réussite au Baccalauréat dans les séries scientifiques", "exam_pass_rate",
         "upper_secondary", "Candidates sitting the Baccalauréat (scientific series)", "rate", "percent",
         "Baccalauréat, séries scientifiques", "total"),
        ("Taux de réussite des filles au Baccalauréat dans les séries scientifiques", "exam_pass_rate",
         "upper_secondary", "Candidates sitting the Baccalauréat (scientific series)", "rate", "percent",
         "Baccalauréat, séries scientifiques", "female")],
    "IV.3.6": [
        ("Proportion de redoublants", "repetition_rate", "tvet",
         "Technical and vocational secondary (ESTP) pupils: proportion repeating their grade",
         "rate", "percent")],
}


def _num(c):
    return float(c.replace(" ", "").replace("%", "").replace(",", "."))


def _rec(spec, ay, value, section):
    _, topic, level, pop, measure, unit, *extra = spec
    category = extra[0] if extra else "Total"
    sex = extra[1] if len(extra) > 1 else "total"
    return {
        "survey": SURVEY, "survey_type": "admin", "data_owner": "nso",
        "topic": topic, "level": level, "category": category, "population": pop, "sex": sex,
        "age_group": "Total", "breakdown": "total", "breakdown_label": "Total",
        "characteristic": "Total", "geography": "Total country", "locality": "all",
        "period": ay[:4], "reference_period": ay, "frequency": "annual", "measure": measure,
        "value": value, "unit": unit, "base_n": "", "flag": "", "table_ref": f"Section {section}",
        "series_code": "",
    }


def parse(local_path: str) -> pd.DataFrame:
    with pdfplumber.open(local_path) as pdf:
        lines = []
        for i in range(36, 44):
            lines += [l.strip() for l in (pdf.pages[i].extract_text() or "").splitlines()]
    # a label wrapped around a split row of cells ("... ..." on one line, the
    # label's last word and the other four cells on the next) is rejoined
    joined, k = [], 0
    while k < len(lines):
        if (k + 2 < len(lines) and re.fullmatch(r"(?:\.\.\. ?)+", lines[k + 1])
                and re.match(r"^[a-zé]+ ", lines[k + 2])):
            word, rest = lines[k + 2].split(" ", 1)
            joined.append(f"{lines[k]} {word} {lines[k + 1]} {rest}")
            k += 3
            continue
        joined.append(lines[k])
        k += 1
    lines = joined
    rows, section, seen = [], None, set()
    rx = re.compile(rf"^(.*?)\s*((?:{_CELL} ){{5}}{_CELL})$")
    for k, l in enumerate(lines):
        m = re.match(r"^(IV\.3\.\d+)\.", l)
        if m:
            section = m.group(1)
            continue
        if section not in _ROWS:
            continue
        mm = rx.match(l)
        if not mm:
            continue
        label = mm.group(1) or (lines[k - 1] if k else "")
        cells = re.findall(_CELL, mm.group(2))
        if len(cells) != 6:
            continue
        for spec in _ROWS[section]:
            if label.startswith(spec[0]):
                key = (section, spec[0])
                if key in seen:
                    raise ValueError(f"{key} read twice")
                seen.add(key)
                for ay, c in zip(_YEARS, cells):
                    if c != "...":
                        rows.append(_rec(spec, ay, _num(c), section))
    want = {(s, sp[0]) for s, specs in _ROWS.items() for sp in specs}
    if want - seen:
        raise ValueError(f"rows not found: {sorted(want - seen)}")
    return pd.DataFrame(rows)


PARSERS = {"cameroon_ins_annuaire_education_2022_edu": parse}
SOURCE_FILE = "indicators/education/source_data/Cameroon/cameroon_ins_annuaire_education_formation_2022.pdf"
CHECKS = {
    ("gross_intake_ratio_first_grade", "primary",
     "Children of the official entry age for SIL, the first primary grade (6 years)", "total", "Total", "2016"): 133.0,
    ("exam_pass_rate", "upper_secondary", "Candidates sitting the Baccalauréat (scientific series)",
     "female", "Baccalauréat, séries scientifiques", "2021"): 64.1,
    ("gross_enrolment_ratio", "primary", "Children aged 6-11 years", "total", "Total", "2016"): 115.5,
    ("gross_enrolment_ratio", "lower_secondary", "Children aged 12-15 years", "total", "Total", "2021"): 52.08,
    ("pupil_teacher_ratio", "primary", "Pupils per teacher, primary", "total", "Total", "2019"): 59.0,
    ("repetition_rate", "tvet",
     "Technical and vocational secondary (ESTP) pupils: proportion repeating their grade",
     "total", "Total", "2016"): 15.48,
}
