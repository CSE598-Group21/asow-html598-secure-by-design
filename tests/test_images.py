"""Stage 3: image decoder and per-navigation budget (headless, in memory).

Spec §10: "Image payload: 2 MiB per image. 4,096 pixels per side and 8
million pixels per decoded image." "Image budget: 32 distinct image loads,
16 MiB of image payload, and 24 million decoded pixels per navigation."
"The image loader rejects images that exceed the decoded dimensions or
trigger Pillow's decompression-bomb protection."
Spec §11: "The image loader uses Pillow for PNG, GIF, and JPEG." "The browser
reuses bounded image results by canonical URL or resolved bundle path during
a navigation." Decisions Q79, Q81, Q82, Q83 and confirmed limit units.
"""
import unittest

from html598 import limits
from unittest import mock

from PIL import Image

from html598 import images
from html598.images import PENDING, FetchResult, ImageStore
from tests.helpers import animated_gif, encoded, png

MIB = 1024 * 1024


def store(sources):
    calls = []

    def fetch(src, limit):
        calls.append(src)
        return sources.get(src)
    s = ImageStore(fetch)
    s.calls = calls
    return s


class Limits(unittest.TestCase):
    # §10 limits; confirmed units: 2 MiB = 2,097,152 bytes, 8 million =
    # 8,000,000 pixels, 16 MiB = 16,777,216 bytes, 24 million = 24,000,000.
    def test_units(self):
        self.assertEqual(limits.IMAGE_PAYLOAD_BYTES, 2_097_152)
        self.assertEqual(limits.IMAGE_MAX_SIDE, 4096)
        self.assertEqual(limits.IMAGE_MAX_PIXELS, 8_000_000)
        self.assertEqual(limits.IMAGE_MAX_LOADS, 32)
        self.assertEqual(limits.IMAGE_TOTAL_PAYLOAD_BYTES, 16_777_216)
        self.assertEqual(limits.IMAGE_DECODED_PIXELS, 24_000_000)
        self.assertEqual(limits.IMAGE_DISPLAY_PIXELS, 24_000_000)


class Decoder(unittest.TestCase):
    # §10 "2 MiB per image" (Q81 step 1): at limit passes, over fails.
    def test_payload_at_and_over_limit(self):
        s = store({"at": png(2, 2, pad_to=2 * MIB), "over": png(2, 2, pad_to=2 * MIB + 1)})
        self.assertTrue(s.source("at").ok)
        r = s.source("over")
        self.assertFalse(r.ok)
        self.assertIn("2097152", r.reason)

    # §11 "PNG, GIF, and JPEG" (Q81 step 2).
    def test_formats(self):
        s = store({"p": encoded(3, 3, "PNG"), "g": encoded(3, 3, "GIF"),
                   "j": encoded(3, 3, "JPEG"), "b": encoded(3, 3, "BMP"),
                   "w": encoded(3, 3, "WEBP"), "t": encoded(3, 3, "TIFF"),
                   "junk": b"not an image"})
        for src in ("p", "g", "j"):
            with self.subTest(src=src):
                self.assertTrue(s.source(src).ok)
        for src in ("b", "w", "t", "junk"):
            with self.subTest(src=src):
                self.assertFalse(s.source(src).ok)

    # §10 "4,096 pixels per side and 8 million pixels per decoded image"
    # (Q81 step 4: header checked before pixels load).
    def test_side_limit(self):
        s = store({"at": png(4096, 1), "over": png(4097, 1), "tall": png(1, 4097)})
        self.assertTrue(s.source("at").ok)
        self.assertFalse(s.source("over").ok)
        self.assertFalse(s.source("tall").ok)

    def test_pixel_limit(self):
        s = store({"at": png(4000, 2000), "over": png(4000, 2001)})
        self.assertTrue(s.source("at").ok)
        r = s.source("over")
        self.assertFalse(r.ok)
        self.assertIn("8000000", r.reason)

    def test_header_checked_before_pixels_load(self):
        s = store({"over": png(4097, 1)})
        with mock.patch.object(Image.Image, "load", side_effect=AssertionError("loaded")):
            r = s.source("over")
        self.assertFalse(r.ok)
        self.assertNotIn("loaded", r.reason)

    # §10 "trigger Pillow's decompression-bomb protection"; Q81: warnings
    # are errors before Image.open is called.
    def test_decompression_bomb_warning_is_an_error(self):
        s = store({"bomb": png(20, 20)})
        with mock.patch.object(Image, "MAX_IMAGE_PIXELS", 100):
            r = s.source("bomb")
        self.assertFalse(r.ok)
        self.assertIn("DecompressionBomb", r.reason)

    # Q81: animated GIFs show the first frame.
    def test_animated_gif_first_frame(self):
        s = store({"anim.gif": animated_gif()})
        r = s.source("anim.gif")
        self.assertTrue(r.ok)
        bitmap = s.display("anim.gif", 4, 4)
        self.assertEqual(bitmap.ok, True)
        self.assertEqual(bitmap.image.convert("RGB").getpixel((0, 0)), (255, 0, 0))

    def test_missing_source(self):
        r = store({}).source("nope.png")
        self.assertFalse(r.ok)


