"""Stage 5: cookie jar. Spec §8 "Form responses and sessions"; §14 scenario
3; decisions Q30, Q121, Q122.

Spec §8: "Cookies are host-only and scoped to the exact origin. The browser
ignores Domain and Path, honors a valid Max-Age ahead of a valid Expires, and
keeps a cookie for the browser session when neither is valid. An elapsed
expiry removes the cookie."
"""
import calendar
import unittest

from html598 import limits

from html598 import cookies as C
from html598.cookies import CookieJar, parse_cookie_date

A = ("https", "comments.example", 443)
B = ("https", "comments.example", 8443)
SUB = ("https", "sub.comments.example", 443)
NOW = calendar.timegm((2026, 11, 28, 12, 0, 0))


class Clock:
    def __init__(self):
        self.t = float(NOW)

    def __call__(self):
        return self.t


class Base(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.jar = CookieJar(now=self.clock)

    def store(self, *headers, origin=A):
        return self.jar.store(origin, list(headers))

    def header(self, origin=A):
        return self.jar.header(origin)


class Parsing(Base):
    # Q30: validate both cookie names and values.
    def test_valid_cookie(self):
        self.store("sid=abc123")
        self.assertEqual(self.header(), "sid=abc123")

    def test_quoted_value(self):
        self.store('q="a b"'.replace(" ", ""))
        self.assertEqual(self.header(), 'q="ab"')

    def test_invalid_names_and_values_ignored(self):
        for h in ("=v", "na me=v", "n(a)=v", "n=v v", 'n=v"', "n=v,w", "n=v\\w", "noequals",
                  "n=\x01", "n\u00e9=v", 'n="unterminated', ""):
            with self.subTest(h=h):
                self.store(h)
                self.assertIsNone(self.header())

    def test_attributes_ignored(self):  # §8 "ignores Domain and Path"
        self.store("a=1; Domain=evil.example; Path=/x; Secure; HttpOnly; SameSite=None; Foo=bar")
        self.assertEqual(self.header(), "a=1")
        self.assertIsNone(self.header(SUB))

    # Q121: Set-Cookie capped at 4 KiB per field.
    def test_field_cap(self):
        at = "n=" + "v" * (4096 - 2)
        self.assertEqual(len(at), 4096)
        self.store(at)
        self.assertEqual(self.header(), at)
        self.jar = CookieJar(now=self.clock)
        self.store("n=" + "v" * (4096 - 1))
        self.assertIsNone(self.header())


class Expiry(Base):
    # §8 "honors a valid Max-Age ahead of a valid Expires"
    def test_max_age_over_expires(self):
        self.store("a=1; Expires=Wed, 01 Jan 2020 00:00:00 GMT; Max-Age=60")
        self.assertEqual(self.header(), "a=1")
        self.clock.t += 61
        self.assertIsNone(self.header())

    # Review finding (R9-20), RFC 6265bis "cap at 400 days": a Max-Age of any
    # length is bounded before the expiry is computed, so a 4,000-digit
    # value in a field that fits the 4 KiB cap stores a capped cookie
    # instead of raising OverflowError; a long negative value deletes.
    def test_huge_max_age_capped(self):
        cap = limits.COOKIE_MAX_AGE_SECONDS
        self.assertEqual(cap, 400 * 24 * 3600)
        field = "sid=1; Max-Age=" + "9" * 4000
        self.assertLessEqual(len(field), limits.COOKIE_FIELD_BYTES)
        self.store(field)
        self.assertEqual(self.header(), "sid=1")
        (cookie,) = self.jar.cookies(A)
        self.assertEqual(cookie.expires, self.clock.t + cap)
        self.store("sid=1; Max-Age=-" + "9" * 4000)
        self.assertIsNone(self.header())

    # R9-20: the digit bound comes before int(), so a Max-Age longer than
    # int()'s 4,300-digit limit is capped too (the field cap is raised here
    # only to let such a value through).
    def test_max_age_digit_bound_before_int(self):
        from unittest import mock
        field = "sid=1; Max-Age=" + "9" * 5000
        self.assertGreater(len(field), limits.COOKIE_FIELD_BYTES)     # over the default cap
        with mock.patch.object(limits, "COOKIE_FIELD_BYTES", 8192):
            self.assertLessEqual(len(field), limits.COOKIE_FIELD_BYTES)   # so it reaches the guard
            self.store(field)
        (cookie,) = self.jar.cookies(A)
        self.assertEqual(cookie.expires, self.clock.t + limits.COOKIE_MAX_AGE_SECONDS)

    # R9-21: leading zeros do not count toward the digit bound. A zero-padded
    # 0 deletes the cookie as Max-Age=0 does (a server ending a session), and
    # a zero-padded small value keeps its value, even past int()'s limit.
    def test_zero_padded_max_age(self):
        for zeros in ("0" * 13, "-" + "0" * 13, "0" * 4000):
            with self.subTest(value=zeros[:16], length=len(zeros)):
                self.store("sid=1")
                self.assertEqual(self.header(), "sid=1")
                self.store("sid=1; Max-Age=" + zeros)
                self.assertIsNone(self.header())
        for padded in ("0" * 13 + "60", "0" * 4000 + "60"):
            with self.subTest(length=len(padded)):
                self.store("sid=1; Max-Age=" + padded)
                (cookie,) = self.jar.cookies(A)
                self.assertEqual(cookie.expires, self.clock.t + 60)

    def test_max_age_at_and_over_cap(self):
        cap = limits.COOKIE_MAX_AGE_SECONDS
        self.store(f"a=1; Max-Age={cap}", f"b=1; Max-Age={cap + 1}")
        self.assertEqual([c.expires for c in self.jar.cookies(A)],
                         [self.clock.t + cap, self.clock.t + cap])

    def test_expires_used_when_max_age_invalid(self):
        self.store("a=1; Max-Age=abc; Expires=Sat, 28 Nov 2026 12:00:30 GMT")
        self.assertEqual(self.header(), "a=1")
        self.clock.t += 31
        self.assertIsNone(self.header())

    # §8 "keeps a cookie for the browser session when neither is valid"
    def test_session_cookie_when_neither_valid(self):
        self.store("a=1; Max-Age=1.5; Expires=not a date")
        self.clock.t += 10 ** 9
        self.assertEqual(self.header(), "a=1")

    # Q30: Max-Age <= 0 deletes; a past Expires deletes.
    def test_delete(self):
        self.store("a=1", "b=2")
        self.store("a=x; Max-Age=0")
        self.assertEqual(self.header(), "b=2")
        self.store("b=x; Expires=Thu, 01 Jan 1970 00:00:00 GMT")
        self.assertIsNone(self.header())
        self.store("c=1; Max-Age=-5")
        self.assertIsNone(self.header())

    # §8 "An elapsed expiry removes the cookie."
    def test_elapsed_expiry_removes(self):
        self.store("a=1; Max-Age=10", "b=2")
        self.clock.t += 10
        self.assertEqual(self.header(), "b=2")
        self.assertEqual([c.name for c in self.jar.cookies(A)], ["b"])

    def test_max_age_syntax(self):
        for v, kept in (("10", True), ("-1", False), ("+10", None), ("1e3", None), ("", None)):
            with self.subTest(v=v):
                jar = CookieJar(now=self.clock)
                jar.store(A, [f"a=1; Max-Age={v}"])
                self.clock.t += 5
                got = jar.header(A)
                self.clock.t -= 5
                if kept is False:
                    self.assertIsNone(got)
                else:
                    self.assertEqual(got, "a=1")      # valid future or session


class CookieDates(unittest.TestCase):
    # Q30: RFC 6265 §5.1.1 cookie-date algorithm.
    def test_formats(self):
        expected = calendar.timegm((1994, 11, 6, 8, 49, 37))
        for text in ("Sun, 06 Nov 1994 08:49:37 GMT", "Sunday, 06-Nov-94 08:49:37 GMT",
                     "Sun Nov  6 08:49:37 1994", "6 nov 1994 8:49:37"):
            with self.subTest(text=text):
                self.assertEqual(parse_cookie_date(text), expected)

    def test_invalid(self):
        for text in ("", "tomorrow", "Sun, 06 Nov 1994", "31 Feb 2026 00:00:00",
                     "06 Nov 1600 00:00:00", "06 Nov 1994 24:00:00", "32 Nov 1994 00:00:00"):
            with self.subTest(text=text):
                self.assertIsNone(parse_cookie_date(text))


class Scope(Base):
    # §8 "host-only and scoped to the exact origin"
    def test_exact_origin(self):
        self.store("a=1")
        self.assertEqual(self.header(A), "a=1")
        self.assertIsNone(self.header(B))
        self.assertIsNone(self.header(SUB))
        self.assertIsNone(self.header(("https", "example", 443)))

    def test_creation_order_and_replacement(self):  # Q121
        self.store("a=1", "b=2", "c=3")
        self.store("a=9")
        self.assertEqual(self.header(), "a=9; b=2; c=3")


class Caps(Base):
    # Q121: 16 per origin, 256 per session, 8 KiB per outgoing Cookie
    # header; expire old entries first, then reject additions over a cap.
    def test_per_origin_cap(self):
        self.store(*[f"c{i}=v" for i in range(16)])
        self.assertEqual(len(self.jar.cookies(A)), 16)
        self.store("c16=v")
        self.assertEqual(len(self.jar.cookies(A)), 16)
        self.assertNotIn("c16", self.header())
        self.store("c0=replaced")                         # replacement allowed
        self.assertIn("c0=replaced", self.header())

    def test_expire_before_cap(self):
        self.store("old=1; Max-Age=5", *[f"c{i}=v" for i in range(15)])
        self.clock.t += 6
        self.store("new=1")
        self.assertIn("new=1", self.header())

    def test_session_cap(self):
        self.assertEqual(limits.COOKIES_PER_SESSION, 256)
        for o in range(16):
            origin = ("https", f"h{o}.example", 443)
            self.jar.store(origin, [f"c{i}=v" for i in range(16)])
        self.assertEqual(self.jar.count(), 256)
        extra = ("https", "extra.example", 443)
        self.jar.store(extra, ["x=1"])
        self.assertIsNone(self.jar.header(extra))

    def test_header_cap(self):
        big = "v" * 2000
        self.store(*[f"c{i}={big}" for i in range(4)])     # 4 x 2,003 + 3 x 2 = 8,018
        self.assertLessEqual(len(self.header()), 8192)
        self.store(f"c4={big}")
        self.assertNotIn("c4=", self.header())
        self.assertLessEqual(len(self.header()), 8192)
        self.assertEqual(limits.COOKIE_HEADER_BYTES, 8192)


if __name__ == "__main__":
    unittest.main()
