"""Canonical HTTPS URLs for authorization and transport.

Spec §8 "Network URL matching": "The browser resolves relative references
first and uses one canonical HTTPS URL for authorization and transport. It
lowercases the scheme and DNS host, omits port 443, uses / for an empty path,
and removes fragments from the request and policy key. ... It accepts ASCII
DNS names, including valid already-encoded IDNA names, and rejects raw
Unicode hosts, IP literals, trailing dots in hosts, user information, invalid
ports, backslashes, spaces, control characters, and malformed percent
escapes. In the path, it uppercases percent escapes, decodes only unreserved
characters, rejects encoded path separators, and removes dot segments. It
preserves the exact query and parameter order for policy matching."

Decisions Q92-Q98, Q35a-Q35f (docs/DECISIONS.md): urlsplit separates the
components; the raw reference is validated first, because urlsplit silently
strips tabs, newlines and surrounding spaces. The resolved URL is validated
again. IDNA2008 validation uses the pinned idna package.
"""
import re
import string
from urllib.parse import urlsplit

import idna

UNRESERVED = frozenset(string.ascii_letters + string.digits + "-._~")
# RFC 3986 §2: unreserved, gen-delims minus "[" "]" (IP literals are
# rejected), sub-delims, and "%" for escapes.
ALLOWED = UNRESERVED | frozenset(":/?#@!$&'()*+,;=%")
_ESCAPE = re.compile(r"%[0-9A-Fa-f]{2}")
_LABEL = re.compile(r"[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?")
_PORT = re.compile(r"[1-9][0-9]{0,4}")
_NUMBER = re.compile(r"[0-9]+|0x[0-9a-f]*")


class URLError(ValueError):
    pass


def _check_characters(ref):
    for i, ch in enumerate(ref):
        if ch == "\\":
            raise URLError(f"backslash at position {i}")
        if ord(ch) <= 0x20 or ord(ch) == 0x7F:
            raise URLError(f"space or control character at position {i}")
        if ord(ch) > 0x7E:
            raise URLError(f"non-ASCII character {ch!r} at position {i}")
        if ch not in ALLOWED:
            raise URLError(f"character {ch!r} is not allowed in a URL")
    for m in re.finditer("%", ref):
        if not _ESCAPE.match(ref, m.start()):
            raise URLError(f"malformed percent escape at position {m.start()}")


def _split(ref):
    """urlsplit plus the query/fragment presence that urlsplit drops."""
    before_fragment, has_fragment, _ = ref.partition("#")
    has_query = "?" in before_fragment
    parts = urlsplit(ref, allow_fragments=True)
    return parts, has_query, bool(has_fragment)


def _host(netloc):
    if "@" in netloc:
        raise URLError("user information is not allowed")
    host, sep, port = netloc.rpartition(":") if ":" in netloc else (netloc, "", "")
    if sep:
        if not _PORT.fullmatch(port) or int(port) > 65535:
            raise URLError(f"invalid port {port!r}")
        port = int(port)
    else:
        port = 443
    if ":" in host:
        raise URLError("invalid port or IP literal")
    if not host:
        raise URLError("empty host")
    if host.endswith("."):
        raise URLError("trailing dot in host")
    if "%" in host:
        raise URLError("percent escapes are not allowed in hosts")
    host = host.lower()
    if len(host) > 253:
        raise URLError("host longer than 253 characters")
    labels = host.split(".")
    if _NUMBER.fullmatch(labels[-1]):
        raise URLError("IP literals are not allowed")             # Q35b
    if len(labels) < 2:
        raise URLError("host must contain at least one dot")     # Q94
    for label in labels:
        if not _LABEL.fullmatch(label):
            raise URLError(f"invalid DNS label {label!r}")
        if label.startswith("xn--"):
            try:
                idna.decode(label)                               # Q35a IDNA2008
            except (idna.IDNAError, UnicodeError) as e:
                raise URLError(f"invalid IDNA label {label!r}: {e}") from None
    return host, port


def _normalize_path(path):
    segments = []
    for seg in path.split("/"):
        out = []
        i = 0
        while i < len(seg):
            if seg[i] == "%":
                code = seg[i + 1:i + 3].upper()
                if code in ("2F", "5C"):
                    raise URLError("encoded path separators are not allowed")
                ch = chr(int(code, 16))
                out.append(ch if ch in UNRESERVED else "%" + code)
                i += 3
            else:
                out.append(seg[i])
                i += 1
        segments.append("".join(out))
    return remove_dot_segments("/".join(segments))


def remove_dot_segments(path):
    """RFC 3986 §5.2.4."""
    out = []
    segments = path.split("/")
    for i, seg in enumerate(segments):
        last = i == len(segments) - 1
        if seg == ".":
            if last:
                out.append("")
        elif seg == "..":
            if len(out) > 1:
                out.pop()
            if last:
                out.append("")
        else:
            out.append(seg)
    result = "/".join(out)
    if path.startswith("/") and not result.startswith("/"):
        result = "/" + result
    return result


def _merge(base_path, ref_path):
    """RFC 3986 §5.2.3 for a base with an authority."""
    if not base_path:
        return "/" + ref_path
    return base_path[:base_path.rfind("/") + 1] + ref_path


def canonicalize(ref, base=None):
    """Return the canonical HTTPS URL for ref (resolved against base)."""
    if not isinstance(ref, str):
        raise URLError("URL must be a string")
    _check_characters(ref)                          # Q93: before resolution
    parts, has_query, _ = _split(ref)
    scheme = parts.scheme.lower()
    if scheme:
        if scheme != "https":
            raise URLError(f"scheme {scheme!r} is not allowed; only HTTPS")
        if not ref[len(scheme) + 1:].startswith("//"):
            raise URLError("HTTPS URL has no host")
        netloc, path, query = parts.netloc, parts.path, parts.query
    else:
        if base is None:
            raise URLError("relative reference without a base URL")
        bparts, bquery_present, _ = _split(base)
        if ref.startswith("//"):
            netloc, path, query = parts.netloc, parts.path, parts.query
        else:
            netloc = bparts.netloc
            if parts.path == "":
                path = bparts.path
                if has_query:
                    query = parts.query
                else:
                    query, has_query = bparts.query, bquery_present
            else:
                path = parts.path if parts.path.startswith("/") else _merge(bparts.path, parts.path)
                query = parts.query
    host, port = _host(netloc)                     # Q93: resolved URL checked
    path = _normalize_path(path) if path else "/"
    if not path.startswith("/"):
        path = "/" + path
    url = "https://" + host + ("" if port == 443 else f":{port}") + path
    if has_query:
        url += "?" + query                          # Q35f: exact, empty "?" kept
    return url


def origin(url):
    """(scheme, host, port) of a canonical URL. Spec §4: "An origin is the
    URL's scheme, host, and effective port." """
    parts = urlsplit(canonicalize(url))
    host, port = _host(parts.netloc)
    return ("https", host, port)
