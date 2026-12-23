"""Compute a reproducible manifest digest for a dataset directory.

Datasets live outside the repository (ADR-0003), so nothing in Git pins what a
given machine actually holds. This produces one value that changes if any file
is added, removed or altered, which is what `docs/DATA_PROVENANCE.md` records.

The digest covers each file's repository-relative path *and* its bytes, in
sorted path order. Including the path matters: two datasets holding identical
images under different names are not the same dataset, and a digest over
content alone would call them equal.

    python tools/dataset_digest.py D:/qdt/datasets/busi_raw

Run it with `-I` if the directory is untrusted; this script imports only the
standard library and reads the files as bytes, never executing them.
"""

from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

#: Read in chunks so a large file does not have to fit in 3.69 GB of RAM.
CHUNK = 1024 * 1024


def digest(root: Path, pattern: str = "*") -> tuple[str, int, int]:
    """Return (hex digest, file count, total bytes) for `root`.

    Raises `FileNotFoundError` rather than returning the digest of an empty
    directory, which would otherwise be a stable-looking value that silently
    says nothing about the data.
    """
    if not root.is_dir():
        msg = f"{root} is not a directory"
        raise FileNotFoundError(msg)

    files = sorted(p for p in root.rglob(pattern) if p.is_file())
    if not files:
        msg = f"{root} contains no files matching {pattern!r}"
        raise FileNotFoundError(msg)

    running = hashlib.sha256()
    total = 0
    for path in files:
        running.update(path.relative_to(root).as_posix().encode("utf-8"))
        with path.open("rb") as handle:
            while chunk := handle.read(CHUNK):
                running.update(chunk)
                total += len(chunk)

    return running.hexdigest(), len(files), total


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="Dataset directory.")
    parser.add_argument(
        "--pattern",
        default="*.png",
        help="Glob for the files to include (default: %(default)s).",
    )
    args = parser.parse_args()

    try:
        value, count, total = digest(args.root, args.pattern)
    except FileNotFoundError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1

    print(f"files:  {count}")
    print(f"bytes:  {total}")
    print(f"sha256: {value}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
