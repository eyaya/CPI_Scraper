"""Malawi MICS 2019-20 survey findings report (NSO) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Malawi/
malawi_mics_2019_final_report.pdf, NSO's own file), read in place through
`discover: shared_copy`. Fieldwork 2019-20 -> period 2019, reference_period
"2019-20". Pages are read with the health module's normaliser
(malawi_mics_2019._pages).

Tables read, all background characteristics as printed:
  SR.6.1W / SR.6.1M  literacy of women / men 15-49: distribution (pre-primary or
                     none / primary, each literate | illiterate; lower secondary;
                     upper secondary; higher; vocational training) + % literate
  LN.1.1   early childhood education attendance, children 36-59 months
  LN.1.2   participation in organised learning (adjusted NAR), age 5
  LN.2.7   gross intake to the last grade (primary, lower secondary), completion
           rates (primary 16-18, lower secondary 18-20, upper secondary 20-22),
           effective transition to lower secondary
  LN.4.1   foundational reading skills, children 7-14, by sex, + GPI

LN.4.1 prints two-line row labels around their numbers; _rejoin_wrapped puts
each such label back on its numbers line (LN.4.1 pages only).

NOT READ, documented: LN.2.3 / LN.2.4 / LN.2.6 / LN.2.8 (attendance, out-of-
school, parity) are printed rotated, and the extracted text detaches the row
labels from their numbers in an irregular order (numbers above labels, then
pairs of labels -- "Urban", "Rural" -- with one numbers line between), so rows
cannot be matched to labels from the text alone; LN.2.6 and LN.4.2 also split
their Total column block onto a separate page. Reading them needs word
geometry, not guesses.
"""
from __future__ import annotations

from indicators.health.parsers.malawi_mics_2019 import END_PATTERNS, HEADINGS, WRAPPED, _pages

import re

from indicators.health.parsers import mics_report as _mr

from ._survey_edu import TableSpec, _apply_subs, _records, _relabel, ecol, to_education

SURVEY = "Malawi MICS 2019"
PERIOD = "2019"
REFERENCE_PERIOD = "2019-20"

_ECE36 = "Children age 36-59 months"
_ECE5 = ("Children age 5 at the beginning of the school year "
         "(1 year younger than the official primary school entry age)")
_SKILLS = "Children age 7-14 years"
_LIT = ["Pre-primary or none, literate", "Pre-primary or none, illiterate",
        "Primary, literate", "Primary, illiterate", "Lower secondary", "Upper secondary",
        "Higher", "Vocational training"]


def _literacy(table, title, sex, pop):
    cols = [ecol(i, "literacy_status", category=c, base=10) for i, c in enumerate(_LIT)]
    cols.append(ecol(9, "literacy_rate", base=10))
    return TableSpec(table, title, 11, cols, population=pop, sex=sex, age_group="15-49")


SPECS = [
    _literacy("SR.6.1W", "Literacy (women)", "female", "Women age 15-49"),
    _literacy("SR.6.1M", "Literacy (men)", "male", "Men age 15-49"),
    TableSpec("LN.1.1", "Early childhood education", 2,
              [ecol(0, "early_learning_participation", "pre_primary", base=1)],
              population=_ECE36, age_group="36-59 months"),
    TableSpec("LN.1.2", "Participation rate in organised learning", 6,
              [ecol(0, "current_attendance", category="Early childhood education programme", base=5),
               ecol(1, "current_attendance", category="Primary education", base=5),
               ecol(2, "current_attendance",
                    category="Not attending any level of education (out of school)", base=5),
               ecol(4, "early_learning_participation", "pre_primary", base=5)],
              population=_ECE5, age_group="5"),
    TableSpec("LN.2.7", "Gross intake, completion and effective transition rates", 12,
              [ecol(0, "gross_intake_ratio_last_grade", "primary", base=1,
                    population="Children of the official age for the last grade of primary school"),
               ecol(2, "completion_rate", "primary", base=3,
                    population="Children age 16-18 years", age_group="16-18"),
               ecol(4, "transition_rate", "lower_secondary", base=5,
                    population="Children who were in the last grade of primary school the previous "
                               "year and are not repeating that grade in the current school year"),
               ecol(6, "gross_intake_ratio_last_grade", "lower_secondary", base=7,
                    population="Children of the official age for the last grade of lower secondary school"),
               ecol(8, "completion_rate", "lower_secondary", base=9,
                    population="Adolescents age 18-20 years", age_group="18-20"),
               ecol(10, "completion_rate", "upper_secondary", base=11,
                    population="Youth age 20-22 years", age_group="20-22")],
              population="(per column)"),
    # male: 90% words, literal, inferential, foundational, N | female: same |
    # total: same 4, GPI, % book not available, N
    TableSpec("LN.4.1", "Foundational reading skills", 17,
              [ecol(3, "foundational_reading", base=4, sex="male"),
               ecol(8, "foundational_reading", base=9, sex="female"),
               ecol(13, "foundational_reading", base=16),
               ecol(14, "gender_parity_index",
                    population="Ratio of girls' to boys' foundational reading skills, children age 7-14")],
              population=_SKILLS, age_group="7-14"),
]

