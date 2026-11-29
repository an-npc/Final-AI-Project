"""Section 13. Live bot (made by Parker; adapted to BaseBot by Claude Code).

Code copied verbatim from main.ipynb (cell-26).
"""
import torch

from models.bot.BaseBot import BaseBot

from .view import view_from_state
from .actions import legal_mask, to_server_action
from .encode import encode


class RLBot(BaseBot):
    def __init__(self, net, greedy=False):
        super().__init__()
        self.net = net
        self.greedy = greedy     # True = always the most likely action; False = sample (harder to exploit)

    def choose_action(self, state):
        v = view_from_state(state, self.id)
        v.can_raise = self.can_raise(state)
        m = legal_mask(v)
        with torch.no_grad():
            logits, _ = self.net(torch.as_tensor(encode(v))[None], torch.as_tensor(m)[None])
        a = int(logits.argmax(-1)) if self.greedy else int(torch.distributions.Categorical(logits=logits).sample())
        return to_server_action(v, a)
