"""One error format for every failed request.

Every error response looks like::

    {"error": "Plain message a student can read.",
     "code": "ai_timeout",
     "request_id": "3f9c0a1b2c4d"}

``error`` is safe to show in the app. ``code`` is stable, so the app can
react to it (for example, offer "Try again" for ``ai_timeout``).
``request_id`` matches the server log line for that request, so a reported
problem can be found without the student sharing their details.

Internal details (exception text, the AI's raw reply) never go in a response.
"""

from __future__ import annotations


class ApiError(Exception):
    """An error with a status, a stable code and a student-safe message."""

    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


# Codes the app can rely on. Add new ones; don't rename existing ones.
BAD_REQUEST = "bad_request"
UNAUTHORIZED = "unauthorized"
NOT_FOUND = "not_found"
TOO_LARGE = "too_large"
RATE_LIMITED = "rate_limited"
AI_TIMEOUT = "ai_timeout"
AI_BUSY = "ai_busy"
AI_UNAVAILABLE = "ai_unavailable"
AI_BAD_RESPONSE = "ai_bad_response"
INTERNAL = "internal"


def bad_request(message: str) -> ApiError:
    return ApiError(400, BAD_REQUEST, message)


def not_found(message: str) -> ApiError:
    return ApiError(404, NOT_FOUND, message)


AI_TIMEOUT_ERROR = ApiError(504, AI_TIMEOUT, "The AI took too long to answer. Please try again.")
AI_BUSY_ERROR = ApiError(503, AI_BUSY, "The AI service is busy right now. Please try again in a minute.")
AI_UNAVAILABLE_ERROR = ApiError(502, AI_UNAVAILABLE, "The AI service is unavailable right now. Please try again later.")
AI_BAD_RESPONSE_ERROR = ApiError(502, AI_BAD_RESPONSE, "The AI gave an answer we couldn't read. Please try again.")
