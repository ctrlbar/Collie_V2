"""Answering a student's question in the chat."""

from __future__ import annotations

from collie import ai, errors, prompts
from collie.domain.profile import StudentProfile


class AdviceService:
    def __init__(self, ai_client):
        self._ai = ai_client

    def answer(self, profile: StudentProfile, college_label: str, question: str) -> str:
        messages = prompts.advice_messages(profile, college_label, question)
        reply = ai.ask_for_json(self._ai, messages, temperature=0.7, max_tokens=500, purpose="advice")
        advice = reply.get("advice")
        if not isinstance(advice, str) or not advice.strip():
            raise errors.AI_BAD_RESPONSE_ERROR
        return advice
