"""Policy network: MLP that maps observations to action logits + value."""
import torch
import torch.nn as nn
from . import OBS_VERSION


class PolicyNet(nn.Module):
    def __init__(self, obs_dim, hidden=512):
        super().__init__()
        self.obs_dim = obs_dim
        self.hidden = hidden
        self.trunk = nn.Sequential(
            nn.Linear(obs_dim, hidden),
            nn.ReLU(),
            nn.LayerNorm(hidden),
            nn.Linear(hidden, hidden),
            nn.ReLU(),
            nn.LayerNorm(hidden),
        )
        self.policy_head = nn.Linear(hidden, 6)  # fold, call, r0.5p, r1p, r2p, allin
        self.value_head = nn.Linear(hidden, 1)

    def forward(self, obs, mask=None):
        h = self.trunk(obs)
        logits = self.policy_head(h)
        value = self.value_head(h).squeeze(-1)
        if mask is not None:
            logits = logits + (mask - 1.0) * 1e9  # illegal actions get huge negative logit
        return logits, value


def save_policy(net, path, hidden):
    """Save the policy network for deployment."""
    torch.save({
        "version": OBS_VERSION,
        "obs_dim": net.obs_dim,
        "hidden": hidden,
        "state_dict": net.state_dict(),
    }, path)


def load_policy(path, device="cpu"):
    """Load a saved policy network."""
    d = torch.load(path, map_location=device, weights_only=False)
    if not isinstance(d, dict) or d.get("version") != OBS_VERSION:
        raise ValueError(f"{path} was not saved by this version ({OBS_VERSION}); retrain.")
    net = PolicyNet(d["obs_dim"], d["hidden"]).to(device)
    net.load_state_dict(d["state_dict"])
    net.eval()
    return net
