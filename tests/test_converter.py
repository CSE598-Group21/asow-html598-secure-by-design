"""Stage 7: HTML 5.1 -> HTML 5.98 converter. Spec §13, §10 (legacy 4 MiB),
§14 scenarios 6-8; decisions Q44-Q51, Q144-Q159 (docs/DECISIONS.md).

Every converted page is checked with the same native parser the browser uses
(§9 "The converter produces .h598 bytes for the same parser used by native
pages").
"""
import io
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import unittest

from html598 import limits
from unittest import mock

import converter
from converter import convert, convert_document
from html598.layout import layout_page
from html598.parser import parse
from tests.helpers import new_session, symlink

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LEGACY = os.path.join(ROOT, "tests", "legacy")
PAGES = os.path.join(ROOT, "tests", "pages")
PARSERS = ("html5lib", "stdlib")
FIXTURES = ["ordinary_simple.html", "ordinary_article.html", "ordinary_form.html",
            "malformed_soup.html", "wrapper_text.html", "styles_http.html",
            "windows1252.html", "bom_utf8.html"]


def read(path):
    with open(path, "rb") as f:
        return f.read()


def legacy(name):
    base = PAGES if name == "legacy_inert_markers.html" else LEGACY
    return read(os.path.join(base, name))


def doc(body, head=""):
    return f"<!DOCTYPE html><html><head>{head}</head><body>{body}</body></html>".encode()


def run(data, parser="html5lib", **kw):
    result = convert_document(data, parser=parser, **kw)
    root = parse(result.output)                       # §13 output invariant
    return root, result.report, result.output.decode("utf-8")


def codes(report, code):
    return [c for c in report["changes"] if c["code"] == code]


def words(root):
    return " ".join(c.text for c in layout_page(root).commands if c.kind == "text")


def tags(node):
    out = []
    stack = [node]
    while stack:
        n = stack.pop()
        if hasattr(n, "tag"):
            out.append(n.tag)
            stack.extend(reversed(n.children))
    return out


class Invariant(unittest.TestCase):
    # §14 scenario 6: "Ordinary and malformed legacy inputs both produce
    # valid, renderable native pages." Q145: both parser paths.
    def test_every_fixture_valid_and_renderable_with_both_parsers(self):
        for name in FIXTURES + ["legacy_inert_markers.html"]:
            for p in PARSERS:
                with self.subTest(name=name, parser=p):
                    root, report, _ = run(legacy(name), p)
                    self.assertEqual(report["fallback"], "none", report)
                    self.assertTrue(layout_page(root).commands)

    def test_stage1_interface(self):  # §9 bytes for the native parser
        out = convert(legacy("ordinary_simple.html"))
        self.assertIsInstance(out, bytes)
        self.assertEqual(parse(out).attributes["title"], "Simple legacy page")

    # §13 "Both paths serialize native pages as UTF-8."
    def test_utf8_output(self):
        for p in PARSERS:
            with self.subTest(parser=p):
                _, _, text = run(legacy("windows1252.html"), p)
                self.assertIn("Café “quoted” €5", text)

    # Q145: the standard-library fallback reports simpler recovery.
    def test_stdlib_fallback_reported(self):
        _, report, _ = run(legacy("ordinary_simple.html"), "stdlib")
        self.assertEqual(report["parser"], "stdlib")
        self.assertTrue(codes(report, "C_PARSER_FALLBACK"))
        _, report, _ = run(legacy("ordinary_simple.html"), "html5lib")
        self.assertEqual((report["parser"], codes(report, "C_PARSER_FALLBACK")), ("html5lib", []))

    def test_auto_prefers_html5lib(self):  # §13 "when installed"
        self.assertEqual(convert_document(legacy("ordinary_simple.html")).report["parser"],
                         "html5lib")
        with mock.patch.object(converter, "html5lib_available", lambda: False):
            self.assertEqual(convert_document(legacy("ordinary_simple.html")).report["parser"],
                             "stdlib")

    # Q145 changed: an explicit html5lib request without the dependency is an
    # error.
    def test_explicit_html5lib_missing(self):
        with mock.patch.object(converter, "html5lib_available", lambda: False):
            with self.assertRaises(converter.ConversionError):
                convert_document(legacy("ordinary_simple.html"), parser="html5lib")

    # §13 "unsupported wrapper text survives" (§14 scenario 6).
    def test_wrapper_text_survives(self):
        for p in PARSERS:
            with self.subTest(parser=p):
                root, _, _ = run(legacy("wrapper_text.html"), p)
                text = words(root)
                for phrase in ("Centered wrapper text", "Font wrapper text", "underlined", "small",
                               "marked", "abbr", "Address wrapper text", "Summary text",
                               "Details text", "Menu item", "Noscript fallback text",
                               "Widget inner text", "Before embed", "after embed."):
                    self.assertIn(phrase, text)
                self.assertNotIn("Template text", text)

    # §14 scenario 6: malformed input with recovery.
    def test_malformed_recovery(self):
        for p in PARSERS:
            with self.subTest(parser=p):
                root, report, _ = run(legacy("malformed_soup.html"), p)
                text = words(root)
                for phrase in ("Unclosed paragraph", "bold", "both", "italic", "block in inline",
                               "cell without row", "proper", "stray item", "text in list",
                               "real item", "inner link", "link in button", "Custom element text",
                               "Garbage", "done"):
                    self.assertIn(phrase, text)


