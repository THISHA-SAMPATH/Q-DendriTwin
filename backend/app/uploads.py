"""Taking an image from a client without trusting any part of it.

This is the only place in the project where a stranger's bytes reach the disk,
so the rules are stated once and applied here rather than in a route.

What is not trusted:

* **The filename.** Never used. A name like `../../models/unet_busi_v1.onnx`
  would otherwise overwrite a model; the stored name is generated and the
  extension comes from what the decoder actually found, not from what the
  client called it.
* **The declared content type.** A client sets it; anyone can set it to
  `image/png`. The bytes are decoded to decide.
* **The byte count.** Read with a running total and abandoned the moment it
  exceeds the cap, rather than buffering the whole body and measuring it.
* **The decoded size.** A few kilobytes of PNG can decode to gigabytes of
  bitmap, so the pixel count is checked before the pixels are produced.

What this does NOT defend against: a well-formed image carrying hostile
content for some *other* consumer. Nothing here is served back to a browser as
HTML, and the mask endpoint sends `image/png` with a nosniff header, which is
the exposure that matters for this application.
"""

from __future__ import annotations

import hashlib
import logging
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO

from app.errors import QDTError, UnsupportedMediaError

log = logging.getLogger(__name__)

#: Decoders we accept, mapped to the extension we store. Anything else is
#: refused by name here rather than by whatever Pillow happens to support,
#: because the set of formats Pillow can open is large, changes between
#: versions, and includes several that have had decoder vulnerabilities.
#:
#: TIFF is the one entry here with a live caveat. CVE-2026-137940 crashes
#: Pillow when `ImageMath` runs an integer divide or modulo against -1 on a
#: mode-`I` image, and a crafted TIFF is how such an image gets in. No fix is
#: published upstream as of 2026-12-26. It is not reachable in this project
#: because nothing imports `ImageMath` -- a fact worth re-checking rather than
#: assuming, since the delivery vector is accepted right here:
#:
#:     grep -rn "ImageMath" backend/
#:
#: If that ever returns a hit, either drop TIFF from this mapping or clamp the
#: divisor. Do not add `ImageMath` to a path that touches an upload without
#: reading the advisory first.
ACCEPTED: dict[str, str] = {
    "PNG": ".png",
    "JPEG": ".jpg",
    "BMP": ".bmp",
    "TIFF": ".tif",
}

CHUNK = 64 * 1024


class UploadTooLargeError(QDTError):
    """The request body exceeded the configured cap."""

    status_code = 413


@dataclass(frozen=True, slots=True)
class StoredImage:
    """An accepted upload, with everything the `scans` row needs.

    The facts here are the ones the decoder established, not the ones the
    client asserted: `media_type` comes from the format Pillow actually found,
    and the dimensions from the header it actually parsed.
    """

    path: Path
    sha256: str
    media_type: str
    width: int
    height: int
    byte_size: int


def _read_capped(source: BinaryIO, limit: int) -> bytes:
    """Read at most `limit` bytes, refusing as soon as the limit is passed.

    Deliberately not `source.read()`: that would hold an arbitrarily large body
    in memory before anyone could object to its size.
    """
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = source.read(CHUNK)
        if not chunk:
            break
        total += len(chunk)
        if total > limit:
            msg = (
                f"the upload exceeds the {limit // 1024} KiB limit. An ultrasound "
                f"frame is normally well under 1 MiB."
            )
            raise UploadTooLargeError(msg)
        chunks.append(chunk)
    return b"".join(chunks)


def store_image(
    source: BinaryIO,
    *,
    out_dir: Path,
    max_bytes: int,
    max_pixels: int,
) -> StoredImage:
    """Validate an uploaded image and write it under a generated name.

    Raises `UnsupportedMediaError` if the bytes are not an image this project
    accepts, and `UploadTooLargeError` if they are too many.

    The digest is taken over the bytes as received, before anything is written.
    It is what lets `scans` deduplicate by content rather than by filename --
    which matters for the leakage story, because the same BUSI frame uploaded
    under two names must not look like two independent cases.
    """
    from PIL import Image, UnidentifiedImageError

    raw = _read_capped(source, max_bytes)
    if not raw:
        msg = "the upload was empty."
        raise UnsupportedMediaError(msg)

    # `Image.open` is lazy: it parses the header and stops, which is what makes
    # it safe to ask for the format and size before committing to decode.
    import io

    try:
        with Image.open(io.BytesIO(raw)) as probe:
            image_format = probe.format or ""
            width, height = probe.size
    except UnidentifiedImageError as error:
        msg = "the upload is not an image this project can read."
        raise UnsupportedMediaError(msg) from error
    except Exception as error:  # a malformed header; Pillow raises broadly
        log.warning("rejected an upload Pillow could not parse", exc_info=error)
        msg = "the upload could not be read as an image."
        raise UnsupportedMediaError(msg) from error

    if image_format not in ACCEPTED:
        msg = (
            f"{image_format or 'this format'} is not accepted. "
            f"Use one of: {', '.join(sorted(ACCEPTED))}."
        )
        raise UnsupportedMediaError(msg)

    if width * height > max_pixels:
        msg = (
            f"the image decodes to {width}x{height} pixels, above the "
            f"{max_pixels:,}-pixel limit."
        )
        raise UploadTooLargeError(msg)

    # Decode fully only now that the format and the size are both acceptable.
    # `load()` is what turns the header into pixels, so a truncated or
    # malformed body fails here rather than deep inside the segmenter.
    try:
        with Image.open(io.BytesIO(raw)) as image:
            image.load()
    except Exception as error:
        log.warning("rejected an upload that failed to decode", exc_info=error)
        msg = "the upload is a damaged or truncated image."
        raise UnsupportedMediaError(msg) from error

    out_dir.mkdir(parents=True, exist_ok=True)
    # The client's filename is never consulted, here or anywhere else.
    stored = out_dir / f"scan-{uuid.uuid4().hex}{ACCEPTED[image_format]}"
    stored.write_bytes(raw)
    log.info(
        "stored an upload",
        extra={"format": image_format, "width": width, "height": height},
    )
    return StoredImage(
        path=stored,
        sha256=hashlib.sha256(raw).hexdigest(),
        media_type=f"image/{image_format.lower()}",
        width=width,
        height=height,
        byte_size=len(raw),
    )
