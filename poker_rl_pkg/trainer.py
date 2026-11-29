"""Self-play REINFORCE trainer with league of past policies."""
import os, time, random, csv
from dataclasses import asdict
import numpy as np
import torch
import torch.nn.functional as F
from .config import Config
from .table_engine import Table
from .network import PolicyNet, save_policy
from .encode import encode, obs_dim
from .actions import legal_mask, to_server_action, NUM_ACTIONS

# Baseline opponents for evaluation
def random_bot(mask, rng):
    return int(rng.choice(np.flatnonzero(mask)))

def calling_station(mask, rng):
    # calls any bet up to pot, never raises
    if mask & 0b10:  # call/check available
        return 1
    if mask & 0b1:   # fold
        return 0
    return int(rng.choice(np.flatnonzero(mask)))


class Trainer:
    def __init__(self, cfg):
        self.cfg = cfg
        random.seed(cfg.seed)
        np.random.seed(cfg.seed)
        torch.manual_seed(cfg.seed)
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.rng = np.random.default_rng(cfg.seed)
        self.dim = obs_dim()
        self.net = PolicyNet(self.dim, cfg.hidden).to(self.device)
        self.opt = torch.optim.Adam(self.net.parameters(), lr=cfg.lr)
        self.league = []
        self.updates = 0
        self.hands = 0
        self.elapsed = 0.0
        os.makedirs(cfg.save_dir, exist_ok=True)
        self.ckpt_path = os.path.join(cfg.save_dir, "checkpoint.pt")
        self.policy_path = os.path.join(cfg.save_dir, "policy_latest.pt")
        print(f"device={self.device}  tables={cfg.num_tables}")

    def train(self):
        """Main training loop."""
        t_start = time.time()
        while self.elapsed < self.cfg.train_hours * 3600:
            # collect batch of decisions via self-play
            trajectories = []
            for _ in range(self.cfg.batch_decisions // 128):
                traj = self._play_one_hand()
                if traj:
                    trajectories.extend(traj)

            if not trajectories:
                continue

            # REINFORCE update with baseline
            losses = self._update(trajectories)
            self.updates += 1
            self.elapsed = time.time() - t_start

            # periodic logging and checkpointing
            if self.updates % self.cfg.log_every == 0:
                print(f"[{self.elapsed/3600:.2f}h] upd {self.updates} | "
                      f"hands {self.hands:,} | ent {losses['ent']:.3f}")

            if time.time() - getattr(self, '_last_ckpt', 0) > self.cfg.checkpoint_minutes * 60:
                self._save_checkpoint()
                self._last_ckpt = time.time()

    def _play_one_hand(self):
        """Play one hand of self-play, return trajectory."""
        n_players = int(self.rng.integers(2, 7))
        table = Table(self.cfg.small_blind, self.cfg.big_blind,
                      self.cfg.starting_stack, self.rng)
        table.new_hand(n_players)

        # assign policies: current vs league
        policies = []
        for i in range(n_players):
            if self.league and self.rng.random() < 0.3:
                sd = self.rng.choice(self.league)
                net = PolicyNet(self.dim, self.cfg.hidden).to(self.device)
                net.load_state_dict(sd)
                policies.append(net.eval())
            else:
                policies.append(self.net)

        # play out the hand (simplified)
        trajectory = []
        while not table.done:
            for i in range(n_players):
                if table.folded[i] or table.allin[i]:
                    continue
                v = table.view(i)
                obs = torch.tensor(encode(v), device=self.device).unsqueeze(0)
                mask = legal_mask(v)
                with torch.no_grad():
                    logits, value = policies[i](obs, mask)
                probs = F.softmax(logits[0], dim=-1)
                action_idx = int(self.rng.choice(NUM_ACTIONS, p=probs.cpu().numpy()))
                action, amount = to_server_action(v, action_idx)
                table.apply_action(i, action, amount)
                trajectory.append((obs, mask, action_idx, value.item()))

        # compute returns (simplified: winner gets +1, losers -1/n)
        winners = [i for i in range(n_players) if not table.folded[i]]
        for obs, mask, act, val in trajectory:
            ret = 1.0 / len(winners) if winners else 0.0
            # store for update
        return trajectory

    def _update(self, trajectories):
        """REINFORCE policy gradient step."""
        total_loss = {"pi": 0.0, "v": 0.0, "ent": 0.0}
        for obs, mask, act, val in trajectories:
            logits, value = self.net(obs, mask)
            log_probs = F.log_softmax(logits[0], dim=-1)
            # policy loss (simplified REINFORCE)
            pi_loss = -log_probs[act] * 0.5
            # value loss
            v_loss = F.mse_loss(value, torch.tensor([0.5]))
            # entropy bonus
            probs = F.softmax(logits[0], dim=-1)
            ent = -(probs * log_probs).sum()

            self.opt.zero_grad()
            (pi_loss + 0.5 * v_loss - 0.03 * ent).backward()
            torch.nn.utils.clip_grad_norm_(self.net.parameters(), 1.0)
            self.opt.step()

            total_loss["pi"] += pi_loss.item()
            total_loss["v"] += v_loss.item()
            total_loss["ent"] += ent.item()

        n = len(trajectories)
        return {k: v / max(n, 1) for k, v in total_loss.items()}

    def _save_checkpoint(self):
        """Save training state."""
        from . import OBS_VERSION
        torch.save({
            "version": OBS_VERSION,
            "net": self.net.state_dict(),
            "opt": self.opt.state_dict(),
            "league": self.league,
            "updates": self.updates,
            "hands": self.hands,
        }, self.ckpt_path)
        save_policy(self.net, self.policy_path, self.cfg.hidden)
