"""Combines two ways of searching: by meaning and by exact words."""

import math
import re
from collections import Counter

# Standard BM25 settings, not tuned for our data.
WORD_REPEAT = 1.5  # How much repeating a word keeps helping.
LENGTH_EFFECT = 0.75  # How much long texts are marked down.

# The usual value for reciprocal rank fusion. Larger values make first place matter less.
FUSION_SMOOTHING = 60


def words(text: str) -> list[str]:
    """Split into lowercase words. "max_age" also gives "max" and "age"."""
    found = re.findall(r"\w+", text.lower())
    parts = [part for word in found if "_" in word for part in word.split("_") if part]
    return found + parts


def rank_by_words(question: str, texts: list[str]) -> list[int]:
    """BM25: a text scores when it contains the question's words, and rare words count most.

    Returns positions in `texts`, best first. Texts that share no words are left out.
    """
    counts = [Counter(words(text)) for text in texts]
    lengths = [count.total() for count in counts]
    average = sum(lengths) / len(lengths) if lengths else 0
    scores = [0.0] * len(texts)

    for word in set(words(question)):
        containing = sum(word in count for count in counts)
        if not containing:
            continue
        rarity = math.log(1 + (len(texts) - containing + 0.5) / (containing + 0.5))
        for index, count in enumerate(counts):
            repeats = count[word]
            size = 1 - LENGTH_EFFECT + LENGTH_EFFECT * lengths[index] / average
            scores[index] += rarity * repeats * (WORD_REPEAT + 1) / (repeats + WORD_REPEAT * size)

    matching = [index for index, score in enumerate(scores) if score > 0]
    return sorted(matching, key=lambda index: scores[index], reverse=True)


def fuse(*rankings: list[int]) -> list[int]:
    """Reciprocal rank fusion: reward a high place in any list, and even more in several.

    It uses places instead of scores, because the two searches score on different scales.
    """
    totals: Counter[int] = Counter()
    for ranking in rankings:
        for place, index in enumerate(ranking, start=1):
            totals[index] += 1 / (FUSION_SMOOTHING + place)
    return [index for index, _ in totals.most_common()]


def reserve_for_words(
    by_meaning: list[int], by_words: list[int], limit: int, reserved: int
) -> list[int]:
    """Fill the places by meaning, but keep the last few for the best word matches.

    This catches exact names and codes without letting weak word matches push out good results.
    """
    chosen = by_meaning[: limit - reserved]
    chosen += [index for index in by_words if index not in chosen][:reserved]
    return chosen + [index for index in by_meaning if index not in chosen]
