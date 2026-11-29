"""Section 9. Training table: a fast copy of the server's PokerEngine rules for self-play.

Code copied verbatim from main.ipynb (cell-18).
"""
from .constants import SUITS
from .view import View
from .evaluator import eval_hand


class Table:
    def __init__(self, sb, bb, start_stack, rng):
        self.sb_amt, self.bb_amt = sb, bb
        self.start_stack = start_stack
        self.rng = rng
        self.done = True

    # --- hand setup -------------------------------------------------------
    def new_hand(self, n, button=None, deck=None):
        self.n = n
        self.button = int(self.rng.integers(n)) if button is None else button
        self.deck = list(deck) if deck is not None else self.rng.permutation(52).tolist()
        self.hole = [[] for _ in range(n)]
        for _ in range(2):                      # deal from left of the button; button last
            for k in range(1, n + 1):
                self.hole[(self.button + k) % n].append(self.deck.pop())
        self.board = []
        self.stack = [self.start_stack] * n
        self.bet = [0] * n
        self.contrib = [0] * n
        self.folded = [False] * n
        self.allin = [False] * n
        self.street = 0
        self.done = False
        self.result = None
        self.round_acted, self.acted_at = set(), {}
        self.current_bet, self.min_raise = 0, self.bb_amt
        if n == 2:
            self.sb_seat, self.bb_seat = self.button, (self.button + 1) % n
        else:
            self.sb_seat, self.bb_seat = (self.button + 1) % n, (self.button + 2) % n
        self._commit(self.sb_seat, self.sb_amt)
        self._commit(self.bb_seat, self.bb_amt)
        self.current_bet = self.bb_amt
        self.cur = self._next_actor(self.bb_seat)
        self._finish_if_ready()

    def _commit(self, i, amt):
        amt = min(amt, self.stack[i])
        self.stack[i] -= amt
        self.bet[i] += amt
        self.contrib[i] += amt
        if self.stack[i] == 0:
            self.allin[i] = True

    @property
    def pot(self):
        return sum(self.contrib)

    def _can_act(self, i):
        return not self.folded[i] and not self.allin[i]

    def _next_actor(self, start):
        for k in range(1, self.n + 1):
            j = (start + k) % self.n
            if self._can_act(j):
                return j
        return None

    def can_raise(self, i):
        if not any(self._can_act(j) for j in range(self.n) if j != i):
            return False
        faced = self.acted_at.get(i)
        return not (faced is not None and faced > 0 and self.current_bet - faced < self.min_raise)

    def view(self, i):
        return View(n=self.n, me=i, button=self.button, sb=self.sb_seat, bb=self.bb_seat,
                    hole=self.hole[i], board=self.board, street=self.street, pot=self.pot,
                    current_bet=self.current_bet, min_raise=self.min_raise,
                    start_stack=self.start_stack, big_blind=self.bb_amt,
                    stack=self.stack, bet=self.bet, folded=self.folded, allin=self.allin,
                    can_raise=self.can_raise(i))

    # --- stepping (mirror of PokerEngine.place_action) -------------------
    def apply(self, action, amount=0):
        """Apply a server-style action for the current player. Returns an error string or None."""
        i = self.cur
        if action == "fold":
            self.folded[i] = True
        elif action == "check":
            if self.bet[i] != self.current_bet:
                return "Cannot check while facing a bet"
        elif action == "call":
            self._commit(i, self.current_bet - self.bet[i])
        elif action in ("raise", "bet"):
            if action == "bet" and self.current_bet != 0:
                return "Use raise when facing an existing bet"
            if not any(self._can_act(j) for j in range(self.n) if j != i):
                return "Cannot bet or raise against only all-in opponents"
            if amount <= self.current_bet:
                return "Raise target must exceed the current bet"
            if amount > self.bet[i] + self.stack[i]:
                return "Raise exceeds available stack"
            raise_size = amount - self.current_bet
            is_all_in = amount == self.bet[i] + self.stack[i]
            if raise_size < self.min_raise and not is_all_in:
                return f"Raise must increase the bet by at least {self.min_raise}"
            faced = self.acted_at.get(i)
            if faced is not None and faced > 0 and self.current_bet - faced < self.min_raise:
                return "A short all-in did not reopen raising"
            self._commit(i, amount - self.bet[i])
            self.current_bet = self.bet[i]
            if raise_size >= self.min_raise:
                self.min_raise = raise_size
                self.round_acted = {i}
        else:
            return "Invalid action"
        self.round_acted.add(i)
        self.acted_at[i] = self.current_bet
        street_before = self.street
        self._finish_if_ready()
        if not self.done and self.street == street_before:
            self.cur = self._next_actor(i)
            self._finish_if_ready()
        return None

    def _round_complete(self):
        contenders = [j for j in range(self.n) if not self.folded[j]]
        if len(contenders) <= 1:
            return True
        actors = [j for j in contenders if not self.allin[j]]
        if len(actors) <= 1:
            return not actors or self.bet[actors[0]] >= max(self.bet[j] for j in contenders)
        return all(self.allin[j] or (j in self.round_acted and self.bet[j] == self.current_bet)
                   for j in contenders)

    def _finish_if_ready(self):
        while not self.done and self._round_complete():
            self._return_uncalled_bet()
            if sum(1 for f in self.folded if not f) <= 1:
                self._resolve()
                return
            self._advance()

    def _return_uncalled_bet(self):
        top = max(self.bet)
        rest = sorted(self.bet, reverse=True)[1] if self.n > 1 else 0
        excess = top - rest
        if excess:
            j = self.bet.index(top)
            self.bet[j] -= excess
            self.contrib[j] -= excess
            self.stack[j] += excess
            self.allin[j] = False

    def _advance(self):
        if self.street == 3:
            self._resolve()
            return
        self.street += 1
        self.round_acted, self.acted_at = set(), {}
        self.current_bet, self.min_raise = 0, self.bb_amt
        self.bet = [0] * self.n
        self.deck.pop()                                     # burn
        self.board += [self.deck.pop() for _ in range(3 if self.street == 1 else 1)]
        self.cur = self._next_actor(self.button)

    def _resolve(self):
        n = self.n
        contenders = [j for j in range(n) if not self.folded[j]]
        pay = [0] * n
        if len(contenders) <= 1:
            if contenders:
                pay[contenders[0]] = self.pot
        else:
            scores = {j: eval_hand(self.hole[j] + self.board) for j in contenders}
            order = [(self.button + k) % n for k in range(1, n + 1)]
            prev = 0
            for level in sorted(set(c for c in self.contrib if c)):
                layer = (level - prev) * sum(1 for c in self.contrib if c >= level)
                elig = [j for j in contenders if self.contrib[j] >= level]
                if elig:
                    best = max(scores[j] for j in elig)
                    winners = [j for j in elig if scores[j] == best]
                    share, rem = divmod(layer, len(winners))
                    for w in winners:
                        pay[w] += share
                    for w in [j for j in order if j in winners][:rem]:
                        pay[w] += 1
                prev = level
        for j in range(n):
            self.stack[j] += pay[j]
        self.payouts = pay
        self.result = [(pay[j] - self.contrib[j]) / self.bb_amt for j in range(n)]   # in BB
        self.done = True
        self.cur = None

    # --- server-format snapshot (used by the self-test to check the live adapter) ----
    def server_state(self, i, ids):
        def card(c):
            return {"rank": c // 4 + 2, "suit": SUITS[c % 4], "label": "x"}
        hidden = {"rank": "?", "suit": "?", "label": "??"}
        players = [{"id": ids[j], "name": ids[j], "stack": self.stack[j], "bet": self.bet[j],
                    "folded": self.folded[j], "all_in": self.allin[j], "connected": True,
                    "hole_cards": [card(c) for c in self.hole[j]] if j == i else [hidden, hidden],
                    "profit_loss": 0, "hands_played": 0} for j in range(self.n)]
        return {"phase": ["PREFLOP", "FLOP", "TURN", "RIVER"][self.street], "pot": self.pot,
                "community_cards": [card(c) for c in self.board], "players": players,
                "current_turn": ids[self.cur], "dealer": ids[self.button],
                "small_blind_player": ids[self.sb_seat], "big_blind_player": ids[self.bb_seat],
                "current_bet": self.current_bet, "minimum_raise": self.min_raise,
                "starting_stack": self.start_stack, "big_blind": self.bb_amt,
                "small_blind": self.sb_amt}
