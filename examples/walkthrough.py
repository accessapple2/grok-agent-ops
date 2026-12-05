"""Tiny walkthrough of the four public-safe patterns.

Run from the repo root after ``pip install -e .``:

    python examples/walkthrough.py
"""

from __future__ import annotations

import tempfile
from pathlib import Path

from agent_ops.approvals import ApprovalLog
from agent_ops.archive import archive_copy
from agent_ops.local_llm import LocalModelClient
from agent_ops.watcher import ChangeWatcher


class StaticTransport:
    def post(self, url: str, payload: dict, timeout: float) -> dict:
        return {"text": f"ack from {payload['model']} via {url}"}


def main() -> None:
    with tempfile.TemporaryDirectory() as raw:
        root = Path(raw)

        snapshots = iter(["grid v1", "grid v1", "grid v2"])
        wakes: list[str] = []
        watcher = ChangeWatcher(
            lambda: next(snapshots),
            root / "watcher-state.json",
            on_change=lambda _payload, digest: wakes.append(digest),
        )
        first = watcher.poll()
        second = watcher.poll()
        third = watcher.poll()
        print(
            "watcher:",
            f"baseline woke={first.woke},",
            f"unchanged woke={second.woke},",
            f"diff woke={third.woke}",
            f"({len(wakes)} wake(s))",
        )

        log = ApprovalLog(root / "approvals.jsonl")
        log.append(
            scope="restart-watcher",
            owner_words="ok, restart the watcher only",
        )
        print("approvals:", len(log.read_all()), "row(s)")

        source = root / "decisions.csv"
        source.write_text("id,decision\n1,hold\n", encoding="utf-8")
        archived = archive_copy(source, root / "archive" / "decisions.csv")
        print("archive digest:", archived.digest[:12], "...")

        client = LocalModelClient(
            StaticTransport(),
            primary_url="http://gpu-box.local/v1/primary",
            fallback_url="http://gpu-box.local/v1/fallback",
        )
        reply = client.complete("status please")
        print("local model:", reply.model, "fallback=", reply.used_fallback)


if __name__ == "__main__":
    main()
