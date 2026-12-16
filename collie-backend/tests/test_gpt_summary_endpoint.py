"""Tests for POST /api/gpt-summary.

College data comes from a small test list (no outside calls exist any more);
OpenAI is replaced with a fake, so these tests are fast and free.
"""

import json
from types import SimpleNamespace

import pytest

import app as backend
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


@pytest.fixture
def fakes(monkeypatch):
    """Fake OpenAI and a one-college list; returns state the test can adjust."""
    state = {"reply": model_reply(), "prompts": []}

    def fake_create(**kwargs):
        state["prompts"].append(kwargs["messages"][-1]["content"])
        reply = state["reply"]
        content = reply if isinstance(reply, str) else json.dumps(reply)
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=content))])

    def use_college(**changes):
        monkeypatch.setattr(backend, "COLLEGES", CollegeStore([college(**changes)]))

    state["use_college"] = use_college
    use_college()
    monkeypatch.setattr(backend.client.chat.completions, "create", fake_create)
    backend.limiter.enabled = False
    yield state
    backend.limiter.enabled = True


@pytest.fixture
def http():
    return backend.app.test_client()


def test_selective_school_score_is_capped(fakes, http):
    resp = http.post("/api/gpt-summary", json=PROFILE)
    assert resp.status_code == 200
    assert resp.get_json()["overallScore"] == 5


def test_same_profile_gets_same_score(fakes, http):
    scores = {http.post("/api/gpt-summary", json=PROFILE).get_json()["overallScore"] for _ in range(10)}
    assert scores == {5}


def test_less_selective_school_keeps_model_score(fakes, http):
    fakes["use_college"](admission_rate=0.60)
    assert http.post("/api/gpt-summary", json=PROFILE).get_json()["overallScore"] == 80


def test_prompt_uses_official_name_and_collected_numbers(fakes, http):
    http.post("/api/gpt-summary", json=PROFILE)
    prompt = fakes["prompts"][-1]
    assert "compared to the college 'Stanford University'" in prompt
    assert "Stanford-University" not in prompt
    assert "Average SAT score at Stanford University is 1510" in prompt
    assert "Average ACT score at Stanford University is 34" in prompt


def test_weighted_school_gpa_puts_weighted_gpa_in_prompt(fakes, http):
    http.post("/api/gpt-summary", json=PROFILE)
    prompt = fakes["prompts"][-1]
    assert "Weighted GPA: 4.4 (on a 5.0 scale)" in prompt
    assert "Unweighted GPA" not in prompt


def test_college_gpa_is_labelled_as_an_estimate(fakes, http):
    http.post("/api/gpt-summary", json=PROFILE)
    prompt = fakes["prompts"][-1]
    assert "No published average GPA is available for Stanford University" in prompt
    assert "about a 4.2 GPA. This is an estimate" in prompt


def test_estimate_of_four_or_less_compares_unweighted_gpa(fakes, http):
    fakes["use_college"](admission_rate=0.30)  # estimate 4.0
    http.post("/api/gpt-summary", json=PROFILE)
    prompt = fakes["prompts"][-1]
    assert "about a 4.0 GPA" in prompt
    assert "Unweighted GPA: 3.9" in prompt


def test_unknown_college_gpa_is_not_available(fakes, http):
    body = {**PROFILE, "college": "unknown college (Unknown-College)"}
    http.post("/api/gpt-summary", json=body)
    assert "The average GPA at unknown college is not publicly available." in fakes["prompts"][-1]


def test_college_id_is_accepted(fakes, http):
    body = {**PROFILE, "college": "anything", "college_id": 243744}
    assert http.post("/api/gpt-summary", json=body).get_json()["overallScore"] == 5


def test_unknown_college_still_gets_uncapped_report(fakes, http):
    body = {**PROFILE, "college": "unknown college (Unknown-College)"}
    resp = http.post("/api/gpt-summary", json=body)
    assert resp.status_code == 200
    assert resp.get_json()["overallScore"] == 80
    assert "compared to the college 'unknown college'" in fakes["prompts"][-1]


def test_non_numeric_overall_score_is_rejected(fakes, http):
    fakes["reply"] = {**model_reply(), "overallScore": "high"}
    resp = http.post("/api/gpt-summary", json=PROFILE)
    assert resp.status_code == 502
    assert resp.get_json()["code"] == "ai_bad_response"


def test_missing_body_is_rejected(fakes, http):
    assert http.post("/api/gpt-summary", json={}).status_code == 400
