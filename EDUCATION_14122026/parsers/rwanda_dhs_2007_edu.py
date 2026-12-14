"""Rwanda Interim DHS 2007-08 final report (Ministry of Health and NISR, with Macro International) -> education rows.

Same retained PDF as the health round (indicators/health/source_data/Rwanda/
rwanda_dhs_2007_final_report.pdf; provenance in the health descriptor), read in
place through `discover: shared_copy`. Fieldwork December 2007 - April 2008 ->
period 2007, reference_period "2007-08". NISR is a named implementing agency.

The interim survey prints only the respondents' attainment (no household
attainment, attendance ratios or literacy tables), with FOUR categories:
  3.3.1 / 3.3.2  attainment of women / men 15-49 (No education, Primary,
                 Secondary, More than secondary) + median years completed; the
                 men's table adds "Total men 15-59" (no 50-59 row is printed),
                 read under its own population "Men age 15-59".
A "-" printed in the median column (45-49 women) is read as not shown (no
figure emitted for that cell). The men's table subtitle says "women age 15-49" -- a misprint; the column
heading ("Number of men") and the figures are the men's.

NOT IN THIS ROUND: household attainment, attendance ratios, literacy,
organised learning, out-of-school, completion and learning outcomes.
"""
from __future__ import annotations

from indicators.health.parsers.rwanda_dhs_2007 import HEADINGS, WRAPPED

from indicators.education.parsers._dhs8_edu import EXT, parse_dhs8, resp_attainment

SURVEY = "Rwanda DHS 2007"
PERIOD = "2007"
REFERENCE_PERIOD = "2007-08"

_CATS = ["No education", "Primary", "Secondary", "More than secondary"]

SPECS = [
    resp_attainment("3.3.1", "female", "Women age 15-49", cats=_CATS),
    resp_attainment("3.3.2", "male", "Men age 15-49", cats=_CATS, ext_pop="Men age 15-59"),
]

# "Total men 15-59" is the men's whole-sample total: open the extension section
# before it so it is read as that population's Total.
SUBS = [(r"^Total men 15[^\d\s]59 ", EXT + r"\nTotal "),
        # a "-" printed in the median column (median not shown) -> missing
        (r"(?<= 100\.0) -(?= [\d,]+$)", " na")]


def parse(local_path: str):
    return parse_dhs8(local_path, SPECS, SURVEY, PERIOD, REFERENCE_PERIOD, ext_hi="59",
                      subs=SUBS, headings=HEADINGS, wrapped=WRAPPED)


PARSERS = {"rwanda_dhs_2007_edu": parse}
SOURCE_FILE = "indicators/health/source_data/Rwanda/rwanda_dhs_2007_final_report.pdf"
CHECKS = {
    ("attainment", "all", "Women age 15-49", "female", "No education"): 22.2,
    ("attainment", "all", "Women age 15-49", "female", "Primary"): 66.2,
    ("median_years_schooling", "all", "Women age 15-49", "female"): 3.6,
    ("attainment", "all", "Men age 15-49", "male", "No education"): 15.4,
    ("median_years_schooling", "all", "Men age 15-49", "male"): 4.3,
    ("attainment", "all", "Men age 15-59", "male", "No education"): 17.5,
    ("median_years_schooling", "all", "Men age 15-59", "male"): 4.1,
}
