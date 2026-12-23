"""T-5818 (aef-project T-011/G-001) — a review seat reads "rate limit" only when its output
reports one. A bare "429" inside a UUID, and the rate-limit telemetry every healthy stream
carries, are not a rate limit."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

_HERE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_HERE))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib.reviewer import judge_cli  # noqa: E402
from _review_runtime import hermetic_review_env  # noqa: E402,F401  (autouse)
import t3852_unavailable_seat_test as ut  # noqa: E402
from t3852_unavailable_seat_test import wdirs  # noqa: E402,F401


def _reason(wdirs, stream, exit_code=1):
    ut._dead_seat(wdirs, "judge-rl", exit_code=exit_code, stream=stream)
    return judge_cli._unavailable_reason("judge-rl")


@pytest.mark.parametrize("event", [
    {"type": "system", "session_id": "0b9c1d2e-77aa-4292-8f10-5cfb94a4c322"},
    {"type": "system", "uuid": "d20fbe32-1111-4297-9abc-fcb1acd3dd42"},
    {"type": "error", "message": "error 429a1b2c-0000-4000-8000-000000000000"},
    {"type": "usage", "input_tokens": 429, "code": 4290},
    {"type": "text", "text": "judge_cli.py:429: error handling is missing"},
    {"type": "rate_limit_event", "rate_limit_info": {"status": "allowed", "resetsAt": 1798261200}},
    {"type": "rate_limit_event", "rate_limit_info": {"status": "allowed_warning"}},
    {"type": "token_count", "rate_limits": {"primary": {"used_percent": 3}}},
])
def test_not_a_rate_limit(wdirs, event):
    assert _reason(wdirs, [event]) == "exit 1"


@pytest.mark.parametrize("event", [
    {"type": "error", "status": 429},
    {"type": "error", "status": "429"},
    {"type": "error", "status_code": 429},
    {"type": "error", "code": 429},
    {"type": "error", "code": "429"},
    {"type": "error", "data": {"statusCode": 429}},
    {"type": "error", "responseBody": json.dumps({"error": {"code": "429"}})},
    {"type": "error", "message": "HTTP 429 Too Many Requests"},
    {"type": "error", "message": "HTTP/1.1 429"},
    {"type": "error", "message": "Request failed with status code 429"},
    {"type": "error", "message": "API Error: 429"},
    {"type": "error", "message": "429 Client Error"},
    {"type": "error", "message": "Too many requests"},
    {"type": "error", "message": "Rate limit reached"},
    {"type": "error", "error": {"type": "rate_limit_error"}},
    {"type": "error", "error": {"type": "rate_limit_exceeded"}},
    {"type": "rate_limit_event", "rate_limit_info": {"status": "rejected"}},
])
def test_a_reported_rate_limit(wdirs, event):
    assert _reason(wdirs, [event]) == "rate limit (exit 1)"


def test_usage_limit_still_wins_over_rate_limit(wdirs):
    ev = [{"type": "error", "status": 429, "message": "You've hit your usage limit."}]
    assert _reason(wdirs, ev) == "usage limit (exit 1)"


def test_provider_refusal_still_wins_over_rate_limit(wdirs):
    ev = [{"type": "error", "status": 429, "message": "Insufficient balance"}]
    assert _reason(wdirs, ev).startswith("provider refused: balance or quota")
