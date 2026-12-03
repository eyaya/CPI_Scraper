"""Benin DHS 2006 final report (INSAE, now INStaD, with Macro International) -> tidy health rows.

Official name: "Enquête Démographique et de Santé (EDSB-III), Bénin 2006",
DHS-5, report in French (2007). Implemented by the Institut National de la
Statistique et de l'Analyse Économique (INSAE, Ministère de la Prospective, du
Développement et de l'Évaluation de l'Action Publique; now INStaD), with the
Programme National de Lutte contre le Sida (HIV testing, laboratory of the
Centre National Hospitalier et Universitaire) and Macro International (MEASURE
DHS). Fieldwork August - November 2006, so period = 2006, reference_period =
"2006".

Source: INSAE's own file on its former domain insae-bj.org
(/2012/jupiter/metho/Enquêtes/EDS/EDSB3/RapportEDS3.pdf), retrieved from a
Wayback `id_` capture (see sources/benin_dhs_2006.yaml).

Geography: the 12 départements printed under "Département" -> breakdown
`region` (Littoral = Cotonou, so it repeats the "Cotonou" residence row; both
kept). Residence: Cotonou / Autres Villes / Ensemble urbain / Rural.

Topics and tables:
  5.5  CPR any / modern, currently married women
  8.1  ANC from health personnel; 8.2 ANC 4+ by residence (transposed, "4+"
       read directly); 8.5 facility delivery; 8.6 delivery assisted by health
       personnel
  9.1  low birth weight among births with a reported weight
  9.3  DTP3, measles, all basic vaccinations; 9.5 ARI care sought; 9.9 ORS
  10.1 households with at least one ITN; 10.2 children under an ITN
  12.1 stunting / wasting / overweight / underweight (de facto children,
       NCHS/CDC/WHO reference); 12.3 exclusive breastfeeding (0-1, 2-3, 4-5
       month rows; "0-5" = national); 12.8 / 12.12.1 anaemia children / women
  13.1 NMR by 5-year period (0-4 row = the 5-year national rate); 13.3 / 13.4
       NMR, 10-year period, by background (Table 13.4's "Taille à la
       naissance" rows are 5-year rates and are dropped)
  14.4 MMR 397 per 100,000 for 0-6 years before the survey (read directly)
  16.3 / 16.4 HIV prevalence (HIV-1 or HIV-2) for women 15-49, men 15-49 and
       both sexes by age and by socio-economic characteristics incl.
       département; men are tested to 64, so "Hommes de 50-64 ans" and
       "Ensemble des hommes de 15-64 ans" are men age 15-64.

NOT IN THIS ROUND'S REPORT (nothing is derived):
* demand satisfied by modern methods - Table 7.3 prints any-method only;
* postnatal check within 2 days - Table 8.7 prints "before leaving the
  facility" and "0-2 days" (non-facility births) separately, no summary;
* zinc / ORS+zinc, health insurance, newborn postnatal check, all
  age-appropriate vaccinations (not tabulated).

Workarounds kept in this module (the shared engine is unchanged), as in
benin_dhs_2011.py: sideways landscape tables are rebuilt from PyMuPDF words
turned back to reading order; "À suivre" closes a table page; footnote
markers alone on a line end the table; wrapped group headings are joined.
Also: a row whose numbers are printed slightly below its first number
("Le plus riche 19" / "33 52 32 83", Table 13.3) is rejoined; Table 13.1's
"Période" column ("0-4 2001-2006") is dropped from the row label.

Indices are 0-based among the row's numeric columns; each comment lists the
printed header order.
"""
from __future__ import annotations

import re
from collections import Counter

from .dhs_report import HEADINGS as ENGINE_HEADINGS
from .dhs_report import Col, TableSpec, _FR_DECIMAL, _group_lines, _norm_heading, parse_table, read_pdf_lines, to_frame

