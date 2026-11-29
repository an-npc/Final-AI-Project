"""Section 2. Config: table settings (must match config.toml) and training hyperparameters.

Code copied verbatim from main.ipynb (cell-4).
"""
from dataclasses import dataclass


@dataclass
class Config:
    # --- table: match ai-poker-server-master/config.toml ---------------------
    small_blind: int = 10
    big_blind: int = 20
    starting_stack: int = 1000
    min_players: int = 2
    max_players: int = 13              # set both to the real table size if you know it
    # --- self-play ------------------------------------------------------------
    num_tables: int = 128
    batch_decisions: int = 8192        # decisions collected per policy update
    minibatch: int = 2048
    lr: float = 1e-4
    entropy_coef: float = 0.03
    entropy_coef_final: float = 0.005
    entropy_decay_updates: int = 20000
    value_coef: float = 0.5
    grad_clip: float = 1.0
    return_scale: float = 20.0         # value head predicts (chips won in BB) / return_scale
    hidden: int = 512
    snapshot_every: int = 200          # updates between adding a frozen copy to the league
    league_size: int = 20
    league_seat_frac: float = 0.3      # fraction of seats played by past snapshots
    # --- evaluation / bookkeeping --------------------------------------------
    eval_every: int = 250
    eval_hands: int = 3000             # per table size per opponent type
    eval_sizes: tuple = (2, 6, 13)
    log_every: int = 25
    checkpoint_minutes: float = 10.0
    train_hours: float = 11.5          # Colab sessions cap around 12 h
    save_dir: str = "poker_rl"         # in Colab, a Drive folder survives disconnects
    seed: int = 0


CFG = Config()