FIXES: dict = {}
# a footnote mark glued to the Total label ("Total1,4") hides it from the engine
SUBS: list = [(r"^Total1,4 ", "Total "),
              # two footnote letters glued to a heading (LN.2.7)
              (r"^Mother's educationB C$", "Mother's education"),
              # a stray "tm" mark after a heading (LN.2.7, second page)
              (r"^Wealth index quintile tm$", "Wealth index quintile")]
# footnote marks glued to row labels
RELABEL: dict = {"LN.4.1": {"Standard 2-33": "Standard 2-3", "6B": "6", "7-82,5": "7-8"}}
# LN.1.2 ends with a "Parity indices" block (female/male, poorest/richest,
# rural/urban ratios): the table is read up to it, not into it.
_END = END_PATTERNS + [r"^Parity indices$"]


_NUMS = re.compile(r"^(?:[\d.,]+|\([\d.,]+\)|\*|na|-)(?: (?:[\d.,]+|\([\d.,]+\)|\*|na|-))+$")
_HMAP = {**_mr.HEADINGS, **_mr.MICS_HEADINGS, **HEADINGS}


def _rejoin_wrapped(pages, table="LN.4.1"):
    """On the LN.4.1 pages, a two-line row label is printed AROUND its numbers
    ("Has functional" / numbers / "difficulty"): rejoin each such triple as one
    row "Has functional difficulty <numbers>". A group heading is never taken as
    a label part. Typography only; no figure is changed."""
    def label_only(l):
        return bool(l) and not _NUMS.match(l) and not re.search(r"\d+\.\d", l)             and _mr._norm_heading(l) not in _HMAP and not l.startswith("Table")
    out = []
    for pg in pages:
        if not (pg and pg[0].startswith(f"Table {table}:")):
            out.append(pg)
            continue
        new, i = [], 0
        while i < len(pg):
            # the label's second part may itself read like a heading ("education",
            # "Secondary"): it only has to be a short non-numeric line
            if (i + 2 < len(pg) and label_only(pg[i]) and _NUMS.match(pg[i + 1])
                    and not _NUMS.match(pg[i + 2]) and len(pg[i + 2].split()) <= 3):
                new.append(f"{pg[i]} {pg[i + 2]} {pg[i + 1]}")
                i += 3
            else:
                new.append(pg[i])
                i += 1
        out.append(new)
    return out


def parse(local_path: str):
    pages = _apply_subs(_rejoin_wrapped(_pages(local_path)), SUBS)
    recs = _relabel(_records(pages, SPECS, "mics", HEADINGS, WRAPPED, FIXES, _END), RELABEL)
    return to_education(recs, SURVEY, PERIOD, REFERENCE_PERIOD, "mics")


PARSERS = {"malawi_mics_2019_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Malawi/malawi_mics_2019_final_report.pdf"
CHECKS = {
    ("literacy_rate", "all", "Women age 15-49", "female"): 62.9,
    ("literacy_rate", "all", "Men age 15-49", "male"): 69.6,
    ("early_learning_participation", "pre_primary", _ECE36): 33.6,
    ("early_learning_participation", "pre_primary", _ECE5): 72.2,
    ("gross_intake_ratio_last_grade", "primary",
     "Children of the official age for the last grade of primary school"): 49.2,
    ("completion_rate", "primary", "Children age 16-18 years"): 33.4,
    ("transition_rate", "lower_secondary",
     "Children who were in the last grade of primary school the previous year and are not "
     "repeating that grade in the current school year"): 74.9,
    ("completion_rate", "lower_secondary", "Adolescents age 18-20 years"): 23.1,
    ("completion_rate", "upper_secondary", "Youth age 20-22 years"): 15.4,
    ("foundational_reading", "all", _SKILLS): 18.9,
}
