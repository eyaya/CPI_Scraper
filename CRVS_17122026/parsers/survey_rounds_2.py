"""Birth registration in five rounds the common survey reader does not cover: Comoros MICS 2022, Cameroon DHS
2018, Tanzania AIS 2003-04 and DHS 2004-05, and the Tanzania census of 2022. Read in place from the reports the
health and education indicators retain.

Every expected row is named below and must be found exactly once, and where the certificate parts are printed they
must add up to the registered total.
"""
from __future__ import annotations

import re
from functools import partial

from ._admin import Table, lines
from .registry_reports import _frame
from .registry_reports_3 import _SEX, _c

U5, B5 = "Children under age 5", "Births in the five years before the survey"
_FIG = r"\(?\d[\d.,]*\)?|\(\*\)"
_H, _E = "indicators/health/source_data/", "indicators/education/source_data/"


def _rows(path, page, names, n):
    """{name: the n figures printed after it}. A name is matched at the end of whatever precedes the figures, as
    running text beside the table can be glued to the row."""
    text = [re.sub(r"(?<=\s)(\d{1,2}) (\d{3})(?=\s|$)", r"\1\2", l.text) for l in lines(path, page)]      # "4 464"
    out = {}
    for name in names:
        rx = re.compile(rf"(?:^|\s){re.escape(name)}((?: (?:{_FIG})){{{n}}})(?: \S+)?$")
        hit = [m for m in map(rx.search, text) if m]
        hit = [m[1].split() for m in hit if m.start() == 0 or not any(h.start() == 0 for h in hit)]
        if len(hit) != 1:
            raise ValueError(f"page {page}: {len(hit)} rows {name!r}")
        out[name] = hit[0]
    return out


def _num(x):
    if x == "(*)":
        return None
    x = x.strip("()")
    return float(x.replace(",", ".")) if re.fullmatch(r"\d+,\d", x) else float(x.replace(",", ""))


def _table(path, survey, ref, page, n, cols, base, groups, population, type_, year, reference, names=None, total="Total", prove=True):
    """cols: {column: (topic, category)}; groups: (breakdown, label as printed, rows as printed)."""
    t = Table(survey, ref, "survey", data_owner="nso", survey_type=type_, population=population, frequency="ad_hoc",
              measure="share", unit="percent", reference_period=reference)
    got = _rows(path, page, [total] + [r for _, _, rs in groups for r in rs], n)
    for b, label, rs in [("total", "Total", [total])] + list(groups):
        for r in rs:
            v = [_num(x) for x in got[r]]
            if prove and len(cols) > 1:
                *parts, tot = [v[j] for j in cols]
                if abs(sum(parts) - tot) > 0.151:
                    raise ValueError(f"{survey} {r}: {parts} do not add up to {tot}")
            name = "Total" if r == total else (names or {}).get(r, r)
            kw = dict(breakdown=b, breakdown_label=label, characteristic=name, base_n=int(v[base]))
            if b == "region":
                kw["geography"] = name
            elif b == "residence":
                kw["locality"] = "urban" if re.search("(?i)^urbai?n|ensemble urbain", r) else "rural" if r == "Rural" else "other"
            elif b == "sex":
                kw["sex"] = "male" if r[0] == "M" else "female"
            elif b == "age":
                kw["age_group"] = name
            for j, (topic, cat) in cols.items():
                t.add(topic, year, v[j], category=cat, flag="based on 25-49 unweighted cases" if got[r][j].startswith("(") else "", **kw)
    return _frame(t)


_REG, _CERT, _NOCERT = ("birth_registration_rate", "Total"), "birth_certificate_rate", ("registered_no_certificate_rate", "Total")

