"""Requests to the original (unversioned) endpoints, used by the contract test.

Installed copies of the app call these paths with these shapes, so their
responses must not change. `tests/fixtures/legacy_contract.json` holds the
responses recorded before the server was split into layers.
"""

import json
from types import SimpleNamespace

STANFORD = "stanford university (Stanford-University)"
UW = "university of washington (University-of-Washington)"
PROFILE = {
    "college": STANFORD,
    "major": "Computer Science",
    "user_stats": {"Unweighted GPA": "3.9", "Weighted GPA": "4.4", "SAT Score": "1520"},
    "extracurriculars": "Robotics captain",
    "honors": "AP Scholar",
    "clubs": "Math club",
}

SUMMARY_REPLY = {
    "categoryRatings": [
        {"title": t, "score": 70, "explanation": "..."}
        for t in ("Academics", "Extracurriculars", "Honors", "Uniqueness", "Impact")
    ],
    "overallScore": 80,
    "overallExplanation": "Solid profile.",
}
ADVICE_REPLY = {"advice": "Lead one project deeply."}

CASES = {
    "all_colleges": ("GET", "/all-colleges", None),
    "stats_found": ("POST", "/analyze/stats", {"college": UW, "user_stats": {"SAT Score": "1400"}}),
    "stats_unmatched": ("POST", "/analyze/stats", {"college": "bethel university (Bethel-University)",
                                                   "user_stats": {"SAT Score": "1400"}}),
    "stats_missing": ("POST", "/analyze/stats", {"college": UW}),
    "summary_capped": ("POST", "/api/gpt-summary", PROFILE),
    "summary_uw": ("POST", "/api/gpt-summary", {**PROFILE, "college": UW}),
    "summary_unknown": ("POST", "/api/gpt-summary", {**PROFILE, "college": "unknown college (Unknown-College)"}),
    "summary_by_id": ("POST", "/api/gpt-summary", {**PROFILE, "college": "anything", "college_id": 236948}),
    "summary_missing": ("POST", "/api/gpt-summary", {"college": STANFORD}),
    "advice": ("POST", "/ask_advice", {**PROFILE, "question": "How do I stand out?"}),
    "advice_missing": ("POST", "/ask_advice", {"college": STANFORD}),
}


def fake_create(**kwargs):
    """Stand-in for OpenAI: the summary or the advice reply, depending on the prompt."""
    system = kwargs["messages"][0]["content"]
    reply = ADVICE_REPLY if "chatbot" in system else SUMMARY_REPLY
    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(reply)))],
        usage=SimpleNamespace(prompt_tokens=1, completion_tokens=1),
    )


def run(client, case):
    """(status, body without request_id)."""
    method, path, body = CASES[case]
    resp = client.open(path, method=method, json=body)
    data = resp.get_json()
    if isinstance(data, dict):
        data.pop("request_id", None)
    return resp.status_code, data
