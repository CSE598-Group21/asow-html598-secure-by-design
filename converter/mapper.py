"""Legacy tree -> native HTML 5.98 tree (before container repair).

Spec §13: "The converter extracts the title, unwraps html and body, and
turns table section wrappers into rows. It keeps visible text and supported
descendants of unsupported passive elements in document order." "IDs and
legacy mappings", "Styles and resources", "Active content".
Decisions Q47-Q51, Q146-Q154 (docs/DECISIONS.md).
"""
import os
import re
from urllib.parse import urljoin

from html598.paths import inside, path_problem
from html598 import schema
from html598.ids import valid_id
from html598.refs import RefError, classify
from html598.tree import Element, Text
from html598.url import URLError, canonicalize

from .css import normalize_style
from .legacy import LNode

EMBEDS = {"iframe", "frame", "frameset", "object", "embed", "applet", "video", "audio",
          "canvas", "svg", "math", "portal", "noembed"}
DROP = {"template", "colgroup", "col", "source", "track", "param", "area", "datalist",
        "wbr", "keygen", "base", "meta", "title"}
UNWRAP = {"thead", "tbody", "tfoot", "picture", "map", "noscript", "u", "s", "small", "big",
          "mark", "abbr", "acronym", "cite", "q", "time", "font", "var", "kbd", "samp", "dfn",
          "ins", "del", "bdi", "bdo", "data", "tt", "strike", "nobr", "ruby", "rb", "rt", "rp",
          "rtc", "output", "meter", "progress", "blink", "marquee", "option", "optgroup",
          "slot", "html", "body"}
RENAME = {"dl": "div", "dt": "div", "dd": "div", "sup": "span", "sub": "span",
          "figure": "section", "figcaption": "p", "menu": "ul", "dir": "ul", "center": "div",
          "address": "div", "details": "div", "summary": "div", "fieldset": "div",
          "legend": "div", "hgroup": "div", "search": "div", "dialog": "div",
          "caption": "p"}
PRESENTATIONAL = {"align", "bgcolor", "color", "border", "width", "height", "valign",
                  "cellpadding", "cellspacing", "face", "size", "background", "nowrap",
                  "hspace", "vspace", "frame", "rules", "clear", "noshade"}
FORM_DESTINATION = {"action", "method", "enctype", "target", "novalidate", "accept-charset"}
TEXT_INPUT_TYPES = {"email", "search", "tel", "url", "number", "date", "datetime-local",
                    "month", "week", "time", "color", "range", "datetime"}
EXECUTABLE = {"javascript", "vbscript"}
_SCHEME = re.compile(r"^([A-Za-z][A-Za-z0-9+.-]*):")


def sanitize_url(value):
    """Q146: diagnostics never include queries or script bodies."""
    m = _SCHEME.match(value.strip())
    if m and m.group(1).lower() in EXECUTABLE | {"data"}:
        return m.group(1).lower() + ":"
    return value.strip().split("?", 1)[0].split("#", 1)[0]


class Context:
    def __init__(self, source_url=None, input_path=None, output_path=None, bundle_root=None):
        self.changes = []
        self.counters = {}
        self.ids = set()
        self.title = None
        self.source_url = source_url
        cwd = os.getcwd()
        self.input_path = os.path.realpath(input_path) if input_path else None
        self.input_dir = os.path.dirname(self.input_path) if input_path else cwd
        self.output_path = os.path.realpath(output_path) if output_path else None
        self.output_dir = os.path.dirname(self.output_path) if output_path else cwd
        self.bundle_root = os.path.realpath(bundle_root or self.output_dir)

    def change(self, code, **detail):
        self.changes.append({"code": code, **detail})

    def count(self, code, key, value):
        k = (code, key, value)
        self.counters[k] = self.counters.get(k, 0) + 1

    def flush_counts(self):
        for (code, key, value), n in self.counters.items():
            self.changes.append({"code": code, key: value, "count": n})
        self.counters = {}


