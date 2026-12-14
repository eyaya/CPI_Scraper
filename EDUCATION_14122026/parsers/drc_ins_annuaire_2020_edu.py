"""DR Congo INS, Annuaire statistique RDC 2020 (9th edition), education
chapter -> education rows. NSO's own file via its Wayback `id_` capture
(ins.cd no longer resolves).

Two rounds are read from this yearbook:

1. "DR Congo QUIBB 2016" (survey_type household_survey, NSO's own EQUIBB
   2016 survey, as tabulated in the yearbook): Tableau 110 (primary), 126
   (secondary), 171 (literacy and adult schooling) -- one indicator per line,
   "(pays)" = national, "(en milieu urbain / rural)" = residence cut, "pour les
   garçons / filles", "des femmes / hommes" = sex.
   WITHHELD as self-contradictory: Tableau 110's net and gross primary
   enrolment rates by residence -- the urban / rural TOTAL rows repeat the
   national boys / girls values and lie outside their own boys / girls urban
   figures (urban NER total 78.70 vs boys 88.30, girls 87.80); only the
   national rows (total, boys, girls -- mutually consistent) are kept.
   Tableau 126's gross secondary enrolment rate (national 46.40 below both
   urban 92.40 and rural 52.40) is withheld entirely. Every other indicator
   passes the check that the national value lies between urban and rural.
2. "DR Congo Education Statistics (INS Annuaire)" (admin, source line Ministry
   of Higher and University Education): higher-education students by sex,
   national, 2014/2015 (Tableau 131 -- its title says "établissements" but the
   rows are students M / F / Total, equal to Tableau 132's 473 894) and 2016
   (Tableau 133). Male + female = total checked.
3. Added 2026-12-12 (same admin round, period 2017): Tableaux 103 / 120 --
   new entrants and taux brut d'admission to the first grade of primary and
   of secondary, by province and sex (see _intake_2017).
NOT READ: the other 2017/2018 provincial admin tables (TBS, TA, ratios); intake-rate rows ("taux
d'admission"); the 15-province Tableau 127 (mixed decimal separators, a "."
cell).
"""
from __future__ import annotations

import re

import pdfplumber
import pandas as pd

Q = "DR Congo QUIBB 2016"
A = "DR Congo Education Statistics (INS Annuaire)"
_LOC = {"pays": ("total", "Total", "all"), "en milieu urbain": ("residence", "Urbain", "urban"),
        "en milieu rural": ("residence", "Rural", "rural"), "en rural": ("residence", "Rural", "rural")}

