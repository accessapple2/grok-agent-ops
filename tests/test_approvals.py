from pathlib import Path

import pytest

from agent_ops.approvals import AppendOnlyError, ApprovalLog


def test_append_persists_exact_owner_words(tmp_path: Path) -> None:
    log = ApprovalLog(tmp_path / "approvals.jsonl")
    words = "yes, apply the watcher change on Sunday after noon"
    record = log.append(scope="apply-watcher-change", owner_words=words)
    assert record.owner_words == words
    assert record.granted is True
    rows = log.read_all()
    assert len(rows) == 1
    assert rows[0].owner_words == words
    assert rows[0].scope == "apply-watcher-change"


def test_corrections_are_new_rows(tmp_path: Path) -> None:
    log = ApprovalLog(tmp_path / "approvals.jsonl")
    log.append(scope="restart-watcher", owner_words="not yet")
    log.append(
        scope="restart-watcher",
        owner_words="ok, restart the watcher only",
        granted=True,
    )
    rows = log.read_all()
    assert len(rows) == 2
    assert rows[0].owner_words == "not yet"
    assert rows[1].owner_words == "ok, restart the watcher only"


def test_rewrite_is_refused(tmp_path: Path) -> None:
    log = ApprovalLog(tmp_path / "approvals.jsonl")
    log.append(scope="delete-nothing", owner_words="do not delete")
    with pytest.raises(AppendOnlyError):
        log.rewrite()
    assert len(log.read_all()) == 1