def _text_of(node):
    out = []
    stack = [node]
    while stack:
        n = stack.pop()
        if isinstance(n, str):
            out.append(n)
        else:
            stack.extend(reversed(n.children))
    return "".join(out)


def _collapse(text):
    return " ".join(text.split())


# -- URLs (Q153, Q51, R4-5, R5-2) ------------------------------------------
def resolve_url(value, kind, ctx):
    """Return (new value, None) or (None, reason)."""
    v = value.strip(" \t\n\f\r")
    if not v:
        return None, "empty"
    if v.startswith("#"):
        if kind == "href" and valid_id(v[1:]):
            return v, None
        return None, "invalid fragment"
    m = _SCHEME.match(v)
    if m:
        scheme = m.group(1).lower()
        if scheme == "https":
            return _https(v, kind)
        if scheme == "http":
            return None, "http"
        if scheme in EXECUTABLE:
            return None, "executable"
        return None, "unsupported scheme"
    if ctx.source_url:
        resolved = urljoin(ctx.source_url, v)
        scheme = resolved.split(":", 1)[0].lower()
        if scheme == "https":
            return _https(resolved, kind)
        return None, "http" if scheme == "http" else "unsupported scheme"
    if v.startswith("//"):
        return None, "unsupported scheme"
    path, _, fragment = v.partition("#")
    if "?" in path:
        return None, "query string"
    if path.startswith("/"):
        return None, "absolute path"
    if path_problem(path):                        # Q178: same names on every OS
        return None, "not a portable file name"
    target = os.path.realpath(os.path.join(ctx.input_dir, path))
    root = ctx.bundle_root
    if target == root or not inside(root, target):
        return None, "outside the bundle"
    if kind == "href":
        lower = target.lower()
        if lower.endswith((".html", ".htm")):
            counterpart = os.path.splitext(target)[0] + ".h598"
            if ctx.input_path and target == ctx.input_path and ctx.output_path:
                counterpart = ctx.output_path
            real = os.path.realpath(counterpart)
            if inside(root, real) and (os.path.isfile(real) or real == ctx.output_path):
                target = real
            else:
                return None, "no converted .h598 counterpart"
        elif not lower.endswith(".h598"):
            return None, "not an .h598 document"
    rel = os.path.relpath(target, ctx.output_dir).replace(os.sep, "/")
    if kind == "href" and fragment and valid_id(fragment):
        rel += "#" + fragment
    try:
        if classify(rel, allow_fragment=(kind == "href"))[0] != "bundle":
            return None, "unsupported characters"
    except RefError:
        return None, "unsupported characters"
    return rel, None


def _https(url, kind):
    base, _, fragment = url.partition("#")
    try:
        canonical = canonicalize(base)
    except URLError:
        return None, "invalid https"
    if kind == "href" and fragment:
        try:
            canonicalize(canonical + "#" + fragment)
            canonical += "#" + fragment
        except URLError:
            pass
    return canonical, None


# -- mapping ---------------------------------------------------------------
def map_document(lroot, ctx):
    root = Element("h598", {"version": "5.98"})
    for child in lroot.children:
        _append(root, map_node(child, ctx, head=False))
    ctx.flush_counts()
    if ctx.title:
        root.attributes["title"] = ctx.title
    return root


def _append(parent, nodes):
    for n in nodes:
        n.parent = parent
        parent.children.append(n)


def _children(node, ctx, head):
    out = []
    for c in node.children:
        out.extend(map_node(c, ctx, head))
    return out