# (regex on the label, topic, level, population, measure, unit, age, residence-ok)
_IND = [
    (r"^Taux Net de scolarisation dans le primaire(?: pour les (garçons|filles))?$", "net_enrolment_ratio",
     "primary", "Children of official primary school age", "rate", "percent", "Total", False),
    (r"^Taux Brut de scolarisation dans le primaire(?: dans le primaire)?(?: pour les (garçons|filles))?$",
     "gross_enrolment_ratio", "primary", "Children of official primary school age", "rate", "percent",
     "Total", False),
    (r"^Proportion d’écoliers commençant la première année d’étude dans l’enseignement primaire et "
     r"achevant la 5ème année()$", "survival_rate", "primary",
     "Pupils starting grade 1 of primary (share reaching grade 5)", "rate", "percent", "Total", True),
    (r"^Rapport filles/garçons dans le primaire()$", "gender_parity_index", "primary",
     "Ratio of girls to boys in primary education", "index", "index", "Total", True),
    (r"^Taux d’achèvement au primaire()$", "completion_rate", "primary",
     "Primary completion rate (EQUIBB definition)", "rate", "percent", "Total", True),
    (r"^Taux de transition entre le primaire et le premier cycle du secondaire()$", "transition_rate",
     "lower_secondary", "Pupils completing primary (transition to 1st-cycle secondary)", "rate",
     "percent", "Total", True),
    (r"^Rapport filles/garçons dans l’enseignement secondaire()$", "gender_parity_index", "secondary",
     "Ratio of girls to boys in secondary education", "index", "index", "Total", True),
    (r"^Taux Net de scolarisation au secondaire()$", "net_enrolment_ratio", "secondary",
     "Children of official secondary school age", "rate", "percent", "Total", True),
    (r"^Taux de redoublement au secondaire()$", "repetition_rate", "secondary",
     "Secondary pupils: share repeating", "rate", "percent", "Total", True),
    (r"^Taux de survie dans le secondaire()$", "survival_rate", "secondary",
     "Pupils entering secondary (survival rate)", "rate", "percent", "Total", True),
    (r"^Taux d’achèvement du secondaire()$", "completion_rate", "secondary",
     "Secondary completion rate (EQUIBB definition)", "rate", "percent", "Total", True),
    (r"^Taux d’alphabétisation des adultes()$", "literacy_rate", "all", "Adults", "rate", "percent",
     "Adults", True),
    (r"^Taux d’alphabétisation des (femmes|hommes)$", "literacy_rate", "all", "Adults", "rate",
     "percent", "Adults", True),
    (r"^Taux d’alphabétisation de 15-24 ans()$", "literacy_rate", "all", "Population aged 15-24",
     "rate", "percent", "15-24", True),
    (r"^Taux d’alphabétisation des (femmes|hommes) de 15-24 ans$", "literacy_rate", "all",
     "Population aged 15-24", "rate", "percent", "15-24", True),
    (r"^Ratio du taux d’alphabétisation des femmes par rapport aux hommes()$", "gender_parity_index",
     "all", "Ratio of women's to men's adult literacy rate", "index", "index", "Adults", True),
    (r"^Nombre moyen d’années de scolarisation des adultes()$", "mean_years_schooling", "all",
     "Adults", "mean", "years", "Adults", True),
]
_SEXW = {"garçons": "male", "filles": "female", "femmes": "female", "hommes": "male", "": "total"}


def _qrec(spec, sex, loc, value, table):
    _, topic, level, pop, measure, unit, age, _ = spec
    br, ch, locality = _LOC[loc]
    return {
        "survey": Q, "survey_type": "household_survey", "data_owner": "nso",
        "topic": topic, "level": level, "category": "Total", "population": pop, "sex": sex,
        "age_group": age, "breakdown": br, "breakdown_label": "Total" if br == "total" else "Milieu",
        "characteristic": ch, "geography": "Total country", "locality": locality,
        "period": "2016", "reference_period": "2016", "frequency": "ad_hoc", "measure": measure,
        "value": value, "unit": unit, "base_n": "", "flag": "",
        "table_ref": f"Annuaire statistique 2020, {table} (source INS EQUIBB 2016)", "series_code": "",
    }


def _arec(sex, ay, value, table):
    return {
        "survey": A, "survey_type": "admin", "data_owner": "nso", "topic": "enrolment",
        "level": "tertiary", "category": "Total",
        "population": "Students enrolled in higher and university education", "sex": sex,
        "age_group": "Total", "breakdown": "total", "breakdown_label": "Total", "characteristic": "Total",
        "geography": "Total country", "locality": "all", "period": ay[:4], "reference_period": ay,
        "frequency": "annual", "measure": "count", "value": value, "unit": "persons", "base_n": "",
        "flag": "", "table_ref": f"Annuaire statistique 2020, {table}", "series_code": "",
    }


