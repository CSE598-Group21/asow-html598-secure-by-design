"""Portable bundle file names (Decision Q178 step 5).

A bundle path is accepted only if every component means the same file on
Windows, Linux and macOS. Windows would read some names as something else:
a device (CON, NUL, COM1, ...), a drive or an alternate data stream (":"),
or a different file (a trailing dot or space is dropped). These names, and
the characters Windows forbids in file names, are rejected on every OS so a
bundle behaves the same everywhere.
"""
import re

_FORBIDDEN = set('<>:"|?*\\')
_RESERVED = re.compile(r"(con|prn|aux|nul|conin\$|conout\$|(com|lpt)[1-9\u00b9\u00b2\u00b3])",
                       re.IGNORECASE)


def component_problem(name):
    """Why one path component is not portable, or None."""
    if name in (".", ".."):
        return None
    if not name:
        return "empty path segment"
    if any(0xD800 <= ord(c) <= 0xDFFF for c in name):         # R9-18: lone surrogates
        return f"{name!r} is not valid Unicode"
    if any(c in _FORBIDDEN or ord(c) < 0x20 or ord(c) == 0x7F for c in name):
        return f"{name!r} contains a character that is not allowed in file names"
    if name[-1] in ". ":
        return f"{name!r} ends with a dot or a space"
    if _RESERVED.fullmatch(name.split(".", 1)[0].rstrip(" ")):
        return f"{name!r} is a reserved device name"
    return None


def path_problem(path):
    """Why a "/"-separated relative path is not portable, or None."""
    for name in path.split("/"):
        problem = component_problem(name)
        if problem:
            return problem
    return None


def inside(root, target):
    """True if target is root or below it. Paths on different drives
    (Windows) are never inside: os.path.commonpath raises ValueError."""
    import os
    try:
        return os.path.commonpath([root, target]) == root
    except ValueError:
        return False