def map_node(n, ctx, head=False):
    if isinstance(n, str):
        return [] if head else [Text(n)]
    tag = n.tag
    if tag == "head":
        return _children(n, ctx, head=True)
    if tag == "title":
        if ctx.title is None:
            ctx.title = _collapse(_text_of(n))
        return []
    if tag == "script":
        ctx.change("C_SCRIPT_REMOVED", element="script", line=n.line)       # no body (Q146)
        return []
    if tag == "style":
        ctx.change("C_STYLESHEET_REMOVED", element="style", line=n.line)
        return []
    if tag == "link":
        if "stylesheet" in n.attrs.get("rel", "").lower().split():
            ctx.change("C_STYLESHEET_REMOVED", element="link",
                       href=sanitize_url(n.attrs.get("href", "")))
        return []
    if head:
        if tag == "noscript":
            return _children(n, ctx, head=True)
        return []                                    # non-display head content
    if tag in DROP:
        return []
    if tag in EMBEDS:
        ctx.change("C_EMBED_REPLACED", element=tag, line=n.line)
        return [Text(f"[embedded content removed: {tag}]")]
    if tag == "input":
        return _input(n, ctx)
    if tag == "select":
        options = [c for c in _walk_l(n) if c.tag == "option"]
        labels = [("*" if "selected" in o.attrs else "") +
                  _collapse(o.attrs.get("label") or _text_of(o)) for o in options]
        ctx.count("C_CONTROL_MAPPED", "from", "select")
        return [Text("[" + " | ".join(labels) + "]")]
    if tag == "img":
        return _img(n, ctx)
    if tag == "table":
        captions = [c for c in n.children if isinstance(c, LNode) and c.tag == "caption"]
        others = LNode("table", n.attrs, n.line)
        others.children = [c for c in n.children if c not in captions]
        out = []
        for cap in captions:
            out.extend(_element(cap, "p", ctx))
            ctx.count("C_ELEMENT_MAPPED", "from", "caption")
        return out + _element(others, "table", ctx)
    if tag in UNWRAP or (tag not in schema.ELEMENTS and tag not in RENAME):
        if tag not in ("html", "body", "thead", "tbody", "tfoot"):
            ctx.count("C_ELEMENT_UNWRAPPED", "element", tag)
        return _children(n, ctx, head)
    if tag in RENAME:
        ctx.count("C_ELEMENT_MAPPED", "from", tag)
        return _element(n, RENAME[tag], ctx)
    if tag == "h598":
        ctx.count("C_ELEMENT_UNWRAPPED", "element", tag)
        return _children(n, ctx, head)
    return _element(n, tag, ctx)


def _walk_l(node):
    stack = [node]
    while stack:
        n = stack.pop()
        if isinstance(n, LNode):
            yield n
            stack.extend(reversed(n.children))


def _element(n, tag, ctx, extra=None):
    attrs = _attributes(n, tag, ctx)
    if extra:
        attrs.update(extra)
    if tag == "a" and "href" not in attrs:
        tag = "span"
        attrs.pop("href", None)
    el = Element(tag, attrs)
    if attrs.get("style"):
        from html598.style import parse_style
        el.style = parse_style(attrs["style"])
    if tag == "textarea":
        _append(el, [Text(_text_of(n))])
    elif tag not in schema.VOID:
        _append(el, _children(n, ctx, False))
    return [el]


