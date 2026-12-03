"""Benin DHS 2011-12 final report (INSAE, now INStaD, with ICF) -> tidy health rows.

Source: "Enquête Démographique et de Santé (EDSB-IV) 2011-2012" (the fourth
EDS of Benin), INSAE with ICF International, INSAE's own file on its former
domain insae-bj.org (files/enquetes-recensements/eds/
EDS_2012_Rapport_final-11-15-2013.pdf), retrieved from a Wayback `id_` capture
(see sources/benin_dhs_2011.yaml). French-language report, DHS-6 layout.
Fieldwork December 2011 - March 2012, so period = 2011, reference_period =
"2011/12".

Geography: 12 départements printed under "Département" -> breakdown `region`
(Littoral = Cotonou, so it repeats the "Cotonou" residence row; both kept).
Residence is printed as Cotonou / Autres villes / Ensemble urbain / Rural.

HIV: blood was tested. Tables 14.3 (age) and 14.4 (socio-economic: residence,
département, education, wealth, ethnicity, religion, employment) print women,
men and both sexes 15-49; men are tested to 64, so each table ends "Ensemble
15-49" (the national row), "50-64" and "Ensemble 15-64" (men only). The
national rows are taken from 14.4; 14.3 keeps its age rows (50-64 as men age
15-64). Table 14.5 (marital status, pregnancy, ...) is not read.

NOT IN THIS ROUND'S REPORT: child anthropometry (stunting / wasting /
overweight / underweight: the report states the height/weight data failed
quality checks and prints no child nutritional-status table); maternal
mortality (no sibling-survival chapter); health insurance (Table 3.8 prints
each scheme and "Aucune" but no "any insurance" column); ORS+zinc (Table 9.8
prints ORS and zinc separately); "all age-appropriate vaccinations" (DHS-6);
a 5-year neonatal mortality by background (12.2 / 12.3 are 10-year tables:
the 5-year national rate is the 0-4 row of Table 12.1). ANC 4+ (Table 8.2) is
printed by residence only.

Workarounds kept in this module (the shared engine is unchanged):
* Landscape tables are drawn SIDEWAYS on unrotated pages (text direction
  bottom-to-top); read_pdf_lines then reads them column by column. After
  read_pdf_lines(lang="fr"), such pages are rebuilt from PyMuPDF words turned
  back to reading order, and any vertical chapter sidebar is dropped.
* "Tableau12.2" is printed without a space; a footnote marker alone on a line
  ("1" / "Calculé par ...") is joined to its text so it ends the table.
* A group heading wrapped over two lines ("Quintiles de bien-" / "être
  économique") is joined; a row whose two-line label is printed around its
  numbers ("Ne fume pas des" / numbers / "cigarettes N") is rebuilt.
* Table 8.2 is transposed (rows = visit counts, columns = Cotonou / Autres
  villes / Ensemble urbain / Rural / Ensemble): its "4+" line is read directly.
* Table 11.2 (breastfeeding by age) has no background breakdown: the 0-1, 2-3,
  4-5 month rows are kept as age rows and the 0-5 row is the national figure.

Indices are 0-based among the row's numeric columns; each comment lists the
printed header order.
"""
from __future__ import annotations

import re
from collections import Counter

from .dhs_report import HEADINGS as ENGINE_HEADINGS
from .dhs_report import Col, TableSpec, _FR_DECIMAL, _group_lines, _norm_heading, parse_table, read_pdf_lines, to_frame

SURVEY = "Benin DHS 2011"
REFERENCE_PERIOD = "2011/12"
PERIOD = "2011"