class Budget(unittest.TestCase):
    # §10 "32 distinct image loads"; Q82: each distinct attempt counts once,
    # including failures.
    def test_load_count_at_and_over_limit(self):
        srcs = {f"i{n}": png(1, 1) for n in range(33)}
        s = store(srcs)
        for n in range(32):
            self.assertTrue(s.source(f"i{n}").ok)
        r = s.source("i32")
        self.assertFalse(r.ok)
        self.assertNotIn("i32", s.calls)          # not fetched

    def test_failures_count_toward_loads(self):
        s = store({"good": png(1, 1)})
        for n in range(32):
            self.assertFalse(s.source(f"missing{n}").ok)
        self.assertFalse(s.source("good").ok)

    def test_repeat_source_counts_once(self):
        s = store({"a": png(1, 1), "bad": None})
        for _ in range(40):
            s.source("a")
            s.source("bad")
        self.assertEqual(s.calls, ["a", "bad"])
        self.assertEqual(s.loads, 2)

    # §10 "16 MiB of image payload": 8 x 2 MiB passes; the 9th fails.
    def test_payload_budget_at_and_over_limit(self):
        srcs = {f"p{n}": png(2, 2, pad_to=2 * MIB) for n in range(9)}
        s = store(srcs)
        for n in range(8):
            self.assertTrue(s.source(f"p{n}").ok, n)
        self.assertEqual(s.total_bytes, 16 * MIB)
        self.assertFalse(s.source("p8").ok)

    # Q82 reading 2 (changed): bytes actually read count toward the 16 MiB
    # budget even when the image is then rejected for exceeding 2 MiB.
    def test_oversize_payload_bytes_count_toward_budget(self):
        over = png(2, 2, pad_to=2 * MIB + 1)
        srcs = {f"p{n}": png(2, 2, pad_to=2 * MIB) for n in range(7)}
        srcs.update(big=over, small=png(1, 1))
        s = store(srcs)
        for n in range(7):
            self.assertTrue(s.source(f"p{n}").ok)
        self.assertFalse(s.source("big").ok)                 # > 2 MiB
        self.assertEqual(s.total_bytes, 7 * 2 * MIB + 2 * MIB + 1)
        self.assertFalse(s.source("small").ok)               # budget exhausted
        self.assertEqual(s.loads, 9)

    # Q82 reading 2: an image rejected before its body is read (fetch returns
    # None) uses zero payload bytes but still counts as an attempt.
    def test_unread_rejection_uses_no_bytes(self):
        s = store({"ok": png(1, 1)})
        self.assertFalse(s.source("denied").ok)
        self.assertEqual((s.total_bytes, s.loads), (0, 1))
        self.assertTrue(s.source("ok").ok)
        self.assertEqual(s.loads, 2)

    # §10 "24 million decoded pixels"; Q81: remaining budget checked before
    # pixels load.
    def test_decoded_pixel_budget(self):
        srcs = {f"d{n}": png(4000, 2000) for n in range(4)}
        s = store(srcs)
        for n in range(3):
            self.assertTrue(s.source(f"d{n}").ok)
        self.assertEqual(s.decoded_pixels, 24_000_000)
        with mock.patch.object(Image.Image, "load", side_effect=AssertionError("loaded")):
            r = s.source("d3")
        self.assertFalse(r.ok)
        self.assertNotIn("loaded", r.reason)


