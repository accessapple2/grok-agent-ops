"""Fail-closed local model client.

The primary model is a local Qwen instance on a home GPU box. If that
call times out or errors, one fallback model is tried. If both fail,
the client raises ``FailClosedError`` and the caller must stop — it
must not invent an answer or continue a privileged path.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol


class FailClosedError(RuntimeError):
    """Both the primary and fallback models were unavailable."""


class TransportError(RuntimeError):
    """The HTTP transport failed or timed out."""


class Transport(Protocol):
    """Minimal POST interface so tests can mock the HTTP layer."""

    def post(
        self, url: str, payload: dict[str, Any], timeout: float
    ) -> dict[str, Any]:
        ...


@dataclass(frozen=True)
class ModelReply:
    model: str
    text: str
    used_fallback: bool


class LocalModelClient:
    """Call a local model, then a fallback, then fail closed.

    Parameters
    ----------
    transport:
        Injected HTTP layer (real or mock).
    primary_url / fallback_url:
        Full URL for each model endpoint.
    primary_model / fallback_model:
        Model names sent in the request body.
    timeout:
        Per-attempt timeout in seconds.
    """

    def __init__(
        self,
        transport: Transport,
        primary_url: str,
        fallback_url: str,
        primary_model: str = "qwen",
        fallback_model: str = "qwen-fallback",
        timeout: float = 8.0,
    ) -> None:
        if timeout <= 0:
            raise ValueError("timeout must be positive")
        self._transport = transport
        self._primary_url = primary_url
        self._fallback_url = fallback_url
        self._primary_model = primary_model
        self._fallback_model = fallback_model
        self._timeout = timeout

    def _call(self, url: str, model: str, prompt: str) -> str:
        payload = {"model": model, "prompt": prompt}
        try:
            response = self._transport.post(
                url, payload, timeout=self._timeout
            )
        except Exception as exc:
            raise TransportError(str(exc)) from exc
        text = response.get("text")
        if not isinstance(text, str) or not text.strip():
            raise TransportError("model returned an empty reply")
        return text

    def complete(self, prompt: str) -> ModelReply:
        """Return a model reply or raise ``FailClosedError``."""
        if not prompt or not prompt.strip():
            raise ValueError("prompt is required")
        primary_error: Exception | None = None
        try:
            text = self._call(self._primary_url, self._primary_model, prompt)
            return ModelReply(
                model=self._primary_model, text=text, used_fallback=False
            )
        except TransportError as exc:
            primary_error = exc
        try:
            text = self._call(self._fallback_url, self._fallback_model, prompt)
            return ModelReply(
                model=self._fallback_model, text=text, used_fallback=True
            )
        except TransportError as fallback_error:
            raise FailClosedError(
                "primary and fallback models failed; refusing to continue"
            ) from fallback_error
