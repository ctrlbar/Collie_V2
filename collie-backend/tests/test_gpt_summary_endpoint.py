"""Tests for POST /api/gpt-summary with every outside service replaced.

College Scorecard, the GPA scraper and OpenAI are swapped for fakes, so these
tests are fast, free, and check how app.py wires the scoring rules together.
"""

import json
from types import SimpleNamespace

import pytest

import app as backend

PROFILE = {
    "college": "stanford university (Stanford-University)",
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


@pytest.fixture
def fakes(monkeypatch):
    """Replace outside services; returns a dict the test can adjust."""
    state = {
        "admission_rate": 0.04,
        "scraped_gpa": 4.18,
        "reply": model_reply(),
        "prompts": [],
    }

    def fake_get(url, params=None, **kwargs):
        if "school.name" in params:
            body = {"results": [{"id": 243744}]}
        else:
            body = {"results": [{
                "latest.admissions.admission_rate.overall": state["admission_rate"],
                "latest.admissions.sat_scores.average.overall": 1512,
                "latest.admissions.act_scores.midpoint.cumulative": 34,
            }]}
        return SimpleNamespace(status_code=200, json=lambda: body)

    def fake_scrape(college):
        gpa = state["scraped_gpa"]
        return {"college": college, "gpa": gpa} if gpa is not None else {"error": "not found"}

    def fake_create(**kwargs):
        state["prompts"].append(kwargs["messages"][-1]["content"])
        reply = state["reply"]
        content = reply if isinstance(reply, str) else json.dumps(reply)
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=content))])

    monkeypatch.setattr(backend.requests, "get", fake_get)
    monkeypatch.setattr(backend, "scrape_college_gpa", fake_scrape)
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
    fakes["admission_rate"] = 0.60
    assert http.post("/api/gpt-summary", json=PROFILE).get_json()["overallScore"] == 80


def test_weighted_school_gpa_puts_weighted_gpa_in_prompt(fakes, http):
    http.post("/api/gpt-summary", json=PROFILE)
    prompt = fakes["prompts"][-1]
    assert "Weighted GPA: 4.4 (on a 5.0 scale)" in prompt
    assert "Unweighted GPA" not in prompt
    assert "Average SAT score at" in prompt and "1510" in prompt


def test_missing_gpa_falls_back_to_selectivity_estimate(fakes, http):
    fakes["scraped_gpa"] = None
    fakes["admission_rate"] = 0.30  # estimate 4.0, so compare unweighted
    http.post("/api/gpt-summary", json=PROFILE)
    prompt = fakes["prompts"][-1]
    assert "average GPA at" in prompt and "is 4.0 " in prompt
    assert "Unweighted GPA: 3.9" in prompt


def test_non_numeric_overall_score_is_rejected(fakes, http):
    fakes["reply"] = {**model_reply(), "overallScore": "high"}
    assert http.post("/api/gpt-summary", json=PROFILE).status_code == 500


def test_missing_body_is_rejected(fakes, http):
    assert http.post("/api/gpt-summary", json={}).status_code == 400
