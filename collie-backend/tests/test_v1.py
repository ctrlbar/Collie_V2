"""The /v1 contract: shapes, input checks and errors new app versions rely on."""

import pytest
from legacy_cases import SUMMARY_REPLY

STANFORD_ID, UW_ID = 243744, 236948
REPORT = {
    "college_id": STANFORD_ID,
    "major": "Computer Science",
    "stats": {"Unweighted GPA": "3.9", "Weighted GPA": "4.4", "SAT Score": 1520},
    "extracurriculars": "Robotics captain",
    "honors": "AP Scholar",
    "clubs": "Math club",
}


@pytest.fixture
def ai(fake_ai):
    fake_ai.reply = SUMMARY_REPLY
    return fake_ai


def error_code(resp):
    body = resp.get_json()
    assert set(body) == {"error", "code", "request_id"}
    return body["code"]


# --- colleges ---------------------------------------------------------------

def test_health(http):
    assert http.get("/v1/health").get_json() == {"status": "ok", "colleges": 3}


def test_colleges_list_has_ids_and_official_names(http):
    colleges = http.get("/v1/colleges").get_json()["colleges"]
    assert colleges[1] == {"id": UW_ID, "key": "university of washington (University-of-Washington)",
                           "name": "University of Washington-Seattle Campus", "city": "Seattle", "state": "WA",
                           "has_data": True}
    assert colleges[2]["id"] is None and colleges[2]["has_data"] is False


def test_college_stats(http):
    body = http.get(f"/v1/colleges/{UW_ID}").get_json()
    assert body["college"]["id"] == UW_ID
    assert (body["admission_rate"], body["average_sat"], body["average_act"]) == (0.43, 1380, 31)
    assert body["expected_profile"] == {"gpa": 3.7, "class_rank_percentile": "top 30–40%", "num_aps": "3–5"}


def test_unknown_college_id_is_404(http):
    resp = http.get("/v1/colleges/999")
    assert resp.status_code == 404 and error_code(resp) == "not_found"


# --- reports ----------------------------------------------------------------

def test_report_shape(http, ai):
    body = http.post("/v1/reports", json=REPORT).get_json()
    assert body["college"] == {"id": STANFORD_ID, "key": "stanford university (Stanford-University)",
                               "name": "Stanford University", "has_data": True}
    assert body["overall"] == {"score": 5, "explanation": "Solid profile.", "capped_by_selectivity": True}
    assert [c["title"] for c in body["categories"]] == ["Academics", "Extracurriculars", "Honors",
                                                        "Uniqueness", "Impact"]


def test_report_uses_same_prompt_as_original_endpoint(http, ai):
    http.post("/v1/reports", json=REPORT)
    legacy = {"college": "stanford university (Stanford-University)", "major": "Computer Science",
              "user_stats": {"Unweighted GPA": "3.9", "Weighted GPA": "4.4", "SAT Score": "1520"},
              "extracurriculars": "Robotics captain", "honors": "AP Scholar", "clubs": "Math club"}
    http.post("/api/gpt-summary", json=legacy)
    assert ai.calls[0]["messages"] == ai.calls[1]["messages"]


def test_less_selective_school_is_not_capped(http, ai):
    body = http.post("/v1/reports", json={**REPORT, "college_id": UW_ID}).get_json()
    assert body["overall"]["score"] == 80 and body["overall"]["capped_by_selectivity"] is False


def test_report_by_key_for_unknown_college(http, ai):
    body = http.post("/v1/reports", json={**{k: v for k, v in REPORT.items() if k != "college_id"},
                                          "college_key": "hogwarts (Hogwarts)"}).get_json()
    assert body["college"] == {"id": None, "key": None, "name": "hogwarts", "has_data": False}
    assert body["overall"]["capped_by_selectivity"] is False


def test_unmatched_college_key_gets_report_without_numbers(http, ai):
    body = http.post("/v1/reports", json={**{k: v for k, v in REPORT.items() if k != "college_id"},
                                          "college_key": "bethel university (Bethel-University)"}).get_json()
    assert body["college"]["has_data"] is False
    assert "Average SAT" not in ai.prompts[-1]


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"college_id": None}, "Send 'college_id' or 'college_key'."),
        ({"college_id": "243744"}, "'college_id' must be a whole number."),
        ({"college_id": True}, "'college_id' must be a whole number."),
        ({"stats": {}}, "'stats' needs at least one entry."),
        ({"stats": ["1500"]}, "'stats' must be an object"),
        ({"stats": {"SAT Score": None}}, "'stats.SAT Score' must be text or a number."),
        ({"stats": {f"s{i}": "1" for i in range(21)}}, "at most 20 entries"),
        ({"major": 5}, "'major' must be text."),
    ],
)
def test_bad_report_input_is_explained(http, ai, change, message):
    body = {**REPORT, **change}
    body = {k: v for k, v in body.items() if v is not None}
    resp = http.post("/v1/reports", json=body)
    assert resp.status_code == 400 and error_code(resp) == "bad_request"
    assert message in resp.get_json()["error"]
    assert ai.calls == []  # nothing is sent to the AI for a bad request


def test_unknown_college_id_report_is_404(http, ai):
    resp = http.post("/v1/reports", json={**REPORT, "college_id": 999})
    assert resp.status_code == 404 and ai.calls == []


def test_long_text_is_cut_to_its_limit(http, ai):
    http.post("/v1/reports", json={**REPORT, "extracurriculars": "x" * 5000})
    assert "x" * 1500 in ai.prompts[-1] and "x" * 1501 not in ai.prompts[-1]


def test_not_json_is_rejected(http):
    resp = http.post("/v1/reports", data="hello", content_type="text/plain")
    assert resp.status_code == 400 and error_code(resp) == "bad_request"


# --- advice -----------------------------------------------------------------

def test_advice(http, fake_ai):
    fake_ai.reply = {"advice": "Lead one project deeply."}
    resp = http.post("/v1/advice", json={"college_id": STANFORD_ID, "question": "How do I stand out?",
                                         "stats": {"SAT Score": "1500"}})
    assert resp.get_json() == {"advice": "Lead one project deeply."}
    assert "College: Stanford University" in fake_ai.prompts[-1]


def test_advice_needs_a_question(http, fake_ai):
    resp = http.post("/v1/advice", json={"college_id": STANFORD_ID, "question": "   "})
    assert resp.status_code == 400 and "'question' is required." in resp.get_json()["error"]
    assert fake_ai.calls == []


# --- app key ----------------------------------------------------------------

def test_app_key_protects_v1_ai_endpoints_but_not_lists(make_app, ai):
    client = make_app(api_key="secret").test_client()
    assert client.post("/v1/reports", json=REPORT).status_code == 401
    assert client.post("/v1/reports", json=REPORT, headers={"X-API-Key": "secret"}).status_code == 200
    assert client.get("/v1/colleges").status_code == 200
    assert client.get("/v1/health").status_code == 200
