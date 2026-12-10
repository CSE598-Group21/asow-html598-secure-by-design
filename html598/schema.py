"""The §7 element/attribute allowlist and content categories.

Spec §7: "The table is the complete native element and attribute allowlist
for the first profile. The shared attributes apply to each non-root element.
All other elements and attributes are invalid in native .h598 input."
Content categories follow §7 "Nesting" and decisions Q13-Q14.
"""
SHARED = frozenset({"id", "class", "title", "style"})
_EXTRA = {
    "a": {"href"},
    "img": {"src", "alt", "width", "height"},
    "form": {"cap"},
    "label": {"for"},
    "input": {"name", "type", "value", "placeholder"},
    "textarea": {"name", "placeholder"},
    "button": {"type"},
}
ELEMENTS = frozenset({
    "h598",
    "div", "span", "section", "nav", "header", "footer", "main", "article", "aside",
    "h1", "h2", "h3", "h4", "h5", "h6", "p", "blockquote", "pre", "code",
    "strong", "b", "em", "i", "br", "hr",
    "ul", "ol", "li", "table", "tr", "th", "td",
    "a", "img", "form", "label", "input", "textarea", "button",
})
# §7 "img, input, br, and hr use the self-closing form"
VOID = frozenset({"img", "input", "br", "hr"})
# §7 "Inline content includes simple formatting, images, line breaks, and
# controls." span is "inline span"; a, label are inline-only (Q13).
INLINE = frozenset({"span", "strong", "b", "em", "i", "code", "a", "img", "br",
                    "input", "textarea", "button", "label"})
# §7 "Paragraphs, headings, and inline elements accept only text and inline
# descendants"; Q13 adds pre, label, a.
INLINE_ONLY = frozenset({"h1", "h2", "h3", "h4", "h5", "h6", "p", "pre",
                         "span", "strong", "b", "em", "i", "code", "a", "label",
                         "button"})
# §7 "A textarea accepts text only"
TEXT_ONLY = frozenset({"textarea"})
# §7 "Lists contain li. Tables contain rows, and rows contain cells."
ONLY_CHILDREN = {"ul": {"li"}, "ol": {"li"}, "table": {"tr"}, "tr": {"td", "th"}}
STRUCTURAL = frozenset(ONLY_CHILDREN)
# §7 "A list item must be inside a list, a row inside a table, and a cell
# inside a row."
REQUIRED_PARENT = {"li": {"ul", "ol"}, "tr": {"table"}, "td": {"tr"}, "th": {"tr"}}
# §7 "for identifies a control"; Q58 targets and Q59 banned label descendants.
LABEL_TARGETS = frozenset({"input", "textarea", "button"})
# Q14
INTERACTIVE = frozenset({"a", "button", "input", "textarea", "label"})


def attributes_for(tag):
    if tag == "h598":
        return {"version", "title"}
    return SHARED | _EXTRA.get(tag, set())
