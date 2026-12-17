"""NBS Seychelles, "Mid-year population estimates, registered births and
deaths, 1971-2016" workbook (source: NBS / Civil Status Office).

Births, deaths, infant deaths and the crude and infant rates. The title says
"registered", so the time basis is registration. Note marks after a year
("1991(4)") become `flag` text. Population is the population indicator's.
"""
from __future__ import annotations

import re

import pandas as pd

from ._common import row

SURVEY = "Seychelles Population and Vital Statistics"
_COLS = [(2, "registered_births", "Live births", "count", "events"),
         (3, "crude_birth_rate", "Mid-year population", "rate", "per_1000_population"),
         (4, "registered_deaths", "Deaths", "count", "events"),
         (5, "crude_death_rate", "Mid-year population", "rate", "per_1000_population"),
         (6, "registered_infant_deaths", "Deaths under one year of age", "count", "events"),
         (7, "infant_mortality_rate", "Live births", "rate", "per_1000_live_births")]


def parse(path: str) -> pd.DataFrame:
    d = pd.read_excel(path, header=None)
    if "REGISTERED BIRTHS AND DEATHS" not in str(d.iat[0, 0]).upper():
        raise ValueError(f"unexpected title: {d.iat[0, 0]!r}")
    heads = [re.sub(r"\s+", " ", str(x)).strip() for x in d.iloc[4, 1:8]]
    if heads != ["Population", "Live Births", "Rate", "Deaths", "Rate", "Deaths", "Mortality Rate"]:
        raise ValueError(f"column headings moved: {heads}")
    notes = {}
    for x in d.iloc[52:].to_numpy().ravel():
        m = re.match(r"^\s*(?:Notes:)?\s*\((\d+)\)\s*(.+)$", str(x), re.S)
        if m:
            notes[m.group(1)] = re.sub(r"\s+", " ", m.group(2)).strip()
    out = []
    for r in d.iloc[5:].itertuples(index=False):
        m = re.fullmatch(r"(\d{4})(?:\.0)?\s*(?:\(\s*(\d+)\s*\))?", str(r[0]).strip())
        if not m:
            continue
        y, note = m.groups()
        if note and note not in notes:
            raise ValueError(f"{r[0]!r}: note {note} not found")
        for c, topic, pop, measure, unit in _COLS:
            if pd.isna(r[c]):
                raise ValueError(f"{y}: empty {topic}")
            out.append(row(survey=SURVEY, topic=topic, population=pop, period=y,
                           time_basis="registration", measure=measure, unit=unit,
                           value=float(r[c]), flag=notes.get(note, ""),
                           table_ref="Population & Vital Statistics, sheet 1"))
    return pd.DataFrame(out)


PARSERS = {"seychelles_vital": parse}
SOURCE_FILE = "indicators/population/source_data/Seychelles/NBS_Seychelles_Population_Vital_Statistics.xlsx"
CHECKS = [
    (dict(topic="registered_births", period="1971"), 1837),
    (dict(topic="registered_births", period="2016"), 1645),
    (dict(topic="registered_deaths", period="2016"), 747),
    (dict(topic="registered_infant_deaths", period="1974"), 73),
    (dict(topic="infant_mortality_rate", period="1977"), 43.2),
    (dict(topic="crude_birth_rate", period="1987"), 24.5),
]