HEADINGS = {
    "taille à la naissance": "size_at_birth",
    "consommation de tabac/ cigarettes": "smoking_status",
    "grossesse/allaitement": "maternity_status",
    "effectif d'enfants nés vivants": "children_ever_born",
    "age (en années)": "age",
    "type de diarrhée": "diarrhoea_type",
    "consommation de tabac/ cigarettes par le mère": "smoking_status",
    "état nutritionnel de la mère": "mother_nutritional_status",
    "interview de la mère": "mother_interview_status",
    "utilisation de cigarettes": "smoking_status",
    "statut tabagique actuel de la mère": "smoking_status",
    "combustible pour cuisiner": "cooking_fuel",
    "lieu d'accouchement": "place_of_delivery",
    "département": "region",
    "age de la mère à la naissance": "mother_age",
    "age de la mère à la naissance de l'enfant": "mother_age",
    "âge de la mère à la naissance de l'enfant": "mother_age",
    "age en mois": "age",
    "groupe d'âges": "age",
    "intervalle avec la naissance précédente": "birth_interval",
    "intervalle intergénésique": "birth_interval",
    "intervalle intergénésique en mois": "birth_interval",
    "grosseur à la naissance": "size_at_birth",
    "sexe de l'enfant": "sex",
    "carnet de vaccination": "vaccination_card",
    "nombre de visites prénatales": "anc_visits",
    "maternité": "maternity_status",
    "nombre d'enfants déjà nés": "children_ever_born",
    "utilise un diu": "using_iud",
    "statut tabagique de la mère": "smoking_status",
    "ethnie": "ethnicity",
    "religion": "religion",
    "emploi (durant les 12 derniers mois)": "employment",
}
WRAPPED = {"secondaire 2d cycle", "secondaire 2d cycle ou", "secondaire 2nd cycle",
           "secondaire 2nd cycle ou", "mère non interviewée"}

_WOMEN_5Y = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_WOMEN_2Y = "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)"
_BIRTHS_5Y = "Live births in the 5 years preceding the survey"
_HIV = {"female": "Women age 15-49 tested for HIV", "male": "Men age 15-49 tested for HIV",
        "total": "Women and men age 15-49 tested for HIV"}
_HIV_MEN_64 = "Men age 15-64 tested for HIV"
# Header end: the LAST header line "[Caractéristique] sociodémographique <column
# words>". The engine default also matches captions that wrap onto a line
# starting "caractéristiques sociodémographiques, EDSB-IV ...".
_HDR = r"^(caract[ée]ristiques?\s+)?sociod[ée]mographiques?(?!\s*,|\s+EDS)(\s|$)"


def _hiv(table, title, **kw):
    """Women / men / both sexes 15-49: % HIV positive and number tested."""
    return [TableSpec(table, title, 6, [Col(2 * i, "hiv_prevalence", 2 * i + 1)],
                      population=_HIV[sex], sex=sex, age_group="15-49", **kw)
            for i, sex in enumerate(("female", "male", "total"))]


