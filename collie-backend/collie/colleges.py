"""The college data the server uses while answering requests.

It comes from data/colleges.json, built ahead of time by the pipeline
(``python -m pipeline.build``). The server loads it once at startup and never
calls College Scorecard during a student's request.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from collie.names import normalize


@dataclass(frozen=True)
class College:
    key: str                       # CollegeData key, as the current app sends it
    id: int | None                 # College Scorecard ID; None if it couldn't be matched
    name: str | None               # official name from College Scorecard
    city: str | None
    state: str | None
    admission_rate: float | None
    sat_avg: float | None
    act_mid: float | None

    @property
    def has_data(self) -> bool:
        return self.id is not None

    @property
    def display_name(self) -> str:
        """Official name if known, else the name part of the key."""
        return self.name or self.key.rsplit(" (", 1)[0]


class CollegeStore:
    def __init__(self, colleges: list[College]):
        self._colleges = colleges
        self._by_key = {c.key: c for c in colleges}
        self._by_id = {c.id: c for c in colleges if c.id is not None}
        by_name: dict[str, list[College]] = {}
        for c in colleges:
            if c.has_data:
                for n in {normalize(c.display_name), normalize(c.key.rsplit(" (", 1)[0])}:
                    by_name.setdefault(n, []).append(c)
        # Only names that point at exactly one school can be looked up by name.
        self._by_name = {n: cs[0] for n, cs in by_name.items() if len({c.id for c in cs}) == 1}

    @classmethod
    def from_file(cls, path: str | Path) -> CollegeStore:
        path = Path(path)
        if not path.exists():
            raise RuntimeError(
                f"College data not found at {path}. Build it with "
                "`python -m pipeline.scorecard` then `python -m pipeline.build`."
            )
        data = json.loads(path.read_text())
        fields = College.__dataclass_fields__
        return cls([College(**{k: row.get(k) for k in fields}) for row in data["colleges"]])

    def __len__(self) -> int:
        return len(self._colleges)

    def all(self) -> list[College]:
        """Every college the app can list, in file order."""
        return list(self._colleges)

    def keys(self) -> list[str]:
        """Every college the app can list, in file order."""
        return [c.key for c in self._colleges]

    def find(self, key: str | None = None, college_id: int | None = None) -> College | None:
        """Look a college up by Scorecard ID, by exact CollegeData key, or by exact name.

        No guessing: a name that matches several schools, or none, returns None.
        """
        if college_id is not None:
            return self._by_id.get(college_id)
        if not key:
            return None
        return self._by_key.get(key) or self._by_name.get(normalize(key))
