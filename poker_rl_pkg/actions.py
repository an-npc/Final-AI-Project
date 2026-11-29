"""Action space: 6 abstract actions mapped to server JSON."""
import math

# fold, check/call, raise-to-0.5pot, raise-to-pot, raise-to-2pot, all-in
NUM_ACTIONS = 6
ACTION_NAMES = ["fold", "call", "r0.5p", "r1p", "r2p", "allin"]
RAISE_FRACS = {2: 0.5, 3: 1.0, 4: 2.0}


def raise_target(v, a):
    """Street-total chips for abstract raise action a (2..5)."""
    call_amt = v.current_bet - v.bet[v.me]
    max_to = v.bet[v.me] + v.stack[v.me]
    if a == 5:
        return max_to
    raise_by = max(int(RAISE_FRACS[a] * (v.pot + call_amt)), v.min_raise)
    return min(v.current_bet + raise_by, max_to)


def legal_mask(v):
    """Bitmask of legal actions given the view."""
    n, i = v.n, v.me
    m = 0
    call_amt = v.current_bet - v.bet[i]
    others_can_act = any(not v.folded[j] and not v.allin[j] for j in range(n) if j != i)
    can_raise = True if v.can_raise is None else v.can_raise

    m |= 1 << 0  # fold always legal (except when facing nothing — but server handles that)
    if call_amt == 0:
        m |= 1 << 1  # check
    elif v.stack[i] >= call_amt:
        m |= 1 << 1  # call
    elif v.stack[i] > 0:
        m |= 1 << 5  # all-in (short)

    if v.stack[i] > call_amt and others_can_act and can_raise:
        max_to = v.bet[i] + v.stack[i]
        for a in range(2, 6):
            target = raise_target(v, a)
            if target > v.current_bet and target <= max_to:
                m |= 1 << a

    return m


def to_server_action(v, a):
    """Map abstract action index to server JSON (action string + amount)."""
    call_amt = v.current_bet - v.bet[v.me]
    if a == 0:
        return "fold", 0
    if a == 1:
        return ("check", 0) if call_amt == 0 else ("call", 0)
    if a == 5 or (v.stack[v.me] <= call_amt + v.min_raise):
        return "all-in", 0
    target = raise_target(v, a)
    return "raise", target
