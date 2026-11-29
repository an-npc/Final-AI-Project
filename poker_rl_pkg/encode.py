"""Observation encoding: View -> fixed-size float vector."""
import math
from .evaluator import hand_category
from .equity import equity

MAX_SEATS = 20
N_OPP_FEAT = 9
N_SCALARS = 16


def obs_dim():
    return (52 + 52 + 4 + N_SCALARS + MAX_SEATS + 3 + MAX_SEATS - 1 +
            (MAX_SEATS - 1) * N_OPP_FEAT + 5 + 9 + 9 + 4)


def _draw_features(hole, board):
    """Flush draw / straight draw indicators."""
    if len(board) < 3:
        return [0.0] * 4
    suits = [c & 3 for c in hole + board]
    ranks = sorted(set(c >> 2 for c in hole + board))
    flush_draw = any(suits.count(s) == 4 for s in range(4))
    gapless = len(ranks) >= 5 and (ranks[-1] - ranks[0] <= 5)
    return [float(flush_draw), float(gapless), 0.0, 0.0]


def encode(v):
    """Encode a View into the network's input vector."""
    n, i = v.n, v.me
    S = float(v.start_stack)
    bb = float(v.big_blind)
    x = [0.0] * obs_dim()
    o = 0

    # hole cards (52 one-hot)
    for c in v.hole:
        x[o + c] = 1.0
    o += 52

    # board cards (52 one-hot)
    for c in v.board:
        x[o + c] = 1.0
    o += 52

    # street (4 one-hot)
    x[o + v.street] = 1.0
    o += 4

    # scalars
    call_amt = v.current_bet - v.bet[i]
    contrib = [S - s for s in v.stack]
    pot = v.pot
    live = sum(1 for f in v.folded if not f)
    actors = sum(1 for j in range(n) if not v.folded[j] and not v.allin[j])
    facing = sum(1 for j in range(n) if j != i and not v.folded[j] and not v.allin[j] and v.bet[j] < v.current_bet)
    pot_odds = call_amt / (pot + call_amt) if call_amt > 0 else 0.0
    eq = equity(v.hole, v.board, live - 1)

    x[o:o + N_SCALARS] = [
        pot / S, call_amt / S, v.stack[i] / S, v.bet[i] / S, contrib[i] / S,
        v.current_bet / S, v.min_raise / S, pot_odds,
        min(v.stack[i] / max(pot, 1), 10) / 10,
        math.log1p(pot / bb) / 5, math.log1p(call_amt / bb) / 5,
        live / n, actors / n, facing / n,
        eq, eq - pot_odds,
    ]
    o += N_SCALARS

    # position (seats from button)
    x[o + (v.button - i) % n] = 1.0
    o += MAX_SEATS
    pos = (i - v.button - 1) % n
    x[o:o + 3] = [float(i == v.sb), float(i == v.bb), pos / max(n - 1, 1)]
    o += 3

    # table size one-hot
    x[o + min(n, MAX_SEATS) - 2] = 1.0
    o += MAX_SEATS - 1

    # opponents (clockwise from left)
    for k in range(1, min(n, MAX_SEATS)):
        j = (i + k) % n
        in_hand = not v.folded[j]
        x[o:o + N_OPP_FEAT] = [
            1.0, float(in_hand), float(v.allin[j]), v.stack[j] / S, v.bet[j] / S, contrib[j] / S,
            float(in_hand and v.bet[j] == v.current_bet),
            float((j - v.button - 1) % n > pos), float(j == v.button),
        ]
        o += N_OPP_FEAT

    # hand features
    r1, r2 = sorted([c >> 2 for c in v.hole], reverse=True)
    suited = (v.hole[0] & 3) == (v.hole[1] & 3)
    x[o:o + 5] = [float(r1 == r2), float(suited), r1 / 12, r2 / 12, (r1 - r2) / 12]
    o += 5

    cat = hand_category(v.hole + v.board) if v.board else (1 if r1 == r2 else 0)
    x[o + cat] = 1.0
    o += 9

    if v.board:
        x[o + hand_category(v.board)] = 1.0
    o += 9

    x[o:o + 4] = _draw_features(v.hole, v.board)
    return x
