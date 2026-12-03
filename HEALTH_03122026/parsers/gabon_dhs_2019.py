"""Gabon DHS 2019-21 final report (DGS, with ICF) -> tidy health rows.

Source: "Enquête Démographique et de Santé du Gabon (EDSG-III) 2019-2021",
Direction Générale de la Statistique (now INSTAT Gabon) with the Ministry of
Health and ICF, final report June 2023. The DGS/INSTAT copy
(instatgabon.org/uploads/folder_1/Gabon-DHS-2019-21-Final-Report-web-version-
with-cover-01Jun2023.pdf, linked from its EDSG-III page) could not be fetched:
the host refuses connections from here and its only Wayback capture is a bot-
verification page. The file is therefore the DHS Program (ICF) copy FR371 - the
same file name/edition the NSO links - as a FALLBACK (see sources/gabon.yaml).
French-language report, DHS-7 layout. Fieldwork in two phases, 23 November
2019 - March 2020 and June - October 2021, so period = 2019,
reference_period = "2019/21" (EDSG-III 2019-21).

Geography: "Province" prints 11 rows - the 9 provinces with Libreville and
Port-Gentil shown apart from Estuaire / Ogooué-Maritime ("Estuaire (sans
Libreville)", "Ogooué-Maritime (sans Port-Gentil)") -> breakdown `region`,
labels as printed. Residence: Port Gentil/Libreville, Autres villes, Ensemble
urbain, Rural.

Women and men were interviewed / tested to age 64: insurance (3.9.1, 3.9.2)
and women's anaemia (11.12.1) end "Ensemble 15-49" (the national row), "50-64"
and "Ensemble 15-64"; the last two are kept under "... age 15-64"
populations.

NOT IN THIS ROUND'S REPORT: HIV prevalence (blood was tested for HIV and
hepatitis B, but results are in a separate report, not in the final report);
ANC 8+ and stillbirth blocks (DHS-7). ANC 4+ (Table 9.2) is printed by
residence only.

Workarounds kept in this module (the shared engine is unchanged):
* Vertical chapter sidebars are dropped and any landscape table drawn sideways
  on an unrotated page is turned back, after read_pdf_lines(lang="fr").
* "À suivre…" at the foot of a split table becomes a "Note :" line; a group
  heading wrapped over two lines is joined; a row whose two-line label is
  printed around its numbers is rebuilt.
* Table 7.4.1 prints no "FEMMES ACTUELLEMENT EN UNION" line over its first
  block: rows before the "FEMMES NON EN UNION SEXUELLEMENT ACTIVES" section are
  currently married women (the caption's first population).
* Table 9.2 is transposed: its "4+" line is read directly.
* MMR (Table 17.4) is a one-line statement "Rapport de mortalité maternelle
  (RMM) 399 IC : (232, 567)": read directly, 7-year period.
* Table 11.3 (breastfeeding by age) has no background breakdown: the 0-1, 2-3,
  4-5 month rows are kept as age rows and the 0-5 row is the national figure.

Indices are 0-based among the row's numeric columns; each comment lists the
printed header order.
"""
from __future__ import annotations

import re
from collections import Counter

from .dhs_report import HEADINGS as ENGINE_HEADINGS
from .dhs_report import Col, TableSpec, _FR_DECIMAL, _group_lines, _norm_heading, parse_table, read_pdf_lines, to_frame

SURVEY = "Gabon DHS 2019"
REFERENCE_PERIOD = "2019/21"
PERIOD = "2019"

HEADINGS = {
    "age en mois": "age",
    "combustible de cuisson": "cooking_fuel",
    "province": "region",
    "âge de la mère à la naissance de l'enfant": "mother_age",
    "intervalle intergénésique en mois": "birth_interval",
    "intervalle intergénésique": "birth_interval",
    "grosseur à la naissance": "size_at_birth",
    "interview de la mère": "mother_interview_status",
    "état nutritionnel de la mère": "mother_nutritional_status",
    "sexe de l'enfant": "sex",
    "lieu d'accouchement": "place_of_delivery",
    "carnet de vaccination": "vaccination_card",
    "statut tabagique de la mère": "smoking_status",
    "statut tabagique actuel de la mère": "smoking_status",
    "utilisation de cigarettes": "smoking_status",
    "combustible pour cuisiner": "cooking_fuel",
    "maternité": "maternity_status",
    "nombre d'enfants déjà nés": "children_ever_born",
    "utilise un diu": "using_iud",
}
WRAPPED = {"ne fume pas des", "moyen ou plus", "pas de repas préparé dans le", "ogooué-maritime (sans port-", "établissement", "ne sait pas/", "secondaire 1er", "port gentil/", "estuaire (sans", "ogooué-maritime", "ogooué-maritime (sans",
           "moyen ou plus gros", "mère non", "normal (bmi 18.5–", "en surpoids/obèse",
           "secondaire 2e cycle ou"}

