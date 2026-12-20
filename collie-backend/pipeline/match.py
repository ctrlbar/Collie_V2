"""Match CollegeData's college list to College Scorecard's official IDs.

The app's college list comes from CollegeData, keyed like
``"stanford university (Stanford-University)"``. College Scorecard (the U.S.
Department of Education's data) identifies the same school by a numeric ID.
Matching them by searching Scorecard for the name and taking the first result
picked the wrong school for common names (University of Washington →
Western Washington University). This module matches them carefully, once,
ahead of time, and says how confident each match is.

Matching steps, stopping at the first that gives an answer. A state written in
the CollegeData link (``Bethel-University-McKenzie-TN``) always narrows the
candidates, and a campus or city written there (``Keiser-University-Tampa-FL``)
picks between campuses.

1. override   a person decided (pipeline/overrides.json)
2. exact      the official name matches
3. alias      one of the school's listed other names matches
4. campus     the campus part matches (``"penn state york"`` →
              ``"Pennsylvania State University-Penn State York"``), or the name
              plus city does (``"washington state university pullman"``)
5. family     several schools start with the name (``"University of Michigan-…"``):
              the campus named in the link, else the only one ("prefix"), else
              the biggest that isn't an online or graduate division ("campus-largest")
6. fuzzy      a close spelling, only when one school clearly wins

Anything else is left unmatched. "prefix", "campus-largest", "fuzzy" and
unmatched entries go to a review list for a person to check.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from rapidfuzz import fuzz, process

from collie.names import normalize

__all__ = ["Match", "Matcher", "ScorecardSchool", "normalize", "parse_collegedata_key", "split_aliases"]

US_STATES = {
    "AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "DC", "FL", "GA", "HI", "ID", "IL", "IN", "IA", "KS",
    "KY", "LA", "ME", "MD", "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH", "NJ", "NM", "NY", "NC",
    "ND", "OH", "OK", "OR", "PA", "RI", "SC", "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV", "WI", "WY",
    "PR", "GU", "VI",
}

FUZZY_MIN_SCORE = 93   # out of 100
FUZZY_MIN_LEAD = 3     # the best candidate must beat the runner-up by this much

REVIEW_METHODS = {"prefix", "campus-largest", "fuzzy"}

# Words that mark an online, graduate or distance division rather than the main campus.
_NOT_MAIN_CAMPUS = {"online", "global", "digital", "graduate", "extended", "distance"}
# Words in a CollegeData link that say nothing about which campus it is.
_FILLER = {"campus", "at", "of", "the", "and", "main"}


@dataclass(frozen=True)
class ScorecardSchool:
    id: int
    name: str
    city: str | None
    state: str | None
    aliases: tuple[str, ...] = ()
    size: int | None = None  # number of students, used to pick the main campus

    @property
    def looks_like_main_campus(self) -> bool:
        return not (_NOT_MAIN_CAMPUS & set(normalize(self.name).split()))


@dataclass(frozen=True)
class Match:
    key: str                  # CollegeData key, exactly as the app sends it
    school_id: int | None     # Scorecard ID, or None if unmatched
    method: str               # override, exact, alias, campus, prefix, campus-largest, fuzzy, ambiguous, none
    note: str = ""

    @property
    def needs_review(self) -> bool:
        return self.method in REVIEW_METHODS or self.school_id is None


# --- Reading names -----------------------------------------------------------

def split_aliases(raw: str | None) -> tuple[str, ...]:
    """Scorecard separates other names with | or ; (commas can be inside a name)."""
    return tuple(a.strip() for a in re.split(r"[|;]", raw or "") if a.strip())


def parse_collegedata_key(key: str) -> tuple[str, str | None]:
    """Split a CollegeData key into (school name, state hint or None).

    ``"bethel university (Bethel-University-McKenzie-TN)"`` → ("bethel university", "TN")
    ``"bethel college (ks) (Bethel-College-KS)"`` → ("bethel college", "KS")
    """
    name, _, slug = key.rpartition(" (")
    slug = slug.rstrip(")")
    state = None

    tail = slug.rsplit("-", 1)[-1]
    if tail.isupper() and tail in US_STATES:
        state = tail

    paren = re.search(r"\s\(([a-z]{2})\)$", name)
    if paren and paren.group(1).upper() in US_STATES:
        state = state or paren.group(1).upper()
        name = name[: paren.start()]
    return name.strip(), state


def link_campus_words(key: str) -> set[str]:
    """Words in the link that aren't in the name: ``Keiser-University-Tampa-FL`` → {"tampa"}."""
    name, state = parse_collegedata_key(key)
    slug = key.rpartition(" (")[2].rstrip(")")
    words = set(normalize(slug).split()) - set(normalize(name).split()) - _FILLER
    if state:
        words.discard(state.lower())
    return words


