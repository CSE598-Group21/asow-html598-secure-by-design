"""Make the mapped tree fit the native content model.

Spec §13: "It adds a div or span where the native parent needs a valid
container." Spec §7 nesting rules; decisions Q13-Q15, Q58, Q59, Q150, Q152,
Q156.
"""
from html598 import limits, schema
from html598.tree import Element, Text

from .legacy import LNode


def flatten_legacy(root, ctx, limit=None):
    """Unwrap legacy elements nested deeper than the limit (Q156), so later
    passes stay shallow. Iterative: legacy depth is unbounded."""
    if limit is None:
        limit = limits.CONVERTER_LEGACY_DEPTH          # R7-3 headroom (56)
    stack = [(root, 0)]
    flattened = 0
    while stack:
        node, depth = stack.pop()
        if depth >= limit:
            # Replace deep element children with their flattened text.
            new = []
            for c in node.children:
                if isinstance(c, LNode):
                    flattened += 1
                    new.extend(_lift(c))
                else:
                    new.append(c)
            node.children = new
            continue
        for c in node.children:
            if isinstance(c, LNode):
                stack.append((c, depth + 1))
    if flattened:
        ctx.change("C_DEPTH_FLATTENED", elements=flattened, limit=limit)


def _lift(node):
    """Text and non-element content of a deep subtree, in order."""
    out, stack = [], [node]
    while stack:
        n = stack.pop()
        if isinstance(n, LNode):
            if n.tag in ("script", "style", "template"):
                continue
            stack.extend(reversed(n.children))
        else:
            out.append(n)
    return out


def _has_control(el):
    stack = list(el.children)
    while stack:
        n = stack.pop()
        if isinstance(n, Element):
            if n.tag in schema.LABEL_TARGETS:
                return True
            stack.extend(n.children)
    return False


def _shared_only(el):
    el.attributes = {k: v for k, v in el.attributes.items() if k in schema.SHARED}


def _wrap(tag, nodes):
    w = Element(tag, {})
    for n in nodes:
        n.parent = w
    w.children = list(nodes)
    return w


def repair(el, ctx, ancestors=frozenset()):
    """Rewrite el's children in place so el's content model holds."""
    out = []
    pending = []                                    # nodes awaiting a wrapper

    def flush():
        if not pending:
            return
        if el.tag in ("ul", "ol"):
            out.append(_wrap("li", pending[:]))
        elif el.tag == "table":
            out.append(_wrap("tr", [_wrap("td", pending[:])]))
        elif el.tag == "tr":
            out.append(_wrap("td", pending[:]))
        ctx.count("C_CONTAINER_ADDED", "parent", el.tag)
        pending.clear()

    queue = list(el.children)
    # Q14: a and button exclude interactive content at any depth, including
    # direct children; §7 forms cannot nest. el itself counts (R9-3).
    context = ancestors | {el.tag}
    while queue:
        c = queue.pop(0)
        if isinstance(c, Text):
            if el.tag in schema.STRUCTURAL:
                if c.text.strip():
                    pending.append(c)
                continue
            out.append(c)
            continue
        tag = c.tag
        if el.tag in schema.TEXT_ONLY:
            out.append(Text(c.text_content()))
            continue
        # Interactive content inside a link or button is unwrapped (Q14, Q150).
        if tag in schema.INTERACTIVE and ({"a", "button"} & context):
            ctx.count("C_ELEMENT_UNWRAPPED", "element", tag)
            if tag == "textarea":
                queue[0:0] = [Text(c.text_content())]
            else:
                queue[0:0] = list(c.children)
            continue
        if tag == "form" and "form" in context:
            ctx.count("C_ELEMENT_UNWRAPPED", "element", "form")
            queue[0:0] = list(c.children)
            continue
        if tag == "label" and _has_control(c):        # Q59
            ctx.count("C_ELEMENT_UNWRAPPED", "element", "label")
            queue[0:0] = list(c.children)
            continue
        if el.tag in schema.INLINE_ONLY and tag not in schema.INLINE:
            ctx.count("C_ELEMENT_MAPPED", "from", tag)
            c.tag = "span"
            _shared_only(c)
            tag = "span"
        # Structural rules (§7): wrap into the required parents.
        if el.tag in ("ul", "ol") and tag != "li":
            pending.append(c)
            continue
        if el.tag == "table" and tag != "tr":
            if tag in ("td", "th"):
                flush()
                out.append(_wrap("tr", [c]))
                ctx.count("C_CONTAINER_ADDED", "parent", "table")
            else:
                pending.append(c)
            continue
        if el.tag == "tr" and tag not in ("td", "th"):
            pending.append(c)
            continue
        flush()
        if tag == "li" and el.tag not in ("ul", "ol"):
            c = _wrap("ul", [c])
            ctx.count("C_CONTAINER_ADDED", "parent", el.tag)
        elif tag == "tr" and el.tag != "table":
            c = _wrap("table", [c])
            ctx.count("C_CONTAINER_ADDED", "parent", el.tag)
        elif tag in ("td", "th") and el.tag != "tr":
            c = _wrap("table", [_wrap("tr", [c])])
            ctx.count("C_CONTAINER_ADDED", "parent", el.tag)
        out.append(c)
    flush()
    # Merge adjacent text so node counts match the native parser.
    merged = []
    for n in out:
        if isinstance(n, Text) and merged and isinstance(merged[-1], Text):
            merged[-1] = Text(merged[-1].text + n.text)
        else:
            merged.append(n)
    el.children = merged
    for n in merged:
        n.parent = el
    for n in merged:
        if isinstance(n, Element) and n.tag not in schema.VOID:
            repair(n, ctx, context)


def check_references(root, ctx):
    """Q152/Q156: drop fragment and label references without a target."""
    ids = {}
    elements = []
    stack = [root]
    while stack:
        n = stack.pop()
        if isinstance(n, Element):
            elements.append(n)
            if "id" in n.attributes:
                ids.setdefault(n.attributes["id"], n)
            stack.extend(reversed(n.children))
    for el in elements:
        href = el.attributes.get("href")
        if el.tag == "a" and href and href.startswith("#") and href[1:] not in ids:
            el.tag = "span"
            del el.attributes["href"]
            ctx.change("C_REFERENCE_DROPPED", kind="fragment", target=href[1:])
        target = el.attributes.get("for")
        if el.tag == "label" and target is not None:
            t = ids.get(target)
            if t is None or t.tag not in schema.LABEL_TARGETS:
                del el.attributes["for"]
                ctx.change("C_REFERENCE_DROPPED", kind="label", target=target)
