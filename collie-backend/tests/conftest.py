import json
import os
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

BACKEND_DIR = Path(__file__).resolve().parent.parent
FIXTURE_COLLEGES = BACKEND_DIR / "tests" / "fixtures" / "colleges.json"

# Tests build their own app with create_app(), a small college list and a
# fake AI. These settings only matter for code that reads the environment
# (like `import app`). No test talks to a real outside service.
os.chdir(BACKEND_DIR)
sys.path.insert(0, str(BACKEND_DIR))
os.environ.setdefault("OPENAI_API_KEY", "test-key-not-real")
os.environ.pop("COLLIE_API_KEY", None)
os.environ["COLLIE_COLLEGES_PATH"] = str(FIXTURE_COLLEGES)

from collie.api import create_app  # noqa: E402
from collie.colleges import CollegeStore  # noqa: E402


class FakeAI:
    """Stands in for the OpenAI client: records prompts and returns `reply`.

    `reply` may be a dict (sent as JSON), a string (sent as is), an exception
    (raised), or a function of the request's keyword arguments.
    """

    def __init__(self, reply=None):
        self.reply = reply if reply is not None else {}
        self.calls = []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    @property
    def prompts(self):
        return [call["messages"][-1]["content"] for call in self.calls]

    def _create(self, **kwargs):
        self.calls.append(kwargs)
        reply = self.reply(**kwargs) if callable(self.reply) else self.reply
        if isinstance(reply, BaseException):
            raise reply
        if not isinstance(reply, str):
            reply = json.dumps(reply)
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=reply))],
            usage=SimpleNamespace(prompt_tokens=100, completion_tokens=50),
        )


@pytest.fixture
def fake_ai():
    return FakeAI()


@pytest.fixture
def colleges():
    return CollegeStore.from_file(FIXTURE_COLLEGES)


@pytest.fixture
def make_app(colleges, fake_ai):
    """Build an app; pass colleges=, ai_client=, rate_limits= or api_key= to change a part."""

    def build(**overrides):
        settings = {"colleges": colleges, "ai_client": fake_ai, "rate_limits": False, "api_key": "", **overrides}
        app = create_app(**settings)
        app.config["TESTING"] = True
        return app

    return build


@pytest.fixture
def http(make_app):
    return make_app().test_client()
