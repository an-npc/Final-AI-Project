"""Live bot adapter — wraps the trained policy for the poker server."""
import torch
from models.bot.BaseBot import BaseBot
from .view import view_from_state
from .encode import encode
from .actions import legal_mask, to_server_action


class RLBot(BaseBot):
    """Connects a trained PolicyNet to the live poker server via BaseBot."""

    def __init__(self, net, greedy=False):
        super().__init__()
        self.net = net
        self.greedy = greedy  # True = argmax; False = sample from distribution

    def choose_action(self, state):
        """Decide action based on trained policy."""
        v = view_from_state(state, self.id)
        v.can_raise = self.can_raise(state)

        obs = torch.tensor(encode(v), device=self.net.device).unsqueeze(0)
        mask = legal_mask(v)
        mask_tensor = torch.tensor(mask, device=self.net.device).unsqueeze(0)

        with torch.no_grad():
            logits, _ = self.net(obs, mask_tensor)

        if self.greedy:
            action_idx = int(logits.argmax(dim=-1))
        else:
            probs = torch.softmax(logits[0], dim=-1)
            action_idx = int(torch.distributions.Categorical(probs).sample())

        return to_server_action(v, action_idx)