def parse(local_path: str) -> pd.DataFrame:
    with pdfplumber.open(local_path) as pdf:
        text = "\n".join(pdf.pages[i].extract_text() or "" for i in range(130, 160))
    rows, got = [], {}
    table = None
    for l in text.splitlines():
        l = l.strip()
        mt = re.match(r"^Tableau (\d+) ››", l)
        if mt:
            table = f"Tableau {mt.group(1)}"
            continue
        if table not in ("Tableau 110", "Tableau 126", "Tableau 171"):
            continue
        m = re.match(r"^(.+?) \((pays|en milieu urbain|en milieu rural|en rural)\) (\d+,\d+)$", l)
        if not m:
            continue
        label, loc, v = m.group(1), m.group(2), float(m.group(3).replace(",", "."))
        for spec in _IND:
            mm = re.match(spec[0], label)
            if mm:
                sex = _SEXW[mm.group(1) or ""]
                got[(spec[1], spec[2], spec[3], spec[6], sex, loc)] = (spec, v, table)
                break
    # consistency: national between urban and rural, for every series printing all three
    for (t, lv, pop, age, sex, loc), (spec, v, table) in list(got.items()):
        if loc != "pays":
            continue
        u = got.get((t, lv, pop, age, sex, "en milieu urbain"))
        r = got.get((t, lv, pop, age, sex, "en milieu rural")) or got.get((t, lv, pop, age, sex, "en rural"))
        if u and r and not (min(u[1], r[1]) - 0.05 <= v <= max(u[1], r[1]) + 0.05):
            raise ValueError(f"{t} {lv} {sex}: national {v} outside urban {u[1]} / rural {r[1]}")
    for (t, lv, pop, age, sex, loc), (spec, v, table) in got.items():
        if loc != "pays" and not spec[7]:
            continue      # withheld residence rows (see docstring)
        rows.append(_qrec(spec, sex, loc, v, table))
    # higher education by sex
    # the RDC column is the first figure after the row label; space-grouped
    # thousands make the split ambiguous, so it is accepted only when
    # M + F equals the printed national total
    t131 =re.search(r"^M ([\d ]+?) \d{1,3} \d{3} .*\n2014/2015 F ([\d ]+?) \d{1,3} \d{3}", text, re.M)
    if not t131:
        raise ValueError("Tableau 131: rows not found")
    m_, f_ = (int(x.replace(" ", "")) for x in (t131.group(1), t131.group(2)))
    tot = 473894      # Tableau 132 national total, printed identically in Tableau 131
    if m_ + f_ != tot:
        raise ValueError(f"Tableau 131: {m_}+{f_} != {tot}")
    for sex, val in (("male", m_), ("female", f_), ("total", tot)):
        rows.append(_arec(sex, "2014/2015", val, "Tableau 131"))
    t133 = text.split("Tableau 133 ››", 1)[1].split("Tableau 134", 1)[0]
    m3 = re.search(r"^RDC (\d+) (\d+) (\d+)$", t133, re.M)
    if not m3 or int(m3.group(1)) + int(m3.group(2)) != int(m3.group(3)):
        raise ValueError("Tableau 133: RDC row missing or inconsistent")
    for sex, val in (("male", m3.group(1)), ("female", m3.group(2)), ("total", m3.group(3))):
        rows.append(_arec(sex, "2016", int(val), "Tableau 133"))
    rows += _intake_2017(text)
    return pd.DataFrame(rows)


def _groupings(tokens, n):
    if n == 0:
        if not tokens:
            yield []
        return
    if tokens:
        for rest in _groupings(tokens[1:], n - 1):
            yield [int(tokens[0])] + rest
    k = 1
    while k < len(tokens) and re.fullmatch(r"\d{3}", tokens[k]) and len(tokens[0]) <= 3:
        for rest in _groupings(tokens[k + 1:], n - 1):
            yield [int("".join(tokens[:k + 1]))] + rest
        k += 1


def _six(cells_text):
    """Six space-grouped counts (entrants G F GF, population G F GF): the
    unique reading with G + F = GF in both triples."""
    ok = {tuple(g) for g in _groupings(cells_text.split(), 6) if g[0] + g[1] == g[2] and g[3] + g[4] == g[5]}
    return list(ok.pop()) if len(ok) == 1 else None


