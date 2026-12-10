"""ID and cap syntax. Decision Q16: [A-Za-z][A-Za-z0-9_-]*, at most 64."""
import re

_ID = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,63}")


def valid_id(value):
    return _ID.fullmatch(value) is not None
