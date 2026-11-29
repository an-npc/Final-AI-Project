"""Section 12. Trainer (half made by Parker): self-play REINFORCE with a value baseline and a league.

Code copied verbatim from main.ipynb (cell-24).
"""
import os, time, math, random, csv
from dataclasses import asdict

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

from .config import Config
from .constants import OBS_VERSION, NUM_ACTIONS, ACTION_NAMES
from .table_engine import Table
from .network import PolicyNet, save_policy
from .encode import encode, obs_dim
from .actions import legal_mask, to_server_action
from .baselines import random_bot, calling_station


class Trainer:
    def __init__(self, cfg: Config):
        self.cfg = cfg
        random.seed(cfg.seed); np.random.seed(cfg.seed); torch.manual_seed(cfg.seed)
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.rng = np.random.default_rng(cfg.seed)
        self.dim = obs_dim()
        self.net = PolicyNet(self.dim, cfg.hidden).to(self.device)
        self.opt = torch.optim.Adam(self.net.parameters(), lr=cfg.lr)
        self.league = []          # CPU state_dicts of frozen past policies
        self.league_nets = []
        self.updates = self.hands = self.decisions = 0
        self.elapsed = 0.0
        os.makedirs(cfg.save_dir, exist_ok=True)
        self.ckpt_path = os.path.join(cfg.save_dir, "checkpoint.pt")
        self.policy_path = os.path.join(cfg.save_dir, "policy_latest.pt")
        self.log_path = os.path.join(cfg.save_dir, "log.csv")
        self._resume()
        self.tables = [Table(cfg.small_blind, cfg.big_blind, cfg.starting_stack,
                             np.random.default_rng(cfg.seed + 1000 + k + self.hands))
                       for k in range(cfg.num_tables)]
        self.seat_role = [[] for _ in self.tables]     # -1 = current policy, k = league[k]
        self.traj = [[] for _ in self.tables]
        self.buf_obs, self.buf_mask, self.buf_act, self.buf_ret = [], [], [], []
        self._reset_stats()
        for k in range(len(self.tables)):
            self._start_hand(k)

    def _reset_stats(self):
        self.stats = {"act": np.zeros(NUM_ACTIONS), "vpip": 0, "pf_decisions": 0}

    # --- persistence --------------------------------------------------------
    def save(self):
        state = {"version": OBS_VERSION, "net": self.net.state_dict(), "opt": self.opt.state_dict(),
                 "league": self.league, "updates": self.updates, "hands": self.hands,
                 "decisions": self.decisions, "elapsed": self.elapsed, "cfg": asdict(self.cfg)}
        tmp = self.ckpt_path + ".tmp"
        torch.save(state, tmp)
        os.replace(tmp, self.ckpt_path)
        save_policy(self.net, self.policy_path, self.cfg.hidden)

    def _resume(self):
        if not os.path.exists(self.ckpt_path):
            print(f"Starting fresh. Saving to {self.cfg.save_dir}")
            return
        s = torch.load(self.ckpt_path, map_location=self.device, weights_only=False)
        if s.get("version") != OBS_VERSION or s["cfg"].get("hidden") != self.cfg.hidden:
            old = self.ckpt_path + ".incompatible"
            os.replace(self.ckpt_path, old)
            print(f"Checkpoint is from a different version or network size; moved to {old}. Starting fresh.")
            return
        self.net.load_state_dict(s["net"]); self.opt.load_state_dict(s["opt"])
        self.league = s["league"]
        for sd in self.league:
            self._add_league_net(sd)
        self.updates, self.hands = s["updates"], s["hands"]
        self.decisions, self.elapsed = s["decisions"], s["elapsed"]
        print(f"Resumed from {self.ckpt_path}: {self.updates} updates, {self.hands:,} hands, "
              f"{self.elapsed / 3600:.2f} h trained")

    def _add_league_net(self, sd):
        net = PolicyNet(self.dim, self.cfg.hidden).to(self.device)
        net.load_state_dict(sd); net.eval()
        self.league_nets.append(net)

    def add_snapshot(self):
        sd = {k: v.detach().cpu().clone() for k, v in self.net.state_dict().items()}
        self.league.append(sd)
        self._add_league_net(sd)
        if len(self.league) > self.cfg.league_size:
            self.league.pop(0); self.league_nets.pop(0)

    # --- self-play ------------------------------------------------------------
    def _start_hand(self, k):
        c = self.cfg
        while True:
            t = self.tables[k]
            n = int(self.rng.integers(c.min_players, c.max_players + 1))
            t.new_hand(n)
            if self.league_nets:
                snap = int(self.rng.integers(len(self.league_nets)))
                roles = [snap if self.rng.random() < c.league_seat_frac else -1 for _ in range(n)]
                if all(r != -1 for r in roles):
                    roles[self.rng.integers(n)] = -1
            else:
                roles = [-1] * n
            self.seat_role[k] = roles
            self.traj[k] = [[] for _ in range(n)]
            if not t.done:      # a hand can only end during setup in degenerate (tiny-stack) configs
                return
            self.hands += 1

    def _finish_hand(self, k):
        t = self.tables[k]
        for seat, steps in enumerate(self.traj[k]):
            if self.seat_role[k][seat] != -1:
                continue
            R = t.result[seat]
            for (o, m, a) in steps:
                self.buf_obs.append(o); self.buf_mask.append(m); self.buf_act.append(a); self.buf_ret.append(R)
        self.hands += 1
        self._start_hand(k)

    @torch.no_grad()
    def _act(self, net, obs, masks, greedy=False):
        x = torch.as_tensor(np.stack(obs), device=self.device)
        m = torch.as_tensor(np.stack(masks), device=self.device)
        logits, _ = net(x, m)
        if greedy:
            return logits.argmax(-1).cpu().numpy()
        return torch.distributions.Categorical(logits=logits).sample().cpu().numpy()

    def play_step(self):
        groups = {}
        for k, t in enumerate(self.tables):
            i = t.cur
            v = t.view(i)
            groups.setdefault(self.seat_role[k][i], []).append((k, i, v, encode(v), legal_mask(v)))
        for role, items in groups.items():
            net = self.net if role == -1 else self.league_nets[role]
            acts = self._act(net, [x[3] for x in items], [x[4] for x in items])
            for (k, i, v, o, m), a in zip(items, acts):
                a = int(a)
                t = self.tables[k]
                if role == -1:
                    self.traj[k][i].append((o, m, a))
                    self.decisions += 1
                    self.stats["act"][a] += 1
                    if t.street == 0:
                        self.stats["pf_decisions"] += 1
                        self.stats["vpip"] += int(a >= 2 or (a == 1 and t.current_bet > t.bet[i]))
                err = t.apply(*to_server_action(v, a))
                assert err is None, f"engine rejected {ACTION_NAMES[a]}: {err}"
                if t.done:
                    self._finish_hand(k)

    # --- learning -------------------------------------------------------------
    def entropy_coef(self):
        c = self.cfg
        f = min(1.0, self.updates / c.entropy_decay_updates)
        return c.entropy_coef + f * (c.entropy_coef_final - c.entropy_coef)

    def update(self):
        c = self.cfg
        obs = torch.as_tensor(np.stack(self.buf_obs), device=self.device)
        mask = torch.as_tensor(np.stack(self.buf_mask), device=self.device)
        act = torch.as_tensor(np.array(self.buf_act), device=self.device)
        ret = torch.as_tensor(np.array(self.buf_ret, dtype=np.float32), device=self.device) / c.return_scale
        self.buf_obs, self.buf_mask, self.buf_act, self.buf_ret = [], [], [], []
        N = len(act)
        with torch.no_grad():
            _, v_old = self.net(obs, mask)
            adv = ret - v_old
            adv = (adv - adv.mean()) / (adv.std() + 1e-8)
        perm = torch.randperm(N, device=self.device)
        ent_c = self.entropy_coef()
        tot = {"pi": 0.0, "v": 0.0, "ent": 0.0}
        nb = 0
        for s in range(0, N, c.minibatch):
            idx = perm[s:s + c.minibatch]
            logits, v = self.net(obs[idx], mask[idx])
            logp_all = F.log_softmax(logits, -1)
            logp = logp_all.gather(1, act[idx, None]).squeeze(1)
            probs = logp_all.exp()
            ent = -(probs * logp_all.masked_fill(~mask[idx], 0)).sum(-1).mean()
            pi_loss = -(logp * adv[idx]).mean()
            v_loss = F.smooth_l1_loss(v, ret[idx])
            loss = pi_loss + c.value_coef * v_loss - ent_c * ent
            self.opt.zero_grad(set_to_none=True)
            loss.backward()
            nn.utils.clip_grad_norm_(self.net.parameters(), c.grad_clip)
            self.opt.step()
            tot["pi"] += pi_loss.item(); tot["v"] += v_loss.item(); tot["ent"] += ent.item(); nb += 1
        self.updates += 1
        return {k: v / nb for k, v in tot.items()}

    # --- evaluation -------------------------------------------------------------
    @torch.no_grad()
    def evaluate(self, bot, hands, n):
        """Current policy in seat 0 vs (n-1) bots at an n-handed table. Returns bb/100 and SE."""
        self.net.eval()
        rng = np.random.default_rng(12345)
        c = self.cfg
        tables = [Table(c.small_blind, c.big_blind, c.starting_stack, np.random.default_rng(777 + k))
                  for k in range(64)]
        results = []
        for t in tables:
            t.new_hand(n)
        while len(results) < hands:
            hero = []
            for k, t in enumerate(tables):
                while not t.done and t.cur != 0:
                    v = t.view(t.cur)
                    t.apply(*to_server_action(v, bot(legal_mask(v), rng)))
                if t.done:
                    results.append(t.result[0]); t.new_hand(n)
                    continue
                v = t.view(0)
                hero.append((k, v, encode(v), legal_mask(v)))
            if hero:
                acts = self._act(self.net, [x[2] for x in hero], [x[3] for x in hero])
                for (k, v, _, _), a in zip(hero, acts):
                    t = tables[k]
                    t.apply(*to_server_action(v, int(a)))
                    if t.done:
                        results.append(t.result[0]); t.new_hand(n)
        self.net.train()
        r = np.array(results[:hands])
        return 100 * r.mean(), 100 * r.std() / math.sqrt(len(r))

    # --- main loop --------------------------------------------------------------
    def log_row(self, row):
        new = not os.path.exists(self.log_path)
        with open(self.log_path, "a", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(row.keys()))
            if new:
                w.writeheader()
            w.writerow(row)

    def train(self):
        c = self.cfg
        print(f"device={self.device}  players={c.min_players}-{c.max_players}  tables={c.num_tables}  "
              f"obs_dim={self.dim}  stack={c.starting_stack} blinds={c.small_blind}/{c.big_blind}")
        t_start = time.time()
        elapsed0 = self.elapsed
        last_ckpt = time.time()
        last_log_t, last_log_h = time.time(), self.hands
        try:
            while self.elapsed < c.train_hours * 3600:
                while len(self.buf_act) < c.batch_decisions:
                    self.play_step()
                losses = self.update()
                self.elapsed = elapsed0 + (time.time() - t_start)

                if self.updates % c.snapshot_every == 0:
                    self.add_snapshot()

                if self.updates % c.log_every == 0:
                    now = time.time()
                    hps = (self.hands - last_log_h) / (now - last_log_t)
                    last_log_t, last_log_h = now, self.hands
                    a = self.stats["act"] / max(1, self.stats["act"].sum())
                    vpip = self.stats["vpip"] / max(1, self.stats["pf_decisions"])
                    dist = " ".join(f"{n}:{p:.2f}" for n, p in zip(ACTION_NAMES, a))
                    print(f"[{self.elapsed / 3600:5.2f}h] upd {self.updates:6d} | hands {self.hands:,} "
                          f"({hps:.0f}/s) | ent {losses['ent']:.3f} vloss {losses['v']:.4f} | "
                          f"pf-VPIP {vpip:.2f} | {dist}")
                    self.log_row({"hours": round(self.elapsed / 3600, 3), "updates": self.updates,
                                  "hands": self.hands, "entropy": losses["ent"], "v_loss": losses["v"],
                                  "pi_loss": losses["pi"], "vpip": vpip,
                                  **{f"p_{n}": p for n, p in zip(ACTION_NAMES, a)}})
                    self._reset_stats()

                if self.updates % c.eval_every == 0:
                    for n in c.eval_sizes:
                        for name, bot in (("random", random_bot), ("caller", calling_station)):
                            m, se = self.evaluate(bot, c.eval_hands, n)
                            print(f"    eval {n:2d}-handed vs {name:7s}: {m:+8.1f} ± {se:.1f} bb/100")
                            self.log_row({"hours": round(self.elapsed / 3600, 3), "updates": self.updates,
                                          "hands": self.hands, f"eval_{n}p_{name}_bb100": m,
                                          f"eval_{n}p_{name}_se": se})

                if time.time() - last_ckpt > c.checkpoint_minutes * 60:
                    self.save(); last_ckpt = time.time()
                    print(f"    checkpoint saved -> {self.ckpt_path}")
        except KeyboardInterrupt:
            print("Interrupted; saving checkpoint...")
        self.save()
        print(f"Done. {self.hands:,} hands, {self.updates} updates.\n"
              f"Policy for the server: {self.policy_path}")
