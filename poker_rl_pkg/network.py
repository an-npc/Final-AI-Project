"""Section 10. Network (made by Parker): shared body, policy head `pi` and value head `v`.

Code copied verbatim from main.ipynb (cell-20).
"""
import torch
import torch.nn as nn

from .constants import OBS_VERSION, NUM_ACTIONS
from .encode import obs_dim


class PolicyNet(nn.Module):
    def __init__(self, in_dim, hidden):
        super().__init__()
        self.body = nn.Sequential(
            nn.Linear(in_dim, hidden), nn.LayerNorm(hidden), nn.GELU(),
            nn.Linear(hidden, hidden), nn.LayerNorm(hidden), nn.GELU(),
            nn.Linear(hidden, hidden // 2), nn.LayerNorm(hidden // 2), nn.GELU(),
        )
        self.pi = nn.Linear(hidden // 2, NUM_ACTIONS)
        self.v = nn.Linear(hidden // 2, 1)

    def forward(self, x, mask):
        h = self.body(x)
        logits = self.pi(h).masked_fill(~mask, -1e9)
        return logits, self.v(h).squeeze(-1)


def save_policy(net, path, hidden):
    torch.save({"version": OBS_VERSION, "obs_dim": obs_dim(), "hidden": hidden,
                "state_dict": {k: v.detach().cpu() for k, v in net.state_dict().items()}}, path)


def load_policy(path, device="cpu"):
    d = torch.load(path, map_location=device, weights_only=False)
    if not isinstance(d, dict) or d.get("version") != OBS_VERSION:
        raise ValueError(f"{path} was not saved by this version of the notebook ({OBS_VERSION}); retrain.")
    net = PolicyNet(d["obs_dim"], d["hidden"]).to(device)
    net.load_state_dict(d["state_dict"])
    net.eval()
    return net
