"""Facts about a college that reports and stats use."""

from __future__ import annotations

from dataclasses import dataclass

from collie.colleges import College
from collie.domain import scoring


@dataclass(frozen=True)
class CollegeFacts:
    """What a report knows about the target college.

    For a college we have no data for, only ``label`` is set, and the report
    is written without school-specific numbers (and so without a score cap).
    """

    label: str                       # name used in the AI prompt
    college_id: int | None = None
    admission_rate: float | None = None
    average_sat: int | None = None
    average_act: float | None = None

    @classmethod
    def of(cls, college: College) -> CollegeFacts:
        return cls(
            label=college.display_name,
            college_id=college.id,
            admission_rate=college.admission_rate,
            average_sat=scoring.round_sat(college.sat_avg),
            average_act=college.act_mid,
        )

    @classmethod
    def unknown(cls, label: str) -> CollegeFacts:
        return cls(label=label)


@dataclass(frozen=True)
class CollegeStats:
    """A college's published numbers and the profile its admits typically have."""

    facts: CollegeFacts
    expected: scoring.ExpectedProfile | None


def stats_for(college: College) -> CollegeStats:
    facts = CollegeFacts.of(college)
    return CollegeStats(facts=facts, expected=scoring.expected_profile(facts.admission_rate))
