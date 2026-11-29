# Trained RL policy

Trained with the self-play REINFORCE code in `main.ipynb` (also in `poker_rl_pkg/`, which is the
same code split into modules). Table: stack 1000, blinds 10/20, 2–13 players per training hand.

| File | What it is |
|---|---|
| `policy_best.pt` | **The policy to present / play.** Checkpoint at ≈45.2M self-play hands (≈24.4 h, update ≈42,580). `run_rl_bot.py` plays this by default. |
| `policy_latest.pt` | Latest trainer output (45.5M hands at commit time). Overwritten every 10 min while `train_rl.py` runs. |
| `checkpoint.pt` | Full training state (weights, optimizer, league) matching `policy_latest.pt`; `train_rl.py` resumes from it. |

## Results

20,000 hands per table on the server's own rules engine (`ai-poker-server-master/app/engine.py`),
stacks reset every hand, bb/100 for the RL bot (± standard error):

| Opponents | `policy_best.pt` | latest (45.5M) | first commit (38.6M) |
|---|---|---|---|
| Heads-up vs MelBot | **+85 ± 9** | +44 ± 7 | +34 ± 10 |
| vs 4 MelBots | **+95 ± 10** | +96 ± 9 | +63 ± 10 |
| vs 2 RandomBots + 2 AllInBots | +25 ± 8 | +21 ± 8 | −8 ± 5 |

`policy_best.pt` vs latest heads-up: −3 ± 5 bb/100 (even). The RL bot beats MelBot, the team's
best hand-written bot. Against Random/All-In bots MelBot wins more (+232 bb/100), because the RL
policy plays tight and never trained against bots that shove every hand.
