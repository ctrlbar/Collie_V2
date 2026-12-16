"""Entry point for gunicorn (`gunicorn app:app`) and `python app.py`.

The code lives in the collie package:

    collie/api/        HTTP: endpoints, input checks, error format, rate limits
    collie/services/   what Collie does: reports, advice, college facts
    collie/domain/     rules with no outside dependencies: scoring, the student profile
    collie/prompts.py  the instructions sent to the AI
    collie/ai.py, colleges.py, logs.py, errors.py   the AI client, college data, logging, errors
"""

import os

from collie.api import create_app

app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
