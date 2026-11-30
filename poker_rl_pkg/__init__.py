"""Self-play REINFORCE poker bot: main.ipynb split into one module per notebook section.

Every module body is copied verbatim from a main.ipynb code cell, so this package trains and plays
exactly like the notebook, and the policy in poker_rl/policy_latest.pt (trained with the notebook code)
loads and plays the same way through this package. If you change one, change the other.

  notebook section         module
  2  Config                config.py
  3  Constants             constants.py
  4  Hand evaluator        evaluator.py
  5  Equity                equity.py
  6  View                  view.py
  7  Actions               actions.py
  8  Observation encoding  encode.py
  9  Training table        table_engine.py
  10 Network               network.py
  11 Baseline opponents    baselines.py
  12 Trainer               trainer.py
  13 Live bot              bot.py
  14 Self-test             selftest.py   (the notebook runs it on import; here call self_test())
  (not in the notebook)    bluff.py      bluffing layer on top of the trained policy (run_rl_bot.py --bluff)

Credits:
  - Parker: the original RL script (rl branch): policy network, live bot, half of the trainer, self-test
  - AI-generated (Claude Code): splitting the script into the notebook and this package, the equity
    inputs, adapting the live bot to BaseBot / run_bot.py, the RLBot checks in the self-test,
    the bluffing layer (bluff.py)
  - Team code used: Colton's equity tables (models/equity/), BaseBot and run_bot.py (models/bot/)
"""
import os as _os
import sys as _sys

# the notebook puts the project folder on the path for the team's models/ package; this works from any folder
_ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
if _ROOT not in _sys.path:
    _sys.path.insert(0, _ROOT)

from .config import Config, CFG
from .constants import (OBS_VERSION, MAX_SEATS, NUM_ACTIONS, RAISE_FRACS, ACTION_NAMES, SUITS,
                        PHASE_TO_STREET)
from .evaluator import eval_hand, hand_category
from .equity import equity
from .view import View, view_from_state
from .actions import raise_target, legal_mask, to_server_action
from .encode import obs_dim, encode
from .table_engine import Table
from .network import PolicyNet, save_policy, load_policy
from .baselines import random_bot, calling_station
from .trainer import Trainer
from .bot import RLBot
from .selftest import self_test
from .bluff import BluffConfig, BluffingRLBot
