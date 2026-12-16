"""The original endpoints answer exactly as they did before the server was split into layers.

Installed copies of the app call these paths. The expected responses, and
the exact messages sent to the AI, were recorded from the old app.py into
fixtures/legacy_contract.json. If this test fails, an old app version would
see something different.
"""

import json
from pathlib import Path

import pytest
from legacy_cases import CASES, fake_create, run

RECORDED = json.loads((Path(__file__).parent / "fixtures" / "legacy_contract.json").read_text())


@pytest.fixture
def client(make_app, fake_ai):
    fake_ai.reply = lambda **kw: json.loads(fake_create(**kw).choices[0].message.content)
    return make_app().test_client()


@pytest.mark.parametrize("case", sorted(CASES))
def test_response_is_unchanged(client, case):
    status, body = run(client, case)
    assert status == RECORDED[case]["status"]
    assert body == RECORDED[case]["body"]


@pytest.mark.parametrize("case", sorted(c for c in CASES if RECORDED[c]["messages"]))
def test_ai_instructions_are_unchanged(client, fake_ai, case):
    run(client, case)
    assert fake_ai.calls[-1]["messages"] == RECORDED[case]["messages"]
