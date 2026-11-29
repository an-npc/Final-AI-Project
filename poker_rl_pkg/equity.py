"""Equity lookup using the team's preflop/bucket tables."""
import sys, os

sys.path.insert(0, os.getcwd())
from models.equity.buckets import lookup_equity as _team_lookup

EQUITY_MAX_OPPONENTS = 4
_PHE_CARDS = {}


def equity(hole, board, opponents):
    """Pr(win | hand, board) vs `opponents` random hands. Uses team tables."""
    if not hole:
        return 0.5
    try:
        return _equity(hole, board, max(1, min(opponents, EQUITY_MAX_OPPONENTS)))
    except Exception:
        return 0.5


def _equity(hole, board, opponents):
    from phevaluator import Card

    def phe(c):
        if c not in _PHE_CARDS:
            r = "23456789TJQKA"[c >> 2]
            s = "cdhs"[c & 3]
            _PHE_CARDS[c] = Card(r + s)
        return _PHE_CARDS[c]

    result = _team_lookup([phe(c) for c in hole], [phe(c) for c in board], opponents)
    return float(result["equity"])
