"""Failures return one readable format, and logs never contain student details."""

import json

import httpx
import openai
import pytest

from collie import ai

PROFILE = {
    "college": "stanford university (Stanford-University)",
    "major": "Computer Science",
    "user_stats": {"Unweighted GPA": "3.9", "SAT Score": "1520"},
    "extracurriculars": "Founded the Zanzibar robotics club",
    "question": "How do I stand out?",
}
SECRET_TEXT = "Zanzibar"  # appears only in the student's input


def fake_openai(fake_ai, *, raises=None, reply=None):
    fake_ai.reply = raises if raises is not None else reply


REQUEST = httpx.Request("POST", "https://api.openai.com/v1/chat/completions")


def rate_limit_error():
    return openai.RateLimitError("slow down", response=httpx.Response(429, request=REQUEST), body=None)


@pytest.mark.parametrize(
    ("raises", "status", "code"),
    [
        (openai.APITimeoutError(request=REQUEST), 504, "ai_timeout"),
        (rate_limit_error(), 503, "ai_busy"),
        (openai.APIConnectionError(request=REQUEST), 502, "ai_unavailable"),
    ],
)
@pytest.mark.parametrize("path", ["/api/gpt-summary", "/ask_advice"])
def test_ai_failures_get_a_clear_error(fake_ai, http, path, raises, status, code):
    fake_openai(fake_ai, raises=raises)
    resp = http.post(path, json=PROFILE)
    body = resp.get_json()
    assert resp.status_code == status
    assert body["code"] == code
    assert body["request_id"] == resp.headers["X-Request-ID"]
    assert "Please try again" in body["error"]


def test_unreadable_ai_reply_is_not_sent_to_the_app(fake_ai, http):
    fake_openai(fake_ai, reply="Sure! Here's some advice about Zanzibar")
    resp = http.post("/ask_advice", json=PROFILE)
    assert resp.status_code == 502
    assert resp.get_json()["code"] == "ai_bad_response"
    assert "raw_response" not in resp.get_json()


def test_advice_reply_must_contain_advice(fake_ai, http):
    fake_openai(fake_ai, reply=json.dumps({"answer": "hi"}))
    assert http.post("/ask_advice", json=PROFILE).get_json()["code"] == "ai_bad_response"


def test_advice_success(fake_ai, http):
    fake_openai(fake_ai, reply='```json\n{"advice": "Lead a project."}\n```')
    resp = http.post("/ask_advice", json=PROFILE)
    assert resp.status_code == 200 and resp.get_json() == {"advice": "Lead a project."}


def test_unexpected_crash_hides_details(fake_ai, http):
    fake_openai(fake_ai, raises=KeyError("internal detail"))
    resp = http.post("/ask_advice", json=PROFILE)
    body = resp.get_json()
    assert resp.status_code == 500 and body["code"] == "internal"
    assert "internal detail" not in json.dumps(body)


def test_missing_input_uses_the_same_format(http):
    resp = http.post("/ask_advice", json={"college": "x"})
    assert resp.status_code == 400
    assert set(resp.get_json()) == {"error", "code", "request_id"}


def test_unknown_page_uses_the_same_format(http):
    resp = http.get("/nope")
    assert resp.status_code == 404 and resp.get_json()["code"] == "not_found"


def test_rate_limit_uses_the_same_format(make_app):
    client = make_app(rate_limits=True).test_client()
    responses = [client.post("/ask_advice", json={}) for _ in range(12)]
    limited = [r for r in responses if r.status_code == 429]
    assert limited and limited[0].get_json()["code"] == "rate_limited"


def test_old_and_v1_paths_share_one_rate_limit(make_app):
    client = make_app(rate_limits=True).test_client()
    statuses = [client.post(path, json={}).status_code for path in ["/ask_advice", "/v1/advice"] * 6]
    assert statuses.count(429) == 2  # 10 per minute across both paths


def test_request_id_from_the_app_is_kept_if_safe(http):
    resp = http.get("/all-colleges", headers={"X-Request-ID": "app-1234abcd"})
    assert resp.headers["X-Request-ID"] == "app-1234abcd"
    resp = http.get("/all-colleges", headers={"X-Request-ID": "bad id {with} spaces"})
    assert resp.headers["X-Request-ID"] != "bad id {with} spaces"
    assert len(resp.headers["X-Request-ID"]) == 12


def test_logs_have_no_student_details(fake_ai, http, capsys):
    fake_openai(fake_ai, reply=json.dumps({"advice": f"Keep building the {SECRET_TEXT} club."}))
    http.post("/ask_advice", json=PROFILE)
    fake_openai(fake_ai, raises=openai.APITimeoutError(request=REQUEST))
    http.post("/ask_advice", json=PROFILE)

    lines = [json.loads(line) for line in capsys.readouterr().out.splitlines() if line.startswith("{")]
    assert lines, "expected JSON log lines on stdout"
    everything = json.dumps(lines)
    assert SECRET_TEXT not in everything
    assert "1520" not in everything
    request_lines = [line for line in lines if line["message"] == "request"]
    assert {line["status"] for line in request_lines} == {200, 504}
    assert all(line["path"] == "/ask_advice" and "ms" in line for line in request_lines)
    assert any(line.get("prompt_tokens") == 100 for line in lines)


def test_ai_client_has_a_time_limit():
    assert ai.make_client().timeout == ai.TIMEOUT_SECONDS
    assert ai.TIMEOUT_SECONDS * (1 + ai.MAX_RETRIES) < 60  # gunicorn --timeout in the Dockerfile
