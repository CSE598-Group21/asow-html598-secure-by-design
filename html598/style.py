"""Native style attribute rules.

Spec §7: "style accepts color, background-color, font-size, font-weight,
font-style, text-align, margin, and padding. Colors use #RRGGBB. Font size,
margin, and padding each accept a single bounded nonnegative px value. The
remaining values are normal or bold for weight, normal or italic for style,
and left, center, or right for alignment."
Decision Q19: font-size 1-128px, margin/padding 0-256px, integers with px.
Decision Q20: "prop: value" pairs separated by ";", lowercase property names,
optional trailing ";", no duplicates, hex in either case.
"""
import re

_COLOR = re.compile(r"#[0-9A-Fa-f]{6}")
_PX = re.compile(r"(0|[1-9][0-9]{0,3})px")      # R9-18: at most 4 digits before int()
_DECL = re.compile(r"([a-z-]+):[ \t]*(\S+)")


def _px(lo, hi):
    def check(v):
        m = _PX.fullmatch(v)
        return m is not None and lo <= int(m.group(1)) <= hi
    return check


def _one_of(*values):
    return lambda v: v in values


PROPERTIES = {
    "color": lambda v: _COLOR.fullmatch(v) is not None,
    "background-color": lambda v: _COLOR.fullmatch(v) is not None,
    "font-size": _px(1, 128),
    "margin": _px(0, 256),
    "padding": _px(0, 256),
    "font-weight": _one_of("normal", "bold"),
    "font-style": _one_of("normal", "italic"),
    "text-align": _one_of("left", "center", "right"),
}


class StyleError(ValueError):
    pass


def parse_style(text):
    """Return an ordered dict of validated declarations."""
    parts = text.split(";")
    if parts and parts[-1].strip() == "" and len(parts) > 1:
        parts = parts[:-1]  # optional trailing ";"
    out = {}
    for part in parts:
        m = _DECL.fullmatch(part.strip(" \t"))
        if not m:
            raise StyleError(f"malformed declaration {part.strip()!r}")
        prop, value = m.groups()
        if prop not in PROPERTIES:
            raise StyleError(f"property {prop!r} is not allowed")
        if prop in out:
            raise StyleError(f"duplicate property {prop!r}")
        if not PROPERTIES[prop](value):
            raise StyleError(f"value {value!r} is not allowed for {prop}")
        out[prop] = value
    return out
