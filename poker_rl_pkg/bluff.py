"""Bluffing component, layered on top of the trained policy (run_rl_bot.py --bluff).

Not part of main.ipynb: the notebook policy is unchanged and still makes every decision except one:
in a good bluffing spot, this layer sometimes replaces the policy's check with a bet.

Why: the trained policy never bluffs. Heads-up, when checked to with a weak hand or a draw after the
flop, it bet 0 times in 16,000 spots, so a weak hand it checks can only win if the opponent also has nothing.

A good bluffing spot (all must hold, with the default settings):
  - the river, and nobody has bet yet (we may bet instead of checking)
  - only one opponent is left in the hand (bluffs rarely get several players to fold)
  - our hand is hopeless: under 15% win chance from the team's equity tables, so checking almost
    always loses at showdown and a bet is the only way to win the pot
Flop/turn bluffs and semi-bluffs (betting a flush or straight draw) are supported but off: they lost
money in testing because the opponents folded only ~30% and weak hands give up their showdown value.

Bet sizing follows the break-even rule: a bluff of b x pot risks b to win 1, so it profits when the
opponent folds more than b / (1 + b) of the time (half pot: 33%, full pot: 50%).
"""
import random
from dataclasses import dataclass

from .actions import legal_mask, to_server_action
from .bot import RLBot
from .constants import RAISE_FRACS
from .encode import _draw_features
from .equity import equity
from .view import view_from_state


@dataclass
class BluffConfig:
    # defaults come from 20,000-hand tests on the server engine (see poker_rl/README.md):
    # river bluffs with hopeless hands made money; flop/turn bluffs and semi-bluffs lost it
    max_opponents: int = 1          # only bluff heads-up (one opponent left in the hand)
    streets: tuple = (3,)           # streets a pure bluff may happen on: 1 flop, 2 turn, 3 river
    weak_equity: float = 0.15       # only hands below this win chance bluff: they lose if we check
    bluff_freq: float = 0.60        # how often a hopeless hand bluffs in a bluffing spot
    bluff_action: int = 2           # 2 = raise half pot (needs 33% folds to break even)
    semi_bluff_freq: float = 0.0    # draws on the flop/turn: off, it lost 27 bb/100 vs MelBot
    semi_bluff_action: int = 3      # 3 = raise one pot (needs 50% folds, minus what the draw wins)


def break_even_fold_rate(action):
    """Share of the time the opponent must fold for a bluff of this size to break even."""
    b = RAISE_FRACS[action]
    return b / (1 + b)


class BluffingRLBot(RLBot):
    """RLBot that adds bluffs and semi-bluffs in good spots; otherwise plays the trained policy."""

    def __init__(self, net, cfg=None, greedy=False, seed=None):
        super().__init__(net, greedy)
        self.cfg = cfg or BluffConfig()
        self.rng = random.Random(seed)
        self.stats = {"decisions": 0, "bluffs": 0, "semi_bluffs": 0}

    def bluff_spot(self, v):
        """Return (abstract action, kind) if we should bluff in this spot, else None."""
        c, i = self.cfg, v.me
        if v.street == 0 or v.current_bet != v.bet[i]:   # preflop, or someone already bet
            return None
        opponents = sum(1 for j in range(v.n) if j != i and not v.folded[j])
        if not 1 <= opponents <= c.max_opponents:
            return None
        flush_draw, straight_draw, _, _ = _draw_features(v.hole, v.board)
        if (flush_draw or straight_draw) and v.street < 3 and c.semi_bluff_freq > 0:
            action, freq, kind = c.semi_bluff_action, c.semi_bluff_freq, "semi_bluffs"
        elif v.street in c.streets and equity(v.hole, v.board, opponents) < c.weak_equity:
            action, freq, kind = c.bluff_action, c.bluff_freq, "bluffs"
        else:
            return None                                    # real hand: let the policy value-bet it
        if not legal_mask(v)[action] or self.rng.random() >= freq:
            return None
        return action, kind

    def choose_action(self, state):
        self.stats["decisions"] += 1
        v = view_from_state(state, self.id)
        v.can_raise = self.can_raise(state)
        spot = self.bluff_spot(v)
        if spot is None:
            return super().choose_action(state)            # the trained policy decides
        action, kind = spot
        self.stats[kind] += 1
        return to_server_action(v, action)
