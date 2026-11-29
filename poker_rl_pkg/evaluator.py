"""Section 4. Hand evaluator: fast 7-card evaluator for the training engine's showdowns.

Code copied verbatim from main.ipynb (cell-8).
"""
STRAIGHT_MASKS = [(0b11111 << (h - 4), h) for h in range(12, 3, -1)] + [(0b1000000001111, 3)]


def _straight_high(mask):
    for m, h in STRAIGHT_MASKS:
        if mask & m == m:
            return h
    return -1


def _score(cat, ranks):
    s = cat
    for i in range(5):
        s = s * 16 + (ranks[i] if i < len(ranks) else 0)
    return s


def eval_hand(cards):
    counts = [0] * 13
    suit_masks = [0, 0, 0, 0]
    suit_counts = [0, 0, 0, 0]
    rmask = 0
    for c in cards:
        r, s = c >> 2, c & 3
        counts[r] += 1
        suit_masks[s] |= 1 << r
        suit_counts[s] += 1
        rmask |= 1 << r
    flush_score = None
    for s in range(4):
        if suit_counts[s] >= 5:
            sm = suit_masks[s]
            h = _straight_high(sm)
            if h >= 0:
                return _score(8, [h])
            fr = [r for r in range(12, -1, -1) if sm >> r & 1][:5]
            flush_score = _score(5, fr)
            break
    quads, trips, pairs, singles = [], [], [], []
    for r in range(12, -1, -1):
        c = counts[r]
        if c == 4: quads.append(r)
        elif c == 3: trips.append(r)
        elif c == 2: pairs.append(r)
        elif c == 1: singles.append(r)
    if quads:
        kick = max([r for r in range(13) if counts[r] and r != quads[0]], default=0)
        return _score(7, [quads[0], kick])
    if trips and (len(trips) > 1 or pairs):
        pair = max(trips[1:] + pairs)
        return _score(6, [trips[0], pair])
    if flush_score is not None:
        return flush_score
    h = _straight_high(rmask)
    if h >= 0:
        return _score(4, [h])
    if trips:
        kick = sorted(trips[1:] + singles, reverse=True)[:2]
        return _score(3, [trips[0]] + kick)
    if len(pairs) >= 2:
        kick = max(pairs[2:] + singles[:1], default=0)
        return _score(2, [pairs[0], pairs[1], kick])
    if pairs:
        return _score(1, [pairs[0]] + singles[:3])
    return _score(0, singles[:5])


def hand_category(cards):
    return eval_hand(cards) >> 20  # 0 high card .. 8 straight flush
