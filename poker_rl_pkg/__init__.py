"""Self-play REINFORCE poker bot (extracted from main.ipynb)."""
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
