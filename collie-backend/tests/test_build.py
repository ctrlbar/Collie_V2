"""Tests for pipeline.build: combining the downloads into data/colleges.json."""

from collie.colleges import College, CollegeStore
from pipeline.build import build

URLS = {
    "university of washington (University-of-Washington)": "https://example.test/uw",
    "trinity college (Trinity-College)": "https://example.test/trinity",
    "hogwarts (Hogwarts)": "https://example.test/hogwarts",
}

SCORECARD = {
    "fetched_at": "2026-12-16T00:00:00+00:00",
    "schools": [
        {"id": 236948, "name": "University of Washington-Seattle Campus", "alias": None, "city": "Seattle",
         "state": "WA", "size": 36000, "admission_rate": 0.43, "sat_avg": 1380, "act_mid": 31},
        {"id": 377555, "name": "University of Washington-Bothell Campus", "alias": None, "city": "Bothell",
         "state": "WA", "size": 6000, "admission_rate": 0.8, "sat_avg": None, "act_mid": None},
        {"id": 237011, "name": "Western Washington University", "alias": "WWU", "city": "Bellingham",
         "state": "WA", "size": 14000, "admission_rate": 0.93, "sat_avg": None, "act_mid": None},
        {"id": 130590, "name": "Trinity College", "alias": None, "city": "Hartford", "state": "CT",
         "size": 2200, "admission_rate": 0.29, "sat_avg": 1430, "act_mid": 32},
    ],
}

GPAS = {"trinity college (Trinity-College)": {"gpa": 3.6, "fetched_at": "2026-12-01T00:00:00+00:00"}}


def test_build_combines_matches_numbers_and_gpas():
    data, review = build(URLS, SCORECARD, {}, GPAS)
    by_key = {c["key"]: c for c in data["colleges"]}

    uw = by_key["university of washington (University-of-Washington)"]
    assert (uw["id"], uw["admission_rate"], uw["match"]) == (236948, 0.43, "campus-largest")

    trinity = by_key["trinity college (Trinity-College)"]
    assert (trinity["id"], trinity["state"], trinity["avg_gpa"]) == (130590, "CT", 3.6)

    hogwarts = by_key["hogwarts (Hogwarts)"]
    assert hogwarts["id"] is None and hogwarts["match"] == "none"

    assert [row[0] for row in review] == [
        "university of washington (University-of-Washington)",
        "hogwarts (Hogwarts)",
    ]


def test_override_replaces_automatic_match():
    data, review = build(URLS, SCORECARD, {"hogwarts (Hogwarts)": 237011}, {})
    hogwarts = next(c for c in data["colleges"] if c["key"] == "hogwarts (Hogwarts)")
    assert (hogwarts["id"], hogwarts["match"]) == (237011, "override")
    assert "hogwarts (Hogwarts)" not in [row[0] for row in review]


def test_built_data_loads_into_the_server_store(tmp_path):
    import json

    data, _ = build(URLS, SCORECARD, {}, GPAS)
    path = tmp_path / "colleges.json"
    path.write_text(json.dumps(data))
    store = CollegeStore.from_file(path)
    found = store.find(key="university of washington (University-of-Washington)")
    assert isinstance(found, College) and found.id == 236948
