"""Pieces every endpoint shares: rate limits, the app key, errors, input trimming."""

from __future__ import annotations

import hmac
import logging

from flask import Flask, jsonify, request
from flask_limiter.util import get_remote_address
from werkzeug.exceptions import HTTPException

from collie import errors, logs
from collie.colleges import College, CollegeStore

log = logging.getLogger("collie.api")

MAX_FIELD_CHARS = 1500
MAX_NAME_CHARS = 200
MAX_STAT_CHARS = 50
MAX_STATS = 20

# Rate limits per client IP. Each is shared by the original and the /v1 path
# for the same operation, so switching paths doesn't double a client's allowance.
REPORT_LIMIT = "5 per minute; 40 per day"
ADVICE_LIMIT = "10 per minute; 150 per day"
STATS_LIMIT = "20 per minute; 200 per day"
LIST_LIMIT = "60 per minute"


def client_ip() -> str:
    # Render sits behind Cloudflare, which sets True-Client-IP / CF-Connecting-IP
    # to the real client address (and overwrites any value the client sends).
    # X-Forwarded-For on Render is appended to, not reset, so it can't be trusted.
    for header in ("True-Client-IP", "CF-Connecting-IP"):
        value = request.headers.get(header, "").strip()
        if value:
            return value
    return get_remote_address()


def clip(value, limit: int = MAX_FIELD_CHARS) -> str:
    """Truncate user-supplied text so prompts (and token costs) stay bounded."""
    if value is None:
        return ""
    return str(value)[:limit]


def clip_stats(stats) -> dict[str, str]:
    if not isinstance(stats, dict):
        return {}
    return {clip(k, MAX_STAT_CHARS): clip(v, MAX_STAT_CHARS) for k, v in list(stats.items())[:MAX_STATS]}


def find_college(store: CollegeStore, college_id, key) -> College | None:
    """By Scorecard ID if one was sent, else by the college text."""
    if isinstance(college_id, int) and not isinstance(college_id, bool):
        return store.find(college_id=college_id)
    return store.find(key=clip(key, MAX_NAME_CHARS))


def install_app_key(app: Flask, api_key: str | None, public_endpoints: set[str]) -> None:
    """When COLLIE_API_KEY is set, AI endpoints need it in the X-API-Key header.

    Leave it unset until an app build that sends the header is live, or older
    installs will break.
    """

    @app.before_request
    def require_app_key():
        if not api_key or request.endpoint in public_endpoints:
            return None
        sent = request.headers.get("X-API-Key", "")
        if not hmac.compare_digest(sent.encode(), api_key.encode()):
            raise errors.ApiError(401, errors.UNAUTHORIZED, "This app version isn't allowed. Please update Collie.")
        return None


HTTP_ERRORS = {
    404: (errors.NOT_FOUND, "That page doesn't exist."),
    405: (errors.BAD_REQUEST, "That request method isn't supported here."),
    413: (errors.TOO_LARGE, "Request too large."),
    429: (errors.RATE_LIMITED, "Too many requests. Please try again in a little while."),
}


def error_response(status: int, code: str, message: str):
    body = {"error": message, "code": code, "request_id": logs.current_request_id()}
    return jsonify(body), status


def install_error_handlers(app: Flask) -> None:
    """Every failure returns {"error", "code", "request_id"} (see collie/errors.py)."""

    @app.errorhandler(errors.ApiError)
    def api_error(e: errors.ApiError):
        return error_response(e.status, e.code, e.message)

    @app.errorhandler(HTTPException)
    def http_error(e: HTTPException):
        code, message = HTTP_ERRORS.get(e.code, (errors.BAD_REQUEST, "The request couldn't be handled."))
        return error_response(e.code or 500, code, message)

    @app.errorhandler(Exception)
    def unexpected_error(e: Exception):
        log.exception("unhandled error")  # the full traceback stays in the server log
        return error_response(500, errors.INTERNAL, "Something went wrong on our side. Please try again.")
