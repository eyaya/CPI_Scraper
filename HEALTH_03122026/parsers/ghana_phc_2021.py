"""Ghana 2021 Population and Housing Census, General Report Volume 3F
"Difficulty in Performing Activities" (GSS) -> tidy disability_prevalence rows.

Implemented by the Ghana Statistical Service (GSS); census night 27 June
2021: period = 2021, reference_period = "2021", survey_type census.
Source: GSS's own file, statsghana.gov.gh/gssmain/fileUpload/pressrelease/
2021 PHC General Report Vol 3F_Difficulty in Performing Activities_final_
161221.pdf, via its Wayback `id_` capture of 2021-12-26 (see
sources/ghana_phc_2021.yaml).

DEFINITION (table notes): Washington Group short set, six domains (seeing,
hearing, walking or climbing stairs, remembering or concentrating, self-care,
communicating). "With difficulty" = some difficulty, a lot of difficulty or
cannot do at all in at least one domain; Table 5.5 / 5.6 split persons by
their most severe level. Population age 5+ (5-17 in Table 5.2, 15+ in 5.6).

Read with hhs_report.parse_grid. The main tables print counts for Ghana and
the 16 regions but a PERCENT column for Ghana only, so only national rates
are emitted - by sex (both / male / female) x locality type (all / urban /
rural); the regional counts are not turned into rates (not derived):
* 5.1  "With difficulty", population 5+.
* 5.2  "With difficulty", population 5-17.
* 5.5  "A lot of difficulty in at least one domain" and "Cannot do at all in
       at least one domain" (most severe level), population 5+: two
       populations kept apart. ("Some difficulty" is not emitted.)
* 5.6  the same two severity rows, population 15+.

STATSBANK (PxWeb, Tier 1): the PHC 2021 disability table on GSS StatsBank
(used by census_characteristics) holds COUNTS only; no rate is computed from
it. Regional / district prevalence would need that derivation - left to the
user.
"""
from __future__ import annotations

from .hhs_report import GCol, GridSpec, parse_grid, read_pages, to_frame

SURVEY = "Ghana PHC 2021"
PERIOD = "2021"
REFERENCE_PERIOD = "2021"

_DOM = "seeing, hearing, walking/climbing, remembering/concentrating, self-care, communicating"
ANY5 = f"Persons age 5 and older (some or a lot of difficulty or cannot do at all in at least one domain: {_DOM})"
ANY517 = f"Persons age 5-17 (some or a lot of difficulty or cannot do at all in at least one domain: {_DOM})"
LOT5 = "Persons age 5 and older (a lot of difficulty, as most severe level, in at least one domain)"
CANNOT5 = "Persons age 5 and older (cannot do at all in at least one domain)"
LOT15 = "Persons age 15 and older (a lot of difficulty, as most severe level, in at least one domain)"
CANNOT15 = "Persons age 15 and older (cannot do at all in at least one domain)"

_CTX = {"All Locality Types": {"place": None}, "All Locality types": {"place": None},
        "Urban": {"place": "Urban"}, "Rural": {"place": "Rural"},
        "Both sexes": {"sex": "total"}, "Both Sexes": {"sex": "total"},
        "Male": {"sex": "male"}, "Female": {"sex": "female"}}
_COMMON = dict(blocks=[[GCol(1)]], repeat=True, context=_CTX, rows="place",
               topic="disability_prevalence")

SPECS = [
    GridSpec("5.1", "POPULATION 5 YEARS AND OLDER BY DIFFICULTY STATUS", 18, population=ANY5,
             age_group="5+", total_labels=("With difficulty",), keep=("With difficulty",),
             expect=("With difficulty",), pages=2, stop=r"^Note: With difficulty", **_COMMON),
    GridSpec("5.2", "POPULATION 5 -17 YEARS BY DIFFICULTY STATUS", 18, population=ANY517,
             age_group="5-17", total_labels=("With difficulty",), keep=("With difficulty",),
             expect=("With difficulty",), pages=2, stop=r"^Note: With difficulty", **_COMMON),
    GridSpec("5.5", "POPULATION 5 YEARS AND OLDER BY SEVERITY", 18, age_group="5+",
             total_labels=("A lot of difficulty in at least one domain", "Cannot do at all in at least one domain"),
             keep=("A lot of difficulty in at least one domain", "Cannot do at all in at least one domain"),
             row_populations={"A lot of difficulty in at least one domain": LOT5,
                              "Cannot do at all in at least one domain": CANNOT5},
             expect=("A lot of difficulty in at least one domain",), pages=3, stop=r"^TABLE 5\.6", **_COMMON),
    GridSpec("5.6", "POPULATION 15 YEARS AND OLDER BY SEVERITY", 18, age_group="15+",
             total_labels=("A lot of difficulty in at least one", "Cannot do at all in at least one"),
             keep=("A lot of difficulty in at least one", "Cannot do at all in at least one"),
             row_populations={"A lot of difficulty in at least one": LOT15,
                              "Cannot do at all in at least one": CANNOT15},
             expect=("Cannot do at all in at least one",), pages=3,
             stop=r"^(Note|Source|APPENDIX|Appendix|REFERENCES|References|ANNEX)\b", **_COMMON),
]

SOURCE_FILE = ("Ghana", "ghana_phc_2021_vol3f_difficulty.pdf")
CHECKS = {
    ("disability_prevalence", ANY5): 7.8,
    ("disability_prevalence", ANY517): 3.0,
    ("disability_prevalence", LOT5): 1.4,
    ("disability_prevalence", CANNOT5): 0.4,
    ("disability_prevalence", LOT15): 1.8,
    ("disability_prevalence", CANNOT15): 0.4,
}


def parse(local_path: str):
    pages = read_pages(local_path)
    recs = [r for spec in SPECS for r in parse_grid(pages, spec)]
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type="census")


PARSERS = {"ghana_phc_2021": parse}
