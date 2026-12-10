"""Stage 1: real Tk integration, recorded separately from headless results.

Spec §1: "with the upstream window and canvas as its desktop base."
Spec §11: "The Tk painter uses those commands."
Decision Q5: reuse the upstream Tk window and canvas; open the local fixture
with our parser and renderer.

This test creates a real Tk window and reads back the canvas items. It does
not prove that a human sees the page; that visual check is separate and is
NOT VERIFIED until the owner confirms it.
"""
import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MINIMAL = os.path.join(ROOT, "tests", "pages", "minimal.h598")


class RealTkWindow(unittest.TestCase):
    def test_upstream_window_canvas_shows_layout_commands(self):
        from html598.browser import open_browser
        from html598.parser import parse
        from html598.layout import layout

        browser = open_browser(MINIMAL)
        try:
            import lab8  # on sys.path once the upstream class is loaded
            browser.window.update()
            # The window and canvas are the upstream ones (Decision Q5).
            self.assertIsInstance(browser, lab8.Browser)
            self.assertEqual(browser.window.title(), "Minimal page")
            items = browser.canvas.find_all()
            shown = [browser.canvas.itemcget(i, "text") for i in items]
            with open(MINIMAL, "rb") as f:
                commands = layout(parse(f.read()))
            self.assertEqual(shown, [c.text for c in commands])
            coords = [tuple(browser.canvas.coords(i)) for i in items]
            self.assertEqual(coords, [(float(c.x), float(c.y)) for c in commands])
        finally:
            browser.window.destroy()


if __name__ == "__main__":
    unittest.main()