class Encoding(unittest.TestCase):
    # Q45 changed: BOM first, then --encoding, then parser detection; the
    # report records the encoding actually used.
    def test_bom_wins(self):
        for p in PARSERS:
            with self.subTest(parser=p):
                root, report, _ = run(legacy("bom_utf8.html"), p, encoding="windows-1252")
                self.assertIn("café €", words(root))
                self.assertEqual(report["encoding"], {"name": "utf-8", "source": "bom"})

    def test_override_beats_detection(self):
        data = '<meta charset="utf-8"><p>caf\xe9</p>'.encode("cp1252")
        for p in PARSERS:
            with self.subTest(parser=p):
                root, report, _ = run(data, p, encoding="iso-8859-1")
                self.assertIn("café", words(root))
                self.assertEqual(report["encoding"]["source"], "override")
                self.assertIn(report["encoding"]["name"], ("iso-8859-1", "windows-1252"))

    def test_detection(self):
        for p in PARSERS:
            with self.subTest(parser=p):
                root, report, _ = run(legacy("windows1252.html"), p)
                self.assertEqual(report["encoding"]["name"], "windows-1252")
                self.assertEqual(root.attributes["title"], "Café")
                root, report, _ = run('<meta charset="utf-8"><p>\u2713</p>'.encode(), p)
                self.assertEqual(report["encoding"]["name"], "utf-8")

    def test_stdlib_meta_prescan(self):
        data = b'<html><head><meta http-equiv="Content-Type" content="text/html; charset=ISO-8859-1">' \
               b'</head><body><p>caf\xe9</p></body></html>'
        root, report, _ = run(data, "stdlib")
        self.assertEqual(report["encoding"]["source"], "meta")
        self.assertIn("café", words(root))

    def test_unknown_override_rejected(self):
        with self.assertRaises(converter.ConversionError):
            convert_document(b"<p>x</p>", encoding="no-such-encoding")


class ActiveContent(unittest.TestCase):
    # §14 scenario 7: "A legacy page with inert markers in a script element,
    # event attribute, and executable URL keeps its visible text after
    # conversion. The converter strips the active features and grants no
    # script approval." Security at a glance: legacy_inert_markers.html.
    def test_inert_markers(self):
        for p in PARSERS:
            with self.subTest(parser=p):
                root, report, text = run(legacy("legacy_inert_markers.html"), p)
                self.assertNotIn("MARKER", text)
                self.assertNotIn("javascript", text.lower())
                self.assertNotIn("onclick", text)
                visible = words(root)
                for phrase in ("Legacy page with inert markers", "Visible paragraph one.",
                               "Click me", "Hover text stays.", "Executable link text",
                               "Executable image alt", "Visible paragraph two."):
                    self.assertIn(phrase, visible)
                self.assertNotIn("script", tags(root))
                self.assertEqual(len(codes(report, "C_SCRIPT_REMOVED")), 2)
                self.assertEqual(sorted(c["attribute"] for c in codes(report, "C_EVENT_ATTR_REMOVED")),
                                 ["onclick", "onmouseover"])
                self.assertEqual({c["reason"] for c in codes(report, "C_URL_REMOVED")}, {"executable"})

    def test_no_script_approval(self):
        result = convert_document(legacy("legacy_inert_markers.html"))
        self.assertFalse(hasattr(result, "policy"))
        self.assertNotIn("scripts", json.dumps(result.report))

    # Q146 changed: diagnostics omit script bodies, event-handler values, form
    # values, and URL queries.
    def test_report_privacy(self):
        for name in ("legacy_inert_markers.html", "ordinary_form.html", "styles_http.html"):
            for p in PARSERS:
                with self.subTest(name=name, parser=p):
                    report = json.dumps(convert_document(legacy(name), parser=p).report)
                    for secret in ("MARKER", "FORM-VALUE", "QUERY-SECRET", "SECRET-QUERY",
                                   "document.write", "h598_marker"):
                        self.assertNotIn(secret, report)


