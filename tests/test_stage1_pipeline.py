"""Stage 1: one simple page through convert -> parse -> layout -> paint.

Each test cites the design document section it checks.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MINIMAL = os.path.join(ROOT, "tests", "pages", "minimal.h598")
LEGACY = os.path.join(ROOT, "tests", "legacy", "ordinary_simple.html")


def read(path):
    with open(path, "rb") as f:
        return f.read()


def texts(commands):
    return [c.text for c in commands if c.kind == "text"]


class MinimalNativePage(unittest.TestCase):
    # Spec §7: "A document is UTF-8 with a single <h598 version="5.98"> root
    # and an optional title."
    def test_minimal_page_parses(self):
        from html598.parser import parse
        root = parse(read(MINIMAL))
        self.assertEqual(root.tag, "h598")
        self.assertEqual(root.attributes["version"], "5.98")
        self.assertEqual(root.attributes["title"], "Minimal page")
        self.assertEqual([c.tag for c in root.element_children()], ["h1", "p"])

    # Spec §7: "It decodes character references once as text or attribute
    # data. Literal < and & use &lt; and &amp;"
    def test_entities_decoded_once(self):
        from html598.parser import parse
        root = parse(read(MINIMAL))
        p = root.element_children()[1]
        self.assertEqual(p.text_content(), "Fish & chips <3")
        once = parse(b'<h598 version="5.98"><p>&amp;lt;</p></h598>')
        self.assertEqual(once.element_children()[0].text_content(), "&lt;")

    # Spec §7: "Paired tags must match"
    def test_mismatched_end_tag_rejected(self):
        from html598.parser import parse, ParseError
        with self.assertRaises(ParseError):
            parse(b'<h598 version="5.98"><p>x</h1></h598>')

    # Spec §7 grammar: "Node = text | start-tag, node*, matching-end-tag"
    def test_unclosed_element_rejected(self):
        from html598.parser import parse, ParseError
        with self.assertRaises(ParseError):
            parse(b'<h598 version="5.98"><p>x</h598>')
        with self.assertRaises(ParseError):
            parse(b'<h598 version="5.98"><p>x</p>')

    # Spec §7 grammar: "Document = optional-space, root-open, node*,
    # root-close, optional-space"; "a single <h598 version="5.98"> root"
    def test_content_outside_root_rejected(self):
        from html598.parser import parse, ParseError
        parse(b'\n  <h598 version="5.98"></h598>\n')  # optional-space is allowed
        for bad in (b'x<h598 version="5.98"></h598>',
                    b'<h598 version="5.98"></h598>x',
                    b'<h598 version="5.98"></h598><h598 version="5.98"></h598>',
                    b'<p>x</p>'):
            with self.subTest(bad=bad), self.assertRaises(ParseError):
                parse(bad)

    # Spec §10: "return a validated tree or an error with a source location
    # and reason."
    def test_parse_error_has_location_and_reason(self):
        from html598.parser import parse, ParseError
        with self.assertRaises(ParseError) as ctx:
            parse(b'<h598 version="5.98">\n<p>x</h1></h598>')
        err = ctx.exception
        self.assertEqual((err.line, err.column), (2, 5))
        self.assertTrue(err.reason)

    # Spec §11: "Layout turns the tree into drawing commands, which the tests
    # inspect without opening a window."
    def test_minimal_page_headless_layout(self):
        from html598.parser import parse
        from html598.layout import layout
        commands = layout(parse(read(MINIMAL)))
        self.assertEqual(texts(commands), ["Hello", "Fish", "&", "chips", "<3"])
        hello, fish = commands[0], commands[1]
        self.assertLess(hello.y, fish.y, "paragraph is laid out below heading")

    # Spec §9: "Its headless mode uses the same layout as the Tk painter."
    # Decision Q4/Q6: --dump prints the command list as JSON.
    def test_dump_cli_prints_layout_commands(self):
        from html598.parser import parse
        from html598.layout import layout
        out = subprocess.run(
            [sys.executable, "-m", "html598", "--dump", MINIMAL],
            cwd=ROOT, capture_output=True, check=True)
        dumped = json.loads(out.stdout)
        expected = [c.to_json() for c in layout(parse(read(MINIMAL)))]
        self.assertEqual(dumped, expected)


class RecordingCanvas:
    """Stands in for tkinter.Canvas; records each painter call."""

    def __init__(self):
        self.calls = []

    def create_text(self, x, y, **kw):
        self.calls.append(("text", x, y, kw))

    def delete(self, tag):
        self.calls.append(("delete", tag))


class TkPainterUsesSameCommands(unittest.TestCase):
    # Spec §11: "The Tk painter uses those commands." Spec §9: headless mode
    # uses the same layout as the Tk painter. Decision Q6.
    def test_painter_calls_map_one_to_one(self):
        from html598.parser import parse
        from html598.layout import layout
        from html598.painter import paint
        commands = layout(parse(read(MINIMAL)))
        canvas = RecordingCanvas()
        # Q68 added the font family (default/monospace) to the interface.
        paint(commands, canvas, scroll=0,
              font_for=lambda size, weight, style, family: (size, weight, style, family))
        text_calls = [c for c in canvas.calls if c[0] == "text"]
        self.assertEqual(len(text_calls), len(commands))
        for call, cmd in zip(text_calls, commands):
            _, x, y, kw = call
            self.assertEqual((x, y, kw["text"]), (cmd.x, cmd.y, cmd.text))
            self.assertEqual(kw["font"], (cmd.size, cmd.weight, cmd.style, cmd.family))
            self.assertEqual(kw["fill"], cmd.color)
            self.assertEqual(kw["anchor"], "nw")

    def test_painter_applies_scroll_offset(self):
        from html598.parser import parse
        from html598.layout import layout
        from html598.painter import paint
        commands = layout(parse(read(MINIMAL)))
        canvas = RecordingCanvas()
        paint(commands, canvas, scroll=10, font_for=lambda *a: a)
        first = [c for c in canvas.calls if c[0] == "text"][0]
        self.assertEqual(first[2], commands[0].y - 10)


class LegacyPageConvertsAndDisplays(unittest.TestCase):
    # Spec §13: "The converter extracts the title, unwraps html and body"
    # Spec §9: "The converter produces .h598 bytes for the same parser used
    # by native pages." Owner instruction (Stage 1): start from HTML 5.1
    # input and verify the original heading and paragraph are displayed.
    def test_legacy_heading_and_paragraph_displayed(self):
        from converter import convert
        from html598.parser import parse
        from html598.layout import layout
        output = convert(read(LEGACY))
        self.assertIsInstance(output, bytes)
        output.decode("utf-8")  # §13 "serialize native pages as UTF-8"
        root = parse(output)
        self.assertEqual(root.attributes["title"], "Simple legacy page")
        self.assertEqual([c.tag for c in root.element_children()], ["h1", "p"])
        shown = " ".join(texts(layout(root)))
        self.assertIn("Legacy heading", shown)
        self.assertIn("A legacy paragraph & more.", shown)

    def test_converter_cli_writes_parseable_page(self):
        from html598.parser import parse
        with tempfile.TemporaryDirectory() as tmp:
            out_path = os.path.join(tmp, "ordinary_simple.h598")
            subprocess.run(
                [sys.executable, "-m", "converter", LEGACY, "-o", out_path],
                cwd=ROOT, capture_output=True, check=True)
            root = parse(read(out_path))
            self.assertEqual(root.attributes["title"], "Simple legacy page")
            dumped = subprocess.run(
                [sys.executable, "-m", "html598", "--dump", out_path],
                cwd=ROOT, capture_output=True, check=True)
            words = [c["text"] for c in json.loads(dumped.stdout)
                     if c["kind"] == "text"]
            self.assertEqual(words[:2], ["Legacy", "heading"])


if __name__ == "__main__":
    unittest.main()
