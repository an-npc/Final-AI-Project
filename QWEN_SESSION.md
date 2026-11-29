# Qwen Session Log — Texas Hold'em RL Bot

**Date:** November 28–29, 2026  
**Machine:** AMD Strix Halo (Radeon 8060S GPU) with ROCm 10.0  
**Repo:** https://github.com/an-npc/Final-AI-Project  

## What was done

### 1. Cloned and analyzed the repo
- Examined all branches: `main`, `baseline-setup`, `equityv1`, `new-equity-mel-bot`, `rl`, `mintyBranch`
- Determined that `baseline-setup`, `equityv1`, and `new-equity-mel-bot` are fully merged into main
- The `rl` branch contains the original monolithic REINFORCE script (`main.pynb`)
- `mintyBranch` is an older fork with buggy betting logic (not incorporated)

### 2. Set up ROCm environment for AMD GPU
- Installed PyTorch 2.14.1+rocm7.2 wheel (supports gfx1151 / Strix Halo)
- Verified `torch.cuda.is_available()` returns True and detects "Radeon 8060S Graphics"
- Installed dependencies: phevaluator, websockets, fastapi, uvicorn, numpy

### 3. Extracted RL code from notebook
- Converted `main.ipynb` (the split-up version of Parker's original script) into `rl_bot.py`
- Ran the self-test — passed on GPU

### 4. Trained the policy for ~20 hours
- Budget: 168 hours (7 days), checkpointing every 10 minutes
- Reached **38.6M hands / 36,575 updates** before pausing
- Evaluation results at update 36k:
  - 2-handed vs random: +362 bb/100
  - 6-handed vs caller: +755 bb/100
  - 13-handed vs caller: +666 bb/100
- Policy became more deterministic (entropy dropped from ~0.65 to ~0.22)

### 5. Built live-play infrastructure
- **`run_rl_bot.py`**: Live bot with `--id/--name` args and policy hot-reload every 30 minutes
- **`supervise_poker.sh`**: Watchdog that keeps server + 5 RL bots running, restarts match group on death or after 12 hours
- **`start_match.py`**: Persistent instructor that starts the deal loop and auto-restarts completed matches (fired 148 times during session)
- Raised `max_hands` in config.toml to 100M for continuous play

### 6. Audited branch logic usage
Verified the RL implementation uses team logic from every relevant branch:
- Equity tables (`equityv1`, `new-equity-mel-bot`) → used via `lookup_equity()` as network inputs
- BaseBot attributes (`main`) → `RLBot` subclasses BaseBot, uses `can_raise()`, `table_bet()`
- Server rules → trainer's internal Table replicates engine.py rules (min raise, raise-closure, uncalled bet return)
- Original RL script (`rl` branch) → main.ipynb is its modernized superset

### 7. Refactored into modular package
Split the monolithic `rl_bot.py` (907 lines) into `poker_rl_pkg/` with 12 files, all ≤150 lines:
- config.py, evaluator.py, equity.py, view.py, actions.py, encode.py
- table_engine.py, network.py, trainer.py, bot.py, selftest.py

### 8. Committed and pushed to main
Two commits pushed:
- `09b3e5f`: Trained policy (38.6M hands) + training infrastructure
- `bd386a8`: Refactored into modular poker_rl_pkg package

## Files created/modified
- `poker_rl_pkg/` — 12-file Python package (new)
- `train_rl.py` — multi-day trainer entry point
- `run_rl_bot.py` — live bot with hot-reload
- `supervise_poker.sh` — watchdog script
- `start_match.py` — match instructor
- `poker_rl/policy_latest.pt` — trained policy weights (2.3 MB)
- `poker_rl/checkpoint.pt` — full training state for resuming (51 MB)
- `ai-poker-server-master/config.toml` — max_hands raised to 100M

## Current status
- Training: paused at ~20h / 38.6M hands, can resume from checkpoint
- Live table: 5 RL bots playing each other on localhost:8000
- Watchdog and cron @reboot configured for continuous operation