class Structure(unittest.TestCase):
    def article(self, p="html5lib"):
        return run(legacy("ordinary_article.html"), p)

    # §13 "extracts the title, unwraps html and body"; Q147 non-display head
    # content discarded.
    def test_title_and_head(self):
        root, report, text = self.article()
        self.assertEqual(root.attributes["title"], "An ordinary article")
        self.assertNotIn("favicon", text)
        self.assertNotIn("elsewhere.example", text)          # <base> ignored (Q153)
        self.assertNotIn("html", tags(root)[1:])

    # §13 "turns table section wrappers into rows"; Q147 caption, colgroup.
    def test_table_sections(self):
        for p in PARSERS:
            with self.subTest(parser=p):
                root, report, _ = self.article(p)
                tables = [n for n in _walk(root) if n.tag == "table"]
                self.assertEqual(len(tables), 1)
                self.assertEqual({c.tag for c in tables[0].element_children()}, {"tr"})
                self.assertEqual(len(tables[0].element_children()), 4)
                caption = _prev_element(tables[0])
                self.assertEqual((caption.tag, caption.text_content()), ("p", "Table caption"))
                self.assertTrue(codes(report, "C_TABLE_SPAN_REMOVED"))

    # §13 "maps dl, dt, and dd to blocks, sup and sub to inline text, and
    # figure and figcaption to a section and paragraph."
    def test_mappings(self):
        for p in PARSERS:
            with self.subTest(parser=p):
                root, _, text = self.article(p)
                self.assertNotIn("<dl", text)
                self.assertIn("<div>Term</div><div>Definition</div>", text)
                self.assertIn("H<span>2</span>O", text)
                self.assertIn("mc<span>2</span>", text)
                self.assertRegex(text, r"<section><img [^>]*/><p>Figure caption</p></section>")

    # §13 "It adds a div or span where the native parent needs a valid
    # container." Q150.
    def test_valid_containers(self):
        for p in PARSERS:
            with self.subTest(parser=p):
                root, report, text = run(legacy("malformed_soup.html"), p)
                self.assertTrue(codes(report, "C_CONTAINER_ADDED") or codes(report, "C_ELEMENT_MAPPED"))
                self.assertNotIn("<label>Name <input", text)

    def test_embed_placeholders(self):  # §13 "replaces unsupported embeds"
        root, report, _ = run(legacy("wrapper_text.html"))
        text = words(root)
        for tag in ("iframe", "object", "video"):
            self.assertIn(f"[embedded content removed: {tag}]", text)
        self.assertEqual(sorted(c["element"] for c in codes(report, "C_EMBED_REPLACED")),
                         ["iframe", "object", "video"])

    def test_frames_replaced(self):  # §8 frames excluded
        root, report, _ = run(b"<frameset><frame src='a.html'><frame src='b.html'></frameset>")
        self.assertIn("[embedded content removed:", words(root))

    def test_line_breaks_and_rules(self):
        root, _, text = self.article()
        self.assertIn("Line one<br />Line two", text)
        self.assertIn("<hr />", text)


def _walk(node):
    stack = [node]
    while stack:
        n = stack.pop()
        if hasattr(n, "tag"):
            yield n
            stack.extend(reversed(n.children))


def _prev_element(node):
    siblings = node.parent.element_children()
    return siblings[siblings.index(node) - 1]


class Repair(unittest.TestCase):
    """Stage 9 (Q174): converter repair of §7 nesting and structure."""

    def check(self, body, parser):
        root, report, text = run(doc(body), parser)
        self.assertEqual(report["fallback"], "none", text)
        return root, report, text

    @staticmethod
    def unwrapped(report):
        return sorted(c["element"] for c in codes(report, "C_ELEMENT_UNWRAPPED"))

    # §7 "Links and buttons exclude interactive descendants." Q14 "a and
    # button exclude them at any depth"; Q150. A direct child and a deeper
    # descendant are both unwrapped and their text kept, without a fallback.
    def test_interactive_inside_link_unwrapped(self):
        cases = [
            ('<p><a href="https://x.example/">go <button>B</button></a></p>', "go B", ["button"]),
            ('<p><a href="https://x.example/">go <span><button>B</button></span></a></p>',
             "go B", ["button"]),
            ('<p><a href="https://x.example/">go <textarea>T</textarea></a></p>', "go T",
             ["textarea"]),
            ('<p><a href="https://x.example/">go <label>L</label></a></p>', "go L", ["label"]),
        ]
        for p in PARSERS:
            for body, visible, gone in cases:
                with self.subTest(parser=p, body=body):
                    root, report, _ = self.check(body, p)
                    (a,) = [n for n in _walk(root) if n.tag == "a"]
                    self.assertEqual(a.attributes["href"], "https://x.example/")
                    self.assertEqual(set(tags(a)[1:]) & {"a", "button", "input", "textarea",
                                                         "label"}, set())
                    self.assertEqual(" ".join(a.text_content().split()), visible)
                    self.assertEqual(self.unwrapped(report), gone)

    # §7 "Links and buttons exclude interactive descendants." (button side).
    def test_interactive_inside_button_unwrapped(self):
        for p in PARSERS:
            for body in ('<form><button>Go <input name="q"></button></form>',
                         '<form><button>Go <span><input name="q"></span></button></form>'):
                with self.subTest(parser=p, body=body):
                    root, report, _ = self.check(body, p)
                    (b,) = [n for n in _walk(root) if n.tag == "button"]
                    self.assertNotIn("input", tags(b)[1:])
                    self.assertEqual(b.text_content().strip(), "Go")
                    self.assertEqual(self.unwrapped(report), ["input"])

    # §7 "Forms cannot nest." A nested form is unwrapped and its content
    # kept inside the outer form. html5lib drops the inner start tag while
    # parsing (HTML parsing rules), so only the standard-library path
    # reports C_ELEMENT_UNWRAPPED.
    def test_nested_form_unwrapped(self):
        for p in PARSERS:
            for body in ('<form id="outer"><p>one</p><form id="inner"><p>two</p></form></form>',
                         '<form id="outer"><p>one</p><div><form id="inner"><p>two</p></form>'
                         '</div></form>'):
                with self.subTest(parser=p, body=body):
                    root, report, _ = self.check(body, p)
                    forms = [n for n in _walk(root) if n.tag == "form"]
                    self.assertEqual([f.attributes.get("id") for f in forms], ["outer"])
                    self.assertEqual(words(root), "one two")
                    self.assertEqual(self.unwrapped(report), ["form"] if p == "stdlib" else [])

    # §7 "Lists contain li. Tables contain rows, and rows contain cells."
    # "A list item must be inside a list, a row inside a table, and a cell
    # inside a row." §13 "It adds a div or span where the native parent needs
    # a valid container." Exact output for the standard-library parser, which
    # keeps the misplaced nodes for repair; html5lib relocates them while
    # parsing, so for it only validity and kept text are checked.
    def test_structural_wrapping(self):
        cases = [
            ('<ul>loose<li>item</li><p>para</p></ul>',
             '<ul><li>loose</li><li>item</li><li><p>para</p></li></ul>', {"ul": 2}),
            ('<table>loose<tr><td>a</td></tr><p>para</p><td>orphan</td></table>',
             '<table><tr><td>loose</td></tr><tr><td>a</td></tr><tr><td><p>para</p></td></tr>'
             '<tr><td>orphan</td></tr></table>', {"table": 3}),
            ('<table><tr>loose<td>a</td><p>para</p></tr></table>',
             '<table><tr><td>loose</td><td>a</td><td><p>para</p></td></tr></table>', {"tr": 2}),
            ('<div><tr><td>a</td></tr></div>',
             '<div><table><tr><td>a</td></tr></table></div>', {"div": 1}),
            ('<div><td>a</td></div>', '<div><table><tr><td>a</td></tr></table></div>', {"div": 1}),
            ('<div><li>a</li></div>', '<div><ul><li>a</li></ul></div>', {"div": 1}),
        ]
        for body, expected, added in cases:
            with self.subTest(parser="stdlib", body=body):
                _, report, text = self.check(body, "stdlib")
                self.assertIn(expected, text)
                self.assertEqual({c["parent"]: c["count"]
                                  for c in codes(report, "C_CONTAINER_ADDED")}, added)
            with self.subTest(parser="html5lib", body=body):
                root, _, _ = self.check(body, "html5lib")
                visible = [w for w in words(root).split() if w != "\u2022"]   # list bullets
                self.assertEqual(sorted(visible),
                                 sorted(re.sub(r"<[^>]*>", " ", body).split()))


