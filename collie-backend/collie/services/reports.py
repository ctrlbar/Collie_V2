"""Writing an admission report: build the prompt, ask the AI, check and cap the answer."""

from __future__ import annotations

import logging
from dataclasses import dataclass

from collie import ai, errors, prompts
from collie.domain import scoring
from collie.domain.profile import StudentProfile
from collie.services.colleges import CollegeFacts

log = logging.getLogger("collie.reports")


@dataclass(frozen=True)
class CategoryRating:
    title: str
    score: float
    explanation: str


@dataclass(frozen=True)
class Report:
    college: CollegeFacts
    categories: list[CategoryRating]
    overall_score: float            # after the selectivity cap
    model_score: float              # what the AI said, before the cap
    overall_explanation: str

    @property
    def capped(self) -> bool:
        return self.overall_score != self.model_score


class ReportService:
    def __init__(self, ai_client):
        self._ai = ai_client

    def create(self, profile: StudentProfile, college: CollegeFacts) -> Report:
        unweighted = scoring.parse_gpa(profile.stats.get("Unweighted GPA"))
        weighted = scoring.parse_gpa(profile.stats.get("Weighted GPA"))

        # There is no public source of colleges' average GPA, so estimate one from
        # the school's selectivity and tell the model it is an estimate.
        estimated_gpa = scoring.estimate_average_gpa(college.admission_rate)
        gpa_choice = scoring.choose_gpa_for_comparison(estimated_gpa, unweighted, weighted)
        stats_to_send = {k: v for k, v in profile.stats.items() if k != gpa_choice.drop_key}

        messages = prompts.summary_messages(profile, college, stats_to_send, gpa_choice.label, estimated_gpa)
        reply = ai.ask_for_json(self._ai, messages, temperature=0, max_tokens=700, purpose="summary")
        categories, model_score, explanation = _check_summary(reply)

        return Report(
            college=college,
            categories=categories,
            overall_score=scoring.cap_overall_score(model_score, college.admission_rate),
            model_score=model_score,
            overall_explanation=explanation,
        )


def _is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _check_summary(reply: dict) -> tuple[list[CategoryRating], float, str]:
    """The parts of a summary reply, or AI_BAD_RESPONSE_ERROR if it isn't shaped right."""
    ratings = reply.get("categoryRatings")
    score = reply.get("overallScore")
    explanation = reply.get("overallExplanation")
    ok = (
        _is_number(score)
        and isinstance(explanation, str)
        and isinstance(ratings, list)
        and all(
            isinstance(item, dict)
            and all(k in item for k in ("title", "score", "explanation"))
            and _is_number(item["score"])
            for item in ratings
        )
    )
    if not ok:
        log.warning("ai summary had the wrong shape")
        raise errors.AI_BAD_RESPONSE_ERROR
    categories = [CategoryRating(str(r["title"]), r["score"], str(r["explanation"])) for r in ratings]
    return categories, score, explanation