SURVEY = "Benin DHS 2006"
REFERENCE_PERIOD = "2006"
PERIOD = "2006"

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
    "intervalle intergénésique précédent": "birth_interval",
    "état de la femme": "maternity_status",
    "nombre d'enfants déjà nés": "children_ever_born",
    "situation d'emploi (12 derniers mois)": "employment",
    "consommation de tabac": "smoking_status",
    "quintile du bien-être économique": "wealth_quintile",
    "quintiles du bien-être économique": "wealth_quintile",
    "utilise diu": "using_iud",
    "statut de grossesse/ allaitement au sein": "maternity_status",
    "statut de grossesse/allaitement au sein": "maternity_status",
    "âge de la mère": "mother_age",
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
    "département": "region",
    "éducation": "education",
    "âge de l'enfant en mois": "age",
    "nombre d'enfants en vie": "living_children",
    "enfants nés vivants": "children_ever_born",
    "age (en années)": "age",
    "ethnie": "ethnicity",
    "religion": "religion",
}

WRAPPED = {"secondaire 2d cycle", "secondaire 2d cycle ou", "secondaire 2nd cycle",
           "secondaire 2nd cycle ou", "mère non interviewée", "non enquêtée mais vivant dans",
           "non enquêtée et ne vivant pas", "ensemble des hommes de", "mère fume des",
           "moyen ou plus gros que", "plus petit que", "très petit ou"}

_CMW = "Currently married women age 15-49"
_W5 = "Women age 15-49 with a live birth in the 5 years preceding the survey (most recent birth)"
_LB5 = "Live births in the 5 years preceding the survey"
_LBW = "Live births in the 5 years preceding the survey with a reported birth weight"
_CH = "Children age 12-23 months"
_ARI = "Children under age 5 with symptoms of ARI in the 2 weeks preceding the survey"
_DIAR = "Children under age 5 with diarrhoea in the 2 weeks preceding the survey"
_ITN = "Children under age 5 who stayed in the household the night before the survey"
_EBF = "Youngest children age 0-5 months living with their mother"
_ANTH = "Children under age 5 (de facto, measured)"
_ANC = "Children age 6-59 months tested for anaemia"
_ANW = "Women age 15-49 tested for anaemia"
_NMR5 = "Births in the 5-year period indicated"
_NMR10 = "Births in the 10-year period preceding the survey"
_MMR = "Live births in the 7 years preceding the survey"
_HIV = {"female": "Women age 15-49 tested for HIV", "male": "Men age 15-49 tested for HIV",
        "total": "Women and men age 15-49 tested for HIV"}
_HIV_MEN_64 = "Men age 15-64 tested for HIV"
_F = dict(sex="female", age_group="15-49")
_NMR = [Col(0, "neonatal_mortality_rate", unit="per_1000_live_births")]
# Header end: the LAST header line "[Caractéristique] sociodémographique <column words>"
_HDR = r"^(caract[ée]ristiques?\s+)?sociod[ée]mographiques?(?!\s*,|\s+EDS)(\s|$)"

