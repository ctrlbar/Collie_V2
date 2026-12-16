"""What a student tells Collie about themselves."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class StudentProfile:
    """A student's inputs, already checked and trimmed by the API layer."""

    stats: dict[str, str] = field(default_factory=dict)  # e.g. {"SAT Score": "1520", "Unweighted GPA": "3.9"}
    extracurriculars: str = ""
    honors: str = ""
    clubs: str = ""
    major: str = ""
