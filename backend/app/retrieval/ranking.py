"""Pure ranking primitives; callers must authorize every candidate before use."""

from collections import defaultdict
from collections.abc import Sequence


def reciprocal_rank_fusion(
    rankings: Sequence[Sequence[str]], k: int = 60
) -> list[tuple[str, float]]:
    """Combine ranked IDs, counting an ID at most once per input ranking."""
    if k < 1:
        raise ValueError("k must be positive")
    scores: defaultdict[str, float] = defaultdict(float)
    for ranking in rankings:
        seen: set[str] = set()
        for rank, identifier in enumerate(ranking, start=1):
            if identifier not in seen:
                scores[identifier] += 1 / (k + rank)
                seen.add(identifier)
    return sorted(scores.items(), key=lambda item: (-item[1], item[0]))
