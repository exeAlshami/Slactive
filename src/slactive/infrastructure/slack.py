"""Slack Web API adapter for updating user status."""

from __future__ import annotations

import json
import logging
import time
import urllib.error
import urllib.request
from typing import Any

from slactive.core.ports import StatusUpdateError

logger = logging.getLogger(__name__)

SLACK_API_BASE = "https://slack.com/api"
SLACK_STATUS_TEXT_MAX_LEN = 100


def _format_slack_hint(error_code: str) -> str:
    hints = {
        "invalid_auth": "Check that SLACK_USER_TOKEN is valid and not revoked.",
        "not_authed": "No Slack token provided. Set SLACK_USER_TOKEN or slack.token.",
        "not_allowed_token_type": (
            "Bot tokens (xoxb-) cannot update user status. "
            "Use a User OAuth Token (xoxp-) with the 'users.profile:write' scope."
        ),
        "missing_scope": (
            "Add the 'users.profile:write' User Token Scope in your Slack App "
            "OAuth & Permissions page and reinstall the app to your workspace."
        ),
        "profile_status_set_failed_not_valid_emoji": (
            "Slack rejected the emoji shortcode. Ensure it is a valid Slack emoji "
            "(e.g. ':fire:', ':computer:') installed in your workspace."
        ),
    }
    return hints.get(error_code, "")


class SlackClient:
    """Adapter implementing StatusUpdater for Slack `users.profile.set` and `auth.test`."""

    def __init__(
        self,
        token: str,
        timeout: float = 10.0,
        max_retries: int = 3,
        api_base: str = SLACK_API_BASE,
    ) -> None:
        self._token = token.strip()
        self._timeout = timeout
        self._max_retries = max_retries
        self._api_base = api_base.rstrip("/")

    @property
    def token(self) -> str:
        return self._token

    def update_token(self, token: str) -> None:
        self._token = token.strip()

    def _validate_token(self) -> None:
        if not self._token:
            raise StatusUpdateError(
                "Slack token is empty. Set SLACK_USER_TOKEN in your environment/.env "
                "or slack.token in config.yaml.",
                error_code="not_authed",
            )
        if self._token.startswith("xoxb-"):
            raise StatusUpdateError(
                "Bot token (xoxb-) detected. Updating your Slack status requires a "
                "User OAuth Token (xoxp-) with the 'users.profile:write' scope.",
                error_code="not_allowed_token_type",
            )

    def _request(self, method: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        self._validate_token()
        url = f"{self._api_base}/{method}"
        body = json.dumps(payload or {}).encode("utf-8")
        headers = {
            "Authorization": f"Bearer {self._token}",
            "Content-Type": "application/json; charset=utf-8",
            "User-Agent": "slactive/0.1.0",
        }

        last_exc: Exception | None = None
        for attempt in range(1, self._max_retries + 1):
            req = urllib.request.Request(url, data=body, headers=headers, method="POST")
            try:
                with urllib.request.urlopen(req, timeout=self._timeout) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
            except urllib.error.HTTPError as exc:
                if exc.code == 429 and attempt < self._max_retries:
                    retry_after = exc.headers.get("Retry-After", "2")
                    delay = min(30.0, max(1.0, float(retry_after)))
                    logger.warning(
                        "Slack rate limited (429) on %s; retrying in %.1fs...", method, delay
                    )
                    time.sleep(delay)
                    last_exc = exc
                    continue
                if 500 <= exc.code < 600 and attempt < self._max_retries:
                    delay = float(2 ** (attempt - 1))
                    logger.warning(
                        "Slack server error (%d) on %s; retrying in %.1fs...",
                        exc.code,
                        method,
                        delay,
                    )
                    time.sleep(delay)
                    last_exc = exc
                    continue
                raise StatusUpdateError(
                    f"Slack HTTP error {exc.code} calling {method}: {exc.reason}"
                ) from exc
            except (urllib.error.URLError, TimeoutError, OSError) as exc:
                last_exc = exc
                if attempt < self._max_retries:
                    delay = float(2 ** (attempt - 1))
                    logger.warning(
                        "Network error calling Slack %s (%s); retrying in %.1fs...",
                        method,
                        exc,
                        delay,
                    )
                    time.sleep(delay)
                    continue
                raise StatusUpdateError(f"Network error calling Slack {method}: {exc}") from exc
            except json.JSONDecodeError as exc:
                raise StatusUpdateError(
                    f"Invalid JSON response from Slack {method}: {exc}"
                ) from exc

            if not data.get("ok"):
                err_code = str(data.get("error", "unknown_error"))
                hint = _format_slack_hint(err_code)
                msg = f"Slack API error in {method}: {err_code}"
                if hint:
                    msg = f"{msg} — {hint}"
                raise StatusUpdateError(msg, error_code=err_code)

            return data

        raise StatusUpdateError(
            f"Slack request {method} failed after {self._max_retries} attempts: {last_exc}"
        )

    def test_auth(self) -> dict[str, Any]:
        """Verify token validity via Slack auth.test."""
        return self._request("auth.test")

    def set_status(
        self,
        emoji: str,
        text: str = "",
        expiration_minutes: int = 0,
        now_timestamp: float | None = None,
    ) -> dict[str, Any]:
        """Update the authenticated user's Slack status emoji and optional text."""
        status_text = text.strip()
        if len(status_text) > SLACK_STATUS_TEXT_MAX_LEN:
            logger.warning(
                "Status text exceeded Slack's %d-char limit; truncating.",
                SLACK_STATUS_TEXT_MAX_LEN,
            )
            status_text = status_text[: SLACK_STATUS_TEXT_MAX_LEN - 1] + "…"

        if expiration_minutes > 0:
            base_ts = time.time() if now_timestamp is None else now_timestamp
            expiration_ts = int(base_ts) + int(expiration_minutes * 60)
        else:
            expiration_ts = 0

        payload = {
            "profile": {
                "status_text": status_text,
                "status_emoji": emoji,
                "status_expiration": expiration_ts,
            }
        }
        return self._request("users.profile.set", payload)
