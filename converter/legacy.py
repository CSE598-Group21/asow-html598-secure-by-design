"""Legacy HTML parsing: html5lib when installed, standard-library fallback.

Spec §13: "The converter passes legacy file bytes to html5lib when
installed. Its standard-library fallback reports simpler recovery and
handles common encodings, including Windows-1252."
Decisions Q45 (changed): BOM first, then --encoding, then parser detection;
the encoding actually used is reported. Q145: stdlib recovery rules.
Both parsers produce the same small tree: LNode(tag, attrs, children, line)
and str text children. Comments, DOCTYPE and PIs are dropped (Q157).
"""
import codecs
import re
from html.parser import HTMLParser


class LNode:
    __slots__ = ("tag", "attrs", "children", "line")

    def __init__(self, tag, attrs=None, line=None):
        self.tag = tag
        self.attrs = attrs or {}
        self.children = []
        self.line = line


class EncodingError(ValueError):
    pass


_BOMS = ((codecs.BOM_UTF8, "utf-8"), (codecs.BOM_UTF16_LE, "utf-16-le"),
         (codecs.BOM_UTF16_BE, "utf-16-be"))
_META = re.compile(rb"""<meta[^>]*?charset\s*=\s*["']?\s*([A-Za-z0-9._:-]+)""", re.I)


def sniff_bom(data):
    for bom, name in _BOMS:
        if data.startswith(bom):
            return name, len(bom)
    return None, 0


def canonical_encoding(label):
    """WHATWG-style label -> codec name (latin-1/ascii mean windows-1252)."""
    try:
        name = codecs.lookup(label).name
    except LookupError:
        raise EncodingError(f"unknown encoding {label!r}") from None
    if name in ("latin-1", "iso8859-1", "ascii", "cp1252"):
        return "windows-1252"
    return {"utf-8": "utf-8"}.get(name, name)


def _codec(name):
    return "cp1252" if name == "windows-1252" else name


# -- html5lib path -----------------------------------------------------------
def parse_html5lib(data, override=None):
    import html5lib
    bom, _ = sniff_bom(data)
    p = html5lib.HTMLParser(tree=html5lib.getTreeBuilder("etree"), namespaceHTMLElements=False)
    doc = p.parse(data, override_encoding=override, useChardet=False)
    name = canonical_encoding(p.documentEncoding or "utf-8")
    source = "bom" if bom else ("override" if override else "html5lib")
    root = LNode("#document")
    _from_etree(doc, root)
    return root, {"name": name, "source": source}



def _from_etree(el, parent):
    """Iterative etree -> LNode copy (legacy nesting depth is unbounded)."""
    stack = [(el, parent)]
    while stack:
        item, target = stack.pop()
        if isinstance(item, str):
            target.children.append(item)
            continue
        if not isinstance(item.tag, str):            # comments / PIs
            continue
        node = LNode(item.tag.lower(), {k.lower(): v for k, v in item.attrib.items()})
        target.children.append(node)
        work = []
        if item.text:
            work.append(item.text)
        for child in item:
            work.append(child)
            if child.tail:
                work.append(child.tail)
        stack.extend((w, node) for w in reversed(work))


# -- standard-library path ---------------------------------------------------
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta",
        "param", "source", "track", "wbr", "frame", "keygen"}
_CLOSES_P = {"address", "article", "aside", "blockquote", "details", "div", "dl", "fieldset",
             "figcaption", "figure", "footer", "form", "h1", "h2", "h3", "h4", "h5", "h6",
             "header", "hr", "main", "menu", "nav", "ol", "p", "pre", "section", "table", "ul"}
_IMPLIED = {"li": ({"li"}, {"ul", "ol", "menu"}), "dt": ({"dt", "dd"}, {"dl"}),
            "dd": ({"dt", "dd"}, {"dl"}), "tr": ({"tr", "td", "th"}, {"table"}),
            "td": ({"td", "th"}, {"tr", "table"}), "th": ({"td", "th"}, {"tr", "table"}),
            "option": ({"option"}, {"select"})}


class _Builder(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = LNode("#document")
        self.stack = [self.root]

    def _close_until(self, tags, stop):
        for i in range(len(self.stack) - 1, 0, -1):
            t = self.stack[i].tag
            if t in stop:
                return
            if t in tags:
                del self.stack[i:]
                return

    def handle_starttag(self, tag, attrs):
        if tag in _CLOSES_P:
            self._close_until({"p"}, {"button", "table", "td", "th", "li"})
        if tag in _IMPLIED:
            closes, stop = _IMPLIED[tag]
            self._close_until(closes, stop)
        node = LNode(tag, {}, self.getpos()[0])
        for k, v in attrs:
            node.attrs.setdefault(k.lower(), v if v is not None else "")
        self.stack[-1].children.append(node)
        if tag not in VOID:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID and self.stack[-1].tag == tag:
            self.stack.pop()

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                return                         # stray end tags are ignored

    def handle_data(self, data):
        self.stack[-1].children.append(data)


def detect_stdlib(data, override=None):
    """Q45: BOM, then override, then meta prescan, UTF-8, Windows-1252."""
    bom, skip = sniff_bom(data)
    if bom:
        return bom, "bom", skip
    if override:
        return canonical_encoding(override), "override", 0
    m = _META.search(data[:1024])
    if m:
        try:
            return canonical_encoding(m.group(1).decode("ascii")), "meta", 0
        except EncodingError:
            pass
    try:
        data.decode("utf-8")
        return "utf-8", "utf-8", 0
    except UnicodeDecodeError:
        return "windows-1252", "windows-1252", 0


def parse_stdlib(data, override=None):
    name, source, skip = detect_stdlib(data, override)
    text = data[skip:].decode(_codec(name), errors="replace")
    b = _Builder()
    b.feed(text.replace("\r\n", "\n").replace("\r", "\n"))
    b.close()
    return b.root, {"name": name, "source": source}
