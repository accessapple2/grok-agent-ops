"""Scripts-first change watcher.

Hash a fetched snapshot and wake a downstream job only when the digest
changes. The first successful fetch writes a baseline and does not wake
anyone — that is what keeps idle polling cheap.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

Fetcher = Callable[[], str | bytes]
ChangeHandler = Callable[[bytes, str], None]


def _as_bytes(snapshot: str | bytes) -> bytes:
    if isinstance(snapshot, bytes):
        return snapshot
    return snapshot.encode("utf-8")


def digest_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


@dataclass(frozen=True)
class WatchResult:
    """Outcome of one poll."""

    changed: bool
    digest: str
    woke: bool


class ChangeWatcher:
    """Compare a fetched snapshot to the last stored digest.

    Parameters
    ----------
    fetcher:
        Returns the current snapshot as text or bytes.
    state_path:
        JSON file that stores the last digest. Created on the first poll.
    on_change:
        Optional callback invoked only when the digest differs from the
        stored baseline. Receives the raw snapshot bytes and the new digest.
    """

    def __init__(
        self,
        fetcher: Fetcher,
        state_path: str | Path,
        on_change: ChangeHandler | None = None,
    ) -> None:
        self._fetcher = fetcher
        self._state_path = Path(state_path)
        self._on_change = on_change

    def _read_last_digest(self) -> str | None:
        if not self._state_path.exists():
            return None
        payload = json.loads(self._state_path.read_text(encoding="utf-8"))
        digest = payload.get("digest")
        if not digest or not isinstance(digest, str):
            return None
        return digest

    def _write_digest(self, digest: str) -> None:
        self._state_path.parent.mkdir(parents=True, exist_ok=True)
        body = json.dumps({"digest": digest}, indent=2)
        self._state_path.write_text(body + "\n", encoding="utf-8")

    def poll(self) -> WatchResult:
        """Fetch once, hash, and wake the handler only on a real change."""
        snapshot = _as_bytes(self._fetcher())
        digest = digest_bytes(snapshot)
        last = self._read_last_digest()
        if last is None:
            self._write_digest(digest)
            return WatchResult(changed=False, digest=digest, woke=False)
        if digest == last:
            return WatchResult(changed=False, digest=digest, woke=False)
        self._write_digest(digest)
        if self._on_change is not None:
            self._on_change(snapshot, digest)
        return WatchResult(changed=True, digest=digest, woke=True)
