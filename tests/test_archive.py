from pathlib import Path

import pytest

from agent_ops.archive import ArchiveError, archive_copy, sha256_file


def test_copy_verifies_matching_digest(tmp_path: Path) -> None:
    source = tmp_path / "ledger.csv"
    source.write_text("id,note\n1,opened\n", encoding="utf-8")
    dest = tmp_path / "archive" / "ledger.csv"
    result = archive_copy(source, dest)
    assert dest.is_file()
    assert source.is_file()
    assert result.digest == sha256_file(source) == sha256_file(dest)


def test_refuses_to_overwrite_existing_archive(tmp_path: Path) -> None:
    source = tmp_path / "ledger.csv"
    source.write_text("id,note\n1,opened\n", encoding="utf-8")
    dest = tmp_path / "archive" / "ledger.csv"
    archive_copy(source, dest)
    source.write_text("id,note\n1,opened\n2,corrected\n", encoding="utf-8")
    with pytest.raises(ArchiveError, match="refusing to overwrite"):
        archive_copy(source, dest)
    # Original archive is untouched; the source is also still there.
    assert dest.read_text(encoding="utf-8") == "id,note\n1,opened\n"
    assert source.is_file()


def test_missing_source_is_refused(tmp_path: Path) -> None:
    with pytest.raises(ArchiveError, match="not a file"):
        archive_copy(tmp_path / "missing.csv", tmp_path / "archive" / "missing.csv")