def _intake_2017(text):
    """2017-2018 admin tables (source: Ministry of Primary, Secondary and
    Technical Education), by province and sex: Tableau 103 -- new entrants to
    the first primary grade and the taux brut d'admission (gross intake ratio
    to the first grade); Tableau 120 -- the same for the first year of
    secondary. The population estimates (denominators) are not emitted.
    Counts are read with G + F = GF; the 26 provinces are checked to sum to
    the national ("RDC") entrants."""
    rows = []
    for tab, level, pop_n, pop_r in (
            ("Tableau 103", "primary", "New entrants to the first grade of primary",
             "Children aged 6 (official entry age, first grade of primary)"),
            ("Tableau 120", "lower_secondary", "New entrants to the first year of secondary (1ère secondaire)",
             "Children aged 12 (official entry age, first year of secondary)")):
        body = text.split(f"{tab} ››", 1)[1]
        body = body.split("Source :", 1)[0]
        got = {}
        for l in body.splitlines():
            m = re.match(r"^(\S+) ([\d ]+?) (\d+(?:,\d+)?)% (\d+(?:,\d+)?)% (\d+(?:,\d+)?)%$", l.strip())
            if not m:
                continue
            six = _six(m.group(2))
            if six is None:
                raise ValueError(f"{tab}: cannot read {l!r}")
            got[m.group(1)] = (six, [float(m.group(k).replace(",", ".")) for k in (3, 4, 5)])
        if len(got) != 27 or "RDC" not in got:
            raise ValueError(f"{tab}: {len(got)} rows")
        nat = got["RDC"][0]
        for j in (0, 1, 2):
            if sum(v[0][j] for g, v in got.items() if g != "RDC") != nat[j]:
                raise ValueError(f"{tab}: provinces do not sum to RDC (col {j})")
        for geo, (six, pct) in got.items():
            nat_row = geo == "RDC"
            base = {"survey": A, "survey_type": "admin", "data_owner": "nso", "level": level,
                    "category": "Total", "age_group": "Total",
                    "breakdown": "total" if nat_row else "region",
                    "breakdown_label": "Total" if nat_row else "Province",
                    "characteristic": "Total" if nat_row else geo,
                    "geography": "Total country" if nat_row else geo, "locality": "all",
                    "period": "2017", "reference_period": "2017-2018", "frequency": "annual",
                    "base_n": "", "flag": "", "table_ref": f"Annuaire statistique 2020, {tab}",
                    "series_code": ""}
            for k, sex in enumerate(("male", "female", "total")):
                rows.append({**base, "topic": "new_entrants_first_grade", "population": pop_n, "sex": sex,
                             "measure": "count", "value": six[k], "unit": "persons"})
                rows.append({**base, "topic": "gross_intake_ratio_first_grade", "population": pop_r,
                             "sex": sex, "measure": "rate", "value": pct[k], "unit": "percent"})
    return rows


PARSERS = {"drc_ins_annuaire_2020_edu": parse}
SOURCE_FILE = "indicators/education/source_data/DR_Congo/drc_ins_annuaire_statistique_2020.pdf"
CHECKS = {
    ("gross_intake_ratio_first_grade", "primary", "Children aged 6 (official entry age, first grade of primary)",
     "total", "Total", "2017"): 138.0,
    ("new_entrants_first_grade", "lower_secondary",
     "New entrants to the first year of secondary (1ère secondaire)", "female", "Total", "2017"): 612052,
    ("net_enrolment_ratio", "primary", "Children of official primary school age", "total", "Total", "2016"): 78.0,
    ("completion_rate", "primary", "Primary completion rate (EQUIBB definition)", "total", "Total", "2016"): 82.1,
    ("literacy_rate", "all", "Adults", "female", "Total", "2016"): 53.2,
    ("enrolment", "tertiary", "Students enrolled in higher and university education", "female", "Total", "2014"): 183212,
    ("enrolment", "tertiary", "Students enrolled in higher and university education", "total", "Total", "2016"): 462604,
}