SPECS = [
    # Any, Any modern, F.ster, Pill, IUD, Inj, Implants, M.condom, LAM, Other modern, Any trad,
    # Periodic abst, Withdrawal, Folk, Not using, Total, N
    TableSpec("5.5", "Utilisation actuelle de la contraception par", 17,
              [Col(0, "contraceptive_prevalence_any", 16), Col(1, "contraceptive_prevalence_modern", 16)],
              population=_CMW, **_F),
    # Doctor, Nurse/midwife, Aide, TBA, Other, No one, Missing, Total, % health personnel, N
    TableSpec("8.1", "Soins prénatals", 10, [Col(8, "anc_skilled_provider", 9)], population=_W5, **_F),
    # Public, Private, Home, Other, Total, % health facility, N births
    TableSpec("8.5", "Lieu de l", 7, [Col(5, "facility_delivery", 6)], population=_LB5),
    # Doctor, Nurse/midwife, Aide, Matrone, TBA, Relative/other, No one, Total,
    # % health personnel, % caesarean, N births
    TableSpec("8.6", "Assistance lors de l", 11, [Col(8, "skilled_birth_attendance", 10)],
              population=_LB5),
    # Weight reported: <2.5, 2.5+, Total, N | % with weight | size: very small, smaller,
    # average+, Total, N
    TableSpec("9.1", "Taille et poids à la naissance", 10, [Col(0, "low_birth_weight", 3)],
              population=_LBW),
    # BCG, DTCoq 1-3, Polio 0-3, Measles, All, None, % card, N
    TableSpec("9.3", "Vaccinations selon les caract", 13,
              [Col(3, "vaccination_dtp3", 12), Col(8, "vaccination_mcv1", 12),
               Col(9, "fully_vaccinated_basic", 12)], population=_CH, age_group="12-23 months"),
    # % ARI, N, % treatment sought from facility/provider, N with ARI
    TableSpec("9.5", "Prévalence et traitement des symptômes d", 4, [Col(2, "ari_care_sought", 3)],
              population=_ARI, age_group="0-59 months"),
    # Treatment sought, ORS, RHF, ORS or RHF, Increased fluids, ORT or increased, Pill/syrup,
    # Injection, Home remedy/other, No treatment, N
    TableSpec("9.9", "Traitement de la diarrhée", 11, [Col(1, "diarrhoea_ors", 10)],
              population=_DIAR, age_group="0-59 months"),
    # Any net: >=1, >1, mean | ever treated: >=1, >1, mean | ITN: >=1, >1, mean | N hh
    TableSpec("10.1", "Possession de moustiquaires", 10, [Col(6, "itn_household_ownership", 9)],
              population="Households"),
    # Any net, Ever-treated net, ITN, N children
    TableSpec("10.2", "Utilisation des moustiquaires par les enfants", 4,
              [Col(2, "itn_use_children", 3)], population=_ITN, age_group="0-59 months"),
    # HAZ <-3, <-2, WHZ <-3, <-2, >+2, WAZ <-3, <-2, >+2, N
    TableSpec("12.1", "État nutritionnel des enfants", 9,
              [Col(1, "stunting", 8), Col(3, "wasting", 8), Col(4, "overweight", 8),
               Col(6, "underweight", 8)], population=_ANTH, age_group="0-59 months"),
    # Not bf, Exclusive, +water, +non-milk liquids, +other milk, +complementary, Total,
    # % currently bf, N youngest <3, % bottle, N all <3
    TableSpec("12.3", "Type d", 11, [Col(1, "exclusive_breastfeeding", 8)], population=_EBF,
              header_end=r"^en mois allaité", default_breakdown=("age", "Âge en mois")),
    # Mild, Moderate, Severe, Any, N
    TableSpec("12.8", "Prévalence de l", 5, [Col(3, "anaemia_children", 4)],
              population=_ANC, age_group="6-59 months"),
    TableSpec("12.12.1", "Prévalence de l", 5, [Col(3, "anaemia_women", 4)], population=_ANW, **_F),
    # NN, PNN, 1q0, 4q1, 5q0
    TableSpec("13.1", "Quotient de mortalité des enfants de moins de cinq ans", 5, _NMR,
              population=_NMR5, header_end=r"^l.enquête Période",
              default_breakdown=("years_preceding_survey", "Nombre d'années ayant précédé l'enquête")),
    TableSpec("13.3", "Quotient de mortalité des enfants selon certaines caractéristiques", 5, _NMR,
              population=_NMR10, header_end=r"^sociodémographique néonatale",
              paren_flag="based on 250-499 unweighted person-months of exposure"),
    TableSpec("13.4", "Quotient de mortalité des enfants selon certaines caractéristiques", 5, _NMR,
              population=_NMR10, header_end=r"^démographique néonatale",
              paren_flag="based on 250-499 unweighted person-months of exposure"),
    # Women: HIV-1, HIV-2, HIV-1 or 2, N | Men: same | Total: same
    *[TableSpec("16.3", "Prévalence du VIH selon l", 12, [Col(4 * i + 2, "hiv_prevalence", 4 * i + 3)],
                population=_HIV[sex], sex=sex, age_group="15-49", header_end=r"^Groupe d.âges VIH",
                default_breakdown=("age", "Groupe d'âges"))
      for i, sex in enumerate(("female", "male", "total"))],
    # Women: % HIV+, N | Men | Total
    *[TableSpec("16.4", "Prévalence du VIH selon certaines caractéristiques socio-é", 6,
                [Col(2 * i, "hiv_prevalence", 2 * i + 1)], population=_HIV[sex], sex=sex,
                age_group="15-49", header_end=r"^socio-économique VIH")
      for i, sex in enumerate(("female", "male", "total"))],
]

for _s in SPECS:
    if _s.header_end == TableSpec.header_end:
        _s.header_end = _HDR

_SUIVRE = re.compile(r"^(?:à|\W)?\s?suivre\W*$", re.I)
_UNWRAP = re.compile(r"(?<=[^\W\d_]|\d)([-/–]) (?=\S)")
_GLUED_INSIDE = re.compile(r"(^|\s)\d+\.\d+(\s|$)")   # a decimal inside a row label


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




