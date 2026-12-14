"""Benin MICS 2014 (MICS5, INSAE) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Benin/
benin_mics_2014_final_report.pdf, INSAE's own file via its Wayback `id_`
capture), read in place through `discover: shared_copy` with the health
module's MICS page reader (two printed pages per sheet, French titles
normalised by its _prep). Fieldwork June-September 2014 -> period 2014.

Tables (MICS5, French, Total printed FIRST), all background characteristics as
printed; Masculin | Féminin | Total column blocks are read as sex:
  ED.1 / ED.1M  % literate, young women / men 15-24
  ED.4   primary school age (6-11): adjusted NAR, % attending pre-school,
         out-of-school
  ED.5   secondary school age (12-18): adjusted NAR, % attending primary,
         out-of-school
  ED.6   survival rate to the last grade of primary (% of children entering
         grade 1 who reach grade 6); the grade-to-grade columns are not emitted
  ED.7   primary "completion rate" -> gross_intake_ratio_last_grade (MICS5
         defines it as children of any age in the last grade, not repeating,
         over the population of primary-completion age: a gross intake ratio,
         as filed for the other MICS4/5 rounds), simple and effective
         transition rates to secondary
  ED.8   gender parity indices of the adjusted NARs (its girls/boys NAR columns
         restate ED.4 / ED.5 and are not emitted)

Typography (no figure changed): a row label printed around its numbers line
("Secondaire 2 ou" / numbers / "plus", "Mère n'est pas" / numbers / "dans le
ménage") is re-joined; footnote letters glued to labels are removed.

NOT IN THIS ROUND: ED.2 school readiness and ED.3 net intake rate (no schema
topic); ED.9 share of girls among out-of-school children (restates ED.4/ED.5's
out-of-school rate; the girls' share is not a schema topic).
"""
from __future__ import annotations

import re

from ._frwest_edu import TableSpec, _split_nums, ecol, mics_health_pages, parse_pages

SURVEY = "Benin MICS 2014"
PERIOD = "2014"
REFERENCE_PERIOD = "2014"

_PRI = "Children of primary school age at the beginning of the school year (6-11 years)"
_SEC = "Children of secondary school age at the beginning of the school year (12-18 years)"
_SURV = "Children entering the first grade of primary school"
_GIR = "Children of primary school completion age (age for the last grade of primary)"
_STR = ("Simple transition: children in the last grade of primary school the previous year")
_ETR = ("Effective transition: children in the last grade of primary school the previous "
        "year who are not repeating that grade")
_GPI = "Ratio of girls' to boys' adjusted net attendance ratio, {lvl} school age"
_SEXES = (("male", 0), ("female", 1), (None, 2))


def _by_sex(width, fields):
    cols = []
    for sex, b in _SEXES:
        for off, topic, level, cat in fields:
            cols.append(ecol(b * width + off, topic, level, cat, base=b * width + width - 1, sex=sex))
    return cols


SPECS = [
    TableSpec("ED.1", "Alphabétisation (jeunes femmes)", 3, [ecol(0, "literacy_rate", base=2)],
              population="Women age 15-24", sex="female", age_group="15-24"),
    TableSpec("ED.1M", "Alphabétisation (jeunes hommes)", 3, [ecol(0, "literacy_rate", base=2)],
              population="Men age 15-24", sex="male", age_group="15-24"),
    TableSpec("ED.4", "Fréquentation de l’école primaire et enfants hors de l’école", 15,
              _by_sex(5, [(0, "adjusted_net_attendance_rate", "primary", "Total"),
                          (2, "current_attendance", "all", "Early childhood education"),
                          (3, "out_of_school_rate", "primary", "Total")]),
              population=_PRI, age_group="6-11"),
    TableSpec("ED.5", "Fréquentation de l’école secondaire et enfants non scolarisés", 12,
              _by_sex(4, [(0, "adjusted_net_attendance_rate", "secondary", "Total"),
                          (1, "current_attendance", "all", "Primary school"),
                          (2, "out_of_school_rate", "secondary", "Total")]),
              population=_SEC, age_group="12-18"),
    TableSpec("ED.6", "Enfants atteignant la dernière classe de l’école primaire", 6,
              [ecol(5, "survival_rate", "primary")], population=_SURV),
    TableSpec("ED.7", "Achèvement de l’école primaire et passage à l’école secondaire", 6,
              [ecol(0, "gross_intake_ratio_last_grade", "primary", base=1, population=_GIR),
               ecol(2, "transition_rate", "secondary", base=3, population=_STR),
               ecol(4, "transition_rate", "secondary", base=5, population=_ETR)],
              population="(per column)"),
    TableSpec("ED.8", "Parité entre les sexes en matière d’éducation", 6,
              [ecol(2, "gender_parity_index", "primary", population=_GPI.format(lvl="primary")),
               ecol(5, "gender_parity_index", "secondary", population=_GPI.format(lvl="secondary"))],
              population="(per column)"),
]

SUBS = [(r"^(Ne peut être )déterminé[a-d]? ", r"\1déterminé ")]


def _join3(pages):
    """A label printed around its numbers line, where the label's first part may
    hold a digit ("Secondaire 2 ou" / numbers / "plus"): first line has no
    trailing numbers, middle line is numbers only (na allowed), third line has no
    digit and starts lower-case."""
    out = []
    for pg in pages:
        new, i = [], 0
        while i < len(pg):
            if i + 2 < len(pg):
                a, (bt, bn), c = pg[i], _split_nums(pg[i + 1]), pg[i + 2]
                at, an = _split_nums(a)
                if (a and not an and not a.startswith("Table") and not bt and len(bn) >= 2
                        and c and not re.search(r"\d", c) and c[0].islower()):
                    new.append(f"{a} {c} {' '.join(bn)}")
                    i += 3
                    continue
            new.append(pg[i])
            i += 1
        out.append(new)
    return out


def parse(local_path: str):
    pages, mod = mics_health_pages("benin_mics_2014", local_path)
    return parse_pages(_join3(pages), SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, kind="mics",
                       headings=mod.HEADINGS, subs=SUBS,
                       end_patterns=getattr(mod, "END_PATTERNS", None))


PARSERS = {"benin_mics_2014_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Benin/benin_mics_2014_final_report.pdf"
CHECKS = {
    ("literacy_rate", "all", "Women age 15-24", "female"): 43.9,
    ("literacy_rate", "all", "Men age 15-24", "male"): 59.6,
    ("adjusted_net_attendance_rate", "primary", _PRI): 74.9,
    ("out_of_school_rate", "primary", _PRI): 25.1,
    ("adjusted_net_attendance_rate", "secondary", _SEC): 44.0,
    ("out_of_school_rate", "secondary", _SEC): 37.6,
    ("survival_rate", "primary", _SURV): 87.4,
    ("gross_intake_ratio_last_grade", "primary", _GIR): 70.5,
    ("transition_rate", "secondary", _STR): 88.6,
    ("transition_rate", "secondary", _ETR): 95.6,
    ("gender_parity_index", "primary", _GPI.format(lvl="primary")): 0.95,
    ("gender_parity_index", "secondary", _GPI.format(lvl="secondary")): 0.76,
}
