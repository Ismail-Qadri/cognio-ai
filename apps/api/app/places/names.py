"""Finds the place someone means, even with a spelling difference such as Bada or Bara."""

import re
from difflib import SequenceMatcher

from app.places.models import Place

GOOD_ENOUGH = 0.75
# When names tie, people usually mean the area or landmark, not the bank named after it.
USUALLY_MEANT = ("area", "landmark", "airport", "train_station", "metro_station", "mall")
# Words that say which kind of place is meant. A metro station often shares its name with the airport
# or railway station next to it. "metro" comes first, so "airport metro" means the metro station.
KINDS = {
    "metro station": "metro_station",
    "metro": "metro_station",
    "railway station": "train_station",
    "train station": "train_station",
    "bus station": "bus_station",
    "airport": "airport",
}


def _words(text: str) -> list[str]:
    return [word for word in re.findall(r"\w+", text.casefold()) if word != "the"]


def _score(wanted: list[str], name: str) -> float:
    words = _words(name)
    if not words:
        return 0
    if words == wanted:
        return 1
    initials = "".join(word[0] for word in words if len(word) > 1)
    if len(initials) >= 3 and [initials] == wanted:
        return 0.9  # KGMU means King George's Medical University.
    if set(wanted) <= set(words):
        return 0.8 + 0.15 * len(wanted) / len(words)  # Fewer extra words is a closer match.
    return 0.95 * SequenceMatcher(None, " ".join(wanted), " ".join(words)).ratio()


def best_match(text: str, places: list[Place]) -> Place | None:
    wanted = _words(text)
    if not wanted:
        return None
    return _match_of_kind(" ".join(wanted), places) or _closest(wanted, places)


def _match_of_kind(text: str, places: list[Place]) -> Place | None:
    """For "Charbagh railway station", look for "Charbagh" among railway stations only."""
    for words, category in KINDS.items():
        if re.search(rf"\b{words}\b", text):
            same_kind = [place for place in places if place.category == category]
            name = _words(text.replace(words, ""))
            if name:
                return _closest(name, same_kind)
            return same_kind[0] if len(same_kind) == 1 else None
    return None


def _closest(wanted: list[str], places: list[Place]) -> Place | None:
    def rank(place: Place) -> tuple[float, int]:
        names = [place.name, *place.other_names.split("; ")]
        usual = place.category in USUALLY_MEANT
        order = -USUALLY_MEANT.index(place.category) if usual else -len(USUALLY_MEANT)
        return max(_score(wanted, name) for name in names), order

    best = max(places, key=rank, default=None)
    return best if best and rank(best)[0] >= GOOD_ENOUGH else None
