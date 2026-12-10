"""HTML 5.1 -> HTML 5.98 converter.

Spec §13 "HTML 5.1 to HTML 5.98 Converter Design" and "Output invariant":
"Every successfully read input yields a page that passes the native parser
when the output can be written. The converter serializes and validates the
mapped tree. If validation fails, it simplifies invalid structures and
attributes and checks the result again. As a fallback, it normalizes and
escapes visible text and truncates it to the limits in Section 10. It
validates the text-only page and uses a fixed, valid diagnostic page when it
cannot recover usable content. The report records losses, truncations, and
fallback choices. Read and write errors remain operational failures."
Spec §10: "Legacy source, 4 MiB, with diagnostic output if the input exceeds
the limit." Decisions Q44-Q51, Q144-Q159 (docs/DECISIONS.md).
"""
from dataclasses import dataclass

from html598.parser import ParseError, parse
from html598 import limits
from html598.tree import Element, Text

from . import serialize
from .legacy import EncodingError, canonical_encoding, parse_html5lib, parse_stdlib
from .mapper import Context, map_button_types, map_document
from .repair import check_references, flatten_legacy, repair

DIAGNOSTIC_PAGE = (b'<h598 version="5.98" title="Conversion failed"><p>The converter could '
                   b'not recover usable content from this page.</p></h598>\n')


class ConversionError(Exception):
    """Configuration errors (unknown encoding, missing html5lib)."""


@dataclass
class Conversion:
    output: bytes
    report: dict


def html5lib_available():
    try:
        import html5lib  # noqa: F401
    except ImportError:
        return False
    return True


def _validate(stage, data):
    """Every page is validated with the native parser before it is used."""
    parse(data)


def _finish(root, ctx):
    """Truncate to §10 limits, recheck references, serialize."""
    if root.attributes.get("title") and len(root.attributes["title"]) > limits.CONVERTER_TITLE_CHARS:
        root.attributes["title"] = root.attributes["title"][:limits.CONVERTER_TITLE_CHARS]
        ctx.change("C_OUTPUT_TRUNCATED", part="title", limit=limits.CONVERTER_TITLE_CHARS)
    check_references(root, ctx)
    cut = serialize.truncate(root)
    if cut is not None:
        ctx.change("C_OUTPUT_TRUNCATED", part="content", limit_bytes=limits.NATIVE_DOCUMENT_BYTES,
                   limit_nodes=limits.NATIVE_MAX_NODES)
        root = cut
        check_references(root, ctx)               # Q156: recheck after truncation
    return serialize.serialize(root)


def _simplified(root):
    """Q155: one simplification pass — blocks become div, inline content
    becomes its text, attributes are removed."""
    new = Element("h598", {"version": "5.98"})
    if "title" in root.attributes:
        new.attributes["title"] = root.attributes["title"]
    stack = [(c, new) for c in reversed(root.children)]
    from html598 import schema
    while stack:
        n, parent = stack.pop()
        if isinstance(n, Text):
            if parent.children and isinstance(parent.children[-1], Text):
                parent.children[-1] = Text(parent.children[-1].text + n.text, parent)
            else:
                parent.children.append(Text(n.text, parent))
        elif n.tag in schema.INLINE or n.tag in ("tr", "td", "th", "li"):
            if n.tag == "img" and n.attributes.get("alt"):
                stack.append((Text(n.attributes["alt"]), parent))
            elif n.tag not in ("input", "textarea"):
                stack.extend((c, parent) for c in reversed(n.children))
        else:
            div = Element("div", {}, parent)
            parent.children.append(div)
            stack.extend((c, div) for c in reversed(n.children))
    return new


def _text_only(root):
    """Q156 changed: built from already filtered (mapped) content."""
    from html598 import schema
    new = Element("h598", {"version": "5.98"})
    if "title" in root.attributes:
        new.attributes["title"] = root.attributes["title"]
    paragraphs, current = [], []
    stack = [root]
    while stack:
        n = stack.pop()
        if n == "BREAK":
            if current:
                paragraphs.append(" ".join(" ".join(current).split()))
                current = []
            continue
        if isinstance(n, Text):
            current.append(n.text)
        elif n.tag in schema.INLINE:
            stack.extend(reversed(n.children))
        else:
            stack.append("BREAK")
            stack.extend(reversed(n.children))
            stack.append("BREAK")
    if current:
        paragraphs.append(" ".join(" ".join(current).split()))
    for text in paragraphs:
        if text:
            p = Element("p", {}, new)
            p.children = [Text(text, p)]
            new.children.append(p)
    return new


def convert_document(data, parser="auto", encoding=None, source_url=None, input_path=None,
                     output_path=None, bundle_root=None):
    if parser not in ("auto", "html5lib", "stdlib"):
        raise ConversionError(f"unknown parser {parser!r}")
    if encoding is not None:
        try:
            canonical_encoding(encoding)
        except EncodingError as e:
            raise ConversionError(str(e)) from None
    use = parser
    if parser == "auto":
        use = "html5lib" if html5lib_available() else "stdlib"
    elif parser == "html5lib" and not html5lib_available():
        raise ConversionError("--parser html5lib was requested but html5lib is not installed "
                              "(pip install -r requirements-converter.txt)")
    ctx = Context(source_url, input_path, output_path, bundle_root)
    if len(data) > limits.LEGACY_SOURCE_BYTES:
        ctx.change("C_INPUT_TRUNCATED", bytes=len(data), limit=limits.LEGACY_SOURCE_BYTES)
        data = data[:limits.LEGACY_SOURCE_BYTES]
    if use == "html5lib":
        lroot, enc = parse_html5lib(data, encoding)
    else:
        lroot, enc = parse_stdlib(data, encoding)
        ctx.change("C_PARSER_FALLBACK", detail="standard-library parser; simpler error recovery")
    ctx.change("C_ENCODING", name=enc["name"], source=enc["source"])
    flatten_legacy(lroot, ctx)             # limits.CONVERTER_LEGACY_DEPTH (R7-3)
    mapped = map_document(lroot, ctx)
    map_button_types(mapped)
    repair(mapped, ctx)
    ctx.flush_counts()
    fallback = "none"
    try:
        output = _finish(mapped, ctx)
        _validate("mapped", output)
    except (ParseError, RecursionError):
        try:
            fallback = "simplified"
            ctx.change("C_FALLBACK", pass_="simplified")
            output = _finish(_simplified(mapped), ctx)
            _validate("simplified", output)
        except (ParseError, RecursionError):
            try:
                fallback = "text-only"
                ctx.change("C_FALLBACK", pass_="text-only")
                output = _finish(_text_only(mapped), ctx)
                _validate("text-only", output)
            except (ParseError, RecursionError):
                fallback = "diagnostic"
                ctx.change("C_FALLBACK", pass_="diagnostic")
                output = DIAGNOSTIC_PAGE
                parse(output)
    summary = {}
    for c in ctx.changes:
        summary[c["code"]] = summary.get(c["code"], 0) + 1
    report = {"input": input_path, "output": output_path, "parser": use, "encoding": enc,
              "fallback": fallback, "changes": ctx.changes, "summary": summary}
    return Conversion(output, report)


def convert(source):
    """Stage 1 interface: legacy bytes -> validated .h598 bytes."""
    return convert_document(source).output


__all__ = ["convert", "convert_document", "Conversion", "ConversionError", "DIAGNOSTIC_PAGE",
           "ParseError", "html5lib_available", "serialize"]