class BrokerInterface(unittest.TestCase):
    # Q32 changed: reads are bounded by the per-image limit and the remaining
    # navigation budget; the store tells the fetcher that limit.
    def test_fetch_limit(self):
        limits = []
        s = ImageStore(lambda src, limit: limits.append(limit) or png(2, 2, pad_to=2 * MIB))
        for n in range(8):
            s.source(f"p{n}")
        self.assertEqual(limits[0], 2 * MIB)
        self.assertEqual(s.total_bytes, 16 * MIB)
        s.source("last")
        self.assertEqual(limits[-1], 2 * MIB)    # nothing fetched with 0 budget
        self.assertEqual(len(limits), 8)

    def test_remaining_budget_bounds_limit(self):
        limits = []
        data = {"a": png(2, 2, pad_to=2 * MIB), "b": png(1, 1)}
        s = ImageStore(lambda src, limit: limits.append(limit) or data.get(src, data["a"]))
        for n in range(7):
            s.source(f"x{n}")
        s.total_bytes = 16 * MIB - 100           # 100 bytes of budget left
        s.source("b")
        self.assertEqual(limits[-1], 100)

    # Q32/R2: the fetcher reports bytes actually read, including the extra
    # byte read to detect oversize.
    def test_fetch_result_bytes_read(self):
        s = ImageStore(lambda src, limit: FetchResult(None, 2 * MIB + 1, "E_LIMIT"))
        r = s.source("a")
        self.assertFalse(r.ok)
        self.assertEqual(s.total_bytes, 2 * MIB + 1)
        self.assertIn("E_LIMIT", r.reason)

    # §11 "reuses bounded image results by canonical URL or resolved bundle
    # path": distinct spellings with one key are one attempt.
    def test_key_for(self):
        calls = []
        s = ImageStore(lambda key, limit: calls.append(key) or png(1, 1),
                       key_for=lambda src: src.lower())
        self.assertTrue(s.source("A.png").ok)
        self.assertTrue(s.source("a.png").ok)
        self.assertEqual((calls, s.loads), (["a.png"], 1))

    def test_key_failure_counts_as_attempt(self):
        def key_for(src):
            raise KeyError("DENY_PATH: outside")
        s = ImageStore(lambda key, limit: png(1, 1), key_for=key_for)
        r = s.source("../x.png")
        self.assertFalse(r.ok)
        self.assertEqual(s.loads, 1)

    # Q124: network images load in the background; the store reports
    # pending, then complete() applies the result.
    def test_pending_then_complete(self):
        s = ImageStore(lambda key, limit: PENDING)
        r = s.source("https://i.example/a.png")
        self.assertTrue(r.pending)
        self.assertFalse(r.ok)
        self.assertEqual(s.loads, 1)
        data = png(3, 2)
        s.complete("https://i.example/a.png", FetchResult(data, len(data)))
        r = s.source("https://i.example/a.png")
        self.assertTrue(r.ok)
        self.assertEqual((r.width, r.height), (3, 2))
        self.assertEqual(s.total_bytes, len(png(3, 2)))

    # Review finding 3 (R9-18), §10 "16 MiB of image payload ... per
    # navigation": a queued background request reserves its byte limit when
    # it is queued, so queued requests can never together exceed the budget;
    # the reservation is replaced by the bytes actually read when the result
    # arrives.
    def test_queued_requests_reserve_budget(self):
        limits_seen = []

        def fetch(key, limit):
            limits_seen.append((key, limit))
            return PENDING
        s = ImageStore(fetch)
        for n in range(8):                                   # 8 x 2 MiB = 16 MiB reserved
            self.assertTrue(s.source(f"https://i.example/{n}.png").pending)
        self.assertEqual([lim for _, lim in limits_seen], [2 * MIB] * 8)
        self.assertEqual(s.reserved_bytes, 16 * MIB)
        r = s.source("https://i.example/8.png")              # nothing left to reserve
        self.assertFalse(r.ok)
        self.assertFalse(r.pending)
        self.assertIn("image budget", r.reason)
        self.assertEqual(len(limits_seen), 8)                # not queued
        data = png(3, 2)
        s.complete("https://i.example/0.png", FetchResult(data, len(data)))
        self.assertEqual((s.total_bytes, s.reserved_bytes), (len(data), 14 * MIB))
        self.assertTrue(s.source("https://i.example/9.png").pending)
        self.assertEqual(limits_seen[-1], ("https://i.example/9.png", 2 * MIB - len(data)))
        self.assertEqual(s.reserved_bytes, 16 * MIB - len(data))
        self.assertLessEqual(s.total_bytes + s.reserved_bytes, 16 * MIB)

    # R9-18: a failed or rejected background result releases its reservation
    # and only the bytes it read count; a stale result changes nothing.
    def test_reservation_reconciled_on_failure(self):
        s = ImageStore(lambda key, limit: PENDING)
        s.source("https://i.example/a.png")
        s.source("https://i.example/b.png")
        self.assertEqual(s.reserved_bytes, 4 * MIB)
        s.complete("https://i.example/a.png", FetchResult(None, 123, "E_HTTP_STATUS"))
        self.assertEqual((s.total_bytes, s.reserved_bytes), (123, 2 * MIB))
        self.assertIsNone(s.complete("https://i.example/zzz.png", FetchResult(b"x", 1)))
        self.assertEqual((s.total_bytes, s.reserved_bytes), (123, 2 * MIB))
        s.complete("https://i.example/b.png", FetchResult(b"x" * 10, 10))
        self.assertEqual((s.total_bytes, s.reserved_bytes), (133, 0))


