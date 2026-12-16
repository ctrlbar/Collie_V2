"""Tests for the college store and the endpoints that only read college data."""

from pathlib import Path

import pytest

import app as backend
from collie.colleges import CollegeStore

FIXTURE = Path(__file__).parent / "fixtures" / "colleges.json"
STANFORD_KEY = "stanford university (Stanford-University)"
UW_KEY = "university of washington (University-of-Washington)"


@pytest.fixture
def store():
    return CollegeStore.from_file(FIXTURE)


@pytest.fixture
def http(monkeypatch, store):
    monkeypatch.setattr(backend, "COLLEGES", store)
    backend.limiter.enabled = False
    yield backend.app.test_client()
    backend.limiter.enabled = True


# --- Store -------------------------------------------------------------------

def test_find_by_exact_key(store):
    assert store.find(key=STANFORD_KEY).id == 243744


def test_find_by_id(store):
    assert store.find(college_id=236948).key == UW_KEY


def test_find_by_plain_name(store):
    assert store.find(key="Stanford University").id == 243744
    assert store.find(key="university of washington").id == 236948


def test_unmatched_college_is_listed_but_has_no_data(store):
    found = store.find(key="bethel university (Bethel-University)")
    assert found is not None and not found.has_data


def test_unknown_name_is_not_guessed(store):
    assert store.find(key="western washington university") is None
    assert store.find(key="") is None
    assert store.find(college_id=999) is None


def test_missing_file_explains_how_to_build_it(tmp_path):
    with pytest.raises(RuntimeError, match="pipeline.build"):
        CollegeStore.from_file(tmp_path / "nope.json")


# --- Endpoints ---------------------------------------------------------------

def test_all_colleges_lists_every_key(http):
    resp = http.get("/all-colleges")
    assert resp.status_code == 200
    assert resp.get_json() == [STANFORD_KEY, UW_KEY, "bethel university (Bethel-University)"]


def test_analyze_stats_uses_matched_school(http):
    resp = http.post("/analyze/stats", json={"college": UW_KEY, "user_stats": {"SAT Score": "1400"}})
    body = resp.get_json()
    assert resp.status_code == 200
    assert body["college_id"] == 236948        # Seattle, not Western Washington
    assert body["admission_rate"] == 0.43
    assert body["average_sat"] == 1380
    assert body["estimated_gpa_based_on_selectivity"] == 3.7


def test_analyze_stats_unmatched_college_is_404(http):
    resp = http.post("/analyze/stats", json={"college": "bethel university (Bethel-University)",
                                             "user_stats": {"SAT Score": "1400"}})
    assert resp.status_code == 404
