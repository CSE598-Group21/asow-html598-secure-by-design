"""Bounded image decoding and the per-navigation image budget.

Spec §10: "Image payload: 2 MiB per image. 4,096 pixels per side and 8
million pixels per decoded image." "Image budget: 32 distinct image loads,
16 MiB of image payload, and 24 million decoded pixels per navigation."
"The browser checks bounds before expensive work where possible." "The image
loader rejects images that exceed the decoded dimensions or trigger Pillow's
decompression-bomb protection."
Spec §11: "The image loader uses Pillow for PNG, GIF, and JPEG." "The browser
reuses bounded image results by canonical URL or resolved bundle path during
a navigation."
Decisions Q79, Q81, Q82, Q83 (docs/DECISIONS.md). Fetching (bundle reads and
network requests) is supplied by the caller (the broker, Stage 5): fetch(key,
limit) returns bytes, None, a FetchResult, or PENDING. Decision Q32 (changed):
limit is min(per-image limit, remaining navigation budget); bytes actually
read count (R2). A reader reads at most limit + 1 bytes, the extra byte only
to detect an oversized body, which is then rejected; so the bytes read can
exceed a request's limit, and the 16 MiB budget, by at most one byte per
oversized response (R9-19). Decision Q124 (changed): network images load in the
background; complete() applies the result. key_for maps a src to the cache key
(canonical URL or resolved bundle path, §11).
"""
import io
import warnings
from dataclasses import dataclass

from PIL import Image

from . import limits

FORMATS = ["PNG", "GIF", "JPEG"]


@dataclass
class Result:
    ok: bool
    reason: str = ""
    image: object = None   # PIL image when ok
    width: int = 0
    height: int = 0
    pending: bool = False


@dataclass
class FetchResult:
    data: object            # bytes, or None when nothing usable was read
    bytes_read: int
    code: str = ""


PENDING = object()


def _fail(reason):
    return Result(False, reason)


def _within(width, height):
    if width > limits.IMAGE_MAX_SIDE or height > limits.IMAGE_MAX_SIDE:
        return f"{width}x{height} exceeds {limits.IMAGE_MAX_SIDE} pixels per side"
    if width * height > limits.IMAGE_MAX_PIXELS:
        return f"{width}x{height} exceeds {limits.IMAGE_MAX_PIXELS} pixels"
    return None


class ImageStore:
    """One navigation's image cache and budget."""

    def __init__(self, fetch, key_for=None):
        self.fetch = fetch
        self.key_for = key_for or (lambda src: src)
        self.sources = {}
        self.bitmaps = {}
        self.pending = set()
        self.loads = 0
        self.total_bytes = 0
        # R9-18: bytes reserved by queued background requests (key -> limit).
        # total_bytes + reserved_bytes never exceeds the navigation budget.
        self.reservations = {}
        self.reserved_bytes = 0
        self.decoded_pixels = 0
        self.display_pixels = 0

    def key(self, src):
        try:
            return self.key_for(src), None
        except Exception as e:  # DENY_PATH, E_URL, ...
            return src, str(e)

    def source(self, src):
        key, problem = self.key(src)
        if key in self.sources:
            return self.sources[key]
        if key in self.pending:
            return Result(False, "loading", pending=True)
        # Q82: each distinct attempt counts once, including failures.
        if self.loads >= limits.IMAGE_MAX_LOADS:
            result = _fail(f"image budget: more than {limits.IMAGE_MAX_LOADS} distinct images")
        else:
            self.loads += 1
            result = _fail(problem) if problem else self._fetch(key)
        if result is PENDING:
            self.pending.add(key)
            return Result(False, "loading", pending=True)
        self.sources[key] = result
        return result

    def _fetch(self, key):
        remaining = limits.IMAGE_TOTAL_PAYLOAD_BYTES - self.total_bytes - self.reserved_bytes
        if remaining <= 0:
            return _fail(f"image budget: payload over {limits.IMAGE_TOTAL_PAYLOAD_BYTES} bytes")
        limit = min(limits.IMAGE_PAYLOAD_BYTES, remaining)
        got = self.fetch(key, limit)
        if got is PENDING:
            # R9-18: reserve the request's limit now; complete() replaces the
            # reservation with the bytes actually read.
            self.reservations[key] = limit
            self.reserved_bytes += limit
            return PENDING
        return self._accept(got)

    def complete(self, key, got):
        """Apply a background result (Q124); called on the Tk thread."""
        if key not in self.pending:
            return None
        self.pending.discard(key)
        self.reserved_bytes -= self.reservations.pop(key, 0)
        self.sources[key] = self._accept(got)
        return self.sources[key]

    def _accept(self, got):
        if not isinstance(got, FetchResult):
            got = FetchResult(got, 0 if got is None else len(got))
        # Reading 2 (changed): bytes actually read count toward the
        # navigation budget, even when the image is then rejected.
        self.total_bytes += got.bytes_read
        data = got.data
        if data is None:
            return _fail(got.code or "image unavailable")
        if len(data) > limits.IMAGE_PAYLOAD_BYTES:
            return _fail(f"payload {len(data)} bytes exceeds {limits.IMAGE_PAYLOAD_BYTES}")
        if self.total_bytes > limits.IMAGE_TOTAL_PAYLOAD_BYTES:
            return _fail(f"image budget: payload over {limits.IMAGE_TOTAL_PAYLOAD_BYTES} bytes")
        return self._decode(data)

    def _decode(self, data):
        try:
            # Q81: make the decompression-bomb warning an error before
            # Image.open, which can raise it.
            with warnings.catch_warnings():
                warnings.simplefilter("error", Image.DecompressionBombWarning)
                im = Image.open(io.BytesIO(data), formats=FORMATS)
                width, height = im.size
                problem = _within(width, height)
                if problem:
                    return _fail(problem)
                if self.decoded_pixels + width * height > limits.IMAGE_DECODED_PIXELS:
                    return _fail(f"image budget: decoded pixels over {limits.IMAGE_DECODED_PIXELS}")
                im.seek(0)          # Q81: animated GIFs show the first frame
                im.load()
                frame = im.convert("RGBA")
        except Exception as e:  # Pillow raises several types for bad input
            return _fail(f"{type(e).__name__}: {e}")
        self.decoded_pixels += width * height
        return Result(True, image=frame, width=width, height=height)

    def display(self, src, width, height):
        """Bitmap for src at width x height (Q79 final checks, Q82 reuse)."""
        key = (self.key(src)[0], width, height)
        if key in self.bitmaps:
            return self.bitmaps[key]
        problem = _within(width, height)
        if problem:
            return _fail("display bitmap " + problem)
        base = self.source(src)
        if not base.ok:
            return base
        if self.display_pixels + width * height > limits.IMAGE_DISPLAY_PIXELS:
            return _fail(f"display bitmaps over {limits.IMAGE_DISPLAY_PIXELS} pixels")
        image = base.image
        if (width, height) != image.size:
            image = image.resize((width, height))
        self.display_pixels += width * height
        result = Result(True, image=image, width=width, height=height)
        self.bitmaps[key] = result
        return result
