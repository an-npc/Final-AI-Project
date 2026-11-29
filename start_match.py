"""Keep the live match dealing: start it, and restart it whenever it completes.

The server idles in WAITING until an instructor connection presses Start, and a
finished match (bankroll exhausted / hand limit) can only be restarted by an
instructor. This script is that instructor: it waits for the bots to be seated,
starts the deal loop, then watches and sends restart_match + resume whenever
the match completes. Exits if the server goes away (the watchdog restarts the
whole group in that case).
"""
import asyncio
import json
import sys
import urllib.request

import websockets

URL = "ws://localhost:8000/ws"
HEALTH = "http://127.0.0.1:8000/health"
MIN_PLAYERS = 2


async def wait_seated():
    for _ in range(60):
        try:
            with urllib.request.urlopen(HEALTH, timeout=3) as r:
                if json.load(r)["players"] >= MIN_PLAYERS:
                    return
        except Exception:
            pass
        await asyncio.sleep(2)
    sys.exit(f"never got {MIN_PLAYERS} players at the table")


async def main():
    await wait_seated()
    async with websockets.connect(URL) as ws:
        await ws.send(json.dumps({"type": "observe"}))
        started = False
        while True:
            try:
                msg = json.loads(await asyncio.wait_for(ws.recv(), 120))
            except asyncio.TimeoutError:
                continue  # quiet table, nothing to do
            payload = msg.get("payload", {})
            if payload.get("match_complete"):
                await ws.send(json.dumps({"type": "restart_match"}))
                await ws.send(json.dumps({"type": "resume"}))
                started = False
                print("match complete -> restarted with fresh stacks", flush=True)
            elif not started:
                await ws.send(json.dumps({"type": "resume"}))
                if payload.get("phase") not in (None, "WAITING"):
                    print(f"match started, phase={payload['phase']}", flush=True)
                    started = True


asyncio.run(main())