class Forms(unittest.TestCase):
    def form(self, p="html5lib"):
        return run(legacy("ordinary_form.html"), p)

    # §13 "removes ... legacy form destinations"; Q50 changed: cap stripped.
    def test_form_destination_and_cap(self):
        for p in PARSERS:
            with self.subTest(parser=p):
                root, report, text = self.form(p)
                form = root.ids["signup"]
                self.assertEqual(form.tag, "form")
                self.assertNotIn("cap", form.attributes)
                self.assertNotIn("action", text)
                self.assertTrue(codes(report, "C_FORM_DESTINATION_REMOVED"))
                self.assertTrue([c for c in codes(report, "C_ATTRIBUTE_DROPPED")
                                 if c.get("attribute") == "cap"])

    # §13 "It maps submit inputs to buttons with their label or the default
    # 'Submit.' It preserves checkbox and radio state and labels as text and
    # shows a select's visible option labels as text." Q47, Q48.
    def test_control_mappings(self):
        for p in PARSERS:
            with self.subTest(parser=p):
                root, report, text = self.form(p)
                visible = words(root)
                self.assertIn("[x] I agree", visible)
                self.assertIn("[ ] News", visible)
                self.assertIn("(•) Plan A", visible)
                self.assertIn("( ) Plan B", visible)
                self.assertIn("[Small | *Medium | Large]", visible)
                self.assertIn("[file upload removed]", visible)
                buttons = [n for n in _walk(root) if n.tag == "button"]
                labels = [(b.attributes.get("type"), b.text_content()) for b in buttons]
                self.assertEqual(labels, [("submit", "Create account"), ("submit", "Submit"),
                                          ("submit", "Go"), ("button", "Reset"),
                                          ("button", "Help"), ("submit", "Default button")])
                inputs = [(n.attributes.get("type", "text"), n.attributes.get("name"))
                          for n in _walk(root) if n.tag == "input"]
                self.assertEqual(inputs, [("text", "user"), ("text", "mail"), ("password", "pw")])
                self.assertIn("textarea", tags(root))
                self.assertTrue(codes(report, "C_CONTROL_MAPPED"))

    # §13 "reports the removal of hidden inputs"; §8 "The parser rejects
    # hidden inputs."
    def test_hidden_input_removed(self):
        root, report, text = self.form()
        self.assertNotIn("hidden", text)
        self.assertEqual(len(codes(report, "C_HIDDEN_INPUT_REMOVED")), 1)

    # §13 "keeps supported form controls visible without a submission grant"
    def test_controls_visible_and_values_kept(self):
        root, _, _ = self.form()
        self.assertEqual(root.ids["user"].attributes.get("value"), "FORM-VALUE-USER")
        self.assertEqual(root.ids["mail"].attributes.get("placeholder"), "you@example.com")


