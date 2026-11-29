"""Self-play REINFORCE poker bot (extracted from main.ipynb).

Credits:
  - Parker: original RL script (rl branch): policy network, live bot, trainer core
  - AI-generated (Claude Code): splitting into this package, equity inputs,
    adapting the live bot to BaseBot/run_bot.py, self-test checks
  - Team code used: Colton's equity tables (models/equity/), BaseBot and run_bot.py

Uses the team's code:
  - models/equity/buckets.py -> lookup_equity() (Colton's preflop table + flop/turn/river
    bucket tables, same ones MelBot uses): network sees hand equity and equity minus pot odds
  - models/bot/BaseBot.py and run_bot.py: live bot is a BaseBot subclass connecting via
    the team's client with rejected-action fallback handling
"""
OBS_VERSION = "bayou-v2"

from .config import Config, CFG
from .evaluator import eval_hand, hand_category
from .equity import equity
from .view import View, view_from_state
from .actions import raise_target, legal_mask, to_server_action
from .encode import obs_dim, encode
from .table_engine import Table
from .network import PolicyNet, save_policy, load_policy
from .trainer import Trainer, random_bot, calling_station
from .bot import RLBot
from .selftest import self_test
