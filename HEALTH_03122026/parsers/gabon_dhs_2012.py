"""Gabon DHS 2012 final report (DGS, with ICF) -> tidy health rows.

Source: "Enquête Démographique et de Santé 2012" (EDSG-II, the second EDS of
Gabon), Direction Générale de la Statistique (DGS, now INSTAT Gabon) with the
ministries of Economy and Health and ICF International, final report April 2013. No copy on an NSO domain could be
found (stat-gabon.org, the DGS site of the time, never hosted it - its
Wayback PDF captures are yearbooks and bulletins only - and instatgabon.org
lists only the 2019-21 round), so the file is the DHS Program (ICF) copy
FR276 as a FALLBACK (see sources/gabon_dhs_2012.yaml). French-language
report, DHS-6 layout. Fieldwork January - May 2012, so period = 2012,
reference_period = "2012".

Geography: "Province" prints 10 rows - Libreville/Port-Gentil together, then
Estuaire (sans Libreville) ... Woleu-N'tem -> breakdown `region`. Tables also
print "Région" (Nord, Est, Ouest, Sud, Libreville/Port-Gentil: survey
groupings of provinces) -> breakdown `zone`. Residence: Libreville/Port-
Gentil, Autres villes, Ensemble urbain, Rural.

HIV: blood was tested (women 15-49, men 15-59). Tables 16.3 (age) and 16.4
(socio-economic: residence, province, region, education, wealth, ethnicity,
...) print women, men and both sexes 15-49 and end "Ensemble 15-49" (the
national row), "50-59" and "Ensemble 15-59" (men only). National rows are
taken from 16.4; 16.3 keeps its age rows (50-59 as men age 15-59).

NOT IN THIS ROUND'S REPORT: health insurance (no table); zinc and ORS+zinc
(Table 10.8 has no zinc column); "all age-appropriate vaccinations" (DHS-6;
the "all vaccines incl. yellow fever, hepatitis B and Hib" column is not
mapped); a 5-year neonatal mortality by background (13.2 / 13.3 are 10-year
tables: the 5-year national rate is the 0-4 row of Table 13.1). ANC 4+
(Table 9.2) is printed by residence only. ARI care sought (Table 10.5)
counts advice/treatment from a health facility, provider OR PHARMACY, as
printed.

Workarounds kept in this module (the shared engine is unchanged):
* Landscape tables drawn sideways on unrotated pages are turned back and
  vertical chapter sidebars dropped, after read_pdf_lines(lang="fr").
* A footnote marker alone on a line makes its text a "Note :" line; "na-"
  (not applicable) is read as "na"; a group heading wrapped over two lines is
  joined; a row whose two-line label is printed around its numbers is rebuilt.
* Table 9.2 is transposed: its "4+" line is read directly.
* MMR: Table 14.3 prints "Rapport de mortalité maternelle (RMM) 316" (7-year
  period, 0-6 years before the survey); its 95% interval 178-454 is printed in
  Appendix Table B.15 (R-2SE, R+2SE) and attached.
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

SURVEY = "Gabon DHS 2012"
REFERENCE_PERIOD = "2012"
PERIOD = "2012"

HEADINGS = {
    "visites prénatales": "anc_visits",
    "visite prénatale": "anc_visits",
    "emploi (durant les 12 derniers mois)": "employment",
    "type de diarrhée": "diarrhoea_type",
    "age (en années)": "age",
    "effectif d'enfants nés vivants": "children_ever_born",
    "grossesse/allaitement": "maternity_status",
    "province": "region",
    "région": "zone",
    "age de la mère à la naissance": "mother_age",
    "âge de la mère à la naissance de l'enfant": "mother_age",
    "age en mois": "age",
    "intervalle avec la naissance précédente": "birth_interval",
    "intervalle intergénésique": "birth_interval",
    "intervalle intergénésique en mois": "birth_interval",
    "grosseur à la naissance": "size_at_birth",
    "taille à la naissance": "size_at_birth",
    "interview de la mère": "mother_interview_status",
    "état nutritionnel de la mère": "mother_nutritional_status",
    "sexe de l'enfant": "sex",
    "lieu d'accouchement": "place_of_delivery",
    "carnet de vaccination": "vaccination_card",
    "statut tabagique de la mère": "smoking_status",
    "maternité": "maternity_status",
    "nombre d'enfants déjà nés": "children_ever_born",
    "utilise un diu": "using_iud",
    "ethnie": "ethnicity",
    "religion": "religion",
}
WRAPPED = {"secondaire 2nd cycle ou", "ogooué maritime (sans", "ogooué maritime (sans port-", "ogooué-maritime (sans port-", "estuaire (sans",
           "moyen ou plus", "mère non", "établissement", "ne sait pas/"}

_WOMEN_5Y = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_WOMEN_2Y = "Women age 15-49 with a live birth in the 2 years preceding the survey (most recent birth)"
_BIRTHS_5Y = "Live births in the 5 years preceding the survey"
_U5 = "Children under age 5 (de facto, measured)"
_HIV = {"female": "Women age 15-49 tested for HIV", "male": "Men age 15-49 tested for HIV",
        "total": "Women and men age 15-49 tested for HIV"}
_HIV_MEN_59 = "Men age 15-59 tested for HIV"
# Header end: the LAST header line "[Caractéristique] sociodémographique <column
# words>". The engine default also matches captions that wrap onto a line
# starting "caractéristiques sociodémographiques, Gabon 2012".
_HDR = r"^(caract[ée]ristiques?\s+)?sociod[ée]mographiques?(?!\s*,|\s+Gabon)(\s|$)"


def _hiv(table, title, **kw):
    """Women / men / both sexes 15-49: % HIV positive and number tested."""
    return [TableSpec(table, title, 6, [Col(2 * i, "hiv_prevalence", 2 * i + 1)],
                      population=_HIV[sex], sex=sex, age_group="15-49", **kw)
            for i, sex in enumerate(("female", "male", "total"))]


SPECS = [
    # Any, Any modern, F.ster, Pill, Inj, M.condom, Other modern, Any trad, Rhythm, Withdrawal,
    # Other, Not using, Total, N (currently married women only)
    TableSpec("7.4", "Utilisation actuelle de la contraception par", 14,
              [Col(0, "contraceptive_prevalence_any", 13),
               Col(1, "contraceptive_prevalence_modern", 13)],
              population="Currently married women age 15-49", sex="female", age_group="15-49"),
    # Unmet (spacing, limiting, total), Met (x3), Demand (x3), % satisfied, % satisfied modern, N
    TableSpec("7.8.1", "Besoins en matière de planification familiale des femmes actuellement", 12,
              [Col(10, "fp_demand_satisfied_modern", 11)],
              population="Currently married women age 15-49", sex="female", age_group="15-49"),
    # Doctor, Nurse/midwife, Assistant nurse, Other, Missing, No ANC, Total, % trained, N women
    TableSpec("9.1", "Soins prénatals", 9,
              [Col(7, "anc_skilled_provider", 8)],
              population=_WOMEN_5Y, sex="female", age_group="15-49"),
    # Public hospital, Other public, Parapublic, Private, Home, Other, Missing, Total,
    # % in facility, N births
    TableSpec("9.5", "Lieu de l", 10,
              [Col(8, "facility_delivery", 9)], population=_BIRTHS_5Y),
    # Doctor, Nurse/midwife, Assistant, Matrone, TBA, Friend/relative/neighbour/other, No one,
    # DK/missing, Total, % trained, % caesarean, N births
    TableSpec("9.8", "Assistance durant l", 12,
              [Col(9, "skilled_birth_attendance", 11)], population=_BIRTHS_5Y),
    # <4h, 4-23h, 1-2d, 3-6d, 7-41d, DK/missing, No PNC, Total, % PNC in 2 days, N women
    TableSpec("9.9", "Moment où les premiers soins postnatals ont été dispensés à la mère", 10,
              [Col(8, "postnatal_check_mother_2days", 9)],
              population=_WOMEN_2Y, sex="female", age_group="15-49"),
    # <1h, 1-3h, 4-23h, 1-2d, 3-6d, DK/missing, No PNC, Total, % PNC in 2 days, N births
    TableSpec("9.11", "Moment où les premiers soins postnatals ont été dispensés au nouveau", 10,
              [Col(8, "postnatal_check_newborn_2days", 9)],
              population="Most recent live births in the 2 years preceding the survey"),
    # % with reported weight, <2.5 kg, 2.5+ kg, Total, N with weight | size: very small,
    # smaller, average+, DK, Total, N births
    TableSpec("10.1", "Taille et poids de l", 11,
              [Col(1, "low_birth_weight", 4)],
              population="Live births in the 5 years preceding the survey with a reported birth weight"),
    # BCG, DTCoq 1-3, Polio 0-3, Measles, All basic, None, Yellow fever, All + YF,
    # HepB 1-3, Hib 1-3, All + YF + HepB + Hib, % card seen, N
    TableSpec("10.3", "Vaccinations selon certaines", 22,
              [Col(3, "vaccination_dtp3", 21), Col(8, "vaccination_mcv1", 21),
               Col(9, "fully_vaccinated_basic", 21)],
              population="Children age 12-23 months", age_group="12-23 months",
              header_end=r"^1 2 3 0 1 2 3 jaune"),
    # % ARI symptoms, N children, % care sought (facility/provider/pharmacy), % antibiotics, N
    TableSpec("10.5", "Prévalence et traitement des symptômes d", 5,
              [Col(2, "ari_care_sought", 4)],
              population="Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # Care sought, ORS, RHF, ORS or RHF, Fluids increased, ORT or fluids, Pills/syrup,
    # Injection, IV, Home remedy/other, No treatment, N with diarrhoea
    TableSpec("10.8", "Traitement de la diarrhée", 12,
              [Col(1, "diarrhoea_ors", 11)],
              population="Children under age 5 with diarrhoea in the 2 weeks preceding the survey",
              age_group="0-59 months"),
    # HAZ: <-3, <-2, mean | WHZ: <-3, <-2, >+2, mean | WAZ: <-3, <-2, >+2, mean | N
    TableSpec("11.1", "État nutritionnel des enfants", 12,
              [Col(1, "stunting", 11), Col(4, "wasting", 11), Col(5, "overweight", 11),
               Col(8, "underweight", 11)],
              population=_U5, age_group="0-59 months"),
    # Not bf, Exclusive, +water, +non-milk, +other milk, +complementary, Total, % currently bf,
    # N youngest <2 living with mother, % bottle, N all children <2
    TableSpec("11.3", "Type d", 11,
              [Col(1, "exclusive_breastfeeding", 8)],
              population="Youngest children age 0-5 months living with their mother",
              header_end=r"^mois\s+allaités", default_breakdown=("age", "Âge en mois")),
    # Any, mild, moderate, severe, N
    TableSpec("11.6", "Prévalence de l", 5,
              [Col(0, "anaemia_children", 4)],
              population="Children age 6-59 months tested for anaemia", age_group="6-59 months"),
    TableSpec("11.10", "Prévalence de l", 5,
              [Col(0, "anaemia_women", 4)],
              population="Women age 15-49 tested for anaemia", sex="female", age_group="15-49"),
    # % any net, % ITN, % LLIN, avg nets, avg ITN, avg LLIN, N hh, % 1 net/2 any, ITN, LLIN, N hh
    TableSpec("12.1", "Possession de moustiquaires par les ménages", 11,
              [Col(1, "itn_household_ownership", 6)], population="Households",
              header_end=r"^socio-économique\s"),
    # % any net, % ITN, % LLIN, % ITN or IRS, N children | in hh with ITN: % ITN, N
    TableSpec("12.5", "Utilisation des moustiquaires par les enfants", 7,
              [Col(1, "itn_use_children", 4)],
              population="Children under age 5 who stayed in the household the night before the survey",
              age_group="0-59 months"),
    # (period) NN, PNN, 1q0, 4q1, 5q0 (no CI printed); row label "0-4 2007-2012"
    TableSpec("13.1", "Quotients de mortalité des enfants de moins de 5 ans", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 5-year period indicated",
              header_end=r"^précédé l.enquête Période",
              default_breakdown=("years_preceding_survey", "Nombre d'années ayant précédé l'enquête")),
    TableSpec("13.2", "Quotients de mortalité des enfants selon certaines caractéristiques socio", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 10-year period preceding the survey",
              header_end=r"^socio-économique\s",
              paren_flag="based on 250-499 unweighted person-months of exposure"),
    TableSpec("13.3", "Quotients de mortalité des enfants selon certaines caractéristiques démo", 5,
              [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")],
              population="Births in the 10-year period preceding the survey",
              header_end=r"^démographique\s",
              paren_flag="based on 250-499 unweighted person-months of exposure"),
    *_hiv("16.3", "Prévalence du VIH selon l", header_end=r"^Groupe d.âges VIH",
          default_breakdown=("age", "Groupe d'âges")),
    *_hiv("16.4", "Prévalence du VIH selon certaines caractéristiques socio", header_end=r"^socio-économique\s"),
]

for _s in SPECS:
    if _s.header_end == TableSpec.header_end:
        _s.header_end = _HDR

_SUIVRE = re.compile(r"^(?:à|\W)?\s?suivre\W*$", re.I)
_UNWRAP = re.compile(r"(?<=[^\W\d_]|\d)([-/–]) (?=\S)")
_GLUED_INSIDE = re.compile(r"(^|\s)\d+\.\d+(\s|$)")   # a decimal inside a row label
_EBF_AGES = {"0-1", "2-3", "4-5"}
_MMR_RE = re.compile(r"^Rapport de mortalité maternelle \(RMM\)\d?\s+(\d+)$")
_MMR_CI_RE = re.compile(r"^Rapport de mortalité maternelle \(RMM\) 2012 (\d+) .* (\d+) (\d+)$")
_ANC4_RE = re.compile(r"^4\+ ([\d.]+) ([\d.]+) ([\d.]+) ([\d.]+) ([\d.]+)$")
_ANC4_COLS = ["Libreville/Port-Gentil", "Autres villes", "Ensemble urbain", "Rural", None]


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
    """ANC 4+ (transposed Table 9.2) and MMR (Table 14.3, CI from Table B.15)."""
    extra, mmr, ci = [], None, None
    for lines in pages:
        table = None
        for l in lines:
            m = re.match(r"^Tableau (\w+\.\d+(?:\.\d+)?)\s", l)
            if m:
                table = m.group(1)
            if table == "14.3" and (m := _MMR_RE.match(l)):
                mmr = float(m.group(1))
            if (m := _MMR_CI_RE.match(l)):
                ci = (float(m.group(1)), float(m.group(2)), float(m.group(3)))
            if table == "9.2" and (m := _ANC4_RE.match(l)):
                for v, col in zip(m.groups(), _ANC4_COLS):
                    bd = ("residence", "Milieu de résidence", col) if col else None
                    extra.append(_rec("anc_4plus_visits", _WOMEN_5Y, float(v), "Table 9.2",
                                      "T9.2:4+", sex="female", age_group="15-49", breakdown=bd))
    if len(extra) != 5 or mmr is None or ci is None or ci[0] != mmr:
        raise ValueError(f"Table 9.2 / 14.3 / B.15 direct reads failed: {len(extra)}, {mmr}, {ci}")
    extra.append(_rec("maternal_mortality_ratio", "Live births in the 7 years preceding the survey",
                      mmr, "Table 14.3", "T14.3:mmr", unit="per_100000_live_births",
                      sex="female", ci=ci[1:]))
    return extra


def _hiv_rows(r: dict) -> dict | None:
    """'Ensemble 15-49' is the national row; '50-59' / 'Ensemble 15-59' are men
    age 15-59 (the women and both-sexes cells there are na). 16.4 glues a
    footnote marker to the age band ("Ensemble 15-491")."""
    v = re.sub(r"^(Ensemble 15-[45]9)1$", r"\1", r["breakdown_value"].replace("–", "-"))
    if v == "Ensemble 15-49":
        if r["table_ref"] != "Table 16.4":
            return None
        r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total",
                 geography="Total country")
    elif v == "Ensemble 15-59":
        if r["table_ref"] != "Table 16.4":
            return None
        r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total",
                 geography="Total country", population=_HIV_MEN_59, age_group="15-59")
    elif v == "50-59":
        if r["table_ref"] != "Table 16.3":
            return None
        r.update(breakdown="age", breakdown_label="Groupe d'âges", population=_HIV_MEN_59,
                 age_group="50-59", geography="Total country")
    return r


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
            if r["table_ref"] == "Table 13.3" and r["breakdown"] == "size_at_birth":
                continue         # 5-year rates (footnote) in a 10-year table
            if r["topic"] == "hiv_prevalence" and (r := _hiv_rows(r)) is None:
                continue
            if r["breakdown"] != "total":
                # a label wrapped after a hyphen or slash keeps a stray space:
                # "Ogooué Maritime (sans Port- Gentil)" -> "(sans Port-Gentil)"
                r["breakdown_value"] = _UNWRAP.sub(r"\1", r["breakdown_value"])
                if r["breakdown"] == "region":
                    r["geography"] = r["breakdown_value"]
            if _GLUED_INSIDE.search(r["breakdown_value"]):
                raise ValueError(f"{r['table_ref']}: numbers inside label {r['breakdown_value']!r}")
            recs.append(r)
    return recs + _direct(pages)


def parse(local_path: str):
    return to_frame(parse_records(local_path), SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"gabon_dhs_2012": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Gabon", "gabon_dhs_2012_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_modern", "Currently married women age 15-49"): 19.4,
    ("contraceptive_prevalence_any", "Currently married women age 15-49"): 31.1,
    ("fp_demand_satisfied_modern", "Currently married women age 15-49"): 33.7,
    ("anc_skilled_provider", _WOMEN_5Y): 94.7,
    ("anc_4plus_visits", _WOMEN_5Y): 77.6,
    ("facility_delivery", _BIRTHS_5Y): 90.2,
    ("skilled_birth_attendance", _BIRTHS_5Y): 90.0,
    ("postnatal_check_mother_2days", _WOMEN_2Y): 58.8,
    ("vaccination_dtp3", "Children age 12-23 months"): 75.0,
    ("fully_vaccinated_basic", "Children age 12-23 months"): 31.6,
    ("anaemia_children", "Children age 6-59 months tested for anaemia"): 60.2,
    ("anaemia_women", "Women age 15-49 tested for anaemia"): 60.6,
    ("itn_household_ownership", "Households"): 36.1,
    ("itn_use_children", "Children under age 5 who stayed in the household the night before the survey"): 38.8,
    ("maternal_mortality_ratio", "Live births in the 7 years preceding the survey"): 316.0,
    ("hiv_prevalence", _HIV["female"]): 5.8,
    ("hiv_prevalence", _HIV["male"]): 2.2,
    ("hiv_prevalence", _HIV["total"]): 4.1,
    ("hiv_prevalence", _HIV_MEN_59): 2.7,
}
