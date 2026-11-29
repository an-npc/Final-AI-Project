"""Train the REINFORCE poker bot locally (extracted from main.ipynb).

Importing rl_bot runs the notebook's self-test first. Then trains for
--hours on the GPU (torch picks cuda == HIP on the Radeon 8060S) and saves
poker_rl/policy_latest.pt, which run_rl_bot.py plays on the server.
Resumes automatically from poker_rl/checkpoint.pt; safe to kill/restart
(SIGINT saves a checkpoint first).
"""
import argparse

from poker_rl_pkg import self_test
self_test()

from poker_rl_pkg.config import CFG
from poker_rl_pkg.trainer import Trainer

parser = argparse.ArgumentParser()
parser.add_argument("--hours", type=float, default=168.0, help="training budget in hours")
args = parser.parse_args()

CFG.train_hours = args.hours
if args.hours > 1:
    # multi-day run: keep the random/caller evals, but at a cheaper cadence than the
    # notebook default (250 updates x 3000 hands x 6 evals eats too much GPU time)
    CFG.eval_every = 1000
    CFG.eval_hands = 1500
else:
    CFG.eval_every = 10**9  # short run: skip the evals entirely
Trainer(CFG).train()
