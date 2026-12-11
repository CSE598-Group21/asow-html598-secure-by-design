"""Session cookie jar.

Spec §8 "Form responses and sessions": "A successful response to an approved
same-origin HTTPS form can create or update a cookie when the grant permits
credentials, even if the request carried no cookie. Cookies are host-only and
scoped to the exact origin. The browser ignores Domain and Path, honors a
valid Max-Age ahead of a valid Expires, and keeps a cookie for the browser
session when neither is valid. An elapsed expiry removes the cookie."
Decisions Q30, Q121, Q122: RFC 6265 §5.2 parsing with validated names and
values; caps of 4 KiB per Set-Cookie field, 16 cookies per origin, 256 per
session, 8 KiB per outgoing Cookie header; expire first, then reject.
Which responses may call store() is the broker's decision (Q122).
"""
import calendar
import re
import time
from dataclasses import dataclass

from . import limits

_TOKEN = re.compile(r"[!#$%&'*+.^_`|~0-9A-Za-z-]+")
# RFC 6265 §4.1.1 cookie-octet, optionally wrapped in DQUOTE
_VALUE = re.compile(r'"?[\x21\x23-\x2B\x2D-\x3A\x3C-\x5B\x5D-\x7E]*"?')
_MAX_AGE = re.compile(r"-?[0-9]+")
_DELIM = re.compile(r"[\x09\x20-\x2F\x3B-\x40\x5B-\x60\x7B-\x7E]+")
_MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct",
           "nov", "dec"]


@dataclass
class Cookie:
    name: str
    value: str
    expires: object        # epoch seconds, or None for a session cookie


def parse_cookie_date(text):
    """RFC 6265 §5.1.1; returns epoch seconds or None."""
    found_time = day = month = year = None
    for token in _DELIM.split(text):
        if not token:
            continue
        if found_time is None:
            m = re.match(r"([0-9]{1,2}):([0-9]{1,2}):([0-9]{1,2})(?:[^0-9]|$)", token)
            if m:
                found_time = tuple(int(g) for g in m.groups())
                continue
        if day is None:
            m = re.match(r"([0-9]{1,2})(?:[^0-9]|$)", token)
            if m:
                day = int(m.group(1))
                continue
        if month is None and token[:3].lower() in _MONTHS:
            month = _MONTHS.index(token[:3].lower()) + 1
            continue
        if year is None:
            m = re.match(r"([0-9]{2,4})(?:[^0-9]|$)", token)
            if m:
                year = int(m.group(1))
                continue
    if None in (found_time, day, month, year):
        return None
    if 70 <= year <= 99:
        year += 1900
    elif 0 <= year <= 69:
        year += 2000
    hour, minute, second = found_time
    if not (1 <= day <= 31 and year >= 1601 and hour <= 23 and minute <= 59
            and second <= 59):
        return None
    if day > calendar.monthrange(year, month)[1]:
        return None                                   # the date does not exist
    return calendar.timegm((year, month, day, hour, minute, second))


def parse_set_cookie(field, now):
    """Return (name, value, expires) or None. expires < now means delete."""
    if len(field) > limits.COOKIE_FIELD_BYTES:
        return None
    parts = field.split(";")
    name, sep, value = parts[0].partition("=")
    name, value = name.strip(" \t"), value.strip(" \t")
    if not sep or not _TOKEN.fullmatch(name) or not _VALUE.fullmatch(value):
        return None
    if value.startswith('"') != value.endswith('"') or value == '"':
        return None
    max_age = expires = None
    for attr in parts[1:]:
        key, _, val = attr.partition("=")
        key, val = key.strip(" \t").lower(), val.strip(" \t")
        if key == "max-age" and _MAX_AGE.fullmatch(val):
            # R9-20: bound the value before int() and the expiry arithmetic
            # (RFC 6265bis caps cookie lifetimes at 400 days). R9-21: leading
            # zeros are not significant, so 0000 means 0 (delete) and only the
            # significant digits are converted.
            negative = val.startswith("-")
            digits = val.lstrip("-").lstrip("0") or "0"
            if len(digits) > 12:
                max_age = -1 if negative else limits.COOKIE_MAX_AGE_SECONDS
            else:
                max_age = min(-int(digits) if negative else int(digits),
                              limits.COOKIE_MAX_AGE_SECONDS)
        elif key == "expires":
            parsed = parse_cookie_date(val)
            if parsed is not None:
                expires = parsed
        # Domain, Path, Secure, HttpOnly, SameSite, others: ignored (§8, Q30)
    if max_age is not None:
        return name, value, (now - 1 if max_age <= 0 else now + max_age)
    return name, value, expires


class CookieJar:
    def __init__(self, now=time.time):
        self.now = now
        self.jar = {}          # origin -> {name: Cookie} (creation order)

    def _expire(self):
        t = self.now()
        for origin in list(self.jar):
            for name in [n for n, c in self.jar[origin].items()
                         if c.expires is not None and c.expires <= t]:
                del self.jar[origin][name]
            if not self.jar[origin]:
                del self.jar[origin]

    def count(self):
        self._expire()
        return sum(len(v) for v in self.jar.values())

    def cookies(self, origin):
        self._expire()
        return list(self.jar.get(origin, {}).values())

    def header(self, origin):
        cs = self.cookies(origin)
        return "; ".join(f"{c.name}={c.value}" for c in cs) or None

    def store(self, origin, fields):
        """Apply Set-Cookie fields for an exact origin. Returns outcomes."""
        outcomes = []
        for field in fields:
            self._expire()
            parsed = parse_set_cookie(field, self.now())
            if parsed is None:
                outcomes.append("ignored")
                continue
            name, value, expires = parsed
            bucket = self.jar.get(origin, {})
            if expires is not None and expires <= self.now():
                bucket.pop(name, None)
                if origin in self.jar and not bucket:
                    del self.jar[origin]
                outcomes.append("deleted")
                continue
            if name not in bucket and (len(bucket) >= limits.COOKIES_PER_ORIGIN
                                       or self.count() >= limits.COOKIES_PER_SESSION):
                outcomes.append("rejected")
                continue
            trial = dict(bucket)
            trial[name] = Cookie(name, value, expires)   # replacement keeps order
            size = len("; ".join(f"{c.name}={c.value}" for c in trial.values()))
            if size > limits.COOKIE_HEADER_BYTES:
                outcomes.append("rejected")
                continue
            self.jar[origin] = trial
            outcomes.append("stored")
        return outcomes