_NUMRUN = re.compile(r"^(?:\(?\d+(?:\.\d+)?\)?\s?){3,}$")


def _rejoin(lines: list[str]) -> list[str]:
    """"Le plus riche 19" / "33 52 32 83": numbers printed a little below the
    row's first number form their own line; join them back."""
    out: list[str] = []
    for l in lines:
        # "2nd" printed a little above "Secondaire cycle ou + ..."
        if out and out[-1] in ("2nd", "1er") and l.startswith("Secondaire cycle"):
            out[-1] = l.replace("Secondaire cycle", f"Secondaire {out[-1]} cycle", 1)
            continue
        if (out and _NUMRUN.match(l) and re.match(r"^\D+ \(?\d+(?:\.\d+)?\)?$", out[-1])
                and not out[-1].startswith(("Tableau", "Note"))):
            out[-1] = f"{out[-1]} {l}"
            continue
        out.append(l)
    return out


_ANC4_LINE = re.compile(r"^4\+ ([\d.]+) ([\d.]+) ([\d.]+) ([\d.]+) ([\d.]+)$")
_ANC4_COLS = ["Cotonou", "Autres Villes", "Ensemble urbain", "Rural", None]


def _direct(pages):
    """ANC 4+ from the transposed Table 8.2; MMR from Table 14.4."""
    extra = []
    for lines in pages:
        if any(l.startswith("Tableau 8.2 Nombre de visites prénatales") for l in lines):
            for l in lines:
                if (m := _ANC4_LINE.match(l)):
                    for v, col in zip(m.groups(), _ANC4_COLS):
                        bd = ("residence", "Milieu de résidence", col) if col else None
                        extra.append(_rec("anc_4plus_visits", _W5, float(v), "Table 8.2",
                                          "T8.2:4+", sex="female", age_group="15-49", breakdown=bd))
        if any(l.startswith("Tableau 14.4 Estimation directe") for l in lines):
            for l in lines:
                if (m := re.match(r"^maternelle \(TMM\)1? (\d+)$", l)):
                    extra.append(_rec("maternal_mortality_ratio", _MMR, float(m.group(1)),
                                      "Table 14.4", "T14.4:TMM", unit="per_100000_live_births"))
    if len(extra) != 6:
        raise ValueError(f"direct reads failed: {len(extra)} rows (expected 5 ANC 4+ and 1 MMR)")
    return extra


def _hiv_rows(r: dict) -> dict | None:
    """'Ensemble 15-49' is the national row (Table 16.4); 'Ensemble des hommes de
    15-64 ans' is men age 15-64 (16.4); 'Hommes de 50-64 ans' is an age row of
    men 15-64 (16.3). Women and both-sexes cells there are na (not emitted)."""
    v = re.sub(r"^(Ensemble 15-49)\d$", r"\1", r["breakdown_value"].replace("–", "-"))   # footnote "15-492"
    if v == "Ensemble 15-49":
        if r["table_ref"] != "Table 16.4":
            return None
        r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total",
                 geography="Total country")
    elif v == "Ensemble des hommes de 15-64 ans":
        if r["table_ref"] != "Table 16.4":
            return None
        r.update(breakdown="total", breakdown_label="Total", breakdown_value="Total",
                 geography="Total country", population=_HIV_MEN_64, age_group="15-64")
    elif v == "Hommes de 50-64 ans":
        if r["table_ref"] != "Table 16.3":
            return None
        r.update(breakdown="age", breakdown_label="Groupe d'âges", breakdown_value="50-64",
                 population=_HIV_MEN_64, age_group="50-64", geography="Total country")
    return r


_FOOTLINE = re.compile(r"^\d{1,2} [A-ZÀ-Ý]\S* \D.{15,}[^\d\s)]$")


