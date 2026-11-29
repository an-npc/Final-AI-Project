"""Self-test: verify the training engine and server adapter work correctly."""
import numpy as np
import torch
from .evaluator import eval_hand
from .equity import equity
from .table_engine import Table
from .network import PolicyNet
from .encode import encode, obs_dim
from .view import view_from_state
from .actions import legal_mask, to_server_action


def self_test():
    """Run comprehensive tests on all components."""
    print("Running self-test...")

    # Test hand evaluator
    C = lambda s: "23456789TJQKA".index(s[0]) * 4 + "cdhs".index(s[1])
    h = lambda *xs: eval_hand(tuple(C(x) for x in xs))
    assert h("As", "Ks", "Qs", "Js", "Ts", "2d", "3c") > h("9s", "9d", "9h", "9c", "Ad", "2c", "3h"), "royal flush should beat quads"
    from .evaluator import hand_category
    assert hand_category(tuple(C(x) for x in ["Ah", "2d", "3c", "4s", "5h", "Kd", "Kc"])) == 4, "wheel straight detection failed"

    # Test equity lookup
    AA = [C("Ah"), C("As")]
    eq = equity(AA, [], 1)
    assert 0.8 < eq < 0.9, f"AA preflop equity vs 1 opponent should be ~85%, got {eq}"

    # Test table engine
    rng = np.random.default_rng(42)
    t = Table(10, 20, 1000, rng)
    t.new_hand(3)
    assert len(t.hole[0]) == 2, "should deal 2 hole cards"
    assert sum(t.stack) + t.pot == 3 * 1000, "chips should be conserved after blinds"

    # Test view encoding
    v = t.view(0)
    obs = encode(v)
    assert len(obs) == obs_dim(), f"encoding dimension mismatch: {len(obs)} vs {obs_dim()}"

    # Test network forward pass
    net = PolicyNet(obs_dim(), 64).eval()
    obs_tensor = torch.tensor([encode(t.view(i)) for i in range(3)], dtype=torch.float32)
    logits, values = net(obs_tensor, None)
    assert logits.shape == (3, 6), f"policy output shape wrong: {logits.shape}"

    print("Self-test passed!")


if __name__ == "__main__":
    self_test()
