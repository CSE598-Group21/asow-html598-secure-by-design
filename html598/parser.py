"""Strict HTML 5.98 parser.

Spec §10: "A tokenizer and stack-based tree builder enforce size and nesting
bounds and return a validated tree or an error with a source location and
reason." "The parser accepts only exact tag names on the allowlist. It
rejects invalid names without repairing them. Decoded text stays text and is
never parsed again as markup."
Spec §7 grammar:
    Document  = optional-space, root-open, node*, root-close, optional-space
    Node      = text | start-tag, node*, matching-end-tag | self-closing-tag
    Attribute = name, "=", double-quoted-value
Decisions Q8-Q21 are recorded in docs/DECISIONS.md.
"""
import re

from . import schema
from . import limits
from .ids import valid_id
from .refs import RefError, classify
from .style import StyleError, parse_style
from .tree import Element, Text

# §10 limits come from html598/limits.py (Q163).

_NAME = r"[A-Za-z][A-Za-z0-9]*"
_START = re.compile(r"<(" + _NAME + r")")
_ATTR = re.compile(r'(\s+)([A-Za-z][A-Za-z0-9_-]*)="([^"]*)"')
_TAG_END = re.compile(r"(\s*/>|>)")
_END = re.compile(r"</(" + _NAME + r")>")
_DIMENSION = re.compile(r"[1-9][0-9]{0,3}")
# Q12: exactly &lt; &amp; &quot;
_REFS = {"&lt;": "<", "&amp;": "&", "&quot;": '"'}


class ParseError(Exception):
    def __init__(self, code, reason, line, column):
        super().__init__(f"{code} at {line}:{column}: {reason}")
        self.code = code
        self.reason = reason
        self.line = line
        self.column = column