def _footnotes(lines: list[str]) -> list[str]:
    """A footnote such as "1 Y compris les femmes ..." (one-letter first word,
    which the engine's footnote pattern misses) closes the table."""
    out: list[str] = []
    for k, l in enumerate(lines):
        if l.startswith("Enfants des mères enquêtées "):
            # rows printed without a group heading (anaemia / nutrition tables)
            out.append("Statut d'interview de la mère")
        if l in ("a", "b", "c"):           # letter footnote marker alone on its line
            l = "Note : (footnote)"
        out.append(f"Note : {l}" if _FOOTLINE.match(l) else l)
        # a table that ends on its "Ensemble" row and runs straight into the
        # text (a sub-section title or a paragraph) is closed there
        nxt = lines[k + 1] if k + 1 < len(lines) else ""
        if (_ENSEMBLE_ROW.match(l)
                and (_SUBSECTION.match(nxt) or (len(nxt) > 60 and not re.search(r"\d\)?$", nxt)))):
            out.append("Note : (end of table)")
    return out


_ENSEMBLE_ROW = re.compile(r"^Ensemble(?: \(?[\d.]+\)?| \*){3,}$")
_SUBSECTION = re.compile(r"^\d{1,2}\.\d{1,2}(?:\.\d{1,2})? [A-ZÀ-Ý]")


def parse_records(local_path: str) -> list[dict]:
    pages = [_footnotes(_rejoin(pg)) for pg in read_pages(local_path)]
    recs: list[dict] = []
    for spec in SPECS:
        for r in parse_table(pages, spec, HEADINGS, WRAPPED):
            t = r["table_ref"]
            if t == "Table 12.3":
                if r["breakdown_value"] == "0-5":
                    r.update(breakdown="total", breakdown_label="Total",
                             breakdown_value="Total", age_group="0-5 months")
                elif r["breakdown_value"] not in ("0-1", "2-3", "4-5"):
                    continue
            if t == "Table 13.1":
                r["breakdown_value"] = re.sub(r" \d{4}-\d{4}$", "", r["breakdown_value"])
            if t == "Table 13.4" and r["breakdown"] in ("size_at_birth", "total"):
                continue      # 5-year rates (footnote 3) / same national row as 13.3
            if r["topic"] == "hiv_prevalence" and (r := _hiv_rows(r)) is None:
                continue
            if r["breakdown"] != "total":
                r["breakdown_value"] = _UNWRAP.sub(r"\1", r["breakdown_value"])
                if r["breakdown"] == "region":
                    r["geography"] = r["breakdown_value"]
            if _GLUED_INSIDE.search(r["breakdown_value"]):
                raise ValueError(f"{t}: numbers inside label {r['breakdown_value']!r}")
            recs.append(r)
    return recs + _direct(pages)


def parse(local_path: str):
    return to_frame(parse_records(local_path), SURVEY, PERIOD, REFERENCE_PERIOD)


PARSERS = {"benin_dhs_2006": parse}
# Retained source + printed national totals, replayed by tests/test_offline.py.
SOURCE_FILE = ("Benin", "benin_dhs_2006_final_report.pdf")
CHECKS = {
    ("contraceptive_prevalence_any", _CMW): 17.0,
    ("contraceptive_prevalence_modern", _CMW): 6.1,
    ("anc_skilled_provider", _W5): 88.0,
    ("anc_4plus_visits", _W5): 60.5,
    ("facility_delivery", _LB5): 78.1,
    ("skilled_birth_attendance", _LB5): 77.7,
    ("low_birth_weight", _LBW): 12.5,
    ("vaccination_dtp3", _CH): 67.0,
    ("vaccination_mcv1", _CH): 61.1,
    ("fully_vaccinated_basic", _CH): 47.1,
    ("ari_care_sought", _ARI): 35.7,
    ("diarrhoea_ors", _DIAR): 23.3,
    ("itn_household_ownership", "Households"): 24.5,
    ("itn_use_children", _ITN): 20.1,
    ("stunting", _ANTH): 43.1,
    ("wasting", _ANTH): 8.4,
    ("overweight", _ANTH): 9.0,
    ("underweight", _ANTH): 18.4,
    ("exclusive_breastfeeding", _EBF): 43.1,
    ("anaemia_children", _ANC): 78.1,
    ("anaemia_women", _ANW): 61.3,
    ("neonatal_mortality_rate", _NMR10): 38.0,
    ("maternal_mortality_ratio", _MMR): 397.0,
    ("hiv_prevalence", _HIV["female"]): 1.5,
    ("hiv_prevalence", _HIV["male"]): 0.8,
    ("hiv_prevalence", _HIV["total"]): 1.2,
    ("hiv_prevalence", _HIV_MEN_64): 0.8,
}
