"""Section 3. Constants: action space and card encoding (card = (rank - 2) * 4 + suit).

Code copied verbatim from main.ipynb (cell-6).
"""
OBS_VERSION = "bayou-v2"     # bump when encode() changes; old checkpoints are then not resumed (v2 = equity inputs)
MAX_SEATS = 20               # server's PokerEngine.MAX_PLAYERS
NUM_ACTIONS = 6              # fold, check/call, raise 0.5 pot, raise 1 pot, raise 2 pot, all-in
RAISE_FRACS = {2: 0.5, 3: 1.0, 4: 2.0}
ACTION_NAMES = ["fold", "call", "r0.5p", "r1p", "r2p", "allin"]
SUITS = ("hearts", "diamonds", "clubs", "spades")          # card int = (rank-2)*4 + suit index
PHASE_TO_STREET = {"PREFLOP": 0, "FLOP": 1, "TURN": 2, "RIVER": 3}