class AttributesAndIds(unittest.TestCase):
    # §13 "keeps the first occurrence of each valid ID and reports later
    # duplicates"; Q152.
    def test_ids(self):
        for p in PARSERS:
            with self.subTest(parser=p):
                root, report, text = run(legacy("malformed_soup.html"), p)
                self.assertEqual(root.ids["dup"].text_content(), "first")
                self.assertEqual(text.count('id="dup"'), 1)
                self.assertNotIn('id="1bad"', text)
                self.assertEqual(len(codes(report, "C_DUPLICATE_ID")), 1)
                self.assertTrue([c for c in codes(report, "C_ATTRIBUTE_DROPPED")
                                 if c.get("attribute") == "id"])

    # §13 "Fragment and label references keep their first target. The
    # converter drops and reports references whose target cannot be
    # preserved."
    def test_references(self):
        root, report, text = run(doc('<p id="a">first</p><p id="a">second</p>'
                                     '<a href="#a">to a</a> <a href="#gone">to gone</a> '
                                     '<label for="t">L</label><p id="t">not a control</p>'
                                     '<label for="f">F</label><input id="f">'))
        self.assertIn('<a href="#a">to a</a>', text)
        self.assertIn("<span>to gone</span>", text)
        self.assertIn('<label for="f">F</label>', text)
        self.assertIn("<label>L</label>", text)
        self.assertEqual(len(codes(report, "C_REFERENCE_DROPPED")), 2)

    def test_named_anchor_becomes_id(self):
        root, _, text = run(legacy("ordinary_article.html"))
        self.assertEqual(root.ids["anchor-target"].text_content(), "Named anchor")
        self.assertIn('<a href="#anchor-target">link to it</a>', text)

    # Q151: presentational attributes dropped and reported; img dimensions.
    def test_attributes(self):
        root, report, text = run(doc('<p align="center" bgcolor="red" lang="en" data-x="1">x</p>'
                                     '<img src="a.png" width="100%" height="40" alt="a">'
                                     '<img src="b.png" width="5000" alt="b"><input name="bad name">'))
        self.assertEqual(text.count("align"), 0)
        dropped = {c["attribute"]: c["count"] for c in codes(report, "C_ATTRIBUTE_DROPPED")}
        for name in ("align", "bgcolor", "lang", "data-x", "width", "name"):
            self.assertIn(name, dropped)
        self.assertIn('<img src="a.png" height="40" alt="a" />', text)
        self.assertNotIn('width="5000"', text)


class Styles(unittest.TestCase):
    def styles(self, p="html5lib"):
        root, report, _ = run(legacy("styles_http.html"), p)
        paragraphs = [n for n in _walk(root) if n.tag == "p"]
        return [n.style for n in paragraphs], report

    # §13 "normalizes supported named colors and three-integer rgb() values
    # with channels from 0 to 255 to #RRGGBB. It keeps other declarations that
    # satisfy the native rules and reports unsupported declarations
    # individually." Q49.
    def test_colors_and_declarations(self):
        for p in PARSERS:
            with self.subTest(parser=p):
                styles, report = self.styles(p)
                self.assertEqual(styles[0], {"color": "#FF0000", "background-color": "#0080FF",
                                             "padding": "5px"})
                self.assertEqual(styles[1], {"color": "#0A141E"})
                self.assertEqual(styles[2], {})
                removed = [(c["property"], c["reason"]) for c in codes(report, "C_STYLE_DECLARATION_REMOVED")]
                for item in (("font-size", "unsupported value"), ("margin", "unsupported value"),
                             ("text-align", "unsupported value"), ("font-weight", "unsupported value"),
                             ("display", "unsupported property"), ("color", "unsupported value"),
                             ("background-color", "unsupported value")):
                    self.assertIn(item, removed)
                self.assertTrue(codes(report, "C_COLOR_NORMALIZED"))

    # Q49 changed: one declaration per property; !important beats normal,
    # later wins; !important stripped and reported.
    def test_winner_selection(self):
        styles, report = self.styles()
        self.assertEqual(styles[3], {"color": "#0000FF", "font-style": "italic"})
        self.assertEqual(styles[4], {"color": "#445566"})
        self.assertTrue(codes(report, "C_IMPORTANT_REMOVED"))
        overridden = [c for c in codes(report, "C_STYLE_DECLARATION_REMOVED")
                      if c["reason"] == "overridden"]
        self.assertEqual(len(overridden), 2)

    # §13 "removes and reports stylesheet links and style blocks"; Q147
    # changed: still reported from the head.
    def test_stylesheets(self):
        for p in PARSERS:
            with self.subTest(parser=p):
                _, report, text = run(legacy("styles_http.html"), p)
                self.assertEqual(sorted(c["element"] for c in codes(report, "C_STYLESHEET_REMOVED")),
                                 ["link", "style"])
                self.assertNotIn("body {", text)

    def test_all_named_colors(self):
        from converter.css import NAMED_COLORS
        self.assertEqual(len(NAMED_COLORS), 148)
        self.assertNotIn("transparent", NAMED_COLORS)
        self.assertEqual(NAMED_COLORS["rebeccapurple"], "#663399")