def _attributes(n, tag, ctx):
    allowed = schema.attributes_for(tag)
    out = {}
    for name, value in n.attrs.items():
        if name.startswith("on"):
            ctx.change("C_EVENT_ATTR_REMOVED", attribute=name, element=n.tag)   # no value
        elif name == "id":
            if not valid_id(value):
                ctx.count("C_ATTRIBUTE_DROPPED", "attribute", "id")
            elif value in ctx.ids:
                ctx.change("C_DUPLICATE_ID", id=value)
            else:
                ctx.ids.add(value)
                out["id"] = value
        elif name == "style":
            decls, changes = normalize_style(value)
            ctx.changes.extend(changes)
            if decls:
                out["style"] = "; ".join(f"{k}: {v}" for k, v in decls.items())
        elif name in ("colspan", "rowspan"):
            ctx.count("C_TABLE_SPAN_REMOVED", "attribute", name)
        elif n.tag == "form" and name in FORM_DESTINATION:
            if name == "action":
                ctx.change("C_FORM_DESTINATION_REMOVED", action=sanitize_url(value))
        elif name in ("class", "title"):
            out[name] = value
        elif name in ("href", "src") and name in allowed:
            new, reason = resolve_url(value, name, ctx)
            if new is None:
                ctx.change("C_URL_REMOVED", element=n.tag, attribute=name,
                           url=sanitize_url(value), reason=reason)
            else:
                out[name] = new
        elif name in ("width", "height") and tag == "img":
            if re.fullmatch(r"[1-9][0-9]{0,3}", value.strip()) and int(value) <= 4096:
                out[name] = value.strip()
            else:
                ctx.count("C_ATTRIBUTE_DROPPED", "attribute", name)
        elif name == "name" and name in allowed:
            if valid_id(value):
                out["name"] = value
            else:
                ctx.count("C_ATTRIBUTE_DROPPED", "attribute", "name")
        elif name in ("alt", "placeholder", "value", "for") and name in allowed:
            out[name] = value
        elif name == "name" and tag == "a":
            if "id" not in n.attrs and valid_id(value) and value not in ctx.ids:
                ctx.ids.add(value)
                out["id"] = value                        # legacy anchor target
                ctx.count("C_ELEMENT_MAPPED", "from", "a[name]")
            else:
                ctx.count("C_ATTRIBUTE_DROPPED", "attribute", "name")
        elif name == "type" and tag == "button":
            out["type"] = "submit" if value.strip().lower() == "submit" else "button"
        elif name == "type" and tag == "input":
            pass                                         # set by the control mapping
        else:
            ctx.count("C_ATTRIBUTE_DROPPED", "attribute", name)   # incl. presentational, cap
    return out


def _input(n, ctx):
    kind = n.attrs.get("type", "text").strip().lower() or "text"
    value = n.attrs.get("value")
    if kind == "hidden":
        ctx.change("C_HIDDEN_INPUT_REMOVED", line=n.line)            # no name/value
        return []
    if kind in ("checkbox", "radio"):
        checked = "checked" in n.attrs
        mark = ("[x] " if checked else "[ ] ") if kind == "checkbox" else \
               ("(•) " if checked else "( ) ")
        ctx.count("C_CONTROL_MAPPED", "from", kind)
        return [Text(mark)]
    if kind == "file":
        ctx.count("C_CONTROL_MAPPED", "from", "file")
        return [Text("[file upload removed]")]
    if kind in ("submit", "image", "reset", "button"):
        default = {"submit": "Submit", "image": "Submit", "reset": "Reset", "button": "Button"}[kind]
        label = value if value else (n.attrs.get("alt") if kind == "image" else None) or default
        button = LNode("button", {k: v for k, v in n.attrs.items()
                                  if k not in ("value", "alt", "src", "name", "type")}, n.line)
        button.children = [label]
        ctx.count("C_CONTROL_MAPPED", "from", kind)
        btype = "submit" if kind in ("submit", "image") else "button"
        return _element(button, "button", ctx, extra={"type": btype})
    extra = {}
    if kind == "password":
        extra["type"] = "password"
    elif kind != "text":
        ctx.count("C_CONTROL_MAPPED", "from", kind)
    return _element(n, "input", ctx, extra=extra)


def _img(n, ctx):
    src = n.attrs.get("src")
    alt = n.attrs.get("alt", "")
    new, reason = (None, "empty") if src is None else resolve_url(src, "src", ctx)
    if new is None:
        if src is not None:
            ctx.change("C_URL_REMOVED", element="img", attribute="src", url=sanitize_url(src),
                       reason=reason)
        for name in n.attrs:
            if name.startswith("on"):
                ctx.change("C_EVENT_ATTR_REMOVED", attribute=name, element="img")
        return [Text(alt or "[image]")]                                     # Q154
    return _element(n, "img", ctx)


def map_button_types(root):
    """Legacy <button> without type submits (HTML 5.1); keep that meaning."""
    stack = [root]
    while stack:
        n = stack.pop()
        if isinstance(n, Element):
            if n.tag == "button" and "type" not in n.attributes:
                n.attributes["type"] = "submit"
            stack.extend(n.children)
