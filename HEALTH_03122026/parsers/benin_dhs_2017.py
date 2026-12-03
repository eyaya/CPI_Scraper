"""Benin DHS 2017-18 final report (INSAE, now INStaD, with ICF) -> tidy health rows.

Source: "Enquête Démographique et de Santé au Bénin 2017-2018" (EDSB-V, the
fifth EDS), INSAE's own file on its former domain insae-bj.org
(images/docs/insae-statistiques/enquetes-recensements/EDS/2017-2018/
1.Benin_EDSBV_Rapport_final.pdf), retrieved from a Wayback `id_` capture (see
sources/benin.yaml). French-language report, DHS-7 layout. Fieldwork November
2017 - February 2018, so period = 2017, reference_period = "2017/18".

Geography: 12 départements (Alibori ... Zou) printed under "Département" ->
breakdown `region`. Littoral is the city of Cotonou, so it repeats the
"Cotonou" row of the residence block (both kept as printed). Residence is
printed as Cotonou / Autres villes / Ensemble urbain / Rural.

NOT IN THIS ROUND'S REPORT: HIV prevalence (no HIV testing in EDSB-V; chapter
13 covers knowledge/behaviour only); health insurance coverage (Tables 3.9.1 /
3.9.2 print each scheme and "Aucune" but no "any insurance" column, and
nothing is derived); ANC 8+ and stillbirth blocks (DHS-7). ANC 4+ (Table 8.2)
is printed by residence only.

Workarounds kept in this module (the shared engine is unchanged):
* Pages carry the chapter name as a VERTICAL sidebar ("Planification
  familiale", "Nutrition des enfants et des femmes"); its words land inside
  table lines ("Planification Tableau 7.4.1", "des <6"). After
  read_pdf_lines(lang="fr"), any page with text in a second writing direction
  is rebuilt from PyMuPDF words minus the minority-direction lines.
* "À suivre…" at the foot of a split table becomes a "Note :" line, so it
  ends the page like a note.
* Table 8.2 is transposed (rows = visit counts, columns = Cotonou / Autres
  villes / Ensemble urbain / Rural / Ensemble): its "4+" line is read directly.
* MMR (Table 15.5) is a one-line statement "Rapport de mortalité maternelle
  (RMM) 391 IC : (299, 484)": read directly, 7-year period.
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

SURVEY = "Benin DHS 2017"
REFERENCE_PERIOD = "2017/18"
PERIOD = "2017"

HEADINGS = {
    "département": "region",
    "âge de la mère à la naissance de l'enfant": "mother_age",
    "intervalle intergénésique en mois": "birth_interval",
    "intervalle intergénésique": "birth_interval",
    "grosseur à la naissance": "size_at_birth",
    "interview de la mère": "mother_interview_status",
    "état nutritionnel de la mère": "mother_nutritional_status",
    "sexe de l'enfant": "sex",
    "nombre de visites prénatales": "anc_visits",
    "statut d'emploi": "employment",
    "état de grossesse": "maternity_status",
    "statut de tabagisme": "smoking_status",
    "groupe d'âges": "age",
    "lieu d'accouchement": "place_of_delivery",
    "statut tabagique de la mère": "smoking_status",
    "carnet de vaccination": "vaccination_card",
    "utilisation de cigarettes": "smoking_status",
    "age en mois": "age",
    "utilise un diu": "using_iud",
    "maternité": "maternity_status",
    "nombre d'enfants déjà nés": "children_ever_born",
    "combustible pour cuisiner": "cooking_fuel",
    "statut tabagique actuel de la mère": "smoking_status",
}
WRAPPED = {"secondaire 2d cycle", "en surpoids/ obèse", "pas de repas préparé dans le", "secondaire 2d cycle ou", "moyen ou plus gros que la",
           "moyen ou plus gros", "mère non interviewée", "mère non interviewée et",
           "mère non interviewée et ne vivant", "mère non interviewée mais"}

_WOMEN_5Y = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_WOMEN_2Y = "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)"
_BIRTHS_5Y = "Live births in the 5 years preceding the survey"
_U5 = "Children under age 5 (de facto, measured)"
_CPR = {
    "FEMMES ACTUELLEMENT EN UNION": "Currently married women age 15-49",
    "FEMMES NON EN UNION SEXUELLEMENT ACTIVES": "Sexually active unmarried women age 15-49",
}
# Header end: the LAST header line "sociodémographique <column words>". The
# engine default also matches captions that wrap onto a line starting
# "caractéristiques sociodémographiques, EDSB-V ...", which cuts the header short.
_HDR = r"^sociod[ée]mographique(\s|$)"
_DEMO = r"^d[ée]mographique(\s|$)|^sociod[ée]mographique(\s|$)"

SPECS = [
    # Any, Any modern, IUD, Inj, Impl, Pill, M.condom, SDM, Other modern, Any trad, Rhythm,
    # Withdrawal, Other, Not using, Total, N
    TableSpec("7.4.1", "Utilisation actuelle de la contraception", 16,
              [Col(0, "contraceptive_prevalence_any", 15),
               Col(1, "contraceptive_prevalence_modern", 15)],
              sections=_CPR, sex="female", age_group="15-49"),
    # Unmet (spacing, limiting, total), Met (x3), Demand (x3), N, % satisfied, % satisfied modern
    TableSpec("7.11.1", "Besoins et demande en matière de planification familiale parmi", 12,
              [Col(11, "fp_demand_satisfied_modern", 9)],
              population="Currently married women age 15-49", sex="female", age_group="15-49"),
    # Doctor, Nurse/midwife, Aide-soignante, CHW, TBA, Matrone, Other, No ANC, Total, % skilled, N
    TableSpec("8.1", "Soins prénatals", 11,
              [Col(9, "anc_skilled_provider", 10)],
              population=_WOMEN_5Y, sex="female", age_group="15-49"),
    # Public, Private, Home, Other, Total, % in facility, N births
    TableSpec("8.5", "Lieu de l", 7,
              [Col(5, "facility_delivery", 6)], population=_BIRTHS_5Y),
    # Doctor, Nurse/midwife, Aide-soignante, TBA, Matrone, Relative/other, No one, Total,
    # % skilled, % skin-to-skin, N births
    TableSpec("8.6", "Assistance au cours de l", 11,
              [Col(8, "skilled_birth_attendance", 10)], population=_BIRTHS_5Y),
    # <4h, 4-23h, 1-2d, 3-6d, 7-41d, DK/missing, No PNC, Total, % PNC in 2 days, N women
    TableSpec("8.9", "Moment où le premier examen postnatal a été dispensé à la mère", 10,
              [Col(8, "postnatal_check_mother_2days", 9)],
              population=_WOMEN_2Y, sex="female", age_group="15-49"),
    # <1h, 1-3h, 4-23h, 1-2d, 3-6d, DK/missing, No PNC, Total, % PNC in 2 days, N births
    TableSpec("8.11", "Moment où le premier examen postnatal a été dispensé au nouveau", 10,
              [Col(8, "postnatal_check_newborn_2days", 9)],
              population="Most recent live births in the 2 years preceding the survey"),
    # Size: very small, smaller, average+, DK, Total; % with reported weight, N births;
    # % < 2.5 kg, N births with reported weight
    TableSpec("9.1", "Taille et poids de l", 9,
              [Col(7, "low_birth_weight", 8)],
              population="Live births in the 5 years preceding the survey with a reported birth weight"),
    # BCG, DTC-HepB-Hib 1-3, Polio 0-3, Pneumo 1-3, Measles, All basic, Yellow fever,
    # All age-appropriate, None, N(12-23m) | All age-appropriate (24-35m), N(24-35m)
    TableSpec("9.3", "Vaccinations par caractéristique", 19,
              [Col(3, "vaccination_dtp3", 16), Col(11, "vaccination_mcv1", 16),
               Col(12, "fully_vaccinated_basic", 16), Col(14, "fully_vaccinated_national", 16)],
              population="Children age 12-23 months", age_group="12-23 months"),
    # % ARI symptoms, N children, % care sought, % same/next day, N with ARI
    TableSpec("9.5", "Prévalence et traitement des symptômes d", 5,
              [Col(2, "ari_care_sought", 4)],
              population="Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # ORS, RHF, ORS or RHF, Zinc, ORS+zinc, ORS or fluids, ORT, CF+ORT, Antibiotic, Antimotility,
    # IV, Home remedy/other, Missing, No treatment, N with diarrhoea
    TableSpec("9.9", "Thérapie de Réhydratation", 15,
              [Col(0, "diarrhoea_ors", 14), Col(3, "diarrhoea_zinc", 14),
               Col(4, "diarrhoea_ors_zinc", 14)],
              population="Children under age 5 with diarrhoea in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # % any net, % ITN, avg nets, avg ITNs, N hh, % 1 net/2 persons any, ITN, N hh
    TableSpec("10.1", "Possession de moustiquaires par les ménages", 8,
              [Col(1, "itn_household_ownership", 4)], population="Households"),
    # % any net, % ITN, N children | in hh with ITN: % ITN, N | 6-59m in hh with ITN: % ITN, N
    TableSpec("10.8", "Utilisation des moustiquaires par les enfants", 7,
              [Col(1, "itn_use_children", 2)],
              population="Children under age 5 who stayed in the household the night before the survey",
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
    TableSpec("11.12", "Prévalence de l", 5,
              [Col(0, "anaemia_women", 4)],
              population="Women age 15-49 tested for anaemia", sex="female", age_group="15-49"),
    # NN, PNN, 1q0, 4q1, 5q0 (no CI printed)
    TableSpec("12.1", "Quotients de mortalité des enfants de moins de 5 ans", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 5-year period indicated",
              header_end=r"^l.enquête\b",
              default_breakdown=("years_preceding_survey", "Nombre d'années avant l'enquête")),
    TableSpec("12.2", "Quotients de mortalité des enfants sur une période de 5 ans", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 5-year period preceding the survey", header_end=_DEMO),
    TableSpec("12.3", "Quotients de mortalité des enfants sur une période de 10 ans", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 10-year period preceding the survey", header_end=_DEMO,
              paren_flag="based on 250-499 unweighted person-years of exposure"),
]

_SUIVRE = re.compile(r"^(?:à|\W)?\s?suivre\W*$", re.I)
for _s in SPECS:
    if _s.header_end == TableSpec.header_end:
        _s.header_end = _HDR

_UNWRAP = re.compile(r"(?<=[^\W\d_]|\d)([-/–]) (?=\S)")
_GLUED_INSIDE = re.compile(r"(^|\s)\d+\.\d+(\s|$)")   # a decimal inside a row label
_EBF_AGES = {"0-1", "2-3", "4-5"}
_MMR_RE = re.compile(r"^Rapport de mortalité maternelle \(RMM\)\d?\s+(\d+)\s+IC\s*:\s*\((\d+),\s*(\d+)\)")
_ANC4_RE = re.compile(r"^4\+ ([\d.]+) ([\d.]+) ([\d.]+) ([\d.]+) ([\d.]+)$")
_ANC4_COLS = ["Cotonou", "Autres villes", "Ensemble urbain", "Rural", None]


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
    """ANC 4+ (transposed Table 8.2) and MMR (Table 15.5) read off their lines."""
    extra = []
    for lines in pages:
        table = None
        for l in lines:
            m = re.match(r"^Tableau (\d+\.\d+(?:\.\d+)?)\s", l)
            if m:
                table = m.group(1)
            if table == "15.5" and (m := _MMR_RE.match(l)):
                extra.append(_rec("maternal_mortality_ratio",
                                  "Live births in the 7 years preceding the survey",
                                  float(m.group(1)), "Table 15.5", "T15.5:mmr",
                                  unit="per_100000_live_births", sex="female",
                                  ci=(float(m.group(2)), float(m.group(3)))))
            if table == "8.2" and (m := _ANC4_RE.match(l)):
                for v, col in zip(m.groups(), _ANC4_COLS):
                    bd = ("residence", "Résidence", col) if col else None
                    extra.append(_rec("anc_4plus_visits", _WOMEN_5Y, float(v), "Table 8.2",
                                      "T8.2:4+", sex="female", age_group="15-49", breakdown=bd))
    topics = sorted(r["topic"] for r in extra)
    if topics != ["anc_4plus_visits"] * 5 + ["maternal_mortality_ratio"]:
        raise ValueError(f"Table 8.2 / 15.5 direct reads failed: {topics}")
    return extra


def parse_records(local_path: str) -> list[dict]:
    pages = read_pages(local_path)
    recs: list[dict] = []
    for spec in SPECS:
        for r in parse_table(pages, spec, HEADINGS, WRAPPED):
            if r["table_ref"] == "Table 11.3":
                if r["breakdown_value"] == "0-5":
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


PARSERS = {"benin_dhs_2017": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Benin", "benin_dhs_2017_final_report.pdf")
CHECKS = {
    ("stunting", _U5): 32.2,
    ("wasting", _U5): 5.0,
    ("underweight", _U5): 16.8,
    ("contraceptive_prevalence_modern", "Currently married women age 15-49"): 12.4,
    ("fp_demand_satisfied_modern", "Currently married women age 15-49"): 25.9,
    ("anc_4plus_visits", _WOMEN_5Y): 52.1,
    ("anc_skilled_provider", _WOMEN_5Y): 83.2,
    ("facility_delivery", _BIRTHS_5Y): 83.9,
    ("skilled_birth_attendance", _BIRTHS_5Y): 78.1,
    ("anaemia_children", "Children age 6-59 months tested for anaemia"): 71.5,
    ("anaemia_women", "Women age 15-49 tested for anaemia"): 57.7,
    ("itn_household_ownership", "Households"): 91.5,
    ("itn_use_children", "Children under age 5 who stayed in the household the night before the survey"): 76.3,
    ("maternal_mortality_ratio", "Live births in the 7 years preceding the survey"): 391.0,
    ("neonatal_mortality_rate", "Births in the 5-year period preceding the survey"): 30.0,
}
