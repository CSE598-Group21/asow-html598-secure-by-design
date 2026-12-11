"""Stage 6: scripts in the real Tk window, and settled dump/window parity.

Spec §12 "Register a callback for click on a supported button or input on an
editable field. The browser supplies the events." Spec §11 "The prototype
relayouts the page after a change and groups updates from one event into a
single redraw." §14 scenarios 5 and 10. Decisions Q37, Q139, Q141, Q143.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

from html598.broker import ImageWorker, RecordingTransport
from html598.cookies import CookieJar
from html598.policy import load_policy
from html598.session import Session
from tests.helpers import png, new_session
from tests.net_helpers import http_response

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXAMPLES = os.path.join(ROOT, "examples")
H598 = [("Content-Type", "text/h598")]


class Event:
    def __init__(self, widget, x, y):
        self.widget, self.x, self.y = widget, x, y


def canvas_texts(b):
    return [b.canvas.itemcget(i, "text") for i in b.canvas.find_all()
            if b.canvas.type(i) == "text"]


class Base(unittest.TestCase):
    def setUp(self):
        from html598.browser import open_browser
        self.open_browser = open_browser
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp)
        self.browsers = []

    def tearDown(self):
        for b in self.browsers:
            b.close()

    def open(self, target, session):
        b = self.open_browser(target, session=session)
        self.browsers.append(b)
        b.window.update()
        return b

    def bundle(self, page, scripts, engine="dukpy"):
        root = os.path.join(self.tmp, "b")
        os.makedirs(root, exist_ok=True)
        with open(os.path.join(root, "page.h598"), "w", encoding="utf-8", newline="") as f:
            f.write(page)
        entries = []
        for name, src in scripts:
            with open(os.path.join(root, name), "w", encoding="utf-8", newline="") as f:
                f.write(src)
            entries.append({"asset": name, "sha256": hashlib.sha256(src.encode()).hexdigest()})
        pol = os.path.join(self.tmp, "p.json")
        with open(pol, "w", encoding="utf-8", newline="") as f:
            json.dump({"version": 1, "documents": [{"bundleDocument": "page.h598",
                                                    "scripts": entries}]}, f)
        s = new_session(self, policy=load_policy(pol, root), bundle_root=root, js_engine=engine,
                    transport=RecordingTransport(), stderr=open(os.devnull, "w", encoding="utf-8", newline=""))
        return self.open(os.path.join(root, "page.h598"), s)

    def click(self, b, element_id):
        cmd = next(c for c in b.page.commands if c.kind == "control" and c.id == element_id)
        b.handle_click(Event(b.canvas, cmd.x + 1 - b.scroll_x, cmd.y + 1 - b.scroll))
        b.window.update()


class LabelForButton(Base):
    # Q183 (HTML 5.98 rule): a real click on a label whose for names a
    # button performs that button's click action. For an ordinary button
    # that fires its approved click callbacks, once per label click.
    def test_label_click_fires_button_callback(self):
        page = ('<h598 version="5.98"><p id="v">0</p>'
                '<p><label for="go">Click the label</label> <button id="go" type="button">Go</button></p></h598>')
        script = ('var n = 0; ui.on("go", "click", function () { n += 1; '
                  'ui.setText("v", String(n)); });\n')
        b = self.bundle(page, [("a.js", script)])
        self.assertIn("0", canvas_texts(b))
        (hit,) = b.page.labels
        self.assertEqual(hit.href, "go")
        for expected in ("1", "2"):
            b.handle_click(Event(b.canvas, hit.x + 1 - b.scroll_x, hit.y + 1 - b.scroll))
            b.window.update()
            self.assertIn(expected, canvas_texts(b))
        self.assertEqual(b.status_bar.cget("text"), "")


class CounterWindow(Base):
    # §14 scenario 5 in the window: clicking "Add one" shows 1, then 2.
    def test_counter_click(self):
        for engine in ("dukpy", "mock"):
            with self.subTest(engine=engine):
                root = os.path.join(self.tmp, engine)
                os.makedirs(root)
                for name in ("counter.h598", "counter.js"):
                    shutil.copy(os.path.join(EXAMPLES, name), root)
                s = new_session(self, policy=load_policy(os.path.join(EXAMPLES, "policy.json"), root),
                            bundle_root=root, js_engine=engine, transport=RecordingTransport(),
                            stderr=open(os.devnull, "w", encoding="utf-8", newline=""))
                b = self.open(os.path.join(root, "counter.h598"), s)
                self.assertIn("0", canvas_texts(b))
                self.click(b, "add")
                self.assertIn("1", canvas_texts(b))
                self.click(b, "add")
                self.assertIn("2", canvas_texts(b))
                self.assertEqual(b.status_bar.cget("text"), "")

    # §14 scenario 5: integrity error shown by the browser; page visible.
    def test_tampered_counter_status(self):
        root = os.path.join(self.tmp, "t")
        os.makedirs(root)
        shutil.copy(os.path.join(EXAMPLES, "counter.h598"), root)
        with open(os.path.join(EXAMPLES, "counter.js"), encoding="utf-8") as f:
            src = f.read()
        with open(os.path.join(root, "counter.js"), "w", encoding="utf-8", newline="") as f:
            f.write(src.replace("+= 1", "+= 5"))
        s = new_session(self, policy=load_policy(os.path.join(EXAMPLES, "policy.json"), root),
                    bundle_root=root, transport=RecordingTransport(), stderr=open(os.devnull, "w", encoding="utf-8", newline=""))
        b = self.open(os.path.join(root, "counter.h598"), s)
        self.assertIn("E_INTEGRITY", b.status_bar.cget("text"))
        self.click(b, "add")
        self.assertIn("0", canvas_texts(b))
        self.assertNotIn("5", canvas_texts(b))


class Repaint(Base):
    # §11 / §14 scenario 10: multiple text updates from one event produce a
    # single repaint.
    def test_single_redraw_per_event(self):
        b = self.bundle('<h598 version="5.98"><p id="a">0</p><p id="c">0</p>'
                        '<button id="go" type="button">Go</button></h598>',
                        [("a.js", 'ui.on("go", "click", function () { for (var i = 1; i <= 20; i++)'
                                  ' { ui.setText("a", String(i)); ui.setText("c", String(-i)); } });\n')])
        before = b.draws
        self.click(b, "go")
        self.assertEqual(b.draws - before, 1)
        self.assertEqual(canvas_texts(b)[:2], ["20", "-20"])

    # §14 scenario 10: "An exception from an approved callback produces a
    # browser error."
    def test_callback_error_in_status_bar(self):
        b = self.bundle('<h598 version="5.98"><p id="a">0</p><button id="go" type="button">Go</button>'
                        '</h598>', [("a.js", 'ui.on("go", "click", function () { ui.setText("a", "1");'
                                             ' throw new Error("RAW"); });\n')])
        self.click(b, "go")
        self.assertIn("E_CALLBACK", b.status_bar.cget("text"))
        self.assertNotIn("RAW", b.status_bar.cget("text"))
        self.assertIn("1", canvas_texts(b))

    # §12 input events from the editable field.
    def test_input_event(self):
        b = self.bundle('<h598 version="5.98"><p id="echo">-</p><p><input id="name" /></p></h598>',
                        [("a.js", 'ui.on("name", "input", function () { ui.setText("echo", '
                                  '"hi " + ui.getValue("name")); });\n')])
        (w,) = b.widgets.values()
        w.widget.focus_force()
        b.window.update()
        w.widget.insert(0, "Ada")
        w.widget.event_generate("<KeyRelease>")
        b.window.update()
        self.assertEqual(canvas_texts(b)[:2], ["hi", "Ada"])
        self.assertEqual(w.value(), "Ada")                 # field kept across relayout


class InputEvents(Base):
    """Reading 4 (Stage 6 close): input events cover keyboard edits and mouse
    paste; fire only when a user edit changes the value; initial values and
    placeholders trigger no event."""

    PAGE = ('<h598 version="5.98"><p id="echo">-</p><p><input id="name" value="Ada" />'
            '<input id="empty" placeholder="Type here" /></p>'
            '<div><textarea id="note" placeholder="Note">seed</textarea></div></h598>')
    JS = ('var n = 0; function hit(id) { return function () { n += 1; '
          'ui.setText("echo", id + ":" + ui.getValue(id) + ":" + n); }; }'
          'ui.on("name", "input", hit("name")); ui.on("empty", "input", hit("empty"));'
          'ui.on("note", "input", hit("note"));\n')

    def widget(self, b, element_id):
        return next(w for w in b.widgets.values()
                    if w.state.element.attributes.get("id") == element_id)

    def echo(self, b):
        return b.session.current.root.ids["echo"].text_content()

    # R6-4: initial values and placeholders trigger no input event (§12).
    def test_initial_values_and_placeholders_fire_nothing(self):
        b = self.bundle(self.PAGE, [("a.js", self.JS)])
        empty = self.widget(b, "empty").widget
        for _ in range(2):
            empty.focus_force()
            b.window.update()
            empty.event_generate("<FocusIn>")
            empty.event_generate("<FocusOut>")
            b.window.update()
        self.assertEqual(self.echo(b), "-")

    # R6-4: a keyboard edit that changes the value fires one input event (§12).
    def test_keyboard_edit(self):
        b = self.bundle(self.PAGE, [("a.js", self.JS)])
        w = self.widget(b, "name").widget
        w.focus_force()
        b.window.update()
        w.insert("end", "!")
        b.window.update()
        self.assertEqual(self.echo(b), "name:Ada!:1")

    # R6-4: mouse paste fires input events on inputs and textareas (§12).
    def test_mouse_paste_entry_and_textarea(self):
        b = self.bundle(self.PAGE, [("a.js", self.JS)])
        b.window.clipboard_clear()
        b.window.clipboard_append("PASTED")
        for element_id, expected in (("empty", "empty:PASTED:1"), ("note", "note:seedPASTED:2")):
            with self.subTest(element_id=element_id):
                w = self.widget(b, element_id).widget
                w.focus_force()
                b.window.update()
                if element_id == "note":
                    w.mark_set("insert", "end-1c")
                w.event_generate("<<Paste>>")
                b.window.update()
                self.assertEqual(self.echo(b), expected)

    # R6-4: fire only when a user edit changes the value.
    def test_key_without_change_fires_nothing(self):
        b = self.bundle(self.PAGE, [("a.js", self.JS)])
        w = self.widget(b, "name").widget
        w.focus_force()
        b.window.update()
        for key in ("<KeyRelease>", "<KeyRelease-Left>", "<KeyRelease-Shift_L>"):
            w.event_generate(key)
        b.window.update()
        self.assertEqual(self.echo(b), "-")


class SettledParity(Base):
    # Q143/R5-4: compare settled --dump and Tk drawing commands using
    # identical inputs and recorded responses.
    def responses(self):
        return {("GET", "https://comments.example/img.h598"): http_response(
                    200, "OK", H598, b'<h598 version="5.98" title="Img"><p>Picture '
                    b'<img src="https://cdn.example/a.png" alt="wait" /> done</p></h598>'),
                ("GET", "https://cdn.example/a.png"): http_response(200, "OK", [], png(30, 12))}

    # Q143/R5-4: settled --dump and Tk commands equal with identical inputs and recorded responses.
    def test_network_image_settled_parity(self):
        dump_session = new_session(self, transport=RecordingTransport(self.responses()), network=True,
                               jar=CookieJar(), stderr=open(os.devnull, "w", encoding="utf-8", newline=""))
        dump_session.open("https://comments.example/img.h598")
        expected = [c.to_json() for c in dump_session.current.page.commands]
        s = new_session(self, transport=RecordingTransport(self.responses()), network=True, jar=CookieJar(),
                    stderr=open(os.devnull, "w", encoding="utf-8", newline=""))
        s.image_worker = ImageWorker(s.broker)
        b = self.open("https://comments.example/img.h598", s)
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline and not any(c.kind == "image" for c in b.page.commands):
            b.window.update()
            time.sleep(0.02)
        b.window.update()
        self.assertEqual([c.to_json() for c in b.page.commands], expected)
        types = [b.canvas.type(i) for i in b.canvas.find_all()]
        self.assertEqual(types, [{"text": "text", "image": "image"}[c["kind"]] for c in expected])

    # Q143/Q141: the CLI --dump (scripts run) equals the Tk window's settled commands.
    def test_cli_dump_matches_window_for_counter(self):
        out = subprocess.run([sys.executable, "-m", "html598", "--dump", "--policy",
                              os.path.join(EXAMPLES, "policy.json"),
                              os.path.join(EXAMPLES, "counter.h598")],
                             cwd=ROOT, capture_output=True, text=True, check=True, encoding="utf-8")
        s = new_session(self, policy=load_policy(os.path.join(EXAMPLES, "policy.json"), EXAMPLES),
                    bundle_root=EXAMPLES, transport=RecordingTransport(),
                    stderr=open(os.devnull, "w", encoding="utf-8", newline=""))
        b = self.open(os.path.join(EXAMPLES, "counter.h598"), s)
        self.assertEqual(json.loads(out.stdout), [c.to_json() for c in b.page.commands])


if __name__ == "__main__":
    unittest.main()
