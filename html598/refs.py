"""Syntax classification of href/src values (Stage 2).

Spec §7: a "Allow a fragment, a contained bundle path, or an HTTPS
destination"; img "Source is a contained bundle path or HTTPS". Spec §7:
"Native documents have no ... executable URL schemes". Spec §8: "The native
parser ... checks links after entity decoding and URL normalization."

Decision Q18: the parser checks syntax only; containment and the .h598
extension are checked at navigation/load time. Full HTTPS canonicalization
(§8 "Network URL matching") arrives in Stage 4 and will be called from here.
"""
import re

from .ids import valid_id
from .url import URLError, canonicalize

_SCHEME = re.compile(r"^([A-Za-z][A-Za-z0-9+.-]*):")


class RefError(ValueError):
    pass


def classify(value, allow_fragment):
    """Return ("fragment", id) | ("https", value) | ("bundle", value)."""
    if not value:
        raise RefError("empty reference")
    # §8 rejects "backslashes, spaces, control characters"
    if any(c <= " " or c == "\x7f" or c == "\\" for c in value):
        raise RefError("reference contains a space, control character, or backslash")
    if value.startswith("#"):
        if not allow_fragment:
            raise RefError("a fragment is not an allowed image source")
        if not valid_id(value[1:]):
            raise RefError("fragment does not name a valid ID")
        return "fragment", value[1:]
    m = _SCHEME.match(value)
    if m:
        if m.group(1).lower() != "https":
            raise RefError(f"scheme {m.group(1)!r} is not allowed; only HTTPS")
        if not value[len(m.group(0)):].startswith("//"):
            raise RefError("HTTPS reference has no host")
        # Q98/§8: "checks links after entity decoding and URL normalization"
        try:
            canonicalize(value)
        except URLError as e:
            raise RefError(str(e)) from None
        return "https", value
    if value.startswith("//"):
        raise RefError("scheme-relative reference is not a bundle path or HTTPS URL")
    first_segment = re.split(r"[/?#]", value, maxsplit=1)[0]
    if ":" in first_segment:
        # RFC 3986 §4.2: a relative path's first segment has no colon; this
        # also catches decoded forms such as "javascript&:x".
        raise RefError("colon in the first path segment")
    return "bundle", value
