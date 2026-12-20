"""The web layer: turns HTTP requests into service calls and results into JSON.

    create_app()                 builds the Flask app (app.py calls it)
    common.py                    rate limits, app key, error format, input trimming
    legacy.py                    the original endpoints, unchanged for installed apps
    v1.py                        the versioned /v1 endpoints new app versions use

Dependencies (the college data and the AI client) are passed in, so tests
build an app with a small college list and a fake AI.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from flask import Flask
from flask_limiter import Limiter
from werkzeug.middleware.proxy_fix import ProxyFix

from collie import ai, logs
from collie.api import common, legacy, v1
from collie.colleges import CollegeStore
from collie.services.advice import AdviceService
from collie.services.reports import ReportService

DEFAULT_COLLEGES_PATH = Path(__file__).resolve().parents[2] / "data" / "colleges.json"
PUBLIC_ENDPOINTS = {"legacy.get_all_colleges", "v1.list_colleges", "v1.health"}


@dataclass
class Services:
    colleges: CollegeStore
    reports: ReportService
    advice: AdviceService


def create_app(colleges: CollegeStore | None = None, ai_client=None, *, rate_limits: bool = True,
               api_key: str | None = None) -> Flask:
    """Build the app. With no arguments, reads settings from the environment."""
    app = Flask(__name__)
    # First, so every request (even a rejected one) gets an ID and a log line.
    logs.setup(app)
    # Render (and most hosts) sit behind one proxy; trust its X-Forwarded-For.
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1)
    # Reject oversized request bodies before they reach the AI calls.
    app.config["MAX_CONTENT_LENGTH"] = 16 * 1024

    if colleges is None:
        colleges = CollegeStore.from_file(os.getenv("COLLIE_COLLEGES_PATH", str(DEFAULT_COLLEGES_PATH)))
    if ai_client is None:
        ai_client = ai.make_client()
    services = Services(colleges=colleges, reports=ReportService(ai_client), advice=AdviceService(ai_client))
    app.extensions["collie"] = services

    limiter = Limiter(
        common.client_ip,
        app=app,
        storage_uri=os.getenv("RATELIMIT_STORAGE_URI", "memory://"),
        enabled=rate_limits,
    )
    app.extensions["collie_limiter"] = limiter  # Flask-Limiter keeps only a weak reference
    common.install_app_key(app, api_key if api_key is not None else os.getenv("COLLIE_API_KEY"), PUBLIC_ENDPOINTS)
    common.install_error_handlers(app)
    legacy.register(app, limiter, services)
    v1.register(app, limiter, services)
    return app
