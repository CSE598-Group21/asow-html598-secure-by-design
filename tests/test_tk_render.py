"""Stage 3: Tk painter and window behavior with a real Tk interpreter.

Spec §11: "The Tk painter creates editable text controls and masks password
fields." "The painter uses ImageTk.PhotoImage and displays alternate text or
a placeholder when an image is unavailable." "The Tk painter uses those
commands." Decisions Q84-Q91. Visual appearance is a separate manual check.
"""
import os
import tempfile
import tkinter
import unittest

from html598.images import ImageStore
from html598.layout import layout_page
from html598.parser import parse
from tests.helpers import doc, png

ITEM_TYPE = {"text": "text", "rect": "rectangle", "line": "line",
             "image": "image", "control": "window"}


class TkPainter(unittest.TestCase):
    def setUp(self):
        from html598.browser import open_browser
        self.tmp = tempfile.TemporaryDirectory()
        self.open_browser = open_browser

    def tearDown(self):
        for b in getattr(self, "browsers", []):
            b.close()                       # Q178: closes the window and releases the bundle folder
        self.tmp.cleanup()

    def open(self, body, title=None, images=None, name="page.h598"):
        path = os.path.join(self.tmp.name, name)
        with open(path, "wb") as f:
            f.write(doc(body, title))
        b = self.open_browser(path, images=images)
        self.browsers = getattr(self, "browsers", []) + [b]
        b.window.update()
        return b

    # §11 "The Tk painter uses those commands": one canvas item per command
    # (buttons are drawn by their rect and text; the control has no item).
    def test_one_canvas_item_per_command(self):
        store = ImageStore(lambda src, limit: png(8, 8) if src == "a.png" else None)
        b = self.open('<div style="background-color: #EEEEEE"><a href="#t">link</a>'
                      '<img src="a.png" /><img src="gone.png" alt="gone" /><hr />'
                      '<input id="t" /><textarea>t</textarea><button>b</button></div>',
                      images=store)
        expected = [ITEM_TYPE[c.kind] for c in b.page.commands
                    if not (c.kind == "control" and c.control == "button")]
        actual = [b.canvas.type(i) for i in b.canvas.find_all()]
        self.assertEqual(actual, expected)

    # §11 "ImageTk.PhotoImage"
    def test_image_painted_with_photoimage(self):
        store = ImageStore(lambda src, limit: png(8, 6))
        b = self.open('<p><img src="a.png" /></p>', images=store)
        (item,) = [i for i in b.canvas.find_all() if b.canvas.type(i) == "image"]
        name = b.canvas.itemcget(item, "image")
        self.assertEqual(b.window.tk.call("image", "type", name), "photo")
        self.assertEqual((b.window.tk.call("image", "width", name),
                          b.window.tk.call("image", "height", name)), (8, 6))

    # §11 "creates editable text controls and masks password fields"; Q84,
    # Q85, Q91: Tk reads the actual value from private control state.
    def test_controls(self):
        b = self.open('<p><input id="u" value="ann" /><input id="p" type="password" '
                      'value="s3cret" /></p><div><textarea id="t">hello</textarea></div>')
        u, p, t = (b.widgets[c.key] for c in b.page.commands if c.kind == "control")
        self.assertIsInstance(u.widget, tkinter.Entry)
        self.assertEqual(u.value(), "ann")
        self.assertEqual(p.widget.cget("show"), "•")
        self.assertEqual(p.value(), "s3cret")
        self.assertIsInstance(t.widget, tkinter.Text)
        self.assertEqual(t.value(), "hello")

    # Q84/Q85: placeholders are display-only for inputs and textareas.
    def test_placeholders_display_only(self):
        b = self.open('<p><input placeholder="Search" /></p>'
                      '<div><textarea placeholder="Say something"></textarea></div>')
        inp, ta = (b.widgets[c.key] for c in b.page.commands if c.kind == "control")
        self.assertEqual(inp.widget.get(), "Search")
        self.assertEqual(inp.value(), "")
        self.assertEqual(ta.widget.get("1.0", "end-1c"), "Say something")
        self.assertEqual(ta.value(), "")
        inp.widget.event_generate("<FocusIn>")
        self.assertEqual(inp.widget.get(), "")
        inp.widget.insert(0, "typed")
        inp.widget.event_generate("<FocusOut>")
        self.assertEqual(inp.value(), "typed")

    def test_password_placeholder_is_not_masked(self):
        b = self.open('<p><input type="password" placeholder="Password" /></p>')
        (pw,) = b.widgets.values()
        self.assertEqual(pw.widget.cget("show"), "")
        self.assertEqual(pw.value(), "")
        pw.widget.event_generate("<FocusIn>")
        self.assertEqual(pw.widget.cget("show"), "•")

    # §11 editable text controls; Q89: user input survives a redraw
    # (scrolling recreates canvas items only).
    def test_input_survives_redraw(self):
        b = self.open("<p><input /></p>" + "<p>x</p>" * 80)
        (inp,) = b.widgets.values()
        inp.widget.insert(0, "kept")
        b.scroll_by(0, 100)
        self.assertEqual(inp.value(), "kept")

    # Q89: ↓ 100px, ↑, mouse wheel, horizontal scrolling, clamped.
    def test_scrolling_clamped(self):
        b = self.open("<p>x</p>" * 60 + "<pre>" + "w" * 200 + "</pre>")
        self.assertGreater(b.page.height, 600)
        b.handle_down(None)
        self.assertEqual(b.scroll, 100)
        b.handle_up(None)
        b.handle_up(None)
        self.assertEqual(b.scroll, 0)
        for _ in range(100):
            b.handle_down(None)
        self.assertEqual(b.scroll, b.page.height - 600)
        b.handle_right(None)
        self.assertGreater(b.scroll_x, 0)
        for _ in range(100):
            b.handle_right(None)
        self.assertEqual(b.scroll_x, b.page.width - 800)
        b.handle_left(None)
        self.assertLess(b.scroll_x, b.page.width - 800)

    def test_mouse_wheel(self):
        b = self.open("<p>x</p>" * 60)
        ev = type("E", (), {"delta": -1, "state": 0})()
        b.handle_wheel(ev)
        self.assertGreater(b.scroll, 0)
        ev.delta = 1
        for _ in range(50):
            b.handle_wheel(ev)
        self.assertEqual(b.scroll, 0)

    def test_short_page_does_not_scroll(self):
        b = self.open("<p>x</p>")
        b.handle_down(None)
        b.handle_right(None)
        self.assertEqual((b.scroll, b.scroll_x), (0, 0))

    def test_painted_positions_follow_scroll(self):
        b = self.open("<p>first</p>" + "<p>x</p>" * 60)
        first = [c for c in b.page.commands if c.kind == "text"][0]
        b.handle_down(None)
        item = b.canvas.find_all()[0]
        self.assertEqual(tuple(b.canvas.coords(item)), (first.x, first.y - 100))

    # Q90: window title is the root title, else the file name.
    def test_window_title(self):
        self.assertEqual(self.open("<p>x</p>", title="Named").window.title(), "Named")
        self.assertEqual(self.open("<p>x</p>", name="untitled.h598").window.title(),
                         "untitled.h598")


if __name__ == "__main__":
    unittest.main()
