"""Unit tests for collie.domain.scoring: pure rules, no network."""

import pytest

from collie.domain import scoring

# --- Score cap ---------------------------------------------------------------

@pytest.mark.parametrize(
    ("admission_rate", "expected_cap"),
    [
        (0.01, 5),
        (0.0499, 5),
        (0.05, 10),   # boundary belongs to the next band
        (0.09, 10),
        (0.10, 20),
        (0.19, 20),
        (0.20, 40),
        (0.3999, 40),
        (0.40, None),  # 40% and up: not capped
        (0.95, None),
        (None, None),  # unknown admit rate: not capped
    ],
)
def test_score_cap_bands(admission_rate, expected_cap):
    assert scoring.score_cap(admission_rate) == expected_cap


def test_cap_lowers_score_above_cap():
    assert scoring.cap_overall_score(80, 0.04) == 5


def test_cap_keeps_score_below_cap():
    assert scoring.cap_overall_score(3, 0.04) == 3


def test_no_cap_for_less_selective_school():
    assert scoring.cap_overall_score(80, 0.60) == 80


def test_cap_is_deterministic():
    # The old code used random.randint, so this used to fail.
    results = {scoring.cap_overall_score(90, 0.15) for _ in range(50)}
    assert results == {20}


# --- Expected profile --------------------------------------------------------

@pytest.mark.parametrize(
    ("admission_rate", "gpa", "sat", "rank", "aps"),
    [
        (0.04, 4.2, 1450, "top 5%", "10+"),
        (0.1499, 4.2, 1450, "top 5%", "10+"),
        (0.15, 4.0, 1300, "top 10–20%", "6–9"),
        (0.39, 4.0, 1300, "top 10–20%", "6–9"),
        (0.40, 3.7, 1150, "top 30–40%", "3–5"),
        (0.90, 3.7, 1150, "top 30–40%", "3–5"),
    ],
)
def test_expected_profile_tiers(admission_rate, gpa, sat, rank, aps):
    profile = scoring.expected_profile(admission_rate)
    assert (profile.gpa, profile.sat, profile.class_rank_percentile, profile.num_aps) == (gpa, sat, rank, aps)


def test_expected_profile_unknown():
    assert scoring.expected_profile(None) is None
    assert scoring.estimate_average_gpa(None) is None


def test_estimate_average_gpa_matches_profile():
    assert scoring.estimate_average_gpa(0.10) == 4.2
    assert scoring.estimate_average_gpa(0.30) == 4.0
    assert scoring.estimate_average_gpa(0.70) == 3.7


# --- Number helpers ----------------------------------------------------------

@pytest.mark.parametrize(("raw", "rounded"), [(1234, 1230), (1236, 1240), (1500.0, 1500), (None, None)])
def test_round_sat(raw, rounded):
    assert scoring.round_sat(raw) == rounded


@pytest.mark.parametrize(
    ("value", "parsed"),
    [("3.9", 3.9), ("4", 4.0), (4.5, 4.5), ("", None), (None, None), ("abc", None), ("3.9.1", None)],
)
def test_parse_gpa(value, parsed):
    assert scoring.parse_gpa(value) == parsed


# --- Which GPA to compare ----------------------------------------------------

def test_weighted_scale_school_uses_weighted_gpa():
    choice = scoring.choose_gpa_for_comparison(4.2, unweighted=3.8, weighted=4.4)
    assert choice.label == "Weighted GPA: 4.4 (on a 5.0 scale)"
    assert choice.drop_key == "Unweighted GPA"


def test_weighted_scale_school_without_weighted_gpa():
    choice = scoring.choose_gpa_for_comparison(4.2, unweighted=3.8, weighted=None)
    assert choice.label == "Weighted GPA: unknown"
    assert choice.drop_key is None


def test_unweighted_scale_school_uses_unweighted_gpa():
    choice = scoring.choose_gpa_for_comparison(3.7, unweighted=3.8, weighted=4.4)
    assert choice.label == "Unweighted GPA: 3.8"
    assert choice.drop_key == "Weighted GPA"


def test_exactly_four_counts_as_unweighted_scale():
    choice = scoring.choose_gpa_for_comparison(4.0, unweighted=3.8, weighted=4.4)
    assert choice.drop_key == "Weighted GPA"


def test_unweighted_scale_school_without_unweighted_gpa():
    choice = scoring.choose_gpa_for_comparison(3.7, unweighted=None, weighted=4.4)
    assert choice.label == "Unweighted GPA: unknown"
    assert choice.drop_key is None


def test_unknown_school_gpa_sends_both():
    choice = scoring.choose_gpa_for_comparison(None, unweighted=3.8, weighted=None)
    assert choice.label == "Unweighted GPA: 3.8, Weighted GPA: unknown"
    assert choice.drop_key is None
