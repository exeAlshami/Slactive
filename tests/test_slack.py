"""Tests for the Slack Web API adapter."""

from __future__ import annotations

import json
from io import BytesIO
from unittest.mock import MagicMock, patch

import pytest

from slactive.core.ports import StatusUpdateError
from slactive.infrastructure.slack import SlackClient


def _mock_response(payload: dict) -> MagicMock:
    cm = MagicMock()
    cm.__enter__.return_value = BytesIO(json.dumps(payload).encode("utf-8"))
    cm.__exit__.return_value = False
    return cm


def test_rejects_empty_and_bot_tokens() -> None:
    with pytest.raises(StatusUpdateError) as exc_empty:
        SlackClient("").set_status(":fire:")
    assert exc_empty.value.error_code == "not_authed"

    with pytest.raises(StatusUpdateError) as exc_bot:
        SlackClient("xoxb-bot-token").set_status(":fire:")
    assert exc_bot.value.error_code == "not_allowed_token_type"


def test_set_status_payload_and_truncation() -> None:
    client = SlackClient("xoxp-user-token")
    captured = []

    def fake_urlopen(req, timeout=10.0):
        captured.append(
            (req.full_url, dict(req.header_items()), json.loads(req.data.decode("utf-8")))
        )
        return _mock_response({"ok": True, "profile": {}})

    with patch("urllib.request.urlopen", side_effect=fake_urlopen):
        resp = client.set_status(
            emoji=":fire:",
            text="x" * 120,
            expiration_minutes=60,
            now_timestamp=1_700_000_000,
        )

    assert resp["ok"] is True
    url, headers, body = captured[0]
    assert url == "https://slack.com/api/users.profile.set"
    assert headers["Authorization"] == "Bearer xoxp-user-token"
    assert body["profile"]["status_emoji"] == ":fire:"
    assert len(body["profile"]["status_text"]) == 100
    assert body["profile"]["status_text"].endswith("…")
    assert body["profile"]["status_expiration"] == 1_700_003_600


def test_slack_api_error_includes_hint() -> None:
    client = SlackClient("xoxp-user-token")
    with patch(
        "urllib.request.urlopen",
        return_value=_mock_response({"ok": False, "error": "missing_scope"}),
    ):
        with pytest.raises(StatusUpdateError) as exc:
            client.set_status(":fire:", "Working")

    assert exc.value.error_code == "missing_scope"
    assert "users.profile:write" in str(exc.value)
