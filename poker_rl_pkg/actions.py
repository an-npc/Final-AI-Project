"""Section 7. Actions: 6 abstract actions -> server actions, and the legal-action mask.

Code copied verbatim from main.ipynb (cell-14).
"""
import numpy as np

from .constants import NUM_ACTIONS, RAISE_FRACS


def raise_target(v, a):
    """Street-total chips for abstract raise action a (2..5)."""
    i = v.me
    max_to = v.bet[i] + v.stack[i]
    if a == 5:
        return max_to
    call_amt = v.current_bet - v.bet[i]
    raise_by = max(int(RAISE_FRACS[a] * (v.pot + call_amt)), v.min_raise)
    return min(v.current_bet + raise_by, max_to)


def legal_mask(v):
    i = v.me
    m = np.zeros(NUM_ACTIONS, dtype=bool)
    call_amt = v.current_bet - v.bet[i]
    m[1] = True
    if call_amt > 0:
        m[0] = True
    others_can_act = any(not v.folded[j] and not v.allin[j] for j in range(v.n) if j != i)
    can_raise = True if v.can_raise is None else v.can_raise
    if v.stack[i] > call_amt and others_can_act and can_raise:
        max_to = v.bet[i] + v.stack[i]
        m[5] = True
        for a in (2, 3, 4):
            if raise_target(v, a) < max_to:
                m[a] = True
    return m


def to_server_action(v, a):
    """Abstract action -> (server action string, amount)."""
    if a == 0:
        return "fold", 0
    if a == 1:
        return ("check", 0) if v.current_bet == v.bet[v.me] else ("call", 0)
    return "raise", int(raise_target(v, a))
