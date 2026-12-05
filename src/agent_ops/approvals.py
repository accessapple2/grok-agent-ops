"""Append-only approval log.

Every privileged action (orders, restarts, deletions) waits for the
owner's explicit OK. The log stores the owner's exact words, the
declared scope, and a timestamp. Corrections are a new row — the file
is never truncated or rewritten in place.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class AppendOnlyError(RuntimeError):
    """Raised when a caller tries to overwrite or rewrite the log."""


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


@dataclass(frozen=True)
class ApprovalRecord:
    """One logged approval, in the owner's exact words."""

    logged_at: str
    scope: str
    owner_words: str
    granted: bool

    def to_row(self) -> dict[str, Any]:
        return {
            "logged_at": self.logged_at,
            "scope": self.scope,
            "owner_words": self.owner_words,
            "granted": self.granted,
        }

    @classmethod
    def from_row(cls, row: dict[str, Any]) -> "ApprovalRecord":
        return cls(
            logged_at=str(row["logged_at"]),
            scope=str(row["scope"]),
            owner_words=str(row["owner_words"]),
            granted=bool(row["granted"]),
        )


class ApprovalLog:
    """JSONL log that can only grow."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)

    def append(
        self,
        scope: str,
        owner_words: str,
        granted: bool = True,
        logged_at: datetime | None = None,
    ) -> ApprovalRecord:
        """Append one record. Exact owner wording is stored verbatim."""
        if not scope or not scope.strip():
            raise ValueError("scope is required")
        if not owner_words or not owner_words.strip():
            raise ValueError("owner_words must be the owner's exact wording")
        when = logged_at or _utc_now()
        if when.tzinfo is None:
            when = when.replace(tzinfo=timezone.utc)
        record = ApprovalRecord(
            logged_at=when.isoformat(),
            scope=scope.strip(),
            owner_words=owner_words,
            granted=granted,
        )
        self.path.parent.mkdir(parents=True, exist_ok=True)
        line = json.dumps(record.to_row(), ensure_ascii=False)
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(line + "\n")
        return record

    def read_all(self) -> list[ApprovalRecord]:
        if not self.path.exists():
            return []
        records: list[ApprovalRecord] = []
        with self.path.open("r", encoding="utf-8") as handle:
            for line in handle:
                text = line.strip()
                if not text:
                    continue
                records.append(ApprovalRecord.from_row(json.loads(text)))
        return records

    def rewrite(self, *_args: Any, **_kwargs: Any) -> None:
        """Explicitly refused. Corrections belong in a new row."""
        raise AppendOnlyError(
            "approval log is append-only; write a new row instead of rewriting"
        )
