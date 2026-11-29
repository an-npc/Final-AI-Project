"""Section 8. Observation encoding: View -> network input vector (includes equity inputs).

Code copied verbatim from main.ipynb (cell-16).
"""
import math

import numpy as np

from .constants import MAX_SEATS
from .view import View
from .evaluator import _straight_high, hand_category
from .equity import equity


N_SCALARS = 16
N_OPP_FEAT = 9


def obs_dim():
    return (52 + 52 + 4 + N_SCALARS + MAX_SEATS + 3 + (MAX_SEATS - 1)
            + (MAX_SEATS - 1) * N_OPP_FEAT + 5 + 9 + 9 + 4)


def _draw_features(hole, board):
    """flush draw, straight draw, overcards to board, hole cards improve on the board."""
    if not board:
        return [0.0, 0.0, 0.0, 0.0]
    cards = hole + board
    fd = 0.0
    if len(board) < 5:
        for s in range(4):
            n_s = sum(1 for c in cards if c & 3 == s)
            if n_s == 4 and any(c & 3 == s for c in hole):
                fd = 1.0
    sd = 0.0
    rmask = 0
    for c in cards:
        rmask |= 1 << (c >> 2)
    if len(board) < 5 and _straight_high(rmask) < 0:
        ext = (rmask << 1) | (1 if rmask >> 12 & 1 else 0)          # bit 0 = ace low
        hole_bits = 0
        for c in hole:
            r = c >> 2
            hole_bits |= 1 << (r + 1)
            if r == 12:
                hole_bits |= 1
        for lo in range(0, 10):
            w = 0b11111 << lo
            if bin(ext & w).count("1") == 4 and ext & hole_bits & w:
                sd = 1.0
                break
    bmax = max(c >> 2 for c in board)
    over = sum(1 for c in hole if c >> 2 > bmax) / 2
    improves = float(hand_category(cards) > hand_category(board))
    return [fd, sd, over, improves]


def encode(v: View):
    n, i = v.n, v.me
    S = float(v.start_stack)
    bb = float(v.big_blind)
    x = np.zeros(obs_dim(), dtype=np.float32)
    o = 0
    for c in v.hole:
        x[o + c] = 1
    o += 52
    for c in v.board:
        x[o + c] = 1
    o += 52
    x[o + v.street] = 1
    o += 4

    call_amt = v.current_bet - v.bet[i]
    contrib = [S - s for s in v.stack]          # chips put in this hand, if stacks start at start_stack
    pot = v.pot
    live = sum(1 for f in v.folded if not f)
    actors = sum(1 for j in range(n) if not v.folded[j] and not v.allin[j])
    facing = sum(1 for j in range(n) if j != i and not v.folded[j] and not v.allin[j] and v.bet[j] < v.current_bet)
    pot_odds = call_amt / (pot + call_amt) if call_amt > 0 else 0.0
    eq = equity(v.hole, v.board, live - 1)      # team equity tables, vs the opponents still in the hand
    x[o:o + N_SCALARS] = [
        pot / S, call_amt / S, v.stack[i] / S, v.bet[i] / S, contrib[i] / S,
        v.current_bet / S, v.min_raise / S, pot_odds,
        min(v.stack[i] / max(pot, 1), 10) / 10,
        math.log1p(pot / bb) / 5, math.log1p(call_amt / bb) / 5,
        live / n, actors / n, facing / n,
        eq, eq - pot_odds,                      # > 0 means calling is profitable on raw equity
    ]
    o += N_SCALARS

    # position: seats from the button (0 = button), flags, and order postflop
    x[o + (v.button - i) % n] = 1
    o += MAX_SEATS
    pos = (i - v.button - 1) % n                # 0 = first to act postflop, n-1 = button
    x[o:o + 3] = [float(i == v.sb), float(i == v.bb), pos / max(n - 1, 1)]
    o += 3
    x[o + min(n, MAX_SEATS) - 2] = 1            # table size one-hot (2..20)
    o += MAX_SEATS - 1

    # opponents, clockwise from my left
    for k in range(1, min(n, MAX_SEATS)):
        j = (i + k) % n
        in_hand = not v.folded[j]
        x[o:o + N_OPP_FEAT] = [
            1.0, float(in_hand), float(v.allin[j]), v.stack[j] / S, v.bet[j] / S, contrib[j] / S,
            float(in_hand and v.bet[j] == v.current_bet),
            float((j - v.button - 1) % n > pos), float(j == v.button),
        ]
        o += N_OPP_FEAT
    o += (MAX_SEATS - min(n, MAX_SEATS)) * N_OPP_FEAT

    r1, r2 = sorted([c >> 2 for c in v.hole], reverse=True)
    suited = (v.hole[0] & 3) == (v.hole[1] & 3)
    x[o:o + 5] = [float(r1 == r2), float(suited), r1 / 12, r2 / 12, (r1 - r2) / 12]
    o += 5
    cat = hand_category(v.hole + v.board) if v.board else (1 if r1 == r2 else 0)
    x[o + cat] = 1
    o += 9
    if v.board:
        x[o + hand_category(v.board)] = 1
    o += 9
    x[o:o + 4] = _draw_features(v.hole, v.board)
    o += 4
    assert o == len(x)
    return x
