"""Section 11. Baseline opponents for evaluation: a random bot and a calling station.

Code copied verbatim from main.ipynb (cell-22).
"""
import numpy as np


def random_bot(mask, rng):
    return int(rng.choice(np.flatnonzero(mask)))


def calling_station(mask, rng):
    return 1
