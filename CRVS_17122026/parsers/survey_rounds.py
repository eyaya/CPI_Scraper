"""Birth registration tables of the DHS / MICS reports the health indicator retains: one parser per
round, `<round>_birthreg`. The table, its pages and its layout are the round's entry in rounds.py;
the reading, and the proof that the certificate parts add up, is _survey_br.py.

CHECKS pins the national share of every round (_round_totals.py)."""
from functools import partial

from ._round_totals import TOTALS
from ._survey_br import read_round, source_file
from .rounds import ROUNDS

PARSERS = {f"{n}_birthreg": partial(read_round, name=n, spec=s) for n, s in ROUNDS.items()}
SOURCE_FILE = {f"{n}_birthreg": source_file(n) for n in ROUNDS}
CHECKS = {f"{n}_birthreg": [(dict(topic=t, period=p), v)] for n, (t, p, v) in TOTALS.items()}