comoros_2022 = partial(_table, survey="Comoros MICS 2022", ref="Table PR.1.1", page=298, n=7, base=4, population=U5, type_="mics", year=2022, reference="2022",
    cols={0: (_CERT, "Birth certificate seen"), 1: (_CERT, "Birth certificate not seen"), 2: _NOCERT, 3: _REG},
    groups=[("sex", "Sexe", ["Masculin", "Féminin"]), ("residence", "Milieu de résidence", ["Urbain", "Rural"]),
            ("region", "Ile", ["Mwali", "Ndzuwani", "Ngazidja", "Moroni", "Reste de Ngazidja"]),
            ("age", "Age (en mois)", ["0-11", "12-23", "24-35", "36-47", "48-59"]),
            ("education", "Niveau d'instruction de la mère", ["Aucun", "Préscolaire / Primaire", "Secondaire", "Supérieur"])],
    names={a: f"{a} months" for a in ("0-11", "12-23", "24-35", "36-47", "48-59")})

cameroon_2018 = partial(_table, survey="Cameroon DHS 2018", ref="Table 2.11", page=86, n=10, base=3, population=U5, type_="dhs", year=2018, reference="2018/19",
    cols={0: (_CERT, "Total"), 1: _NOCERT, 2: _REG}, total="Ensemble 0-4",
    groups=[("age", "Âge actuel (en années)", ["<2", "2-4"]), ("sex", "Sexe", ["Masculin", "Féminin"]),
            ("residence", "Milieu de résidence", ["Yaoundé/Douala", "Autre urbain", "Ensemble urbain", "Rural"]),
            ("region", "Région", ["Adamaoua", "Yaoundé)", "Douala", "Est", "Extrême-Nord", "Littoral (Sans Douala)", "Nord", "Nord-Ouest", "Ouest", "Sud",
                                  "Sud-Ouest", "Yaoundé"]),
            ("wealth_quintile", "Quintile de bien-être économique", ["Le plus bas", "Second", "Moyen", "Quatrième", "Le plus élevé"])],
    names={"Yaoundé)": "Centre (sans Yaoundé)", "Littoral (Sans Douala)": "Littoral (sans Douala)"})

tanzania_2003 = partial(_table, survey="Tanzania AIS 2003", ref="Table 3.9", page=42, n=2, base=1, year=2003, reference="2003/04", type_="ais",
    population="Most recent births to women in the five years before the survey", cols={0: _REG},
    groups=[("residence", "Residence", ["Urban", "Rural"]), ("education", "Education", ["No education", "Primary incomplete", "Primary complete", "Secondary +"]),
            ("wealth_quintile", "Wealth quintile", ["Lowest", "Second", "Middle", "Fourth", "Highest"])])

# the table asks about notification forms and certificates, not about registration as such
tanzania_2004 = partial(_table, survey="Tanzania DHS 2004", ref="Table 9.10", page=167, n=4, base=3, year=2004, reference="2004/05", type_="dhs",
    population=B5, cols={2: (_CERT, "Total")},
    groups=[("residence", "Residence", ["Urban", "Rural"]),
            ("mainland_zanzibar", "Mainland/Zanzibar", ["Mainland", "Zanzibar", "Unguja", "Pemba"]),
            ("region", "Region", ["Dodoma", "Arusha", "Kilimanjaro", "Tanga", "Morogoro", "Pwani", "Dar es Salaam", "Lindi", "Mtwara", "Ruvuma", "Iringa", "Mbeya",
                                  "Singida", "Tabora", "Rukwa", "Kigoma", "Shinyanga", "Kagera", "Mwanza", "Mara", "Manyara", "Zanzibar North", "Zanzibar South",
                                  "Town West", "Pemba North", "Pemba South"]),
            ("wealth_quintile", "Wealth quintile", ["Lowest", "Second", "Middle", "Fourth", "Highest"])],
    names={"Zanzibar North": "Unguja North", "Zanzibar South": "Unguja South"})

_TZ = ["Dodoma", "Arusha", "Kilimanjaro", "Tanga", "Morogoro", "Pwani", "Dar es Salaam", "Lindi", "Mtwara", "Ruvuma", "Iringa", "Mbeya", "Singida", "Tabora",
       "Rukwa", "Kigoma", "Shinyanga", "Kagera", "Mwanza", "Mara", "Manyara", "Njombe", "Katavi", "Simiyu", "Geita", "Songwe", "Zanzibar",
       "Kaskazini Unguja", "Kusini Unguja", "Mjini Magharibi", "Kaskazini Pemba", "Kusini Pemba"]