class DisplayBitmaps(unittest.TestCase):
    # Q79: final bitmap dimensions checked before resizing or creating a Tk
    # image: either side > 4,096 or > 8,000,000 pixels uses the fallback.
    def test_final_bitmap_limits(self):
        s = store({"a": png(4, 4)})
        self.assertTrue(s.display("a", 4096, 1).ok)
        self.assertTrue(s.display("a", 4000, 2000).ok)
        with mock.patch.object(Image.Image, "resize", side_effect=AssertionError("resized")):
            for w, h in ((4097, 1), (1, 4097), (4000, 2001)):
                with self.subTest(w=w, h=h):
                    r = s.display("a", w, h)
                    self.assertFalse(r.ok)
                    self.assertNotIn("resized", r.reason)

    # Q82: scaled images are reused by source and target size.
    def test_reuse_by_source_and_size(self):
        s = store({"a": png(10, 10)})
        first = s.display("a", 20, 20)
        again = s.display("a", 20, 20)
        other = s.display("a", 30, 30)
        self.assertIs(first.image, again.image)
        self.assertIsNot(first.image, other.image)
        self.assertEqual(s.display_pixels, 400 + 900)
        self.assertEqual(s.calls, ["a"])

    # Q82: retained display bitmaps capped at 24,000,000 pixels.
    def test_display_pixel_cap(self):
        s = store({"a": png(4, 4)})
        self.assertTrue(s.display("a", 4000, 2000).ok)
        self.assertTrue(s.display("a", 2000, 4000).ok)
        self.assertTrue(s.display("a", 2000, 3999).ok)     # 23,998,000 total
        self.assertTrue(s.display("a", 1, 2000).ok)        # 24,000,000 total
        r = s.display("a", 1, 1)
        self.assertFalse(r.ok)
        self.assertEqual(s.display_pixels, 24_000_000)

    def test_failed_source_has_no_bitmap(self):
        r = store({}).display("missing", 10, 10)
        self.assertFalse(r.ok)


if __name__ == "__main__":
    unittest.main()