class _Parser:
    def __init__(self, text):
        self.text = text
        self.nodes = 0
        self.ids = {}
        self.caps = set()
        self.references = []  # (element, kind, target) checked after parse

    # -- locations and errors ------------------------------------------
    def where(self, pos):
        line = self.text.count("\n", 0, pos) + 1
        return line, pos - (self.text.rfind("\n", 0, pos) + 1) + 1

    def fail(self, code, reason, pos):
        raise ParseError(code, reason, *self.where(pos))

    # -- character references (§7, Q12) --------------------------------
    def decode(self, data, offset):
        out = []
        i = 0
        while True:
            j = data.find("&", i)
            if j < 0:
                out.append(data[i:])
                return "".join(out)
            out.append(data[i:j])
            for ref, char in _REFS.items():
                if data.startswith(ref, j):
                    out.append(char)
                    i = j + len(ref)
                    break
            else:
                self.fail("E_SYNTAX", "only &lt;, &amp;, and &quot; are allowed; "
                          "write a literal & as &amp;", offset + j)

    # -- tree building --------------------------------------------------
    def count_node(self, pos):
        self.nodes += 1
        if self.nodes > limits.NATIVE_MAX_NODES:
            self.fail("E_LIMIT", f"more than {limits.NATIVE_MAX_NODES} nodes", pos)

    def run(self):
        text = self.text
        pos = len(text) - len(text.lstrip())  # optional-space
        if not text.startswith("<h598", pos) or _START.match(text, pos).group(1) != "h598":
            if text.startswith("<!", pos) or text.startswith("<?", pos):
                self.fail("E_SYNTAX", "comments, DOCTYPE, and processing "
                          "instructions are not allowed", pos)
            self.fail("E_SYNTAX", "the document must start with the <h598> root", pos)
        root = None
        stack = []
        while pos < len(text):
            if root is not None and not stack:
                if text[pos:].strip():
                    self.fail("E_SYNTAX", "content after the root element", pos)
                break
            if text.startswith("<!", pos) or text.startswith("<?", pos):
                self.fail("E_SYNTAX", "comments, DOCTYPE, and processing "
                          "instructions are not allowed", pos)
            if text.startswith("</", pos):
                pos = self.end_tag(pos, stack)
            elif text.startswith("<", pos):
                node, pos = self.start_tag(pos, stack)
                if root is None:
                    root = node
            else:
                end = text.find("<", pos)
                end = len(text) if end < 0 else end
                self.text_node(text[pos:end], pos, stack[-1])
                pos = end
        if stack:
            self.fail("E_SYNTAX", f"<{stack[-1].tag}> is not closed", len(text))
        self.check_references()
        root.ids = self.ids
        return root

    def end_tag(self, pos, stack):
        m = _END.match(self.text, pos)
        if not m:
            self.fail("E_SYNTAX", "malformed end tag", pos)
        if not stack or stack[-1].tag != m.group(1):
            self.fail("E_SYNTAX", f"end tag </{m.group(1)}> does not match the "
                      "open element", pos)
        stack.pop()
        return m.end()

    def start_tag(self, pos, stack):
        text = self.text
        m = _START.match(text, pos)
        if not m:
            self.fail("E_SYNTAX", "malformed tag", pos)
        tag = m.group(1)
        if tag not in schema.ELEMENTS:
            self.fail("E_UNKNOWN_TAG", f"<{tag}> is not an HTML 5.98 element", pos)
        i = m.end()
        raw_attrs = []
        while True:
            am = _ATTR.match(text, i)
            if not am:
                break
            raw_attrs.append((am.group(2), am.group(3), am.start(3)))
            if len(raw_attrs) > limits.NATIVE_MAX_ATTRIBUTES:
                self.fail("E_LIMIT", f"more than {limits.NATIVE_MAX_ATTRIBUTES} attributes", pos)
            i = am.end()
        em = _TAG_END.match(text, i)
        if not em:
            self.fail("E_SYNTAX", f"malformed <{tag}> tag", pos)
        self_closing = em.group(1) != ">"
        line, col = self.where(pos)
        parent = stack[-1] if stack else None
        self.check_placement(tag, stack, pos)
        if (tag in schema.VOID) != self_closing:
            form = "must use" if tag in schema.VOID else "must not use"
            self.fail("E_NESTING", f"<{tag}> {form} the self-closing form", pos)
        attributes = self.attributes(tag, raw_attrs, pos)
        node = Element(tag, attributes, parent, line, col)
        self.count_node(pos)
        if len(stack) + 1 > limits.NATIVE_MAX_DEPTH:
            self.fail("E_LIMIT", f"nesting deeper than {limits.NATIVE_MAX_DEPTH}", pos)
        self.element_values(node, pos)
        if parent is not None:
            parent.children.append(node)
        if not self_closing:
            stack.append(node)
        return node, em.end()

    def text_node(self, raw, pos, parent):
        if parent.tag in schema.STRUCTURAL:
            # §7 "Formatting whitespace is allowed between children." Q21:
            # discarded formatting whitespace is not a node.
            if raw.strip():
                self.fail("E_NESTING", f"text is not allowed directly inside "
                          f"<{parent.tag}>", pos + len(raw) - len(raw.lstrip()))
            return
        self.count_node(pos)
        parent.children.append(Text(self.decode(raw, pos), parent))

    # -- §7 nesting rules, Q13-Q15 -------------------------------------
    def check_placement(self, tag, stack, pos):
        def bad(reason):
            self.fail("E_NESTING", reason, pos)

        if not stack:
            return  # the root; run() guarantees it is h598
        if tag == "h598":
            bad("<h598> may only be the document root")
        parent = stack[-1].tag
        required = schema.REQUIRED_PARENT.get(tag)
        if required and parent not in required:
            bad(f"<{tag}> must be inside {' or '.join('<%s>' % p for p in sorted(required))}")
        allowed = schema.ONLY_CHILDREN.get(parent)
        if allowed is not None and tag not in allowed:
            bad(f"<{parent}> may only contain {' or '.join('<%s>' % c for c in sorted(allowed))}")
        if parent in schema.TEXT_ONLY:
            bad(f"<{parent}> accepts text only")
        if parent in schema.INLINE_ONLY and tag not in schema.INLINE:
            bad(f"<{tag}> is not inline content and cannot be inside <{parent}>")
        ancestors = {n.tag for n in stack}
        if tag in schema.INTERACTIVE:
            for a in ("a", "button"):
                if a in ancestors:
                    bad(f"<{a}> cannot contain interactive <{tag}>")
        if tag in schema.LABEL_TARGETS and "label" in ancestors:
            # Q14/Q59: a label cannot contain an input, textarea, or button
            # at any depth.
            bad(f"<label> cannot contain <{tag}>")
        if tag == "form" and "form" in ancestors:
            bad("forms cannot nest")

    # -- §7 attribute rules --------------------------------------------
    def attributes(self, tag, raw_attrs, pos):
        allowed = schema.attributes_for(tag)
        out = {}
        for name, raw, offset in raw_attrs:
            if name in out:
                self.fail("E_DUPLICATE_ATTR", f"duplicate attribute {name!r}", pos)
            if name not in allowed:
                self.fail("E_UNKNOWN_ATTR", f"attribute {name!r} is not allowed "
                          f"on <{tag}>", pos)
            if "<" in raw:
                self.fail("E_SYNTAX", "write a literal < in an attribute as &lt;",
                          offset + raw.index("<"))
            out[name] = self.decode(raw, offset)
        return out

    def element_values(self, node, pos):
        tag, attrs = node.tag, node.attributes

        def bad(code, reason):
            self.fail(code, reason, pos)

        if tag == "h598":
            if "version" not in attrs:
                bad("E_VERSION", "the root requires version=\"5.98\"")
            if attrs["version"] != "5.98":
                bad("E_VERSION", f"unsupported version {attrs['version']!r}")
        if "id" in attrs:
            if not valid_id(attrs["id"]):
                bad("E_ATTR_VALUE", f"invalid id {attrs['id']!r}")
            if attrs["id"] in self.ids:
                bad("E_DUPLICATE_ID", f"duplicate id {attrs['id']!r}")
            self.ids[attrs["id"]] = node
        if "cap" in attrs:
            if not valid_id(attrs["cap"]):
                bad("E_ATTR_VALUE", f"invalid cap {attrs['cap']!r}")
            if attrs["cap"] in self.caps:
                bad("E_DUPLICATE_CAP", f"cap {attrs['cap']!r} is used by another form")
            self.caps.add(attrs["cap"])
        if "name" in attrs and not valid_id(attrs["name"]):
            # Q63: name follows the id/cap syntax and 64-character limit.
            bad("E_ATTR_VALUE", f"invalid name {attrs['name']!r}")
        if "style" in attrs:
            try:
                node.style = parse_style(attrs["style"])
            except StyleError as e:
                bad("E_STYLE", str(e))
        if tag == "input" and attrs.get("type", "text") not in ("text", "password"):
            bad("E_ATTR_VALUE", f"input type {attrs['type']!r} is not allowed; "
                "types are text and password (hidden inputs are rejected)")
        if tag == "button" and attrs.get("type", "button") not in ("button", "submit"):
            bad("E_ATTR_VALUE", f"button type {attrs['type']!r} is not allowed")
        for dim in ("width", "height"):
            if tag == "img" and dim in attrs:
                v = attrs[dim]
                if not (_DIMENSION.fullmatch(v) and int(v) <= 4096):
                    bad("E_ATTR_VALUE", f"{dim} must be an integer from 1 to 4096")
        for name in ("href", "src"):
            if name in attrs:
                try:
                    kind, target = classify(attrs[name], allow_fragment=(name == "href"))
                except RefError as e:
                    bad("E_URL", f"{name}: {e}")
                if kind == "fragment":
                    self.references.append((node, "fragment", target))
        if tag == "label" and "for" in attrs:
            self.references.append((node, "for", attrs["for"]))

    def check_references(self):
        # Q17: same-document targets are checked after the full document.
        for node, kind, target in self.references:
            what = "label for" if kind == "for" else "fragment"
            if target not in self.ids:
                raise ParseError("E_REFERENCE", f"{what} target {target!r} does "
                                 "not exist", node.line, node.column)
            if kind == "for" and self.ids[target].tag not in schema.LABEL_TARGETS:
                # §7 "for identifies a control"; Q58: input, textarea, button.
                raise ParseError("E_REFERENCE", f"label for target {target!r} is "
                                 f"<{self.ids[target].tag}>, not a control",
                                 node.line, node.column)


def parse(source):
    """Parse .h598 bytes into a validated tree rooted at the h598 element."""
    if len(source) > limits.NATIVE_DOCUMENT_BYTES:
        # §10: "The browser checks bounds before expensive work"
        raise ParseError("E_LIMIT", f"document is {len(source)} bytes; the limit "
                         f"is {limits.NATIVE_DOCUMENT_BYTES}", 1, 1)
    if source.startswith(b"\xef\xbb\xbf"):
        raise ParseError("E_SYNTAX", "a byte order mark is not allowed", 1, 1)
    try:
        text = source.decode("utf-8")
    except UnicodeDecodeError as e:
        raise ParseError("E_SYNTAX", "document is not valid UTF-8", 1, e.start + 1)
    # Q11/Q62: CRLF and lone CR both become LF.
    return _Parser(text.replace("\r\n", "\n").replace("\r", "\n")).run()
