"""Stage 3: renderer/layout (headless). Spec §11; decisions Q66-Q91.

Spec §11: "The renderer lays out the typed tree and applies validated style
values to text, spacing, alignment, and backgrounds. Its table layout uses a
simple grid with wrapping cells." "Layout turns the tree into drawing
commands, which the tests inspect without opening a window."
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

from html598.images import ImageStore
from html598.layout import (CONTENT_WIDTH, HSTEP, VSTEP, layout_page,
                            text_width)
from html598.parser import parse
from tests.helpers import doc, png

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def page(body, images=None):
    return layout_page(parse(doc(body)), images=images)


def texts(p):
    return [c for c in p.commands if c.kind == "text"]


def by_text(p, text):
    found = [c for c in texts(p) if c.text == text]
    assert len(found) == 1, (text, [c.text for c in texts(p)])
    return found[0]


def kinds(p, kind):
    return [c for c in p.commands if c.kind == kind]


class Headings(unittest.TestCase):
    # Q56/Q66: headings bold; h1 32, h2 24, h3 19, h4 16, h5 13, h6 11.
    def test_heading_sizes_and_weight(self):
        sizes = {"h1": 32, "h2": 24, "h3": 19, "h4": 16, "h5": 13, "h6": 11}
        for tag, size in sizes.items():
            with self.subTest(tag=tag):
                t = by_text(page(f"<{tag}>Title</{tag}>"), "Title")
                self.assertEqual((t.size, t.weight), (size, "bold"))


class BaseText(unittest.TestCase):
    # Q67: 16px, normal, #000000; page 800 wide with 13px side margins.
    def test_defaults(self):
        t = by_text(page("<p>word</p>"), "word")
        self.assertEqual((t.size, t.weight, t.style, t.color, t.family),
                         (16, "normal", "normal", "#000000", "default"))
        self.assertEqual(t.x, HSTEP)
        self.assertEqual(CONTENT_WIDTH, 800 - 2 * 13)

    # Q67/Q54: line height is 1.25 x size.
    def test_line_height(self):
        p = page("<p>one<br />two</p>")
        self.assertEqual(by_text(p, "two").y - by_text(p, "one").y, 20)

    # Q68: strong/b bold, em/i italic, code/pre monospace.
    def test_element_defaults(self):
        p = page("<p><strong>s</strong> <b>b</b> <em>e</em> <i>i</i> "
                 "<code>c</code></p><pre>m</pre>")
        self.assertEqual(by_text(p, "s").weight, "bold")
        self.assertEqual(by_text(p, "b").weight, "bold")
        self.assertEqual(by_text(p, "e").style, "italic")
        self.assertEqual(by_text(p, "i").style, "italic")
        self.assertEqual(by_text(p, "c").family, "monospace")
        self.assertEqual(by_text(p, "m").family, "monospace")

    # Q68: links #0000EE with an underline.
    def test_link_color_and_underline(self):
        p = page('<p><a href="https://e.example/">go there</a></p>')
        go, there = by_text(p, "go"), by_text(p, "there")
        self.assertEqual((go.color, there.color), ("#0000EE", "#0000EE"))
        lines = kinds(p, "line")
        self.assertEqual(len(lines), 1)
        line = lines[0]
        self.assertEqual(line.color, "#0000EE")
        self.assertEqual(line.x1, go.x)
        self.assertEqual(line.x2, there.x + text_width("there", 16))
        self.assertGreater(line.y1, go.y)
        self.assertLessEqual(line.y1, go.y + 20)


class VerticalSpacing(unittest.TestCase):
    # Q69: 1em margins on p; adjacent margins collapse to the larger one.
    def test_paragraph_margins_collapse(self):
        p = page("<p>one</p><p>two</p>")
        one, two = by_text(p, "one"), by_text(p, "two")
        self.assertEqual(one.y, VSTEP + 16)
        self.assertEqual(two.y, one.y + 20 + 16)   # not + 32

    def test_larger_margin_wins(self):
        # h1 bottom margin 0.67em x 32px = 21.44px > p top margin 16px
        p = page("<h1>T</h1><p>body</p>")
        t, body = by_text(p, "T"), by_text(p, "body")
        self.assertAlmostEqual(body.y, t.y + 40 + 21.44, places=2)

    def test_margin_elements(self):
        for tag, inner in (("p", "x"), ("blockquote", "x"), ("pre", "x"),
                           ("ul", "<li>x</li>"), ("ol", "<li>x</li>"),
                           ("table", "<tr><td>x</td></tr>"), ("form", "x")):
            with self.subTest(tag=tag):
                p = page(f"<{tag}>{inner}</{tag}><div>after</div>")
                x, after = by_text(p, "x"), by_text(p, "after")
                self.assertGreaterEqual(x.y, VSTEP + 16)
                self.assertGreaterEqual(after.y - (x.y + 20), 16)


class Whitespace(unittest.TestCase):
    # Q70: whitespace runs collapse to one space outside pre.
    def test_collapse(self):
        p = page("<p>a   \n\t  b</p>")
        a, b = by_text(p, "a"), by_text(p, "b")
        self.assertAlmostEqual(b.x - a.x, text_width("a ", 16), places=2)

    # Q70: pre keeps spaces and newlines and expands tabs to 8-column stops.
    def test_pre_preserves(self):
        p = page("<pre>a  b\nc\td</pre>")
        lines = [c.text for c in texts(p)]
        self.assertEqual(lines, ["a  b", "c       d"])
        self.assertEqual(texts(p)[1].y - texts(p)[0].y, 20)

    # Q72: pre is not wrapped; the page grows for horizontal scrolling.
    def test_pre_unwrapped(self):
        p = page("<pre>" + "x" * 200 + "</pre>")
        self.assertEqual([c.text for c in texts(p)], ["x" * 200])
        self.assertGreaterEqual(p.width, HSTEP + text_width("x" * 200, 16))


class LongWords(unittest.TestCase):
    # Q72: overlong words wrap in ordinary text and table cells.
    def test_word_broken_at_line_width(self):
        p = page("<p>" + "x" * 100 + "</p>")
        chunks = [c.text for c in texts(p)]
        self.assertEqual("".join(chunks), "x" * 100)
        self.assertEqual(chunks, ["x" * 80, "x" * 20])   # 80 x 9.6 = 768 <= 774
        for c in texts(p):
            self.assertLessEqual(c.x + text_width(c.text, 16), HSTEP + CONTENT_WIDTH)
        self.assertEqual(p.width, 800)

    def test_word_broken_in_table_cell(self):
        p = page("<table><tr><td>" + "y" * 100 + "</td><td>z</td></tr></table>")
        chunks = [c for c in texts(p) if c.text.startswith("y")]
        self.assertGreater(len(chunks), 1)
        cell_right = HSTEP + CONTENT_WIDTH / 2
        for c in chunks:
            self.assertLessEqual(c.x + text_width(c.text, 16), cell_right)


class BlockquoteAndRule(unittest.TestCase):
    # Q71: blockquote indented 40px on both sides.
    def test_blockquote_indent(self):
        words = " ".join(["w"] * 200)
        p = page(f"<blockquote>{words}</blockquote>")
        xs = [c.x for c in texts(p)]
        self.assertEqual(min(xs), HSTEP + 40)
        for c in texts(p):
            self.assertLessEqual(c.x + text_width(c.text, 16), HSTEP + CONTENT_WIDTH - 40)

    # Q71: hr is a 1px gray line across the content width, 8px margins.
    def test_hr(self):
        p = page("<div>a</div><hr /><div>b</div>")
        (line,) = kinds(p, "line")
        a, b = by_text(p, "a"), by_text(p, "b")
        self.assertEqual((line.x1, line.x2, line.width, line.color),
                         (HSTEP, HSTEP + CONTENT_WIDTH, 1, "#808080"))
        self.assertEqual(line.y1, a.y + 20 + 8)
        self.assertEqual(b.y, line.y1 + 1 + 8)


class StyleApplication(unittest.TestCase):
    # Q73: color, font-size, font-weight, font-style, text-align inherit;
    # background-color, margin, padding do not.
    def test_inherited_properties(self):
        p = page('<div style="color: #112233; font-size: 20px; font-weight: bold; '
                 'font-style: italic; text-align: right"><span>in</span></div>')
        t = by_text(p, "in")
        self.assertEqual((t.color, t.size, t.weight, t.style),
                         ("#112233", 20, "bold", "italic"))
        self.assertAlmostEqual(t.x + text_width("in", 20), HSTEP + CONTENT_WIDTH, places=2)

    def test_non_inherited_properties(self):
        p = page('<div style="background-color: #FFFF00; padding: 10px; margin: 10px">'
                 '<p style="margin: 0px">in</p></div>')
        rects = kinds(p, "rect")
        self.assertEqual(len(rects), 1)               # only the div paints
        t = by_text(p, "in")
        self.assertEqual(t.x, HSTEP + 10 + 10)         # not + 20 more

    # Q74: margin and padding on all four sides; background fills the
    # padding box; text-align positions each line.
    def test_block_box(self):
        p = page('<div style="margin: 10px; padding: 5px; background-color: #ABCDEF">'
                 'x</div><div>next</div>')
        (rect,) = kinds(p, "rect")
        x, nxt = by_text(p, "x"), by_text(p, "next")
        self.assertEqual((rect.x, rect.y), (HSTEP + 10, VSTEP + 10))
        self.assertEqual(rect.w, CONTENT_WIDTH - 20)
        self.assertEqual(rect.h, 5 + 20 + 5)
        self.assertEqual(rect.fill, "#ABCDEF")
        self.assertEqual((x.x, x.y), (HSTEP + 15, VSTEP + 15))
        self.assertEqual(nxt.y, rect.y + rect.h + 10)

    def test_text_align(self):
        for align, expected in (("left", HSTEP),
                                ("center", HSTEP + (CONTENT_WIDTH - text_width("mid", 16)) / 2),
                                ("right", HSTEP + CONTENT_WIDTH - text_width("mid", 16))):
            with self.subTest(align=align):
                t = by_text(page(f'<p style="text-align: {align}">mid</p>'), "mid")
                self.assertAlmostEqual(t.x, expected, places=2)

    # Q75: inline margin/padding add horizontal space only; inline
    # background paints behind the element's text on each line.
    def test_inline_box(self):
        p = page('<p>a <span style="padding: 5px; margin: 3px; '
                 'background-color: #00FF00">mid</span> z</p>')
        a, mid, z = by_text(p, "a"), by_text(p, "mid"), by_text(p, "z")
        self.assertAlmostEqual(mid.x, a.x + text_width("a ", 16) + 3 + 5, places=2)
        self.assertEqual(mid.y, a.y)                    # no vertical shift
        self.assertAlmostEqual(z.x, mid.x + text_width("mid", 16) + 5 + 3
                               + text_width(" ", 16), places=2)
        (rect,) = kinds(p, "rect")
        self.assertAlmostEqual(rect.x, mid.x - 5, places=2)
        self.assertAlmostEqual(rect.w, text_width("mid", 16) + 10, places=2)
        self.assertEqual(rect.fill, "#00FF00")

    def test_inline_background_per_line(self):
        words = " ".join(["w"] * 120)
        p = page(f'<p><span style="background-color: #00FF00">{words}</span></p>')
        line_ys = sorted({c.y for c in texts(p)})
        self.assertGreater(len(line_ys), 1)
        self.assertEqual(sorted(r.y for r in kinds(p, "rect")), line_ys)

    def test_style_font_size_changes_line_height(self):
        p = page('<p style="font-size: 40px">big<br />next</p>')
        self.assertEqual(by_text(p, "next").y - by_text(p, "big").y, 50)


class Lists(unittest.TestCase):
    # Q76: ul markers by depth; ol 1., 2. restarting per list; 40px indent;
    # marker right-aligned in the indent.
    def markers(self, p):
        return [c.text for c in texts(p) if c.text in ("•", "◦", "▪")
                or c.text.endswith(".")]

    # Q76: ul markers by depth; ol 1., 2. restarting per list; 40px indent; marker right-aligned in the indent.
    def test_ul_markers_by_depth(self):
        p = page("<ul><li>a<ul><li>b<ul><li>c<ul><li>d</li></ul></li></ul></li></ul></li></ul>")
        self.assertEqual(self.markers(p), ["•", "◦", "▪", "▪"])

    # Q76: ul markers by depth; ol 1., 2. restarting per list; 40px indent; marker right-aligned in the indent.
    def test_ol_numbers_restart(self):
        p = page("<ol><li>a</li><li>b<ol><li>c</li></ol></li><li>d</li></ol>"
                 "<ol><li>e</li></ol>")
        self.assertEqual(self.markers(p), ["1.", "2.", "1.", "3.", "1."])

    # Q76: ul markers by depth; ol 1., 2. restarting per list; 40px indent; marker right-aligned in the indent.
    def test_indent_and_marker_position(self):
        p = page("<ul><li>item</li></ul>")
        item, bullet = by_text(p, "item"), by_text(p, "•")
        self.assertEqual(item.x, HSTEP + 40)
        self.assertEqual(bullet.y, item.y)
        right = bullet.x + text_width("•", 16)
        self.assertLess(right, item.x)
        self.assertGreater(bullet.x, HSTEP)
        nested = page("<ul><li>a<ul><li>b</li></ul></li></ul>")
        self.assertEqual(by_text(nested, "b").x, HSTEP + 80)

    # Q76: ul markers by depth; ol 1., 2. restarting per list; 40px indent; marker right-aligned in the indent.
    def test_marker_right_aligned(self):
        p = page("<ol>" + "<li>x</li>" * 10 + "</ol>")
        one, ten = by_text(p, "1."), by_text(p, "10.")
        self.assertAlmostEqual(one.x + text_width("1.", 16),
                               ten.x + text_width("10.", 16), places=2)


class Tables(unittest.TestCase):
    # Q77: equal-width columns; cells wrap; short rows leave empty slots;
    # row height is the tallest cell. Q78: 4px padding, th bold centered,
    # 1px #808080 borders.
    def cells(self, p):
        return [r for r in kinds(p, "rect") if r.outline == "#808080"]

    # Q77: equal-width columns; cells wrap; short rows leave empty slots; row height is the tallest cell. Q78: 4px padding, th bold centered, 1px #808080 borders. §11 "a simple grid with wrapping cells".
    def test_equal_columns(self):
        p = page("<table><tr><td>a</td><td>b</td></tr></table>")
        a, b = by_text(p, "a"), by_text(p, "b")
        self.assertEqual(a.x, HSTEP + 4)
        self.assertEqual(b.x, HSTEP + CONTENT_WIDTH / 2 + 4)
        widths = {r.w for r in self.cells(p)}
        self.assertEqual(widths, {CONTENT_WIDTH / 2})

    # Q77: equal-width columns; cells wrap; short rows leave empty slots; row height is the tallest cell. Q78: 4px padding, th bold centered, 1px #808080 borders. §11 "a simple grid with wrapping cells".
    def test_short_rows_and_row_height(self):
        words = " ".join(["w"] * 60)
        p = page(f"<table><tr><td>{words}</td><td>b</td><td>c</td></tr>"
                 "<tr><td>only</td></tr></table>")
        cells = self.cells(p)
        self.assertEqual(len(cells), 4)                   # empty slots not drawn
        self.assertEqual({r.w for r in cells}, {CONTENT_WIDTH / 3})
        row1 = [r for r in cells if r.y == cells[0].y]
        self.assertEqual(len(row1), 3)
        self.assertEqual(len({r.h for r in row1}), 1)     # tallest cell wins
        self.assertGreater(row1[0].h, 20 + 8)

    # Q77: equal-width columns; cells wrap; short rows leave empty slots; row height is the tallest cell. Q78: 4px padding, th bold centered, 1px #808080 borders. §11 "a simple grid with wrapping cells".
    def test_th_bold_centered(self):
        p = page("<table><tr><th>head</th><th>x</th></tr></table>")
        head = by_text(p, "head")
        self.assertEqual(head.weight, "bold")
        cell = self.cells(p)[0]
        self.assertAlmostEqual(head.x, cell.x + 4 + (cell.w - 8 - text_width("head", 16)) / 2,
                               places=2)

    # Q77: equal-width columns; cells wrap; short rows leave empty slots; row height is the tallest cell. Q78: 4px padding, th bold centered, 1px #808080 borders. §11 "a simple grid with wrapping cells".
    def test_borders(self):
        p = page("<table><tr><td>a</td></tr></table>")
        (cell,) = self.cells(p)
        self.assertEqual((cell.outline, cell.fill), ("#808080", None))

    # Q77: the table grows when a fixed-size control, image, or pre needs room.
    def test_table_grows_for_controls(self):
        p = page("<table><tr>" + "<td><input /></td>" * 5 + "</tr></table>")
        widths = {r.w for r in self.cells(p)}
        self.assertEqual(widths, {200 + 8})               # equal, at least 208
        self.assertGreaterEqual(p.width, HSTEP + 5 * 208)

    def test_table_grows_for_pre(self):
        p = page("<table><tr><td><pre>" + "p" * 100 + "</pre></td><td>b</td></tr></table>")
        need = text_width("p" * 100, 16) + 8
        self.assertEqual({r.w for r in self.cells(p)}, {need})


class Images(unittest.TestCase):
    # Q79: both dims exact; one keeps aspect; neither uses decoded size
    # shrunk to fit; inline flow; line grows to the tallest image.
    def store(self, **sources):
        return ImageStore(lambda src, limit: sources.get(src))

    # §11 images; Q79: both dims exact; one keeps aspect; neither uses decoded size shrunk to fit; inline flow; line grows to the tallest image.
    def test_explicit_size(self):
        p = page('<p><img src="a.png" width="30" height="10" /></p>',
                 self.store(**{"a.png": png(4, 4)}))
        (img,) = kinds(p, "image")
        self.assertEqual((img.w, img.h), (30, 10))

    # §11 images; Q79: both dims exact; one keeps aspect; neither uses decoded size shrunk to fit; inline flow; line grows to the tallest image.
    def test_one_dimension_keeps_aspect(self):
        s = self.store(**{"a.png": png(40, 20)})
        (img,) = kinds(page('<p><img src="a.png" width="10" /></p>', s), "image")
        self.assertEqual((img.w, img.h), (10, 5))
        (img,) = kinds(page('<p><img src="a.png" height="10" /></p>', s), "image")
        self.assertEqual((img.w, img.h), (20, 10))

    # §11 images; Q79: both dims exact; one keeps aspect; neither uses decoded size shrunk to fit; inline flow; line grows to the tallest image.
    def test_intrinsic_size_and_shrink_to_fit(self):
        s = self.store(**{"a.png": png(40, 20), "wide.png": png(1548, 100)})
        (img,) = kinds(page('<p><img src="a.png" /></p>', s), "image")
        self.assertEqual((img.w, img.h), (40, 20))
        (img,) = kinds(page('<p><img src="wide.png" /></p>', s), "image")
        self.assertEqual((img.w, img.h), (CONTENT_WIDTH, 50))

    # §11 images; Q79: both dims exact; one keeps aspect; neither uses decoded size shrunk to fit; inline flow; line grows to the tallest image.
    def test_inline_flow_and_line_height(self):
        s = self.store(**{"a.png": png(4, 4)})
        p = page('<p>left <img src="a.png" width="30" height="50" /> right<br />next</p>', s)
        left, right, nxt = by_text(p, "left"), by_text(p, "right"), by_text(p, "next")
        (img,) = kinds(p, "image")
        self.assertAlmostEqual(img.x, left.x + text_width("left ", 16), places=2)
        self.assertGreater(right.x, img.x + 30)
        self.assertEqual(img.y + 50, left.y + 20)        # bottoms aligned
        self.assertEqual(nxt.y, img.y + 50)              # line grew to 50

    # Q80: fallback box with alt text, sized by attributes or by the text;
    # [image] when alt is missing or empty.
    def test_fallback_with_alt(self):
        p = page('<p><img src="missing.png" alt="A cat" /></p>', self.store())
        self.assertEqual(kinds(p, "image"), [])
        (box,) = kinds(p, "rect")
        self.assertEqual(box.outline, "#808080")
        self.assertEqual([c.text for c in texts(p)], ["A cat"])
        cat = texts(p)[0]
        self.assertAlmostEqual(box.w, text_width("A cat", 16) + 8, places=2)
        self.assertGreaterEqual(cat.x, box.x)

    def test_fallback_sized_by_attributes(self):
        p = page('<p><img src="missing.png" alt="x" width="120" height="80" /></p>')
        (box,) = kinds(p, "rect")
        self.assertEqual((box.w, box.h), (120, 80))

    def test_fallback_placeholder_without_alt(self):
        for img in ('<img src="m.png" />', '<img src="m.png" alt="" />'):
            with self.subTest(img=img):
                p = page(f"<p>{img}</p>")
                self.assertEqual([c.text for c in texts(p)], ["[image]"])


class Controls(unittest.TestCase):
    # Q84: input 200px wide, one line high; password masked.
    def control(self, body):
        (c,) = kinds(page(body), "control")
        return c

    # Q84: input 200px wide, one line high; Q84/Q91 placeholder display-only, value in initial.
    def test_text_input(self):
        c = self.control('<p><input id="q" value="hello" placeholder="Search" /></p>')
        self.assertEqual((c.control, c.id, c.w, c.h), ("input", "q", 200, 24))
        self.assertEqual(c.to_json()["initial"], "hello")
        self.assertEqual(c.to_json()["placeholder"], "Search")
        self.assertFalse(c.to_json()["masked"])

    # Q91: password --dump includes masked: true and omits initial.
    def test_password_not_in_dump(self):
        c = self.control('<p><input type="password" value="s3cret" /></p>')
        j = c.to_json()
        self.assertEqual(j["control"], "password")
        self.assertTrue(j["masked"])
        self.assertNotIn("initial", j)
        self.assertNotIn("s3cret", json.dumps(j))

    # Q85: textarea 200 x 60, initial text is the element's text.
    def test_textarea(self):
        c = self.control('<div><textarea placeholder="Say">line1\nline2</textarea></div>')
        self.assertEqual((c.control, c.w, c.h), ("textarea", 200, 60))
        self.assertEqual(c.to_json()["initial"], "line1\nline2")

    # Q86: fields in a form with cap start empty (§7 "Forms with cap ignore
    # value"; "Forms with cap ignore this text").
    def test_capped_form_fields_start_empty(self):
        p = page('<form cap="save-comment"><input value="seed" />'
                 '<textarea>seed text</textarea><input type="password" value="pw" />'
                 '</form><form><input value="kept" /></form>')
        initials = [c.to_json().get("initial") for c in kinds(p, "control")]
        self.assertEqual(initials, ["", "", None, "kept"])
        pw = [c for c in kinds(p, "control") if c.control == "password"][0]
        self.assertEqual(p.controls[pw.key].initial, "")

    # Q91: Tk reads the actual value from private control state.
    def test_private_control_state(self):
        p = page('<p><input type="password" value="s3cret" /></p>')
        (c,) = kinds(p, "control")
        self.assertEqual(p.controls[c.key].initial, "s3cret")

    # Q87: button drawn as #E0E0E0 box, 1px border, 4px padding, text.
    def test_button(self):
        p = page('<p><button id="add">Add one</button></p>')
        (box,) = kinds(p, "rect")
        (ctl,) = kinds(p, "control")
        add = by_text(p, "Add")
        self.assertEqual((box.fill, box.outline), ("#E0E0E0", "#808080"))
        self.assertEqual((add.x, add.y), (box.x + 4, box.y + 4))
        self.assertAlmostEqual(box.w, text_width("Add one", 16) + 8, places=2)
        self.assertEqual(box.h, 20 + 8)
        self.assertEqual((ctl.control, ctl.id, ctl.x, ctl.y, ctl.w, ctl.h),
                         ("button", "add", box.x, box.y, box.w, box.h))

    # Q88: label is plain inline text.
    def test_label_text(self):
        p = page('<p><label for="f">Name</label> <input id="f" /></p>')
        self.assertEqual(by_text(p, "Name").weight, "normal")


class Viewport(unittest.TestCase):
    # Q89: clamp scrolling to the content bounds.
    def test_clamp(self):
        from html598.viewport import clamp_scroll
        self.assertEqual(clamp_scroll(-50, -50, 1000, 2000), (0, 0))
        self.assertEqual(clamp_scroll(10**6, 10**6, 1000, 2000), (200, 1400))
        self.assertEqual(clamp_scroll(10**6, 10**6, 300, 300), (0, 0))
        self.assertEqual(clamp_scroll(50, 60, 1000, 2000), (50, 60))

    def test_page_bounds(self):
        p = page("<p>x</p>")
        self.assertEqual(p.width, 800)
        self.assertGreaterEqual(p.height, by_text(p, "x").y + 20)


class HitRegions(unittest.TestCase):
    # Q130: link hit boxes in Page.links, not drawing commands.
    def test_link_hits(self):
        p = page('<p>see <a href="next.h598">the next page</a> now</p>')
        (hit,) = p.links
        the, pg = by_text(p, "the"), by_text(p, "page")
        self.assertEqual(hit.href, "next.h598")
        self.assertEqual((hit.x, hit.y), (the.x, the.y))
        self.assertAlmostEqual(hit.x + hit.w, pg.x + text_width("page", 16), places=2)
        self.assertEqual(hit.h, 20)
        self.assertNotIn("link", {c.kind for c in p.commands})

    def test_link_hits_per_line_and_images(self):
        words = " ".join(["w"] * 120)
        p = page(f'<p><a href="#t">{words}</a></p><p id="t">t</p>')
        self.assertGreater(len(p.links), 1)
        self.assertEqual({h.href for h in p.links}, {"#t"})
        store = ImageStore(lambda src, limit: png(30, 10))
        p = page('<p><a href="x.h598"><img src="a.png" /></a></p>', store)
        (hit,) = p.links
        (img,) = kinds(p, "image")
        self.assertEqual((hit.x, hit.y, hit.w, hit.h), (img.x, img.y, 30, 10))

    # Q88: label hit boxes, so a click focuses the for control.
    def test_label_hits(self):
        p = page('<p><label for="f">Your name</label> <input id="f" /></p>')
        (hit,) = p.labels
        your = by_text(p, "Your")
        self.assertEqual((hit.href, hit.x, hit.y), ("f", your.x, your.y))

    # Q125/Q127: element positions for fragment scrolling.
    def test_positions(self):
        p = page('<p id="a">x</p><div id="b"><span id="c">in</span></div>'
                 '<p>t <img id="d" src="m.png" alt="d" /></p>')
        self.assertEqual(p.positions["a"], VSTEP + 16)
        self.assertEqual(p.positions["c"], by_text(p, "in").y)
        self.assertEqual(set(p.positions), {"a", "b", "c", "d"})

    # Review finding 4 (R9-18), Q125/Q127: an empty inline element with an ID
    # (a converted <a name="..."></a>) still gets a scroll position: the top
    # of the line it sits on. Nothing is drawn for it.
    def test_empty_inline_element_position(self):
        body = ("<p>top</p>" + "<p>filler</p>" * 30 +
                '<p>before {} after</p><p><span id="solo"></span></p><p>end</p>')
        with_ids = layout_page(parse(doc(body.format('<span id="t"></span>'))))
        without = layout_page(parse(doc(body.format("<span></span>"))))   # same markup, no ID
        self.assertEqual(with_ids.positions["t"], by_text(with_ids, "before").y)
        self.assertEqual(with_ids.positions["t"], by_text(with_ids, "after").y)
        self.assertGreater(with_ids.positions["solo"], by_text(with_ids, "after").y)
        self.assertLess(with_ids.positions["solo"], by_text(with_ids, "end").y)
        self.assertEqual([c.to_json() for c in with_ids.commands],
                         [c.to_json() for c in without.commands])
        self.assertEqual(with_ids.links, without.links)

    # R9-18: an empty ID element on a trailing line (after a final <br />)
    # still gets a position: the bottom of the paragraph's text.
    def test_empty_inline_element_after_final_break(self):
        p = page('<p>text<br /><span id="t"></span></p><p>next</p>')
        text = by_text(p, "text")
        self.assertGreater(p.positions["t"], text.y)
        self.assertLess(p.positions["t"], by_text(p, "next").y)

    # R9-18: an empty link keeps its target position but no click region.
    def test_empty_link_position_without_hit_region(self):
        p = layout_page(parse(doc('<p>x <a id="e" href="#e"></a> y</p>')))
        self.assertEqual(p.positions["e"], by_text(p, "x").y)
        self.assertEqual(p.links, [])


class DemoPage(unittest.TestCase):
    # §11 renderer features together; tests/pages/stage3_demo.h598 is the
    # manual Tk check page for Stage 3.
    def test_demo_page_lays_out(self):
        with open(os.path.join(ROOT, "tests", "pages", "stage3_demo.h598"), "rb") as f:
            p = layout_page(parse(f.read()))
        self.assertEqual(p.title, "Stage 3 renderer demo")
        self.assertEqual({c.kind for c in p.commands},
                         {"text", "rect", "line", "control"})
        self.assertGreater(p.width, 800)          # unwrapped pre scrolls
        self.assertGreater(p.height, 600)


class Dump(unittest.TestCase):
    # Q91: --dump prints every command kind, with no password value.
    def test_dump_kinds(self):
        body = ('<div style="background-color: #EEEEEE"><a href="https://e.example/">l</a>'
                '<img src="m.png" alt="alt" /><input type="password" value="pw-secret" />'
                '<button>b</button></div><hr />')
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "k.h598")
            with open(path, "wb") as f:
                f.write(doc(body))
            out = subprocess.run([sys.executable, "-m", "html598", "--dump", path],
                                 cwd=ROOT, capture_output=True, check=True)
        dumped = json.loads(out.stdout)
        self.assertEqual({c["kind"] for c in dumped}, {"text", "rect", "line", "control"})
        self.assertNotIn(b"pw-secret", out.stdout)
        expected = [c.to_json() for c in layout_page(parse(doc(body))).commands]
        self.assertEqual(dumped, expected)


if __name__ == "__main__":
    unittest.main()
