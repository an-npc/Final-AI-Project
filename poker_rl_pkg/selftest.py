"""Section 14. Self-test (Parker's; the RLBot checks are AI-generated, Claude Code).

Run it with `python -m poker_rl_pkg.selftest`, or call self_test().

Code copied verbatim from main.ipynb (cell-28).
"""
import numpy as np

from .constants import SUITS
from .evaluator import eval_hand
from .equity import equity
from .view import view_from_state
from .actions import legal_mask, to_server_action
from .encode import encode, obs_dim
from .table_engine import Table
from .network import PolicyNet
from .bot import RLBot


def self_test():
    C = lambda s: "23456789TJQKA".index(s[0]) * 4 + "cdhs".index(s[1])
    h = lambda *xs: eval_hand([C(x) for x in xs])
    assert h("As", "Ks", "Qs", "Js", "Ts", "2d", "3c") > h("9s", "9d", "9h", "9c", "Ad", "2c", "3h")
    assert h("Ah", "2d", "3c", "4s", "5h", "Kd", "Kc") >> 20 == 4
    assert h("Kh", "Kd", "Kc", "2s", "2h", "2d", "As") >> 20 == 6
    assert h("Ah", "Ad", "Kc", "Ks", "Qh", "Qd", "2c") > h("Ah", "Ad", "Kc", "Ks", "Jh", "Jd", "2c")
    AA = [4 * 12 + SUITS.index("hearts"), 4 * 12 + SUITS.index("spades")]
    assert 0.84 < equity(AA, [], 1) < 0.87, "AA vs 1 opponent should be about 85% (team preflop table)"
    rng = np.random.default_rng(0)
    t = Table(10, 20, 1000, rng)
    net = PolicyNet(obs_dim(), 64).eval()      # untrained network, only its legality is tested
    for n in range(2, 14):
        ids = [f"p{j}" for j in range(n)]
        for hand in range(100):
            t.new_hand(n)
            bots = {pid: RLBot(net) for pid in ids if rng.random() < 0.5}   # about half the seats play as RLBot
            while not t.done:
                i = t.cur
                v = t.view(i)
                m = legal_mask(v)
                state = t.server_state(i, ids)
                # the live adapter must see exactly what training sees
                v2 = view_from_state(state, ids[i])
                assert np.array_equal(encode(v), encode(v2)), "server adapter encodes differently"
                assert np.array_equal(m & legal_mask(v2), m)
                if ids[i] in bots:          # RLBot, exactly as on the server
                    action, amount = bots[ids[i]].act(state, ids[i])
                else:
                    action, amount = to_server_action(v, int(rng.choice(np.flatnonzero(m))))
                err = t.apply(action, amount)
                assert err is None, f"{action} {amount}: {err}"
            assert sum(t.payouts) == t.pot and sum(t.contrib) == t.pot, "chips not conserved"
            assert all(s >= 0 for s in t.stack)
    print("self-test passed")


if __name__ == "__main__":
    self_test()
