#!/usr/bin/env bash
# Keeps the live showcase running: poker server + 5 RL bots playing each other.
# Restarts the whole match group when any process dies or when the match is older
# than MATCH_HOURS (the server ends a match at max_hands or when players go broke,
# and only an instructor can restart it, so a fresh group is the clean fix).
# The trainer is NOT managed here; it runs separately via train_rl.py.
ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"
PY="$ROOT/.venv/bin/python"
MATCH_HOURS=${MATCH_HOURS:-12}
N_BOTS=${N_BOTS:-5}
LOG=poker_rl/live.log
mkdir -p poker_rl

GROUP_PIDS=""
GROUP_START=0

start_group() {
    echo "$(date) starting match group ($N_BOTS RL bots)" >> "$LOG"
    (cd ai-poker-server-master && exec "$PY" -m uvicorn app.server:app --host 127.0.0.1 --port 8000) >> "$LOG" 2>&1 &
    GROUP_PIDS=$!
    for _ in $(seq 30); do curl -sf http://127.0.0.1:8000/health > /dev/null && break; sleep 1; done
    for i in $(seq "$N_BOTS"); do
        "$PY" -u run_rl_bot.py --id "rl-$i" --name "RL Bot $i" >> "$LOG" 2>&1 &
        GROUP_PIDS="$GROUP_PIDS $!"
    done
    # instructor: starts the deal loop and restarts the match when it completes
    "$PY" -u start_match.py >> "$LOG" 2>&1 &
    GROUP_PIDS="$GROUP_PIDS $!"
    GROUP_START=$(date +%s)
}

stop_group() {
    kill $GROUP_PIDS 2> /dev/null
    wait $GROUP_PIDS 2> /dev/null
}

trap 'stop_group; exit 0' TERM INT

start_group
while true; do
    sleep 30
    for pid in $GROUP_PIDS; do
        if ! kill -0 "$pid" 2> /dev/null; then
            echo "$(date) process $pid died; restarting group" >> "$LOG"
            stop_group
            start_group
            continue 2
        fi
    done
    if (( $(date +%s) - GROUP_START > MATCH_HOURS * 3600 )); then
        echo "$(date) match older than ${MATCH_HOURS}h; restarting group with fresh stacks" >> "$LOG"
        stop_group
        start_group
    fi
done