SPECS = [
    # Any, Any modern, F.ster, Pill, IUD, Inj, Impl, M.condom, LAM, Other modern, Any trad,
    # Rhythm, Withdrawal, Other, Not using, Total, N (currently married women only)
    TableSpec("7.4", "Utilisation actuelle de la contraception par", 17,
              [Col(0, "contraceptive_prevalence_any", 16),
               Col(1, "contraceptive_prevalence_modern", 16)],
              population="Currently married women age 15-49", sex="female", age_group="15-49"),
    # Unmet (spacing, limiting, total), Met (x3), Demand (x3), % satisfied, % satisfied modern, N
    TableSpec("7.10.1", "Besoins en matière de planification familiale des femmes actuellement", 12,
              [Col(10, "fp_demand_satisfied_modern", 11)],
              population="Currently married women age 15-49", sex="female", age_group="15-49"),
    # Doctor, Nurse/midwife, Skilled (sum), Aide/assistant midwife, CHW, TBA, Matrone, Other,
    # Missing, No ANC, Total, % trained provider, N
    TableSpec("8.1", "Soins prénatals", 13,
              [Col(11, "anc_skilled_provider", 12)],
              population=_WOMEN_5Y, sex="female", age_group="15-49"),
    # Public, Private, Home, Other, Missing, Total, % in facility, N births
    TableSpec("8.6", "Lieu de l", 8,
              [Col(6, "facility_delivery", 7)], population=_BIRTHS_5Y),
    # Doctor, Midwife, Aide/assistant, TBA, Matrone, Relative/other, No one, Total, % trained,
    # % caesarean, N births
    TableSpec("8.7", "Assistance durant l", 11,
              [Col(8, "skilled_birth_attendance", 10)], population=_BIRTHS_5Y),
    # <4h, 4-23h, 1-2d, 3-6d, 7-41d, DK/missing, No PNC, Total, % PNC in 2 days, N women
    TableSpec("8.8", "Moment où les premiers soins postnatals ont été dispensés à la mère", 10,
              [Col(8, "postnatal_check_mother_2days", 9)],
              population=_WOMEN_2Y, sex="female", age_group="15-49"),
    # <1h, 1-3h, 4-23h, 1-2d, 3-6d, DK/missing, No PNC in 2 days, Total, % PNC in 2 days, N
    TableSpec("8.10", "Moment où les premiers soins postnatals ont été dispensés au nouveau", 10,
              [Col(8, "postnatal_check_newborn_2days", 9)],
              population="Most recent live births in the 2 years preceding the survey"),
    # % with reported weight, <2.5 kg, 2.5+ kg, Total, N with weight | size: very small,
    # smaller, average+, DK, Total, N births
    TableSpec("9.1", "Taille et poids de l", 11,
              [Col(1, "low_birth_weight", 4)],
              population="Live births in the 5 years preceding the survey with a reported birth weight"),
    # BCG, DTCoq 1-3, Polio 0-3, Measles, All basic, None, HepB-Hib 1-3, Vitamin A,
    # Yellow fever, % card seen, N
    TableSpec("9.3", "Vaccinations selon certaines", 18,
              [Col(3, "vaccination_dtp3", 17), Col(8, "vaccination_mcv1", 17),
               Col(9, "fully_vaccinated_basic", 17)],
              population="Children age 12-23 months", age_group="12-23 months"),
    # % ARI symptoms, N children, % care sought, % antibiotics, N with ARI
    TableSpec("9.5", "Prévalence et traitement des symptômes d", 5,
              [Col(2, "ari_care_sought", 4)],
              population="Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # Care sought, ORS, RHF, ORS or RHF, Fluids increased, ORT or fluids, Antibiotic,
    # Antimotility, Zinc, Home remedy/other, Missing, No treatment, N with diarrhoea
    TableSpec("9.8", "Traitement de la diarrhée", 13,
              [Col(1, "diarrhoea_ors", 12), Col(8, "diarrhoea_zinc", 12)],
              population="Children under age 5 with diarrhoea in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # % any net, % ITN, % LLIN, avg nets, avg ITN, avg LLIN, N hh, % 1 net/2 any, ITN, LLIN, N hh
    TableSpec("10.1", "Possession de moustiquaires par les ménages", 11,
              [Col(1, "itn_household_ownership", 6)], population="Households"),
    # % any net, % ITN, % LLIN, % ITN or IRS, N children | in hh with ITN: % ITN, N
    TableSpec("10.5", "Utilisation des moustiquaires par les enfants", 7,
              [Col(1, "itn_use_children", 4)],
              population="Children under age 5 who stayed in the household the night before the survey",
              age_group="0-59 months"),
    # Not bf, Exclusive, +water, +non-milk, +other milk, +complementary, Total, % currently bf,
    # N youngest <2 living with mother, % bottle, N all children <2
    TableSpec("11.2", "Type d", 11,
              [Col(1, "exclusive_breastfeeding", 8)],
              population="Youngest children age 0-5 months living with their mother",
              header_end=r"^Age en mois\b", default_breakdown=("age", "Age en mois")),
    # Any, mild, moderate, severe, N
    TableSpec("11.6", "Prévalence de l", 5,
              [Col(0, "anaemia_children", 4)],
              population="Children age 6-59 months tested for anaemia", age_group="6-59 months"),
    TableSpec("11.10", "Prévalence de l", 5,
              [Col(0, "anaemia_women", 4)],
              population="Women age 15-49 tested for anaemia", sex="female", age_group="15-49"),
    # NN, PNN, 1q0, 4q1, 5q0 (no CI printed)
    TableSpec("12.1", "Quotients de mortalité des enfants de moins de 5 ans", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 5-year period indicated",
              header_end=r"^précédé l.enquête \(NN\)",
              default_breakdown=("years_preceding_survey", "Nombre d'années ayant précédé l'enquête")),
    TableSpec("12.2", "Quotients de mortalité des enfants selon certaines caractéristiques socio", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 10-year period preceding the survey",
              header_end=r"^socio-économique\b",
              paren_flag="based on 250-499 unweighted person-months of exposure"),
    TableSpec("12.3", "Quotients de mortalité des enfants selon certaines caractéristiques démo", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 10-year period preceding the survey",
              header_end=r"^démographique\b",
              paren_flag="based on 250-499 unweighted person-months of exposure"),
    *_hiv("14.3", "Prévalence du VIH selon l", header_end=r"^Groupe d.âges VIH",
          default_breakdown=("age", "Groupe d'âges")),
    *_hiv("14.4", "Prévalence du VIH selon certaines caractéristiques socio", header_end=r"^socio-économique\b"),
]

for _s in SPECS:
    if _s.header_end == TableSpec.header_end:
        _s.header_end = _HDR

_SUIVRE = re.compile(r"^(?:à|\W)?\s?suivre\W*$", re.I)
_UNWRAP = re.compile(r"(?<=[^\W\d_]|\d)([-/–]) (?=\S)")
_GLUED_INSIDE = re.compile(r"(^|\s)\d+\.\d+(\s|$)")   # a decimal inside a row label
_EBF_AGES = {"0-1", "2-3", "4-5"}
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
    """ANC 4+ read off the transposed Table 8.2."""
    extra = []
    for lines in pages:
        table = None
        for l in lines:
            m = re.match(r"^Tableau (\d+\.\d+(?:\.\d+)?)\s", l)
            if m:
                table = m.group(1)
            if table == "8.2" and (m := _ANC4_RE.match(l)):
                for v, col in zip(m.groups(), _ANC4_COLS):
                    bd = ("residence", "Milieu de résidence", col) if col else None
                    extra.append(_rec("anc_4plus_visits", _WOMEN_5Y, float(v), "Table 8.2",
                                      "T8.2:4+", sex="female", age_group="15-49", breakdown=bd))
    if len(extra) != 5:
        raise ValueError(f"Table 8.2 direct read failed: {len(extra)} rows")
    return extra


def _hiv_rows(r: dict) -> dict | None:
    """'Ensemble 15-49' is the national row; '50-64' / 'Ensemble 15-64' are men
    age 15-64 (the women and both-sexes cells there are na)."""
    v = r["breakdown_value"].replace("–", "-")
    if v == "Ensemble 15-49":
        if r["table_ref"] != "Table 14.4":
            return None
        r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total",
                 geography="Total country")
    elif v == "Ensemble 15-64":
        if r["table_ref"] != "Table 14.4":
            return None
        r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total",
                 geography="Total country", population=_HIV_MEN_64, age_group="15-64")
    elif v == "50-64":
        if r["table_ref"] != "Table 14.3":
            return None
        r.update(breakdown="age", breakdown_label="Groupe d'âges", population=_HIV_MEN_64,
                 age_group="50-64", geography="Total country")
    return r


