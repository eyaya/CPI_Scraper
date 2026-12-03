"""Morocco RGPH 2024 (Recensement Général de la Population et de l'Habitat),
"Les personnes en situation de handicap au Maroc -- Analyse issue du RGPH de
2024" (Haut-Commissariat au Plan, March 2026, in partnership with UNFPA) ->
tidy disability_prevalence rows.

Definition (section 3): a person in a disability situation (PSH) has a great
or total incapacity ("incapacité grande ou totale") in at least one of six
functional domains -- vision, hearing, mobility, communication, cognition,
self-care. National prevalence 4.8% in 2024 (1.73 million persons). Census
2024 -> period 2024, survey_type "census". Report in French: labels kept as
printed.

Table read: Tableau 7 "Prévalence du handicap (%) par région, selon le milieu
de résidence et le sexe": per region (12) and National, columns Urbain,
Rural, Masculin, Féminin, Total. Each cell is its own text line. Rows:
  Total     -> population "Persons ...", breakdown region (geography =
               region) or total for National;
  Urbain / Rural -> breakdown residence within the region (geography =
               region; Total country for National);
  Masculin / Féminin -> populations "Males ..." / "Females ..." (sex is part
               of the population, the house convention), same breakdown as
               Total.
No base counts are printed (base_n blank).

NOT IN THIS ROUND: the prevalence by age group (<15, 15-59, 60+) is printed
only in the text and Figure 1, not in a table; Tableaux 2, 4, 5 are
prevalence by functional domain (a different quantity); the 2014 figures
quoted (5.1%) come from the earlier census and are not tabulated by region
here.
"""
from __future__ import annotations

import re

from .dhs_report import to_frame

SURVEY = "Morocco RGPH 2024"
SURVEY_TYPE = "census"
PERIOD = "2024"
REFERENCE_PERIOD = "2024"
_DEF = ("(great or total incapacity in at least one of vision, hearing, mobility, communication, "
        "cognition or self-care)")
POP = {"male": f"Males {_DEF}", "female": f"Females {_DEF}", "total": f"Persons {_DEF}"}

_NUM = re.compile(r"^\d+(?:,\d+)?$")
_REGIONS = 12


def parse(local_path: str):
    import pymupdf
    pymupdf.TOOLS.mupdf_display_errors(False)
    doc = pymupdf.open(local_path)
    page = next(p for p in doc if re.search(r"Tableau 7\.\s*Pr.valence du handicap \(%\) par r.gion",
                                            p.get_text()) and "National" in p.get_text())
    t = page.get_text()
    t = t[re.search(r"Tableau 7\.", t).start():]
    hdr = re.search(r"Masculin\s*\nF.minin\s*\n", t)
    lines = [s.strip() for s in t[hdr.end():].split("\n") if s.strip()]
    rows, i = [], 0
    while i < len(lines):
        lab = lines[i]
        cells = lines[i + 1:i + 6]
        if len(cells) < 5 or not all(_NUM.match(c) for c in cells):
            raise ValueError(f"Tableau 7: row {lab!r} does not carry 5 numbers: {cells}")
        rows.append((lab, [float(c.replace(",", ".")) for c in cells]))
        i += 6
        if lab == "National":
            break
    if len(rows) != _REGIONS + 1 or rows[-1][0] != "National":
        raise ValueError(f"Tableau 7: expected 12 regions + National, got {[r[0] for r in rows]}")
    recs = []
    for lab, (urb, rur, mas, fem, tot) in rows:
        nat = lab == "National"
        geo = "Total country" if nat else lab
        place = ("total", "Total", "Total") if nat else ("region", "Région", lab)

        def rec(sex, slug, blabel, bval, v, col):
            recs.append({
                "topic": "disability_prevalence", "population": POP[sex], "sex": sex,
                "age_group": "all", "breakdown": slug, "breakdown_label": blabel,
                "breakdown_value": bval, "geography": geo, "value": v, "unit": "percent",
                "ci_low": None, "ci_high": None, "base_n": None, "flag": "",
                "table_ref": "Tableau 7", "series_code": f"T7:{col}",
            })
        rec("total", *place, tot, "total")
        rec("male", *place, mas, "masculin")
        rec("female", *place, fem, "feminin")
        rec("total", "residence", "Milieu de résidence", "Urbain", urb, "urbain")
        rec("total", "residence", "Milieu de résidence", "Rural", rur, "rural")
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type=SURVEY_TYPE)


PARSERS = {"morocco_census_2024": parse}
SOURCE_FILE = ("Morocco", "morocco_rgph_2024_handicap_report.pdf")
CHECKS = {
    ("disability_prevalence", POP["total"]): 4.8,
    ("disability_prevalence", POP["male"]): 4.7,
    ("disability_prevalence", POP["female"]): 4.8,
}
