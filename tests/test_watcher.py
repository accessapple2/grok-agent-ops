from pathlib import Path

from agent_ops.watcher import ChangeWatcher


def test_first_poll_writes_baseline_and_does_not_wake(tmp_path: Path) -> None:
    calls: list[str] = []
    snapshots = iter(["alpha"])

    def fetcher() -> str:
        return next(snapshots)

    watcher = ChangeWatcher(
        fetcher,
        tmp_path / "state.json",
        on_change=lambda _payload, digest: calls.append(digest),
    )
    result = watcher.poll()
    assert result.changed is False
    assert result.woke is False
    assert calls == []
    assert (tmp_path / "state.json").is_file()


def test_unchanged_snapshot_does_not_wake(tmp_path: Path) -> None:
    calls: list[str] = []
    watcher = ChangeWatcher(
        lambda: "same",
        tmp_path / "state.json",
        on_change=lambda _payload, digest: calls.append(digest),
    )
    watcher.poll()
    again = watcher.poll()
    assert again.changed is False
    assert again.woke is False
    assert calls == []


def test_changed_snapshot_wakes_handler(tmp_path: Path) -> None:
    calls: list[tuple[bytes, str]] = []
    snapshots = iter(["first", "second"])

    watcher = ChangeWatcher(
        lambda: next(snapshots),
        tmp_path / "state.json",
        on_change=lambda payload, digest: calls.append((payload, digest)),
    )
    watcher.poll()
    result = watcher.poll()
    assert result.changed is True
    assert result.woke is True
    assert len(calls) == 1
    assert calls[0][0] == b"second"
    assert calls[0][1] == result.digest
