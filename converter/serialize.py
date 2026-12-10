"""Native tree -> .h598 text, with exact size accounting and truncation.

Spec §7: "Literal < and & use &lt; and &amp;, and attribute delimiters use
&quot; inside values." Q12/Q157: only those three escapes are emitted. No
formatting whitespace is added (Q156); the page ends with one newline.
Spec §13: "As a fallback, it normalizes and escapes visible text and
truncates it to the limits in Section 10." Q156 changed: reserve room for
the marker, measure the final escaped UTF-8 output.
"""
from html598 import limits, schema
from html598.tree import Element, Text

MARKER = "[content truncated]"


def esc_text(s):
    return s.replace("&", "&amp;").replace("<", "&lt;")


def esc_attr(s):
    return esc_text(s).replace('"', "&quot;")


def open_tag(el):
    attrs = "".join(f' {k}="{esc_attr(v)}"' for k, v in el.attributes.items())
    if el.tag in schema.VOID:
        return f"<{el.tag}{attrs} />"
    return f"<{el.tag}{attrs}>"


def close_tag(el):
    return "" if el.tag in schema.VOID else f"</{el.tag}>"


def serialize(root):
    out = []
    stack = [("open", root)]
    while stack:
        kind, n = stack.pop()
        if kind == "close":
            out.append(close_tag(n))
        elif isinstance(n, Text):
            out.append(esc_text(n.text))
        else:
            out.append(open_tag(n))
            stack.append(("close", n))
            stack.extend(("open", c) for c in reversed(n.children))
    return ("".join(out) + "\n").encode("utf-8")


def count_nodes(root):
    total, stack = 0, [root]
    while stack:
        n = stack.pop()
        total += 1
        if isinstance(n, Element):
            stack.extend(n.children)
    return total


def _size(s):
    return len(s.encode("utf-8"))


def truncate(root):
    """Return a new tree within limits.NATIVE_DOCUMENT_BYTES / limits.NATIVE_MAX_NODES with a final marker
    paragraph, or None when no truncation is needed."""
    if count_nodes(root) <= limits.NATIVE_MAX_NODES and len(serialize(root)) <= limits.NATIVE_DOCUMENT_BYTES:
        return None
    marker = Element("p", {})
    marker.children = [Text(MARKER, marker)]
    reserve_bytes = _size(open_tag(marker) + esc_text(MARKER) + close_tag(marker)) + 1
    byte_budget = limits.NATIVE_DOCUMENT_BYTES - reserve_bytes
    node_budget = limits.NATIVE_MAX_NODES - 2
    new_root = Element(root.tag, dict(root.attributes))
    used_bytes = _size(open_tag(new_root) + close_tag(new_root))
    used_nodes = 1
    # Depth-first copy; closing tags of open ancestors are already counted.
    stack = [(c, new_root) for c in reversed(root.children)]
    while stack:
        node, parent = stack.pop()
        if used_nodes + 1 > node_budget:
            break
        if isinstance(node, Text):
            text = node.text
            cost = _size(esc_text(text))
            if used_bytes + cost > byte_budget:
                room = byte_budget - used_bytes
                keep = []
                for ch in text:
                    c = _size(esc_text(ch))
                    if c > room:
                        break
                    keep.append(ch)
                    room -= c
                if keep:
                    parent.children.append(Text("".join(keep), parent))
                    used_nodes += 1
                break
            parent.children.append(Text(text, parent))
            used_bytes += cost
            used_nodes += 1
            continue
        copy = Element(node.tag, dict(node.attributes), parent)
        cost = _size(open_tag(copy) + close_tag(copy))
        if used_bytes + cost > byte_budget:
            break
        parent.children.append(copy)
        used_bytes += cost
        used_nodes += 1
        stack.extend((c, copy) for c in reversed(node.children))
    marker.parent = new_root
    new_root.children.append(marker)
    return new_root
