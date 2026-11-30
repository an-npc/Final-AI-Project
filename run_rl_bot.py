"""Play the trained RL policy on the poker server (extracted from main.ipynb cell 16).

Start the server first (or use supervise_poker.sh, which starts everything):
    cd ai-poker-server-master && python -m uvicorn app.server:app --port 8000
Then from the project folder:
    python run_rl_bot.py --id rl-1 --name "RL Bot 1"

By default it plays poker_rl/policy_best.pt, the best policy found so far (see poker_rl/README.md).
Pass --policy poker_rl/policy_latest.pt to follow the trainer instead: --reload-minutes re-reads the
policy file while seated, so a running bot picks up new checkpoints without leaving its seat.
--bluff adds the bluffing layer (poker_rl_pkg/bluff.py) on top of the policy.
"""
import argparse
import asyncio
import os
import time

from poker_rl_pkg import self_test
self_test()

from poker_rl_pkg.config import CFG
from poker_rl_pkg.network import load_policy
from poker_rl_pkg.bot import RLBot
from poker_rl_pkg.bluff import BluffingRLBot
from run_bot import play

parser = argparse.ArgumentParser()
parser.add_argument("--id", default="group-1-rl", help="stable player_id")
parser.add_argument("--name", default="Group 1 RL Bot", help="name shown at the table")
parser.add_argument("--url", default="ws://localhost:8000/ws")
parser.add_argument("--policy", default=os.path.join(CFG.save_dir, "policy_best.pt"),
                    help="policy file to play (poker_rl/policy_latest.pt follows the trainer)")
parser.add_argument("--reload-minutes", type=float, default=30.0,
                    help="re-read the policy file this often (0 = never)")
parser.add_argument("--bluff", action="store_true",
                    help="add river bluffs in good spots (poker_rl_pkg/bluff.py)")
args = parser.parse_args()

POLICY_PATH = args.policy
net = load_policy(POLICY_PATH)
print(f"loaded policy on {next(net.parameters()).device}")


async def hot_reload():
    """Pull in the trainer's newest checkpoint. Safe: RLBot.choose_action is
    synchronous, so a reload can never land mid-inference in the event loop."""
    seen = os.path.getmtime(POLICY_PATH)
    while True:
        await asyncio.sleep(args.reload_minutes * 60)
        try:
            if os.path.getmtime(POLICY_PATH) > seen:
                net.load_state_dict(load_policy(POLICY_PATH).state_dict())
                seen = time.time()
                print("policy reloaded from", POLICY_PATH)
        except Exception as e:
            print("policy reload failed:", e)


async def main():
    if args.reload_minutes > 0:
        asyncio.create_task(hot_reload())
    while True:  # survive server restarts; the watchdog restarts the group anyway
        try:
            bot = BluffingRLBot(net) if args.bluff else RLBot(net)
            await play(bot, args.id, args.name, args.url)
        except Exception as e:
            print(f"disconnected ({e}); retrying in 5s")
            await asyncio.sleep(5)


if __name__ == "__main__":
    asyncio.run(main())
