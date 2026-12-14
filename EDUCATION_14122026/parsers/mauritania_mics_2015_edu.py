"""Mauritania MICS 2015 (MICS5, ONS) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/
Mauritania/mauritania_mics_2015_final_report.pdf, ONS's own file via its
Wayback `id_` capture), read in place through `discover: shared_copy` with the
health module's MICS page reader and title normaliser (_prep). Fieldwork July -
November 2015 -> period 2015.

Tables (MICS5 education chapter, French), all background characteristics as
printed (13 wilayas as region, milieu, mother's education, wealth, language of
the household head):
  ED.1 / ED.1M  % literate, young women / young men 15-24 (MICS 7.1)
  ED.4          primary (age 6-11 at the start of the school year): adjusted NAR
                and % out of school, Masculin / Féminin blocks; the Total block is
                printed on the next page under "Table ED.4 (cont'd)" with its own
                column count, so that page is read as table "ED.4 (total)"
  ED.5          secondary (age 12-18): adjusted NAR, % attending primary, % out
                of school, by sex
  ED.7          primary completion rate, transition rate and effective transition
                rate to secondary, each with its own population column
  ED.8          gender parity indices of the adjusted NARs (primary, secondary);
                its girls/boys NAR columns restate ED.4 / ED.5 and are not emitted

ED.4 prints six numbers per sex block; only the two whose position is
unambiguous are emitted: the adjusted NAR (first, footnote [1]) and the
out-of-school rate (fifth, footnote [a]; it equals the sum of the second and
third columns, as the footnote defines it). The middle columns' header is
garbled in the PDF (Koranic school / pre-school / not attending) and they are not
emitted.

Typography handled in SUBS (no figure changed): the chapter's vertical sidebar
("Alphabétisation et éducation", "Enquête par Grappes à Indicateurs Multiples
Mauritanie 2015") interleaved with the rows is removed; thin-space thousands are
joined.

NOT IN THIS ROUND: ED.2 school readiness and ED.3 net intake rate (no schema
topic); ED.6 survival to the last grade (the round's own definition: rate of
those entering grade 1 who reach grade 6 -- kept out pending a schema decision);
ED.9 parity of out-of-school children.
"""
from __future__ import annotations

from ._frwest_edu import TableSpec, ecol, mics_health_pages, parse_pages

SURVEY = "Mauritania MICS 2015"
PERIOD = "2015"
REFERENCE_PERIOD = "2015"

_PRI = "Children of primary school age at the beginning of the school year (6-11 years)"
_SEC = "Children of secondary school age at the beginning of the school year (12-18 years)"
_GPI = "Ratio of girls' to boys' adjusted net attendance ratio, {lvl} school age"
_SIDE = r"(?:Alphabétisation|et|éducation|éduction|Enquête|par Grappes|à Indicateurs|Multiples|Mauritanie|MISC5|2015)"


def _blocks(sexes, width, fields):
    cols = []
    for b, sex in enumerate(sexes):
        for off, topic, level, cat in fields:
            cols.append(ecol(b * width + off, topic, level, cat, base=b * width + width - 1, sex=sex))
    return cols


_ED4 = [(0, "adjusted_net_attendance_rate", "primary", "Total"),
        (4, "out_of_school_rate", "primary", "Total")]

SPECS = [
    TableSpec("ED.1", "Alphabétisation (jeunes femmes)", 3, [ecol(0, "literacy_rate", base=2)],
              population="Women age 15-24", sex="female", age_group="15-24"),
    TableSpec("ED.1M", "Alphabétisation (jeunes hommes)", 3, [ecol(0, "literacy_rate", base=2)],
              population="Men age 15-24", sex="male", age_group="15-24"),
    TableSpec("ED.4", "Fréquentation de l’école primaire", 12,
              _blocks(("male", "female"), 6, _ED4), population=_PRI, age_group="6-11"),
    TableSpec("ED.4T", "Fréquentation de l’école primaire (total)", 6,
              _blocks((None,), 6, _ED4), population=_PRI, age_group="6-11"),
    TableSpec("ED.5", "Fréquentation de l’école secondaire", 12,
              _blocks(("male", "female", None), 4,
                      [(0, "adjusted_net_attendance_rate", "secondary", "Total"),
                       (1, "current_attendance", "all", "Primary school"),
                       (2, "out_of_school_rate", "secondary", "Total")]),
              population=_SEC, age_group="12-18"),
    TableSpec("ED.7", "Achèvement de l’école primaire", 6,
              [ecol(0, "completion_rate", "primary", base=1,
                    population="Children of the official age for the last grade of primary school"),
               ecol(2, "transition_rate", "secondary", base=3,
                    population="Children who were in the last grade of primary school the previous year",
                    measure="rate"),
               ecol(4, "transition_rate", "secondary", base=5,
                    # worded so its first 50 characters differ from the transition
                    # population above (the series_id slug is cut at 50)
                    population="Children not repeating the last grade of primary school who were "
                               "in it the previous year")],
              population="(per column)"),
    TableSpec("ED.8", "Parité entre les sexes en matière d’éducation", 6,
              [ecol(2, "gender_parity_index", "primary", population=_GPI.format(lvl="primary")),
               ecol(5, "gender_parity_index", "secondary", population=_GPI.format(lvl="secondary"))],
              population="(per column)"),
]

SUBS = [
    (rf"^{_SIDE}$", ""),
    (rf"^{_SIDE} (?=[A-ZÀ-Ý[])", ""),
    (rf"(?<=[\d)*]) {_SIDE}$", ""),
    (r"(?<![\d.])(\d{1,3})[  ](\d{3})(?=\s|$)", r"\1\2"),   # thin-space thousands
    # the Total block of ED.4 sits on the next page with its own column count
    (r"^Table ED\.4 \(cont'd\)$", "Table ED.4T: Fréquentation de l’école primaire (total)"),
]


# Misprinted lines as extracted -> as meant. Typography only; no figure changed.
FIXES = {
    "ED.8": {
        # "." = not applicable (no primary-age children whose mother's education
        # cannot be determined): the engine's missing token
        "Ne peut être déterminé [a] 0.0 0.0 . 39.9 39.7 1.00":
            "Ne peut être déterminé [a] 0.0 0.0 na 39.9 39.7 1.00",
    },
}


def parse(local_path: str):
    pages, mod = mics_health_pages("mauritania_mics_2015", local_path)
    return parse_pages(pages, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, kind="mics",
                       headings=mod.HEADINGS, subs=SUBS, fixes=FIXES, rejoin=True)


PARSERS = {"mauritania_mics_2015_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Mauritania/mauritania_mics_2015_final_report.pdf"
CHECKS = {
    ("literacy_rate", "all", "Women age 15-24", "female"): 52.4,
    ("literacy_rate", "all", "Men age 15-24", "male"): 67.8,
    ("adjusted_net_attendance_rate", "primary", _PRI, "male"): 49.7,
    ("adjusted_net_attendance_rate", "primary", _PRI, "female"): 53.5,
    ("adjusted_net_attendance_rate", "primary", _PRI): 51.6,
    ("out_of_school_rate", "primary", _PRI): 28.9,
    ("adjusted_net_attendance_rate", "secondary", _SEC): 28.0,
    ("out_of_school_rate", "secondary", _SEC): 33.8,
    ("completion_rate", "primary",
     "Children of the official age for the last grade of primary school"): 52.4,
    ("gender_parity_index", "primary", _GPI.format(lvl="primary")): 1.08,
    ("gender_parity_index", "secondary", _GPI.format(lvl="secondary")): 0.90,
}