def tanzania_census_2022(path):
    """People who hold a birth certificate. Columns are both sexes, male, female."""
    t = Table("Tanzania PHC 2022", "Table 6.1", "survey", data_owner="nso", survey_type="census", population="Resident population", frequency="ad_hoc",
              measure="share", unit="percent")

    def put(c, **kw):
        for s, v in zip(("total", "male", "female"), c):
            t.add(_CERT, 2022, v, sex=s, **kw)

    tabs, cur = [], None                             # the country, rural, urban: each opens with its Total row
    for page in (115, 116):
        for l in lines(path, page):
            c = l.cells
            if l.label == "Total" and len(c) == 12:
                cur = {"Total": c[:3]}
                tabs.append(cur)
            elif cur is not None and not l.label and len(c) == 15 and c[1] is None:
                cur[f"{c[0]}-{c[2]} years"] = c[3:6]
            elif cur is not None and not l.label and len(c) == 13 and c[0] == 80:
                cur["80+ years"] = c[1:4]
    if [len(x) for x in tabs] != [18, 18, 18] or [x["Total"][0] for x in tabs] != [28.8, 21.1, 43.3]:
        raise ValueError(f"Tables 6.1-6.3: {[(len(x), x['Total']) for x in tabs]}")
    for a, c in tabs[0].items():
        put(c, age_group=a)
    for loc, x, ref in (("rural", tabs[1], "Table 6.2"), ("urban", tabs[2], "Table 6.3")):
        for a in ("Total", "0-4 years"):
            put(x[a], age_group=a, table_ref=ref, locality=loc, breakdown="residence", breakdown_label="Residence", characteristic=loc.title())
    rows = [l for l in lines(path, 117) if len(l.cells) == 12]
    if [l.label for l in rows[:2]] != ["Tanzania"] * 2 or len(rows) != 34 or any(not n.startswith(l.label) and l.label != "Tanzania" for l, n in zip(rows[2:], _TZ)):
        raise ValueError(f"Table 6.4: {[l.label for l in rows]}")
    for n, l in zip(["Mainland Tanzania"] + _TZ, rows[1:]):
        put(l.cells[:3], table_ref="Table 6.4", **t.place(n, "Region"))
    return _frame(t)


PARSERS = {"comoros_mics_2022_birthreg": comoros_2022, "cameroon_dhs_2018_birthreg": cameroon_2018, "tanzania_ais_2003_birthreg": tanzania_2003,
           "tanzania_dhs_2004_birthreg": tanzania_2004, "tanzania_census_2022_birthcert": tanzania_census_2022}
SOURCE_FILE = {"comoros_mics_2022_birthreg": _E + "Comoros/comoros_mics_2022_final_report.pdf",
               "cameroon_dhs_2018_birthreg": _H + "Cameroon/cameroon_dhs_2018_final_report.pdf",
               "tanzania_ais_2003_birthreg": _H + "Tanzania/tanzania_ais_2003_04_final_report.pdf",
               "tanzania_dhs_2004_birthreg": _H + "Tanzania/tanzania_dhs_2004_05_final_report.pdf",
               "tanzania_census_2022_birthcert": _E + "Tanzania/tanzania_urt_profile_2022phc.pdf"}
_R = "birth_registration_rate"
CHECKS = {
    "comoros_mics_2022_birthreg": [_c(_R, "2022", 95.1), _c(_R, "2022", 92.5, geography="Ndzuwani")],
    "cameroon_dhs_2018_birthreg": [_c(_R, "2018", 61.9), _c(_R, "2018", 92.7, geography="Douala"), _c(_CERT, "2018", 48.9)],
    "tanzania_ais_2003_birthreg": [_c(_R, "2003", 10.7)],
    "tanzania_dhs_2004_birthreg": [_c(_CERT, "2004", 7.1), _c(_CERT, "2004", 0.3, geography="Kagera")],
    "tanzania_census_2022_birthcert": [_c(_CERT, "2022", 28.8), _c(_CERT, "2022", 46.8, age_group="0-4 years"), _c(_CERT, "2022", 52.3, geography="Dar es Salaam"),
                                       _c(_CERT, "2022", 43.3, locality="urban")],
}
