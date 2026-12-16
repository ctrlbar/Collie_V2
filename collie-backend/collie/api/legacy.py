"""The original endpoints, kept exactly as they were for installed copies of the app.

New app versions use /v1 (collie/api/v1.py). These paths stay until no
supported app version calls them. Their request and response shapes are
pinned by tests/test_legacy_contract.py: change them only on purpose.
"""

from __future__ import annotations

from flask import Blueprint, Flask, jsonify, request
from flask_limiter import Limiter

from collie import errors, logs
from collie.api import common
from collie.domain.profile import StudentProfile
from collie.services.colleges import CollegeFacts, stats_for


def register(app: Flask, limiter: Limiter, services) -> None:
    bp = Blueprint("legacy", __name__)
    report_limit = limiter.shared_limit(common.REPORT_LIMIT, scope="report")
    advice_limit = limiter.shared_limit(common.ADVICE_LIMIT, scope="advice")
    stats_limit = limiter.shared_limit(common.STATS_LIMIT, scope="stats")
    list_limit = limiter.shared_limit(common.LIST_LIMIT, scope="colleges")

    @bp.post("/api/gpt-summary")
    @report_limit
    def gpt_summary():
        data = request.get_json(silent=True)
        if not isinstance(data, dict) or not data:
            raise errors.bad_request("No data received.")

        college = common.clip(data.get("college"), common.MAX_NAME_CHARS) or None
        user_stats = common.clip_stats(data.get("user_stats")) or None
        if not college or not user_stats:
            raise errors.bad_request("Missing college or user_stats.")

        profile = StudentProfile(
            stats=user_stats,
            extracurriculars=common.clip(data.get("extracurriculars", "")),
            honors=common.clip(data.get("honors", "")),
            clubs=common.clip(data.get("clubs", "")),
            major=common.clip(data.get("major", "N/A"), common.MAX_NAME_CHARS),
        )
        found = common.find_college(services.colleges, data.get("college_id"), data.get("college"))
        logs.add_fields(college_id=found.id if found else None)
        facts = CollegeFacts.of(found) if found and found.has_data else CollegeFacts.unknown(college.rsplit(" (", 1)[0])

        report = services.reports.create(profile, facts)
        return jsonify({
            "college": college,
            "categoryRatings": [
                {"title": c.title, "score": c.score, "explanation": c.explanation} for c in report.categories
            ],
            "overallScore": report.overall_score,
            "overallExplanation": report.overall_explanation,
        })

    @bp.post("/ask_advice")
    @advice_limit
    def ask_advice():
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            data = {}
        found = common.find_college(services.colleges, data.get("college_id"), data.get("college"))
        logs.add_fields(college_id=found.id if found else None)
        label = found.display_name if found else common.clip(data.get("college", ""), common.MAX_NAME_CHARS)
        profile = StudentProfile(
            stats=common.clip_stats(data.get("user_stats", {})),
            extracurriculars=common.clip(data.get("extracurriculars", "")),
            honors=common.clip(data.get("honors", "")),
            clubs=common.clip(data.get("clubs", "")),
            major=common.clip(data.get("major", ""), common.MAX_NAME_CHARS),
        )
        question = common.clip(data.get("question", ""))
        if not question:
            raise errors.bad_request("No question provided.")
        return jsonify({"advice": services.advice.answer(profile, label, question)})

    @bp.get("/all-colleges")
    @list_limit
    def get_all_colleges():
        return jsonify(services.colleges.keys())

    @bp.post("/analyze/stats")
    @stats_limit
    def analyze_stats():
        data = request.get_json(silent=True)
        if not isinstance(data, dict) or not data:
            raise errors.bad_request("No data received.")
        college_name = common.clip(data.get("college"), common.MAX_NAME_CHARS) or None
        user_stats = common.clip_stats(data.get("user_stats")) or None
        if not college_name or not user_stats:
            raise errors.bad_request("Missing college name or user stats.")

        found = common.find_college(services.colleges, data.get("college_id"), data.get("college"))
        logs.add_fields(college_id=found.id if found else None)
        if not found or not found.has_data:
            raise errors.not_found("We don't have data for that college yet.")

        stats = stats_for(found)
        expected = stats.expected
        return jsonify({
            "college": college_name,
            "college_id": stats.facts.college_id,
            "admission_rate": stats.facts.admission_rate,
            "average_sat": stats.facts.average_sat,
            "average_act": stats.facts.average_act,
            "estimated_gpa_based_on_selectivity": expected.gpa if expected else "unknown",
            "expected_class_rank_percentile": expected.class_rank_percentile if expected else "unknown",
            "expected_num_aps": expected.num_aps if expected else "unknown",
            "used_fallback_sat": stats.facts.average_sat is None,
            "user_stats": user_stats,
            "message": "See your results below!",
        })

    app.register_blueprint(bp)
