"""Ghana 2010 Population and Housing Census (GSS) -> tidy disability_prevalence rows.

Implemented by the Ghana Statistical Service (GSS); census night 26 September
2010: period = 2010, reference_period = "2010", survey_type census.
Sources (GSS's own files, Wayback `id_` captures; see sources/ghana_phc_2010.yaml):
* primary: "2010 Population and Housing Census, National Analytical Report"
  (May 2013), statsghana.gov.gh/docfiles/publications/2010_PHC_National_
  Analytical_Report.pdf (capture 2013-10-15);
* extra: census monograph "Disability in Ghana" (2014),
  statsghana.gov.gh/docfiles/2010phc/Mono/Disability in Ghana.pdf (capture
  2018-02-19), for the sex x locality rates.

DEFINITION (Analytical Report section 13.2): individuals were asked whether
they had any serious disability (visual, hearing, speech, physical,
intellectual, emotional/behavioural, other) that limits full participation in
life activities such as mobility, work and social life. Rate = persons with
disability / population, all ages. Not the Washington Group severity scale.

Read with hhs_report.parse_grid:
* Analytical Report Table 13.7  disability rate by age group (all ages, 0-14,
  15-64, 65+) for Ghana and the 10 regions (region x age cells carry the age
  group in `age_group`). Its two count rows (total population, persons with
  disability) are dropped by line fixes. (Table 13.1 reprints the all-ages
  regional rates; not read again.)
* Monograph Table 3.1 ("With a disability" row only)  rate by sex x urban /
  rural (table_ref "Monograph Table 3.1"); its national 3.0 equals the
  Analytical Report's and is kept once. The type-of-disability rows of that
  table are a distribution of PWD and are not emitted.

NOT EMITTED: district rates (the 216 district analytical reports print them,
one PDF per district - not collected in this pilot); distributions of PWD by
region, type, ethnicity, education, ... (shares of PWD, not prevalence).
"""
from __future__ import annotations

from .hhs_report import GCol, GridSpec, parse_grid, read_pages, to_frame

SURVEY = "Ghana PHC 2010"
PERIOD = "2010"
REFERENCE_PERIOD = "2010"

POP = "Persons (any serious disability limiting full participation in life activities)"

SPECS = [
    GridSpec("13.7", "Distribution of disability rate by age and region", 4,
             [[GCol(0), GCol(1, age="0-14"), GCol(2, age="15-64"), GCol(3, age="65+")]],
             topic="disability_prevalence", population=POP, rows="place", row_default="region",
             total_labels=("All regions",), pages=1,
             expect=("All regions", "Western", "Upper West"),
             fixes={"Total Population 24,658,823 9,450,398 14,040,893 1,167,532": None,
                    "With disability 737,743 132,881 441,405 163,457": None}),
]
MONO = [
    GridSpec("3.1", "Distribution of disability by sex and type of locality", 9,
             [[GCol(0), GCol(1, place="Urban"), GCol(2, place="Rural"),
               GCol(3, sex="male"), GCol(4, sex="male", place="Urban"), GCol(5, sex="male", place="Rural"),
               GCol(6, sex="female"), GCol(7, sex="female", place="Urban"),
               GCol(8, sex="female", place="Rural")]],
             topic="disability_prevalence", population=POP, rows="place",
             total_labels=("With a disability",), keep=("With a disability",),
             expect=("With a disability",), pages=1),
]

SOURCE_FILE = ("Ghana", "ghana_phc_2010_national_analytical_report.pdf")
CHECKS = {("disability_prevalence", POP): 3.0}


def _add(recs, seen, new):
    for r in new:
        k = (r["sex"], r["age_group"], r["breakdown"], r["breakdown_value"], r["geography"])
        if k in seen:
            if seen[k] != r["value"] or r["breakdown"] != "total":
                raise ValueError(f"conflicting census rows {k}: {seen[k]} vs {r['value']}")
            continue
        seen[k] = r["value"]
        recs.append(r)


def parse(local_path: str, extras: list | None = None):
    recs, seen = [], {}
    pages = read_pages(local_path)
    _add(recs, seen, [r for s in SPECS for r in parse_grid(pages, s)])
    del pages
    for path in extras or []:
        if path.lower().endswith("disability_monograph.pdf"):
            mono = read_pages(path)
            new = [r for s in MONO for r in parse_grid(mono, s)]
            for r in new:
                r["table_ref"] = "Monograph Table 3.1"
            _add(recs, seen, new)
    return to_frame(recs, SURVEY, PERIOD, REFERENCE_PERIOD, survey_type="census")


PARSERS = {"ghana_phc_2010": parse}
