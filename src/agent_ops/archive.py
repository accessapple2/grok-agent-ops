"""Archive by copy, then verify.

Source files are never deleted by this module. The archive path is a
new copy. After the copy, both sides are hashed with SHA-256 and must
match. An existing archive file is never overwritten — pick a new
destination instead.
"""

from __future__ import annotations

import hashlib
import shutil
from dataclasses import dataclass
from pathlib import Path


class ArchiveError(RuntimeError):
    """Archive refused or could not be verified."""


def sha256_file(path: Path, chunk_size: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(chunk_size)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


@dataclass(frozen=True)
class ArchiveResult:
    source: Path
    destination: Path
    digest: str


def archive_copy(source: str | Path, destination: str | Path) -> ArchiveResult:
    """Copy ``source`` to ``destination``, then verify the hashes match.

    Refuses to overwrite an existing destination. Does not delete the
    source, even if verification fails. A failed copy that cannot be
    verified raises ``ArchiveError`` and leaves both paths in place.
    """
    src = Path(source)
    dest = Path(destination)
    if not src.is_file():
        raise ArchiveError(f"source is not a file: {src}")
    if dest.exists():
        raise ArchiveError(
            f"refusing to overwrite existing archive: {dest}"
        )
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dest)
    source_digest = sha256_file(src)
    dest_digest = sha256_file(dest)
    if source_digest != dest_digest:
        raise ArchiveError(
            "archive copy failed verification: "
            f"source={source_digest} destination={dest_digest}"
        )
    return ArchiveResult(source=src, destination=dest, digest=source_digest)
