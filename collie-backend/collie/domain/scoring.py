"""Collie's scoring rules, in one place.

Everything here is a pure function: the same input always gives the same
output, nothing touches the network, and nothing is random. That makes these
rules easy to test and safe to reuse from any endpoint.

Before this module existed the rules lived inline in ``app.py``, copied in
more than one place, and the score cap used ``random.randint``. See
``tests/test_scoring.py`` for the behaviour they pin down.
"""

from __future__ import annotations

from dataclasses import dataclass

# ---------------------------------------------------------------------------
# Score cap
#
# The AI's overall score is capped by how selective the school is, so a very
# selective school never shows an unrealistic estimate. Each entry is
# (admission rate below which the cap applies, highest overall score allowed).
# Schools admitting 40% or more are not capped.
#
# The caps used to be randomised (for example 5 + randint(0, 1)), so the same
# student could get different scores. They are now fixed at the low end of
# each old range.
# ---------------------------------------------------------------------------
SCORE_CAPS: tuple[tuple[float, int], ...] = (
    (0.05, 5),   # ultra-selective
    (0.10, 10),  # very selective
    (0.20, 20),  # selective
    (0.40, 40),  # moderately selective
)


def score_cap(admission_rate: float | None) -> int | None:
    """Highest overall score allowed for a school, or None for no cap."""
    if admission_rate is None:
        return None
    for below, cap in SCORE_CAPS:
        if admission_rate < below:
            return cap
    return None


def cap_overall_score(score: float, admission_rate: float | None) -> float:
    """Apply the selectivity cap to the AI's overall score."""
    cap = score_cap(admission_rate)
    return score if cap is None else min(score, cap)


# ---------------------------------------------------------------------------
# Expected applicant profile
#
# Rough benchmarks shown next to the student's own stats, and used as a stand-in
# average GPA when no real figure is available.
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class ExpectedProfile:
    gpa: float
    sat: int
    class_rank_percentile: str
    num_aps: str


_HIGHLY_SELECTIVE = ExpectedProfile(gpa=4.2, sat=1450, class_rank_percentile="top 5%", num_aps="10+")
_SELECTIVE = ExpectedProfile(gpa=4.0, sat=1300, class_rank_percentile="top 10–20%", num_aps="6–9")
_LESS_SELECTIVE = ExpectedProfile(gpa=3.7, sat=1150, class_rank_percentile="top 30–40%", num_aps="3–5")


def expected_profile(admission_rate: float | None) -> ExpectedProfile | None:
    """Benchmark profile for a school's selectivity, or None if unknown."""
    if admission_rate is None:
        return None
    if admission_rate < 0.15:
        return _HIGHLY_SELECTIVE
    if admission_rate < 0.40:
        return _SELECTIVE
    return _LESS_SELECTIVE


def estimate_average_gpa(admission_rate: float | None) -> float | None:
    """Stand-in average GPA when no real figure exists, or None if unknown."""
    profile = expected_profile(admission_rate)
    return profile.gpa if profile else None


# ---------------------------------------------------------------------------
# Small helpers for numbers that arrive as text
# ---------------------------------------------------------------------------
def round_sat(raw_sat: float | None) -> int | None:
    """Round an average SAT score to the nearest 10, as shown to students."""
    if raw_sat is None:
        return None
    return int(round(raw_sat / 10) * 10)


def parse_gpa(value: object) -> float | None:
    """Read a GPA sent as text ("3.9"); None if missing or not a number."""
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------------------
# Which of the student's GPAs to compare
#
# Colleges report average GPA either on a 4.0 scale (unweighted) or higher
# (weighted). Compare like with like: if the school's average is above 4.0,
# use the student's weighted GPA, otherwise their unweighted GPA.
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class GpaChoice:
    label: str               # text placed in the prompt
    drop_key: str | None     # stat to leave out of the prompt, if any


def choose_gpa_for_comparison(
    college_avg_gpa: float | None,
    unweighted: float | None,
    weighted: float | None,
) -> GpaChoice:
    if college_avg_gpa is None:
        u = unweighted if unweighted is not None else "unknown"
        w = weighted if weighted is not None else "unknown"
        return GpaChoice(f"Unweighted GPA: {u}, Weighted GPA: {w}", None)

    if college_avg_gpa > 4.0:
        if weighted is None:
            return GpaChoice("Weighted GPA: unknown", None)
        return GpaChoice(f"Weighted GPA: {weighted} (on a 5.0 scale)", "Unweighted GPA")

    if unweighted is None:
        return GpaChoice("Unweighted GPA: unknown", None)
    return GpaChoice(f"Unweighted GPA: {unweighted}", "Weighted GPA")