_WOMEN_5Y = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_WOMEN_2Y = "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)"
_BIRTHS_5Y = "Live births in the 5 years preceding the survey"
_U5 = "Children under age 5 (de facto, measured)"
_CPR = {
    "FEMMES ACTUELLEMENT EN UNION": "Currently married women age 15-49",
    "FEMMES NON EN UNION SEXUELLEMENT ACTIVES": "Sexually active unmarried women age 15-49",
}
# Header end: the LAST header line "[Caractéristique] sociodémographique <column
# words>". The engine default also matches captions that wrap onto a line
# starting "caractéristiques sociodémographiques, EDSG-III ...".
_HDR = r"^(caract[ée]ristiques?\s+)?sociod[ée]mographiques?(?!\s*,|\s+EDS)(\s|$)"

SPECS = [
    # CNAMGS, CNSS, Private/commercial, Other, None, Any insurance, N women
    TableSpec("3.9.1", "Couverture médicale : Femme", 7,
              [Col(5, "health_insurance_coverage", 6)],
              population="Women age 15-49", sex="female", age_group="15-49"),
    # CNAMGS, CNSS, Private/commercial, None, Any insurance, N men
    TableSpec("3.9.2", "Couverture médicale : Homme", 6,
              [Col(4, "health_insurance_coverage", 5)],
              population="Men age 15-49", sex="male", age_group="15-49"),
    # Any, Any modern, F.ster, Pill, IUD, Inj, Impl, M.condom, EC, SDM, LAM, Other modern,
    # Any trad, Rhythm, Withdrawal, Other, Not using, Total, N
    TableSpec("7.4.1", "Utilisation actuelle de la contraception selon certaines", 19,
              [Col(0, "contraceptive_prevalence_any", 18),
               Col(1, "contraceptive_prevalence_modern", 18)],
              population="Currently married women age 15-49",   # first block: no section line printed
              sections=_CPR, sex="female", age_group="15-49"),
    # Unmet (spacing, limiting, total), Met (x3), Demand (x3), N, % satisfied, % satisfied modern
    TableSpec("7.12.1", "Besoins et demande en matière de planification familiale parmi", 12,
              [Col(11, "fp_demand_satisfied_modern", 9)],
              population="Currently married women age 15-49", sex="female", age_group="15-49"),
    # Gynaecologist, Other doctor, Midwife, Nurse-midwife, Nurse, TBA, Matrone, Other, No ANC,
    # Total, % trained provider, N women
    TableSpec("9.1", "Soins prénatals", 12,
              [Col(10, "anc_skilled_provider", 11)],
              population=_WOMEN_5Y, sex="female", age_group="15-49"),
    # Public, Private, Home, Other, Total, % in facility, N births
    TableSpec("9.5", "Lieu de l", 7,
              [Col(5, "facility_delivery", 6)], population=_BIRTHS_5Y),
    # Gynaecologist, Other doctor, Midwife, Nurse-midwife, Nurse, Matrone, TBA, Relative/other,
    # No one, Total, % skilled, % skin-to-skin, N births
    TableSpec("9.6", "Assistance au cours de l", 13,
              [Col(10, "skilled_birth_attendance", 12)], population=_BIRTHS_5Y),
    # <4h, 4-23h, 1-2d, 3-6d, 7-41d, DK/missing, No PNC, Total, % PNC in 2 days, N women
    TableSpec("9.9", "Moment où le premier examen postnatal a été dispensé à la mère", 10,
              [Col(8, "postnatal_check_mother_2days", 9)],
              population=_WOMEN_2Y, sex="female", age_group="15-49"),
    # <1h, 1-3h, 4-23h, 1-2d, 3-6d, DK/missing, No PNC, Total, % PNC in 2 days, N births
    TableSpec("9.11", "Moment où le premier examen postnatal a été dispensé au nouveau", 10,
              [Col(8, "postnatal_check_newborn_2days", 9)],
              population="Most recent live births in the 2 years preceding the survey"),
    # Size: very small, smaller, average+, DK, Total; % with reported weight, N births;
    # % < 2.5 kg, N births with reported weight
    TableSpec("10.1", "Taille et poids de l", 9,
              [Col(7, "low_birth_weight", 8)],
              population="Live births in the 5 years preceding the survey with a reported birth weight"),
    # BCG, OPV 0-3, IPV, DTCoq 1-3, HepB 1-3, Measles, Yellow fever, All basic,
    # All age-appropriate, None, N
    TableSpec("10.3", "Vaccinations par caractéristique", 18,
              [Col(8, "vaccination_dtp3", 17), Col(12, "vaccination_mcv1", 17),
               Col(14, "fully_vaccinated_basic", 17), Col(15, "fully_vaccinated_national", 17)],
              population="Children age 12-23 months", age_group="12-23 months"),
    # % ARI symptoms, N children, % care sought, % same/next day, N with ARI
    TableSpec("10.5", "Prévalence et traitement des symptômes d", 5,
              [Col(2, "ari_care_sought", 4)],
              population="Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # ORS, RHF, ORS or RHF, Zinc, ORS+zinc, ORS or fluids, ORT, CF+ORT, Antibiotic, Antimotility,
    # IV, Home remedy/other, Missing, No treatment, N with diarrhoea
    TableSpec("10.10", "Thérapie de réhydratation", 15,
              [Col(0, "diarrhoea_ors", 14), Col(3, "diarrhoea_zinc", 14),
               Col(4, "diarrhoea_ors_zinc", 14)],
              population="Children under age 5 with diarrhoea in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # HAZ: <-3, <-2, mean, N | WHZ: <-3, <-2, >+2, mean, N | WAZ: <-3, <-2, >+2, mean, N
    TableSpec("11.1", "État nutritionnel des enfants", 14,
              [Col(1, "stunting", 3), Col(5, "wasting", 8), Col(6, "overweight", 8),
               Col(10, "underweight", 13)],
              population=_U5, age_group="0-59 months"),
    # Not bf, Exclusive, +water, +non-milk, +other milk, +complementary, Total, % currently bf,
    # N youngest <2 living with mother, % bottle, N all children <2
    TableSpec("11.3", "Type d", 11,
              [Col(1, "exclusive_breastfeeding", 8)],
              population="Youngest children age 0-5 months living with their mother",
              header_end=r"^Âge en mois\b", default_breakdown=("age", "Âge en mois")),
    # Any, mild, moderate, severe, N
    TableSpec("11.8", "Prévalence de l", 5,
              [Col(0, "anaemia_children", 4)],
              population="Children age 6-59 months tested for anaemia", age_group="6-59 months"),
    TableSpec("11.12.1", "Prévalence de l", 5,
              [Col(0, "anaemia_women", 4)],
              population="Women age 15-49 tested for anaemia", sex="female", age_group="15-49"),
    # NN, PNN, 1q0, 4q1, 5q0 (no CI printed)
    TableSpec("12.1", "Quotients de mortalité des enfants de moins de 5 ans", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 5-year period indicated",
              header_end=r"^l.enquête \(NN\)",
              default_breakdown=("years_preceding_survey", "Nombre d'années avant l'enquête")),
    TableSpec("12.2", "Quotients de mortalité des enfants sur 5 ans", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 5-year period preceding the survey",
              header_end=r"^d[ée]mographique \(NN\)"),
    TableSpec("12.3", "Quotients de mortalité des enfants sur 10 ans", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 10-year period preceding the survey",
              header_end=r"^sociod[ée]mographiques? \(NN\)",
              paren_flag="based on 250-499 unweighted person-years of exposure"),
    # % any net, % ITN, avg nets, avg ITNs, N hh, % 1 net/2 persons any, ITN, N hh
    TableSpec("13.1", "Possession de moustiquaires par les ménages", 8,
              [Col(1, "itn_household_ownership", 4)], population="Households",
              header_end=r"^Caract[ée]ristique\s+quelconque"),
    # % any net, % ITN, N children | in hh with ITN: % ITN, N
    TableSpec("13.7", "Utilisation des moustiquaires par les enfants", 5,
              [Col(1, "itn_use_children", 2)],
              population="Children under age 5 who stayed in the household the night before the survey",
              age_group="0-59 months"),
]

for _s in SPECS:
    if _s.header_end == TableSpec.header_end:
        _s.header_end = _HDR

_SUIVRE = re.compile(r"^(?:à|\W)?\s?suivre\W*$", re.I)
_UNWRAP = re.compile(r"(?<=[^\W\d_]|\d)([-/–]) (?=\S)")
_GLUED_INSIDE = re.compile(r"(^|\s)\d+\.\d+(\s|$)")   # a decimal inside a row label
_EBF_AGES = {"0–1", "2–3", "4–5", "0-1", "2-3", "4-5"}
_AGE_64 = {"Table 3.9.1", "Table 3.9.2", "Table 11.12.1"}
_MMR_RE = re.compile(r"^Rapport de mortalité maternelle \(RMM\)\d?\s+(\d+)\s+IC\s*:\s*\((\d+),\s*(\d+)\)")
_ANC4_RE = re.compile(r"^4\+ ([\d.]+) ([\d.]+) ([\d.]+) ([\d.]+) ([\d.]+)$")
_ANC4_COLS = ["Port Gentil/Libreville", "Autres villes", "Ensemble urbain", "Rural", None]


def read_pages(path: str) -> list[list[str]]:
    """read_pdf_lines(lang="fr"), then rebuild any page whose text runs in more
    than one direction: drop the vertical chapter sidebar and turn a table
    drawn sideways on an unrotated page back to reading order."""
    import pymupdf
    pages = read_pdf_lines(path, lang="fr")
    with pymupdf.open(path) as doc:
        for i, p in enumerate(doc):
            lines, chars = [], Counter()
            for b in p.get_text("dict")["blocks"]:
                for l in b.get("lines", []):
                    dr = tuple(round(x) for x in l["dir"])
                    n = sum(len(s["text"].strip()) for s in l["spans"])
                    lines.append((dr, l["bbox"], n))
                    chars[dr] += n
            if not chars or (len([d for d, c in chars.items() if c]) < 2 and (1, 0) in chars):
                continue
            main = chars.most_common(1)[0][0]
            side = [pymupdf.Rect(bb) for dr, bb, n in lines if dr != main and n]
            words = [w for w in p.get_text("words")
                     if not any(pymupdf.Point((w[0] + w[2]) / 2, (w[1] + w[3]) / 2) in r for r in side)]
            # a landscape table drawn sideways on an unrotated page: turn the
            # word boxes so that lines run left to right again
            W, H = p.rect.width, p.rect.height
            if main == (0, -1):      # text runs bottom to top
                words = [(H - w[3], w[0], H - w[1], w[2], w[4]) for w in words]
            elif main == (0, 1):     # text runs top to bottom
                words = [(w[1], W - w[2], w[3], W - w[0], w[4]) for w in words]
            if len(words) >= 40:
                pages[i] = [_FR_DECIMAL.sub(r"\1.\2", l) for l in _group_lines(words, merge_thousands=True)]
    # "À suivre…" (to be continued) closes a table page like a note does
    pages = [["Note : à suivre" if _SUIVRE.match(l) else l for l in pg] for pg in pages]
    return [_join_headings(_merge_split_rows(_fix_lines(pg))) for pg in pages]


def _fix_lines(lines: list[str]) -> list[str]:
    """"Tableau12.2" -> "Tableau 12.2"; a footnote marker printed on its own
    line ("1" / "Calculé par ...") makes its text a "Note :" line, so it ends
    the table - unless table rows follow within three lines, in which case the
    marker belongs to a group heading ("3" / "Intervalle intergénésique") and
    is dropped."""
    out: list[str] = []
    for k, l in enumerate(lines):
        l = re.sub(r"^Tableau(?=\d)", "Tableau ", l)
        l = re.sub(r"(?<=\s)na-(?=\s|$)", "na", l)      # "na-" = not applicable
        # a "<0.1" cell is a bound, not a value: not emitted (read like "*")
        l = re.sub(r"(?<=\s)<0\.\d(?=\s|$)", "*", l)
        if re.fullmatch(r"[`'’´]+", l.strip()):           # stray accent mark
            continue
        if out and re.fullmatch(r"\d{1,2}", out[-1]) and re.match(r"[A-ZÀ-Ý]", l):
            rows_follow = any(len(t := x.split()) >= 4 and all(_NUMTOK.match(y) for y in t[-3:])
                              for x in lines[k + 1:k + 4])
            out[-1] = l if rows_follow else f"Note : {l}"
            continue
        if (len(out) > 1 and re.fullmatch(r"\d{1,2}", out[-1]) and l[:1].islower()
                and not re.search(r"\d\)?$", out[-2])):
            out[-1] = l       # footnote marker between the two halves of a heading
            continue
        out.append(l)
    return out


_NUMTOK = re.compile(r"^\(?-?\d[\d.,]*\)?$|^\*$")


def _split_text_nums(line: str):
    """("cigarettes", "7903") for a line of words followed by numbers, else None."""
    toks = line.split()
    k = len(toks)
    while k > 0 and _NUMTOK.match(toks[k - 1]):
        k -= 1
    if k == 0 or k == len(toks) or any(re.search(r"\d", t) for t in toks[:k]):
        return None
    return " ".join(toks[:k]), " ".join(toks[k:])


def _merge_split_rows(lines: list[str]) -> list[str]:
    """A two-line row label printed vertically centred splits the row in three:
    "Ne fume pas des" / "57.6 25.6 30.2 1.8" / "cigarettes 7903". Rebuild it as
    "Ne fume pas des cigarettes 57.6 25.6 30.2 1.8 7903"."""
    out: list[str] = []
    i = 0
    while i < len(lines):
        l = lines[i]
        if (out and i + 1 < len(lines) and l.split() and all(_NUMTOK.match(t) for t in l.split())
                and not any(_NUMTOK.match(t) for t in out[-1].split())
                and (m := _split_text_nums(lines[i + 1]))
                and m[0][:1].islower()):
            out[-1] = f"{out[-1]} {m[0]} {l} {m[1]}"
            i += 2
            continue
        out.append(l)
        i += 1
    return out


_HMAP = {**ENGINE_HEADINGS, **HEADINGS}
_FOOTMARK = re.compile(r"(?<=[^\W\d_])\d+(?:,\d+)*$")   # "en mois3"


def _join_headings(lines: list[str]) -> list[str]:
    """Join a group heading wrapped over two label-only lines when the first
    half is itself a heading ("Niveau d’instruction" + "de la mère") or ends
    in a hyphen ("Quintiles de bien-" + "être économique"); otherwise the
    engine takes the first half and rejects the second."""
    out: list[str] = []
    for l in lines:
        if out and not re.search(r"\d", _FOOTMARK.sub("", l)) and not re.search(r"\d\S*$", out[-1]):
            prev = out[-1]
            for joined in (prev + l, prev + " " + l):
                if _norm_heading(joined) in _HMAP and _norm_heading(l) not in _HMAP:
                    out[-1] = joined
                    break
            else:
                out.append(l)
            continue
        out.append(l)
    return out


def _rec(topic, population, value, table_ref, code, unit="percent", sex="total",
         age_group="Total", breakdown=None, ci=(None, None)):
    slug, label, val = breakdown or ("total", "Total", "Total")
    return {"topic": topic, "population": population, "sex": sex, "age_group": age_group,
            "breakdown": slug, "breakdown_label": label, "breakdown_value": val,
            "geography": "Total country", "value": value, "unit": unit,
            "ci_low": ci[0], "ci_high": ci[1], "base_n": None, "flag": "",
            "table_ref": table_ref, "series_code": code}


def _direct(pages):
    """ANC 4+ (transposed Table 9.2) and MMR (Table 17.4) read off their lines."""
    extra = []
    for lines in pages:
        table = None
        for l in lines:
            m = re.match(r"^Tableau (\d+\.\d+(?:\.\d+)?)\s", l)
            if m:
                table = m.group(1)
            if table == "17.4" and (m := _MMR_RE.match(l)):
                extra.append(_rec("maternal_mortality_ratio",
                                  "Live births in the 7 years preceding the survey",
                                  float(m.group(1)), "Table 17.4", "T17.4:mmr",
                                  unit="per_100000_live_births", sex="female",
                                  ci=(float(m.group(2)), float(m.group(3)))))
            if table == "9.2" and (m := _ANC4_RE.match(l)):
                for v, col in zip(m.groups(), _ANC4_COLS):
                    bd = ("residence", "Résidence", col) if col else None
                    extra.append(_rec("anc_4plus_visits", _WOMEN_5Y, float(v), "Table 9.2",
                                      "T9.2:4+", sex="female", age_group="15-49", breakdown=bd))
    topics = sorted(r["topic"] for r in extra)
    if topics != ["anc_4plus_visits"] * 5 + ["maternal_mortality_ratio"]:
        raise ValueError(f"Table 9.2 / 17.4 direct reads failed: {topics}")
    return extra


def _age_64(r: dict) -> dict:
    """'Ensemble 15-49' is the national row; '50-64' and 'Ensemble 15-64' go to
    the population age 15-64."""
    v = r["breakdown_value"].replace("–", "-")
    if v not in ("Ensemble 15-49", "50-64", "Ensemble 15-64"):
        return r
    if v != "Ensemble 15-49":
        r["population"] = r["population"].replace("15-49", "15-64")
    if v.startswith("Ensemble"):
        r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total",
                 geography="Total country", age_group=v.split()[1])
    else:
        r.update(breakdown="age", breakdown_label="Groupe d'âges", geography="Total country",
                 age_group=r["breakdown_value"])
    return r


def parse_records(local_path: str) -> list[dict]:
    pages = read_pages(local_path)
    recs: list[dict] = []
    for spec in SPECS:
        for r in parse_table(pages, spec, HEADINGS, WRAPPED):
            if r["table_ref"] == "Table 12.3" and r["breakdown"] == "size_at_birth":
                continue         # 5-year rates (footnote) in a 10-year table
            if r["table_ref"] in _AGE_64:
                r = _age_64(r)
            if r["table_ref"] == "Table 11.3":
                if r["breakdown_value"] in ("0–5", "0-5"):
                    r.update(breakdown="total", breakdown_label="Total",
                             breakdown_value="Total", age_group="0-5 months")
                elif r["breakdown_value"] not in _EBF_AGES:
                    continue
            if r["breakdown"] != "total":
                # a label wrapped after a hyphen or slash keeps a stray space:
                # "Ogooué-Maritime (sans Port- Gentil)" -> "(sans Port-Gentil)"
                r["breakdown_value"] = _UNWRAP.sub(r"\1", r["breakdown_value"])
                if r["breakdown"] == "region":
                    r["geography"] = r["breakdown_value"]
            if _GLUED_INSIDE.search(r["breakdown_value"]):
                raise ValueError(f"{r['table_ref']}: numbers inside label {r['breakdown_value']!r}")
            recs.append(r)
    return recs + _direct(pages)


def parse(local_path: str):
    return to_frame(parse_records(local_path), SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"gabon_dhs_2019": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Gabon", "gabon_dhs_2019_final_report.pdf")
CHECKS = {
    ("health_insurance_coverage", "Women age 15-49"): 46.6,
    ("health_insurance_coverage", "Men age 15-49"): 60.0,
    ("contraceptive_prevalence_modern", "Currently married women age 15-49"): 17.3,
    ("fp_demand_satisfied_modern", "Currently married women age 15-49"): 29.7,
    ("anc_skilled_provider", _WOMEN_5Y): 97.1,
    ("anc_4plus_visits", _WOMEN_5Y): 77.8,
    ("facility_delivery", _BIRTHS_5Y): 95.1,
    ("skilled_birth_attendance", _BIRTHS_5Y): 95.2,
    ("postnatal_check_mother_2days", _WOMEN_2Y): 73.1,
    ("low_birth_weight", "Live births in the 5 years preceding the survey with a reported birth weight"): 14.0,
    ("vaccination_dtp3", "Children age 12-23 months"): 68.3,
    ("fully_vaccinated_basic", "Children age 12-23 months"): 44.4,
    ("anaemia_children", "Children age 6-59 months tested for anaemia"): 68.3,
    ("anaemia_women", "Women age 15-49 tested for anaemia"): 64.9,
    ("itn_household_ownership", "Households"): 21.4,
    ("itn_use_children", "Children under age 5 who stayed in the household the night before the survey"): 19.0,
    ("neonatal_mortality_rate", "Births in the 5-year period preceding the survey"): 18.0,
    ("maternal_mortality_ratio", "Live births in the 7 years preceding the survey"): 399.0,
}
