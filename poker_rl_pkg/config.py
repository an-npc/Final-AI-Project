"""Training configuration."""
from dataclasses import dataclass


@dataclass
class Config:
    # --- table: match ai-poker-server-master/config.toml ---------------------
    small_blind: int = 10
    big_blind: int = 20
    starting_stack: int = 1000
    min_players: int = 2
    max_players: int = 13
    # --- self-play ------------------------------------------------------------
    num_tables: int = 128
    batch_decisions: int = 8192
    minibatch: int = 2048
    lr: float = 1e-4
    entropy_coef: float = 0.03
    entropy_coef_final: float = 0.005
    entropy_decay_updates: int = 20000
    value_coef: float = 0.5
    grad_clip: float = 1.0
    return_scale: float = 20.0
    hidden: int = 512
    snapshot_every: int = 200
    league_size: int = 20
    league_seat_frac: float = 0.3
    # --- evaluation / bookkeeping --------------------------------------------
    eval_every: int = 250
    eval_hands: int = 3000
    eval_sizes: tuple = (2, 6, 13)
    log_every: int = 25
    checkpoint_minutes: float = 10.0
    train_hours: float = 11.5
    save_dir: str = "poker_rl"
    seed: int = 0


CFG = Config()
