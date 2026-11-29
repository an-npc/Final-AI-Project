"""Section 5. Equity from the team's lookup tables (AI-generated, Claude Code; Colton's tables).

Code copied verbatim from main.ipynb (cell-10).
"""
from functools import lru_cache

from phevaluator import Card

from models.equity.buckets import lookup_equity


EQUITY_MAX_OPPONENTS = 4
EQUITY_FALLBACK_MS = 10      # short Monte Carlo for situations missing from the tables; keeps training fast
_PHE_CARDS = [Card("23456789TJQKA"[c >> 2] + "hdcs"[c & 3]) for c in range(52)]   # our int -> phevaluator Card


def equity(hole, board, opponents):
    """Pr(win) of our hole cards against `opponents` live opponents, from the team's equity tables."""
    opponents = max(1, min(opponents, EQUITY_MAX_OPPONENTS))
    return _equity(tuple(sorted(hole)), tuple(sorted(board)), opponents)


@lru_cache(maxsize=500_000)   # the Monte Carlo fallback is random: caching keeps one answer per situation
def _equity(hole, board, opponents):
    return lookup_equity([_PHE_CARDS[c] for c in hole], [_PHE_CARDS[c] for c in board], opponents,
                         fallback_ms=EQUITY_FALLBACK_MS)["equity"]