class Links(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp)

    # §14 scenario 8: "HTTP link labels and image alt text remain visible
    # without any request to those destinations." §13 "provides a
    # placeholder when no alt text exists."
    def test_http_references_no_request(self):
        def no_network(*a, **kw):
            raise AssertionError("network used")
        with mock.patch.object(socket, "socket", no_network), \
                mock.patch.object(socket, "create_connection", no_network), \
                mock.patch.object(socket, "getaddrinfo", no_network):
            for p in PARSERS:
                with self.subTest(parser=p):
                    root, report, text = run(legacy("styles_http.html"), p)
                    visible = words(root)
                    self.assertIn("the plain HTTP page", visible)
                    self.assertIn("HTTP image alt", visible)
                    self.assertIn("[image]", visible)
                    self.assertNotIn("http://", text)
                    self.assertNotIn("mailto", text)
                    self.assertIn("Mail link", visible)
                    self.assertIn("IP link", visible)
                    reasons = sorted(c["reason"] for c in codes(report, "C_URL_REMOVED"))
                    self.assertEqual(reasons, ["http", "http", "http", "invalid https",
                                               "unsupported scheme"])

    # §13 "keeps allowed local and HTTPS targets"; §8 canonical form.
    def test_https_kept_canonical(self):
        _, _, text = run(legacy("ordinary_article.html"))
        self.assertIn('href="https://example.com/page?x=1#top"', text)

    # §13 "resolves ... relative remote references against the supplied
    # source URL."
    def test_source_url(self):
        data = doc('<a href="docs/a.html?x=1#s">rel</a> <img src="/img/p.png" alt="p"> '
                   '<a href="//cdn.example/x.h598">proto-rel</a>')
        _, _, text = run(data, source_url="https://site.example/base/index.html")
        self.assertIn('href="https://site.example/base/docs/a.html?x=1#s"', text)
        self.assertIn('src="https://site.example/img/p.png"', text)
        self.assertIn('href="https://cdn.example/x.h598"', text)
        root, report, text = run(data, source_url="http://site.example/base/index.html")
        self.assertNotIn("site.example", text)
        self.assertEqual({c["reason"] for c in codes(report, "C_URL_REMOVED")}, {"http"})

    def write(self, rel, data=b""):
        path = os.path.join(self.tmp, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(data)
        return path

    # Q153 changed: resolve relative to the input file, check bundle
    # containment, then rewrite relative to the output file. Q51 changed:
    # .html → .h598 only when the counterpart exists or is the output.
    def test_local_references(self):
        self.write("site/other.h598")
        self.write("site/pics/a.png")
        src = self.write("site/legacy/page.html", doc(
            '<a href="../other.html#sec">has counterpart</a> '
            '<a href="../missing.html">no counterpart</a> '
            '<a href="page.html#top">self</a> '
            '<a href="../other.h598">native</a> '
            '<a href="../notes.pdf">pdf</a> '
            '<a href="../other.html?x=SECRET-Q">query</a> '
            '<a href="../../outside.html">outside</a> '
            '<a href="/abs.html">absolute</a> '
            '<img src="../pics/a.png" alt="pic"> <img src="../../x.png" alt="outside pic">'
            '<p id="top">t</p>'))
        out = os.path.join(self.tmp, "site", "converted", "page.h598")
        root, report, text = run(read(src), input_path=src, output_path=out,
                                 bundle_root=os.path.join(self.tmp, "site"))
        self.assertIn('<a href="../other.h598#sec">has counterpart</a>', text)
        self.assertIn('<a href="page.h598#top">self</a>', text)
        self.assertIn('<a href="../other.h598">native</a>', text)
        self.assertIn('src="../pics/a.png"', text)
        for label in ("no counterpart", "pdf", "query", "outside", "absolute"):
            self.assertIn(f"<span>{label}</span>", text)
        self.assertIn("outside pic", words(root))
        self.assertNotIn("SECRET-Q", json.dumps(report))
        reasons = sorted(c["reason"] for c in codes(report, "C_URL_REMOVED"))
        self.assertEqual(reasons, ["absolute path", "no converted .h598 counterpart",
                                   "not an .h598 document", "outside the bundle",
                                   "outside the bundle", "query string"])

    # Review finding 4 (R9-18): a legacy empty named anchor stays a link
    # target after conversion. A "#target" link scrolls to the line that
    # holds it, in both parsers.
    def test_empty_named_anchor_is_a_scroll_target(self):
        from html598.session import Session
        body = ('<p><a href="#target">go</a></p>' + "<p>filler</p>" * 40 +
                '<p><a name="target"></a>here</p>')
        for p in PARSERS:
            with self.subTest(parser=p):
                root, _, text = run(doc(body), p)
                self.assertIn('<span id="target"></span>here', text)
                page = layout_page(root)
                here = [c for c in page.commands if c.kind == "text" and c.text == "here"][0]
                self.assertEqual(page.positions["target"], here.y)
                out = os.path.join(self.tmp, f"page-{p}.h598")
                with open(out, "wb") as f:
                    f.write(text.encode("utf-8"))
                s = new_session(self, bundle_root=self.tmp)
                s.open(out)
                self.assertEqual(s.follow("#target").scroll_to, here.y)

    # Q178 step 5: local references with Windows-unsafe names are removed on
    # every OS (the same output everywhere).
    def test_windows_unsafe_local_names_removed(self):
        self.write("site/pics/nul.png")
        src = self.write("site/page.html", doc(
            '<img src="pics/nul.png" alt="device"> <img src="pics/a.png:s" alt="stream">'))
        _, report, text = run(read(src), input_path=src,
                              output_path=os.path.join(self.tmp, "site", "page.h598"))
        self.assertNotIn("nul.png", text)
        self.assertEqual([c["reason"] for c in codes(report, "C_URL_REMOVED")],
                         ["not a portable file name", "not a portable file name"])

    def test_default_bundle_root_is_output_folder(self):
        self.write("out/pics/a.png")
        src = self.write("in/page.html", doc('<img src="../out/pics/a.png" alt="a">'))
        out = os.path.join(self.tmp, "out", "page.h598")
        _, _, text = run(read(src), input_path=src, output_path=out)
        self.assertIn('src="pics/a.png"', text)

    def test_symlink_escape(self):
        outside = self.write("elsewhere/secret.png")
        os.makedirs(os.path.join(self.tmp, "site"))
        symlink(self, os.path.dirname(outside), os.path.join(self.tmp, "site", "link"))
        src = self.write("site/page.html", doc('<img src="link/secret.png" alt="s">'))
        _, report, text = run(read(src), input_path=src,
                              output_path=os.path.join(self.tmp, "site", "page.h598"))
        self.assertNotIn("secret.png", text)
        self.assertEqual(codes(report, "C_URL_REMOVED")[0]["reason"], "outside the bundle")

    def test_without_paths_local_refs_relative_to_cwd(self):
        _, report, text = run(doc('<a href="x.html">x</a>'))
        self.assertIn("<span>x</span>", text)


class Limits(unittest.TestCase):
    # §10 "Legacy source, 4 MiB, with diagnostic output if the input exceeds
    # the limit." Q46: only the first 4 MiB are converted.
    def test_input_limit(self):
        head = b"<p>"
        at = head + b"a" * (limits.LEGACY_SOURCE_BYTES - len(head))
        self.assertEqual(len(at), 4194304)
        _, report, _ = run(at, "stdlib")
        self.assertEqual(codes(report, "C_INPUT_TRUNCATED"), [])
        _, report, _ = run(at + b"b", "stdlib")
        (entry,) = codes(report, "C_INPUT_TRUNCATED")
        self.assertEqual(entry["bytes"], 4194305)

    # Q156: depth over 64 unwrapped, text kept.
    def test_depth(self):
        root, report, _ = run(doc("<div>" * 200 + "deep text" + "</div>" * 200))
        self.assertIn("deep text", words(root))
        self.assertTrue(codes(report, "C_DEPTH_FLATTENED"))

    # §13 "truncates it to the limits in Section 10"; Q156 changed: reserve
    # room for the marker, measure the final escaped output, recheck
    # references after truncation.
    def test_node_limit_truncation(self):
        body = '<a href="#last">jump</a>' + "<p>x</p>" * 12000 + '<p id="last">end</p>'
        root, report, text = run(doc(body), "stdlib")
        self.assertTrue(codes(report, "C_OUTPUT_TRUNCATED"))
        self.assertTrue(text.rstrip().endswith("<p>[content truncated]</p></h598>"))
        self.assertIn("<span>jump</span>", text)              # target truncated away
        self.assertNotIn('href="#last"', text)

    def test_byte_limit_truncation(self):
        body = "<p>" + "&amp;" * 600000 + "</p>"                  # escapes to 3 MB
        result = convert_document(doc(body), parser="stdlib")
        self.assertLessEqual(len(result.output), 1024 * 1024)
        parse(result.output)
        self.assertTrue(result.output.rstrip().endswith(b"<p>[content truncated]</p></h598>"))
        self.assertTrue(codes(result.report, "C_OUTPUT_TRUNCATED"))

    def test_large_title_truncated(self):
        result = convert_document(doc("<p>x</p>", "<title>" + "t" * 2_000_000 + "</title>"))
        self.assertLessEqual(len(result.output), 1024 * 1024)
        parse(result.output)


def failing(stages):
    """Patch the converter's validation so the named passes fail."""
    real = converter._validate

    def fake(stage, data):
        if stage in stages:
            raise converter.ParseError("E_SYNTAX", "forced failure for the test", 1, 1)
        return real(stage, data)
    return mock.patch.object(converter, "_validate", fake)


class Fallbacks(unittest.TestCase):
    """§13 "Output invariant": simplification, text-only, diagnostic page."""

    # Q155 changed: one simplification pass before the text-only fallback.
    def test_simplification_pass(self):
        with failing({"mapped"}):
            result = convert_document(legacy("ordinary_article.html"))
        self.assertEqual(result.report["fallback"], "simplified")
        root = parse(result.output)
        self.assertIn("Introduction", words(root))

    # Q156 changed: the text fallback is built from already filtered content.
    def test_text_only_fallback(self):
        with failing({"mapped", "simplified"}):
            result = convert_document(legacy("legacy_inert_markers.html"))
        self.assertEqual(result.report["fallback"], "text-only")
        root = parse(result.output)
        self.assertIn("Visible paragraph one.", words(root))
        self.assertNotIn(b"MARKER", result.output)
        self.assertEqual({e.tag for e in _walk(root)}, {"h598", "p"})

    def test_diagnostic_page(self):
        with failing({"mapped", "simplified", "text-only"}):
            result = convert_document(legacy("ordinary_simple.html"))
        self.assertEqual(result.report["fallback"], "diagnostic")
        self.assertEqual(result.output, converter.DIAGNOSTIC_PAGE)
        parse(result.output)

    def test_empty_input(self):
        root, report, _ = run(b"")
        self.assertEqual(report["fallback"], "none")


class Cli(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp)
        self.src = os.path.join(self.tmp, "in.html")
        shutil.copy(os.path.join(LEGACY, "ordinary_article.html"), self.src)

    def cli(self, *args):
        return subprocess.run([sys.executable, "-m", "converter", *args], cwd=ROOT,
                              capture_output=True, text=True, encoding="utf-8")

    # Q44 changed: exit 0 once the validated page and report are written.
    def test_writes_page_and_report(self):
        out = os.path.join(self.tmp, "out.h598")
        r = self.cli(self.src, "-o", out)
        self.assertEqual(r.returncode, 0, r.stderr)
        parse(read(out))
        with open(out + ".report.json", encoding="utf-8") as f:
            report = json.load(f)
        self.assertEqual(report["output"], out)
        self.assertIn("changes", report)
        self.assertIn("converted", r.stderr)

    # Q44 changed: reject collisions between input, output, and report paths
    # before writing.
    def test_collisions(self):
        before = read(self.src)
        link = os.path.join(self.tmp, "link.html")
        symlink(self, self.src, link)
        out = os.path.join(self.tmp, "o.h598")
        for args in ((self.src, "-o", self.src), (self.src, "-o", link),
                     (self.src, "-o", out, "--report", out),
                     (self.src, "-o", out, "--report", self.src)):
            with self.subTest(args=args):
                r = self.cli(*args)
                self.assertNotEqual(r.returncode, 0)
                self.assertIn("collision", r.stderr.lower())
                self.assertEqual(read(self.src), before)
                self.assertFalse(os.path.exists(out))

    # Review finding 2 (R9-18), Q44: a hard link is the same file under
    # another name. Output or report hard-linked to the input, or to each
    # other, is a collision; nothing is written and the input is unchanged.
    def test_hard_link_collisions(self):
        before = read(self.src)
        out = os.path.join(self.tmp, "o.h598")
        hard_out = os.path.join(self.tmp, "hard.h598")
        hard_rep = os.path.join(self.tmp, "hard.json")
        os.link(self.src, hard_out)
        os.link(self.src, hard_rep)
        cases = [(self.src, "-o", hard_out),
                 (self.src, "-o", out, "--report", hard_rep)]
        for args in cases:
            with self.subTest(args=args):
                r = self.cli(*args)
                self.assertEqual(r.returncode, 2, r.stderr)
                self.assertIn("collision", r.stderr.lower())
                self.assertEqual(read(self.src), before)
                self.assertFalse(os.path.exists(out))
        other = os.path.join(self.tmp, "other.h598")
        with open(other, "wb") as f:
            f.write(b"existing")
        linked_report = os.path.join(self.tmp, "other.json")
        os.link(other, linked_report)
        r = self.cli(self.src, "-o", other, "--report", linked_report)
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn("collision", r.stderr.lower())
        self.assertEqual(read(other), b"existing")

    def test_operational_failures(self):  # §13 "Read and write errors remain operational failures."
        r = self.cli(os.path.join(self.tmp, "missing.html"), "-o", os.path.join(self.tmp, "x.h598"))
        self.assertEqual(r.returncode, 1)
        r = self.cli(self.src, "-o", os.path.join(self.tmp, "no", "dir", "x.h598"))
        self.assertEqual(r.returncode, 1)

    def test_explicit_html5lib_missing(self):  # Q145 changed
        code = ("import sys; sys.modules['html5lib'] = None; from converter.__main__ import main; "
                f"sys.exit(main([{self.src!r}, '-o', {os.path.join(self.tmp, 'y.h598')!r}, "
                "'--parser', 'html5lib']))")
        r = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("html5lib", r.stderr)
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "y.h598")))

    # §10 'Legacy source, 4 MiB, with diagnostic output if the input exceeds the
    # limit'; Q46/Q171: a bounded input prefix is converted, with a truncation
    # report (C_INPUT_TRUNCATED) and a stderr notice.
    def test_oversize_input_prefix_and_truncation_report(self):
        big = os.path.join(self.tmp, "big.html")
        with open(big, "wb") as f:
            f.write(b"<p>" + b"x" * (4 * 1024 * 1024))
        r = self.cli(big, "-o", os.path.join(self.tmp, "big.h598"), "--parser", "stdlib")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("4194304", r.stderr)


if __name__ == "__main__":
    unittest.main()
