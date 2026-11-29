"""Hand evaluator — scores 7-card hands, returns (category, tiebreakers)."""
from functools import lru_cache

STRAIGHT_MASKS = [(0b11111 << (h - 4), h) for h in range(12, 3, -1)] + [(0b1000000001111, 3)]


def _straight_high(mask):
    for m, high in STRAIGHT_MASKS:
        if (mask & m) == m:
            return high
    return None


def _score(cat, ranks):
    return cat * 15**7 + sum(r * 15**(6 - i) for i, r in enumerate(sorted(ranks, reverse=True)))


@lru_cache(maxsize=2**20)
def eval_hand(cards):
    """Score a set of cards (any number >= 5). Returns higher = better."""
    mask = 0
    rank_counts = {}
    for c in cards:
        r, s = c >> 2, c & 3
        mask |= 1 << r
        rank_counts[r] = rank_counts.get(r, 0) + 1

    flush_suit = None
    suit_counts = [0, 0, 0, 0]
    for c in cards:
        suit_counts[c & 3] += 1
        if suit_counts[c & 3] >= 5:
            flush_suit = c & 3

    groups = sorted(rank_counts.items(), key=lambda x: (x[1], x[0]), reverse=True)
    group_sizes = [g[1] for g in groups]
    group_ranks = [g[0] for g in groups]

    if flush_suit is not None:
        flush_mask = 0
        for c in cards:
            if (c & 3) == flush_suit:
                flush_mask |= 1 << (c >> 2)
        sh = _straight_high(flush_mask)
        if sh == 14:
            return _score(9, [14])
        if sh is not None:
            return _score(8, [sh])

    if group_sizes[0] == 4:
        return _score(7, group_ranks[:2])
    if group_sizes[:2] == [3, 2]:
        return _score(6, group_ranks[:2])

    sh = _straight_high(mask)
    if sh is not None:
        return _score(4, [sh])

    if flush_suit is not None:
        ranks = sorted([c >> 2 for c in cards if (c & 3) == flush_suit], reverse=True)[:5]
        return _score(5, ranks)

    if group_sizes[0] == 3:
        return _score(3, group_ranks[:4])
    if group_sizes[:2] == [2, 2]:
        return _score(2, group_ranks[:3])
    if group_sizes[0] == 2:
        return _score(1, group_ranks[:5])

    ranks = sorted([c >> 2 for c in cards], reverse=True)[:5]
    return _score(0, ranks)


def hand_category(cards):
    """Return just the category (0-8), not tiebreakers."""
    score = eval_hand(tuple(sorted(set(cards))))
    return score // (15**7)
