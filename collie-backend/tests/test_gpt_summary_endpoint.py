"""Tests for POST /api/gpt-summary.

College data comes from a small test list (no outside calls exist any more);
OpenAI is replaced with a fake, so these tests are fast and free.
"""


import pytest

from collie.colleges import College, CollegeStore

STANFORD_KEY = "stanford university (Stanford-University)"

PROFILE = {
    "college": STANFORD_KEY,
    "major": "Computer Science",
    "user_stats": {"Unweighted GPA": "3.9", "Weighted GPA": "4.4", "SAT Score": "1520"},
    "extracurriculars": "Robotics captain",
    "honors": "AP Scholar",
    "clubs": "Math club",
}


def model_reply(overall_score=80):
    return {
        "categoryRatings": [
            {"title": t, "score": 70, "explanation": "..."}
            for t in ("Academics", "Extracurriculars", "Honors", "Uniqueness", "Impact")
        ],
        "overallScore": overall_score,
        "overallExplanation": "Solid profile.",
    }


def college(**changes):
    base = dict(key=STANFORD_KEY, id=243744, name="Stanford University", city="Stanford", state="CA",
                admission_rate=0.04, sat_avg=1512, act_mid=34)
    return College(**{**base, **changes})


class Setup:
    """A one-college app with a fake AI. `use_college(**changes)` swaps the college."""

    def __init__(self, make_app, fake_ai):
        self._make_app = make_app
        self.ai = fake_ai
        self.ai.reply = model_reply()
        self.use_college()

    def use_college(self, **changes):
        self.client = self._make_app(colleges=CollegeStore([college(**changes)])).test_client()

    @property
    def prompt(self):
        return self.ai.prompts[-1]


@pytest.fixture
def setup(make_app, fake_ai):
    return Setup(make_app, fake_ai)


@pytest.fixture
def http(setup):
    return setup.client


def test_selective_school_score_is_capped(setup, http):
    resp = http.post("/api/gpt-summary", json=PROFILE)
    assert resp.status_code == 200
    assert resp.get_json()["overallScore"] == 5


def test_same_profile_gets_same_score(setup, http):
    scores = {http.post("/api/gpt-summary", json=PROFILE).get_json()["overallScore"] for _ in range(10)}
    assert scores == {5}


def test_less_selective_school_keeps_model_score(setup, http):
    setup.use_college(admission_rate=0.60)
    assert setup.client.post("/api/gpt-summary", json=PROFILE).get_json()["overallScore"] == 80


def test_prompt_uses_official_name_and_collected_numbers(setup, http):
    http.post("/api/gpt-summary", json=PROFILE)
    prompt = setup.prompt
    assert "compared to the college 'Stanford University'" in prompt
    assert "Stanford-University" not in prompt
    assert "Average SAT score at Stanford University is 1510" in prompt
    assert "Average ACT score at Stanford University is 34" in prompt


def test_weighted_school_gpa_puts_weighted_gpa_in_prompt(setup, http):
    http.post("/api/gpt-summary", json=PROFILE)
    prompt = setup.prompt
    assert "Weighted GPA: 4.4 (on a 5.0 scale)" in prompt
    assert "Unweighted GPA" not in prompt


def test_college_gpa_is_labelled_as_an_estimate(setup, http):
    http.post("/api/gpt-summary", json=PROFILE)
    prompt = setup.prompt
    assert "No published average GPA is available for Stanford University" in prompt
    assert "about a 4.2 GPA. This is an estimate" in prompt


def test_estimate_of_four_or_less_compares_unweighted_gpa(setup, http):
    setup.use_college(admission_rate=0.30)  # estimate 4.0
    setup.client.post("/api/gpt-summary", json=PROFILE)
    prompt = setup.prompt
    assert "about a 4.0 GPA" in prompt
    assert "Unweighted GPA: 3.9" in prompt


def test_unknown_college_gpa_is_not_available(setup, http):
    body = {**PROFILE, "college": "unknown college (Unknown-College)"}
    http.post("/api/gpt-summary", json=body)
    assert "The average GPA at unknown college is not publicly available." in setup.prompt


def test_college_id_is_accepted(setup, http):
    body = {**PROFILE, "college": "anything", "college_id": 243744}
    assert http.post("/api/gpt-summary", json=body).get_json()["overallScore"] == 5


def test_unknown_college_still_gets_uncapped_report(setup, http):
    body = {**PROFILE, "college": "unknown college (Unknown-College)"}
    resp = http.post("/api/gpt-summary", json=body)
    assert resp.status_code == 200
    assert resp.get_json()["overallScore"] == 80
    assert "compared to the college 'unknown college'" in setup.prompt


def test_non_numeric_overall_score_is_rejected(setup, http):
    setup.ai.reply = {**model_reply(), "overallScore": "high"}
    resp = http.post("/api/gpt-summary", json=PROFILE)
    assert resp.status_code == 502
    assert resp.get_json()["code"] == "ai_bad_response"


def test_missing_body_is_rejected(setup, http):
    assert http.post("/api/gpt-summary", json={}).status_code == 400