# --- Matching ----------------------------------------------------------------

def _index(pairs) -> dict[str, list[ScorecardSchool]]:
    out: dict[str, list[ScorecardSchool]] = {}
    for name, school in pairs:
        out.setdefault(normalize(name), []).append(school)
    return out


def _unique(schools: list[ScorecardSchool]) -> list[ScorecardSchool]:
    return list({s.id: s for s in schools}.values())


class Matcher:
    def __init__(self, schools: list[ScorecardSchool], overrides: dict[str, int | None] | None = None):
        self.overrides = overrides or {}
        self._by_name = _index((s.name, s) for s in schools)
        self._by_alias = _index((a, s) for s in schools for a in s.aliases)
        self._by_campus = _index((s.name.split("-", 1)[1], s) for s in schools if "-" in s.name)
        # "Ohio University-Main Campus" in Athens is "ohio university athens".
        self._by_name_city = _index(
            [(f"{s.name} {s.city}", s) for s in schools if s.city]
            + [(f"{s.name.split('-', 1)[0]} {s.city}", s) for s in schools if s.city and "-" in s.name]
        )
        self._by_base = _index((s.name.split("-", 1)[0], s) for s in schools if "-" in s.name)
        self._normalized = [(normalize(s.name), s) for s in schools]
        self._fuzzy_index = {**self._by_alias, **self._by_name}
        self._fuzzy_names = list(self._fuzzy_index)

    def match(self, key: str) -> Match:
        if key in self.overrides:
            return Match(key, self.overrides[key], "override")

        name, state = parse_collegedata_key(key)
        wanted = normalize(name)
        campus_words = link_campus_words(key)

        def in_state(candidates: list[ScorecardSchool]) -> list[ScorecardSchool]:
            candidates = _unique(candidates)
            return [s for s in candidates if s.state == state] if state else candidates

        for method, index in (("exact", self._by_name), ("alias", self._by_alias),
                              ("campus", self._by_campus), ("campus", self._by_name_city)):
            candidates = in_state(index.get(wanted, []))
            if len(candidates) == 1:
                return Match(key, candidates[0].id, method)
            if candidates:
                picked = self._pick_by_link(candidates, campus_words)
                if picked:
                    return Match(key, picked.id, "campus")
                real_campuses = [s for s in candidates if s.looks_like_main_campus]
                if len(real_campuses) == 1:  # the others are online or graduate divisions
                    return Match(key, real_campuses[0].id, method)
                if method != "alias":  # a shared nickname is not decisive; keep looking
                    names = "; ".join(f"{s.name} ({s.state})" for s in candidates)
                    return Match(key, None, "ambiguous", f"same name in several places: {names}")

        family = in_state(self._by_base.get(wanted, [])
                          + [s for n, s in self._normalized if n.startswith(wanted + " ")])
        if family:
            picked = self._pick_by_link(family, campus_words)
            if picked:
                return Match(key, picked.id, "campus")
            if len(family) == 1:
                return Match(key, family[0].id, "prefix", f"{family[0].name} ({family[0].state})")
            main = max(family, key=lambda s: (s.looks_like_main_campus, s.size or 0))
            others = ", ".join(s.name for s in family if s is not main)
            return Match(key, main.id, "campus-largest", f"chose {main.name}; also {others}")

        return self._fuzzy(key, wanted, state)

    @staticmethod
    def _pick_by_link(candidates: list[ScorecardSchool], campus_words: set[str]) -> ScorecardSchool | None:
        """The one candidate whose name or city contains the campus named in the link."""
        if not campus_words:
            return None
        hits = [s for s in candidates if campus_words <= set(normalize(f"{s.name} {s.city or ''}").split())]
        if len(hits) > 1:
            hits = [s for s in hits if s.looks_like_main_campus]
        return hits[0] if len(hits) == 1 else None

    def _fuzzy(self, key: str, wanted: str, state: str | None) -> Match:
        hits = process.extract(wanted, self._fuzzy_names, scorer=fuzz.token_sort_ratio, limit=5)
        scored: list[tuple[float, ScorecardSchool]] = []
        for candidate, score, _ in hits:
            for s in self._fuzzy_index[candidate]:
                if not state or s.state == state:
                    scored.append((score, s))
        if not scored:
            return Match(key, None, "none")

        scored.sort(key=lambda pair: pair[0], reverse=True)
        best_score, best = scored[0]
        runner_up = next((sc for sc, s in scored[1:] if s.id != best.id), 0)
        if best_score >= FUZZY_MIN_SCORE and best_score - runner_up >= FUZZY_MIN_LEAD:
            return Match(key, best.id, "fuzzy", f"{best.name} ({best.state}), score {best_score:.0f}")
        return Match(key, None, "none", f"closest: {best.name} ({best.state}), score {best_score:.0f}")