def parse_records(local_path: str) -> list[dict]:
    pages = read_pages(local_path)
    recs: list[dict] = []
    for spec in SPECS:
        for r in parse_table(pages, spec, HEADINGS, WRAPPED):
            if r["table_ref"] == "Table 11.2":
                if r["breakdown_value"] == "0-5":
                    r.update(breakdown="total", breakdown_label="Total",
                             breakdown_value="Total", age_group="0-5 months")
                elif r["breakdown_value"] not in _EBF_AGES:
                    continue
            if r["table_ref"] == "Table 12.3" and r["breakdown"] == "size_at_birth":
                continue         # 5-year rates (footnote) in a 10-year table
            if r["topic"] == "hiv_prevalence" and (r := _hiv_rows(r)) is None:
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


PARSERS = {"benin_dhs_2011": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Benin", "benin_dhs_2011_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_modern", "Currently married women age 15-49"): 7.9,
    ("contraceptive_prevalence_any", "Currently married women age 15-49"): 12.9,
    ("fp_demand_satisfied_modern", "Currently married women age 15-49"): 17.4,
    ("anc_skilled_provider", _WOMEN_5Y): 85.8,
    ("anc_4plus_visits", _WOMEN_5Y): 58.2,
    ("facility_delivery", _BIRTHS_5Y): 86.9,
    ("skilled_birth_attendance", _BIRTHS_5Y): 84.1,
    ("vaccination_dtp3", "Children age 12-23 months"): 73.7,
    ("fully_vaccinated_basic", "Children age 12-23 months"): 47.6,
    ("anaemia_children", "Children age 6-59 months tested for anaemia"): 58.3,
    ("anaemia_women", "Women age 15-49 tested for anaemia"): 41.4,
    ("itn_household_ownership", "Households"): 79.8,
    ("itn_use_children", "Children under age 5 who stayed in the household the night before the survey"): 69.7,
    ("hiv_prevalence", _HIV["female"]): 1.4,
    ("hiv_prevalence", _HIV["male"]): 1.0,
    ("hiv_prevalence", _HIV["total"]): 1.2,
    ("hiv_prevalence", _HIV_MEN_64): 0.9,
}
