"""Version 1 of the Collie API: the contract new app versions use.

    GET  /v1/health                 is the server up (no rate limit, no app key)
    GET  /v1/colleges               every college the app can pick
    GET  /v1/colleges/<id>          one college's numbers and typical admitted profile
    POST /v1/reports                an admission report for one student and college
    POST /v1/advice                 an answer to a student's question

Rules for changing it: add fields freely; never remove or rename a field or
change its meaning. A breaking change gets a new prefix (/v2) while /v1 keeps
working for apps already installed. Errors use the shared format in
collie/errors.py. Full field list: docs/api-v1.md.
"""

from __future__ import annotations

from flask import Blueprint, Flask, jsonify, request
from flask_limiter import Limiter

from collie import errors, logs
from collie.api import common
from collie.colleges import College
from collie.domain.profile import StudentProfile
from collie.services.colleges import CollegeFacts, stats_for
from collie.services.reports import Report

# ---------------------------------------------------------------------------
# Reading request bodies. Wrong types are rejected with a message naming the
# field; text that is too long is cut to its limit (documented in api-v1.md).
# ---------------------------------------------------------------------------


def _body() -> dict:
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise errors.bad_request("Send a JSON object.")
    return data


def _text(data: dict, field: str, limit: int = common.MAX_FIELD_CHARS, required: bool = False) -> str:
    value = data.get(field)
    if value is None:
        value = ""
    if not isinstance(value, str):
        raise errors.bad_request(f"'{field}' must be text.")
    value = value.strip()[:limit]
    if required and not value:
        raise errors.bad_request(f"'{field}' is required.")
    return value


def _stats(data: dict, required: bool) -> dict[str, str]:
    stats = data.get("stats")
    if stats is None:
        stats = {}
    if not isinstance(stats, dict):
        raise errors.bad_request("'stats' must be an object, like {\"SAT Score\": \"1500\"}.")
    if len(stats) > common.MAX_STATS:
        raise errors.bad_request(f"'stats' can have at most {common.MAX_STATS} entries.")
    clean = {}
    for name, value in stats.items():
        if isinstance(value, bool) or not isinstance(value, (str, int, float)):
            raise errors.bad_request(f"'stats.{name}' must be text or a number.")
        clean[name[:common.MAX_STAT_CHARS]] = str(value).strip()[:common.MAX_STAT_CHARS]
    if required and not clean:
        raise errors.bad_request("'stats' needs at least one entry.")
    return clean


def _profile(data: dict, stats_required: bool) -> StudentProfile:
    return StudentProfile(
        stats=_stats(data, required=stats_required),
        extracurriculars=_text(data, "extracurriculars"),
        honors=_text(data, "honors"),
        clubs=_text(data, "clubs"),
        major=_text(data, "major", limit=common.MAX_NAME_CHARS),
    )


def _college(services, data: dict) -> tuple[College | None, str]:
    """(the college if we know it, the name to use for it).

    `college_id` (Scorecard ID) is preferred. An unknown ID is an error; an
    unknown `college_key` is allowed, and the answer is written without
    school-specific numbers.
    """
    college_id = data.get("college_id")
    key = _text(data, "college_key", limit=common.MAX_NAME_CHARS)
    if college_id is not None:
        if isinstance(college_id, bool) or not isinstance(college_id, int):
            raise errors.bad_request("'college_id' must be a whole number.")
        found = services.colleges.find(college_id=college_id)
        if not found:
            raise errors.not_found("We don't know a college with that ID.")
    elif key:
        found = services.colleges.find(key=key)
    else:
        raise errors.bad_request("Send 'college_id' or 'college_key'.")
    logs.add_fields(college_id=found.id if found else None)
    return found, (found.display_name if found else key.rsplit(" (", 1)[0])


# ---------------------------------------------------------------------------
# Response shapes
# ---------------------------------------------------------------------------


def _college_json(c: College) -> dict:
    return {"id": c.id, "key": c.key, "name": c.display_name, "city": c.city, "state": c.state,
            "has_data": c.has_data}


def _report_json(report: Report, found: College | None, label: str) -> dict:
    return {
        "college": {"id": found.id if found else None, "key": found.key if found else None, "name": label,
                    "has_data": bool(found and found.has_data)},
        "overall": {
            "score": report.overall_score,
            "explanation": report.overall_explanation,
            # True when the school's admission rate lowered the AI's score.
            "capped_by_selectivity": report.capped,
        },
        "categories": [{"title": c.title, "score": c.score, "explanation": c.explanation}
                       for c in report.categories],
    }


def register(app: Flask, limiter: Limiter, services) -> None:
    bp = Blueprint("v1", __name__, url_prefix="/v1")
    report_limit = limiter.shared_limit(common.REPORT_LIMIT, scope="report")
    advice_limit = limiter.shared_limit(common.ADVICE_LIMIT, scope="advice")
    stats_limit = limiter.shared_limit(common.STATS_LIMIT, scope="stats")
    list_limit = limiter.shared_limit(common.LIST_LIMIT, scope="colleges")

    @bp.get("/health")
    @limiter.exempt
    def health():
        return jsonify({"status": "ok", "colleges": len(services.colleges)})

    @bp.get("/colleges")
    @list_limit
    def list_colleges():
        return jsonify({"colleges": [_college_json(c) for c in services.colleges.all()]})

    @bp.get("/colleges/<int:college_id>")
    @stats_limit
    def college_stats(college_id: int):
        found = services.colleges.find(college_id=college_id)
        logs.add_fields(college_id=college_id)
        if not found:
            raise errors.not_found("We don't know a college with that ID.")
        stats = stats_for(found)
        e = stats.expected
        return jsonify({
            "college": _college_json(found),
            "admission_rate": stats.facts.admission_rate,
            "average_sat": stats.facts.average_sat,
            "average_act": stats.facts.average_act,
            # Typical admitted student, estimated from selectivity; null if the admission rate is unknown.
            "expected_profile": (
                {"gpa": e.gpa, "class_rank_percentile": e.class_rank_percentile, "num_aps": e.num_aps}
                if e else None
            ),
        })

    @bp.post("/reports")
    @report_limit
    def create_report():
        data = _body()
        found, label = _college(services, data)
        profile = _profile(data, stats_required=True)
        facts = CollegeFacts.of(found) if found and found.has_data else CollegeFacts.unknown(label)
        report = services.reports.create(profile, facts)
        return jsonify(_report_json(report, found, label))

    @bp.post("/advice")
    @advice_limit
    def advice():
        data = _body()
        question = _text(data, "question", required=True)
        found, label = _college(services, data)
        profile = _profile(data, stats_required=False)
        return jsonify({"advice": services.advice.answer(profile, label, question)})

    app.register_blueprint(bp)
