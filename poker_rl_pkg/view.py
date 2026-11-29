"""Section 6. View: what one player can see; shared by the training table and the live bot.

Code copied verbatim from main.ipynb (cell-12).
"""
from .constants import SUITS, PHASE_TO_STREET


class View:
    __slots__ = ("n", "me", "button", "sb", "bb", "hole", "board", "street", "pot", "current_bet",
                 "min_raise", "start_stack", "big_blind", "stack", "bet", "folded", "allin", "can_raise")

    def __init__(self, **kw):
        for k in self.__slots__:
            setattr(self, k, kw.get(k))


def view_from_state(state, my_id):
    """Convert a server `state` payload into a View for player `my_id`."""
    dealt = [p for p in state["players"] if p["hole_cards"]]       # join order == seat order
    ids = [p["id"] for p in dealt]
    me = ids.index(my_id)

    def card(c):
        return (int(c["rank"]) - 2) * 4 + SUITS.index(c["suit"])

    def idx(pid):
        return ids.index(pid) if pid in ids else -1

    return View(
        n=len(dealt), me=me, button=idx(state["dealer"]),
        sb=idx(state.get("small_blind_player")), bb=idx(state.get("big_blind_player")),
        hole=[card(c) for c in dealt[me]["hole_cards"]],
        board=[card(c) for c in state["community_cards"]],
        street=PHASE_TO_STREET[state["phase"]],
        pot=state["pot"], current_bet=state["current_bet"], min_raise=state["minimum_raise"],
        start_stack=state["starting_stack"], big_blind=state["big_blind"],
        stack=[p["stack"] for p in dealt], bet=[p["bet"] for p in dealt],
        folded=[p["folded"] for p in dealt], allin=[p["all_in"] for p in dealt],
        can_raise=None,   # the live bot fills this in with BaseBot.can_raise()
    )
