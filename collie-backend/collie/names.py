"""Comparing college names across data sources."""

from __future__ import annotations

import re

_WORD_SWAPS = {"saint": "st", "&": "and"}


def normalize(name: str) -> str:
    """Lower-case a name and smooth over spelling differences between sources.

    "The University of Washington-Seattle Campus" → "university of washington seattle"
    "Saint Mary's College" and "St. Marys College" → "st marys college"
    """
    text = name.lower().replace("&", " and ").replace("’", "'")
    text = text.replace("state university of new york", "suny").replace("city university of new york", "cuny")
    text = re.sub(r"[.,'()]", "", text)
    text = re.sub(r"[-/:]", " ", text)
    words = [_WORD_SWAPS.get(w, w) for w in text.split()]
    if words and words[0] == "the":
        words = words[1:]
    if words and words[-1] == "campus":
        words = words[:-1]
    return " ".join(_system_first(words))


def _system_first(words: list[str]) -> list[str]:
    """New York's systems are written many ways; put SUNY/CUNY first and drop filler.

    "Brooklyn College (City University of New York)" → "cuny brooklyn college"
    "State University of New York College at Geneseo" → "suny geneseo"
    "SUNY College at Geneseo" → "suny geneseo"
    """
    for system in ("suny", "cuny"):
        if system in words:
            rest = [w for w in words if w != system]
            if system == "suny":
                rest = [w for w in rest if w not in ("college", "at")]
            return [system, *rest]
    return words
