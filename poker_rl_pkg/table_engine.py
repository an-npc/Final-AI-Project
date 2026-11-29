"""Training table — copy of the server's rules for self-play."""
import numpy as np
from .evaluator import eval_hand

STREETS = ["preflop", "flop", "turn", "river"]


class Table:
    def __init__(self, sb, bb, start_stack, rng):
        self.sb_amt, self.bb_amt = sb, bb
        self.start_stack = start_stack
        self.rng = rng
        self.n = 0
        self.stack = []
        self.bet = []
        self.folded = []
        self.allin = []
        self.hole = []
        self.board = []
        self.pot = 0
        self.current_bet = 0
        self.min_raise = bb
        self.street = 0
        self.cur = 0
        self.acted_at = {}
        self.done = False

    def new_hand(self, n):
        """Deal a new hand with n players."""
        assert 2 <= n <= 13
        self.n = n
        self.stack = [self.start_stack] * n
        self.bet = [0] * n
        self.folded = [False] * n
        self.allin = [False] * n
        self.hole = [[] for _ in range(n)]
        self.board = []
        self.pot = 0
        self.current_bet = 0
        self.min_raise = self.bb_amt
        self.street = 0
        self.acted_at = {}
        self.done = False

        # shuffle and deal
        deck = list(range(52))
        self.rng.shuffle(deck)
        for i in range(n):
            self.hole[i] = [deck.pop(), deck.pop()]
        self.board = [deck.pop() for _ in range(5)]

        # blinds
        self.button = int(self.rng.integers(n))
        if n == 2:
            self.sb_seat, self.bb_seat = self.button, (self.button + 1) % n
        else:
            self.sb_seat, self.bb_seat = (self.button + 1) % n, (self.button + 2) % n

        self._commit(self.sb_seat, self.sb_amt)
        self._commit(self.bb_seat, self.bb_amt)
        self.current_bet = self.bb_amt
        self.cur = (self.bb_seat + 1) % n
        while self.folded[self.cur] or self.allin[self.cur]:
            self.cur = (self.cur + 1) % n

    def _commit(self, i, amount):
        """Player i puts chips into the pot."""
        actual = min(amount, self.stack[i])
        self.stack[i] -= actual
        self.bet[i] += actual
        self.pot += actual
        if self.stack[i] == 0:
            self.allin[i] = True

    def view(self, i):
        """Build a View for player i."""
        from .view import View
        return View(
            n=self.n, me=i, button=self.button, sb=self.sb_seat, bb=self.bb_seat,
            hole=self.hole[i], board=self.board[:3 + self.street] if self.street > 0 else [],
            street=self.street, pot=self.pot, current_bet=self.current_bet,
            min_raise=self.min_raise, start_stack=self.start_stack, big_blind=self.bb_amt,
            stack=list(self.stack), bet=list(self.bet), folded=list(self.folded),
            allin=list(self.allin), can_raise=self.can_raise(i)
        )

    def can_raise(self, i):
        """Can player i raise? (short all-in reopen rule)"""
        faced = self.acted_at.get(i)
        return not (faced is not None and faced > 0 and self.current_bet - faced < self.min_raise)

    def apply_action(self, i, action, amount=0):
        """Apply player i's action."""
        if action == "fold":
            self.folded[i] = True
        elif action in ("call", "check"):
            to_call = self.current_bet - self.bet[i]
            self._commit(i, to_call)
        elif action in ("raise", "bet", "all-in"):
            if amount == 0:
                amount = self.bet[i] + self.stack[i]
            raise_amt = max(amount - self.bet[i], self.min_raise)
            self._commit(i, raise_amt)
            if amount > self.current_bet and not self.allin[i]:
                self.min_raise = amount - self.current_bet
            self.current_bet = amount

        self.acted_at[i] = self.current_bet
        return None  # no error for now (simplified)

    def next_player(self):
        """Advance to the next active player."""
        start = self.cur
        while True:
            self.cur = (self.cur + 1) % self.n
            if not self.folded[self.cur] and not self.allin[self.cur]:
                return self.cur
            if self.cur == start:
                break
        return None

    def street_complete(self):
        """Check if the current betting round is over."""
        for i in range(self.n):
            if not self.folded[i] and not self.allin[i]:
                if self.bet[i] < self.current_bet or self.acted_at.get(i, 0) < self.current_bet:
                    return False
        return True

    def advance_street(self):
        """Move to the next street."""
        # return uncalled bets
        for i in range(self.n):
            if not self.folded[i] and self.bet[i] > self.current_bet:
                refund = self.bet[i] - self.current_bet
                self.stack[i] += refund
                self.pot -= refund
                self.bet[i] = self.current_bet

        self.street += 1
        if self.street == 1:
            self.board[:3] = [self.rng.integers(52)] * 3
        elif self.street < 4:
            self.board[self.street + 2] = int(self.rng.integers(52))

        self.current_bet = 0
        self.min_raise = self.bb_amt
        self.acted_at = {}
        for i in range(self.n):
            self.bet[i] = 0

    def showdown(self):
        """Determine the winner and distribute the pot."""
        active = [i for i in range(self.n) if not self.folded[i]]
        best_score, winners = -1, []
        for i in active:
            score = eval_hand(tuple(sorted(set(self.hole[i] + self.board))))
            if score > best_score:
                best_score = score
                winners = [i]
            elif score == best_score:
                winners.append(i)

        share = self.pot // len(winners)
        for i in winners:
            self.stack[i] += share
        self.pot = 0
        return winners
