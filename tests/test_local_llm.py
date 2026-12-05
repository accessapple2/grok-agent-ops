from typing import Any

import pytest

from agent_ops.local_llm import FailClosedError, LocalModelClient, TransportError


class ScriptedTransport:
    def __init__(self, replies: dict[str, dict[str, Any] | Exception]) -> None:
        self.replies = replies
        self.calls: list[str] = []

    def post(
        self, url: str, payload: dict[str, Any], timeout: float
    ) -> dict[str, Any]:
        self.calls.append(url)
        assert timeout > 0
        assert "model" in payload and "prompt" in payload
        reply = self.replies[url]
        if isinstance(reply, Exception):
            raise reply
        return reply


PRIMARY = "http://gpu-box.local/v1/primary"
FALLBACK = "http://gpu-box.local/v1/fallback"


def test_primary_success_does_not_use_fallback() -> None:
    transport = ScriptedTransport(
        {PRIMARY: {"text": "hold and wait for the owner"}}
    )
    client = LocalModelClient(
        transport,
        primary_url=PRIMARY,
        fallback_url=FALLBACK,
        timeout=1.5,
    )
    reply = client.complete("summarize the open items")
    assert reply.text == "hold and wait for the owner"
    assert reply.used_fallback is False
    assert reply.model == "qwen"
    assert transport.calls == [PRIMARY]


def test_fallback_used_after_primary_timeout() -> None:
    transport = ScriptedTransport(
        {
            PRIMARY: TimeoutError("timed out"),
            FALLBACK: {"text": "fallback draft only"},
        }
    )
    client = LocalModelClient(
        transport,
        primary_url=PRIMARY,
        fallback_url=FALLBACK,
        fallback_model="qwen-fallback",
        timeout=0.5,
    )
    reply = client.complete("draft a status note")
    assert reply.used_fallback is True
    assert reply.model == "qwen-fallback"
    assert reply.text == "fallback draft only"
    assert transport.calls == [PRIMARY, FALLBACK]


def test_both_failures_fail_closed() -> None:
    transport = ScriptedTransport(
        {
            PRIMARY: TimeoutError("timed out"),
            FALLBACK: TransportError("box unreachable"),
        }
    )
    client = LocalModelClient(
        transport,
        primary_url=PRIMARY,
        fallback_url=FALLBACK,
        timeout=0.5,
    )
    with pytest.raises(FailClosedError, match="refusing to continue"):
        client.complete("anything")
    assert transport.calls == [PRIMARY, FALLBACK]
