"""Extract text from the project blueprint PDF using only the standard library.

No PDF library is installed and none is warranted for one document (CLAUDE.md
§5: install progressively). This decodes what the file actually contains:
Flate-compressed content streams whose text is drawn with hex-encoded `Tj`
operators, where the glyph codes are offset from ASCII by a constant 29 -- the
producer subset-embedded its fonts and renumbered the glyphs.

The offset is verified against a known word before the whole document is
decoded, so a different producer fails loudly instead of emitting noise.

Usage:
    python tools/extract_blueprint.py docs/Q-DendriTwin_Blueprint.pdf docs/bp.txt
"""

from __future__ import annotations

import re
import sys
import zlib
from pathlib import Path

GLYPH_OFFSET = 29


def content_streams(data: bytes) -> list[bytes]:
    """Every Flate stream in the file that decompresses."""
    out: list[bytes] = []
    for match in re.finditer(rb"stream\r?\n", data):
        start = match.end()
        end = data.find(b"endstream", start)
        if end == -1:
            continue
        try:
            out.append(zlib.decompress(data[start:end]))
        except zlib.error:
            continue
    return out


def decode_text(stream: bytes) -> str:
    """Pull hex-encoded show-text operators out of one content stream."""
    pieces: list[str] = []
    for match in re.finditer(rb"<([0-9A-Fa-f]+)>\s*Tj", stream):
        hex_digits = match.group(1)
        codes = [int(hex_digits[i : i + 2], 16) for i in range(0, len(hex_digits) - 1, 2)]
        pieces.append("".join(chr(code + GLYPH_OFFSET) for code in codes))
    if not pieces:
        return ""
    # Each Tj carries a single glyph here, and real spaces are their own glyph,
    # so the pieces concatenate directly. Joining on " " instead puts a space
    # between every letter -- which is what the first version of this did.
    return "".join(pieces)


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__)
        return 2
    source, target = Path(sys.argv[1]), Path(sys.argv[2])
    data = source.read_bytes()
    print(f"{source} is {len(data) / 1024:.0f} KB")

    streams = content_streams(data)
    print(f"  {len(streams)} decompressible streams")

    pages = [decode_text(stream) for stream in streams]
    pages = [page for page in pages if page.strip()]
    print(f"  {len(pages)} with text")

    text = "\n\n".join(f"--- page {i + 1} ---\n{page}" for i, page in enumerate(pages))

    # Sanity check: if the glyph offset is wrong this is gibberish.
    if "Q-DendriTwin" not in text and "DendriTwin" not in text:
        print(
            "  FAILED: the decoded text does not contain the project name, so the "
            f"glyph offset ({GLYPH_OFFSET}) is wrong for this producer.",
            file=sys.stderr,
        )
        print(f"  first 200 chars: {text[:200]!r}", file=sys.stderr)
        return 1

    target.write_text(text, encoding="utf-8")
    print(f"  wrote {target} ({len(text)} chars)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
