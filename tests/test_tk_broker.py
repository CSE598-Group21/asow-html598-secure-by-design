"""Stage 5: the Tk window driving the broker (real Tk; recording transport).

Spec §8: "A real click or Enter in the bound form authorizes just one
submission"; "A form submission leaves the current document open and shows
a browser-owned success or failure status." "External links use a separate
user-activated navigation rule." Decisions Q28, Q88, Q120, Q124, Q125, Q130.
"""
import os
import shutil
import tempfile
import threading
import time
import tkinter
import unittest

from html598.broker import ImageWorker, RecordingTransport
from html598.cookies import CookieJar
from html598.policy import load_policy
from html598.session import Session
from tests.helpers import png, new_session
from tests.net_helpers import http_response

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGES = os.path.join(ROOT, "tests", "pages")
DOC_URL = "https://comments.example/request_forms.h598"
H598 = [("Content-Type", "text/h598")]


class Event:
    def __init__(self, widget, x, y):
        self.widget, self.x, self.y = widget, x, y


class Base(unittest.TestCase):
    def setUp(self):
        from html598.browser import open_browser
        self.open_browser = open_browser
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp)
        with open(os.path.join(PAGES, "request_forms.h598"), "rb") as f:
            forms = f.read()
        self.transport = RecordingTransport({
            ("GET", DOC_URL): http_response(200, "OK", H598, forms),
            ("POST", "https://comments.example/comments"): http_response(200, "OK", []),
        })
        self.browsers = []

    def tearDown(self):
        for b in self.browsers:
            b.close()

    def session(self, policy=None, worker=None, root=None):
        return new_session(self, policy=policy, transport=self.transport, network=True,
                       jar=CookieJar(), stderr=open(os.devnull, "w", encoding="utf-8", newline=""), bundle_root=root,
                       image_worker=worker)

    def open(self, target, session):
        b = self.open_browser(target, session=session)
        self.browsers.append(b)
        b.window.update()
        return b

    def click_command(self, b, pred):
        cmd = next(c for c in b.page.commands if pred(c))
        b.handle_click(Event(b.canvas, cmd.x + 1 - b.scroll_x, cmd.y + 1 - b.scroll))
        b.window.update()

    def posts(self):
        return [r for r in self.transport.requests if r.method == "POST"]


class FormsInWindow(Base):
    def forms(self):
        policy = load_policy(os.path.join(PAGES, "request_forms_policy.json"))
        return self.open(DOC_URL, self.session(policy))

    def widget(self, b, element_id):
        return next(w for w in b.widgets.values()
                    if w.state.element.attributes.get("id") == element_id)

    # §8 "A real click ... authorizes just one submission"; values from the
    # browser-controlled field; status shown; page kept (Q120).
    def test_click_submit_sends_typed_value(self):
        b = self.forms()
        page = b.session.current
        self.widget(b, "comment").widget.insert(0, "typed by user")
        self.click_command(b, lambda c: c.kind == "control" and c.id == "send")
        (post,) = self.posts()
        self.assertEqual(post.body, b"comment=typed+by+user")
        self.assertIn('Form "comment-form": sent — server replied 200', b.status_bar.cget("text"))
        self.assertIs(b.session.current, page)

    def test_denied_form_status(self):
        b = self.forms()
        self.click_command(b, lambda c: c.kind == "control" and c.id == "send-extra")
        self.assertEqual(self.posts(), [])
        self.assertIn("not sent (DENY_FIELDS", b.status_bar.cget("text"))

    # Q183 (HTML 5.98 rule): a real click on a label for a submit button
    # submits through the same path as clicking the button: one fresh,
    # single-use activation per click, and the installed grant decides.
    LABEL_PAGE = ('<h598 version="5.98">'
                  '<form id="comment-form" cap="save-comment"><input id="comment" name="comment" /> '
                  '<button id="send" type="submit">Send</button></form>'
                  '<form id="extra-form" cap="extra-grant"><input id="extra-comment" name="comment" /> '
                  '<input id="extra-field" name="extra" /> <button id="send-extra" type="submit">Send</button></form>'
                  '<p><label for="send">Send label</label> <label for="send-extra">Extra label</label> '
                  '<label for="comment">Field label</label></p></h598>')

    def label_forms(self):
        self.transport.responses[("GET", DOC_URL)] = http_response(
            200, "OK", H598, self.LABEL_PAGE.encode())
        return self.forms()

    def click_label(self, b, target):
        hit = next(h for h in b.page.labels if h.href == target)
        b.handle_click(Event(b.canvas, hit.x + 1 - b.scroll_x, hit.y + 1 - b.scroll))
        b.window.update()

    def test_label_click_submits_approved_form(self):
        b = self.label_forms()
        self.widget(b, "comment").widget.insert(0, "via label")
        self.click_label(b, "send")
        self.assertEqual([p.body for p in self.posts()], [b"comment=via+label"])
        self.assertIn('Form "comment-form": sent', b.status_bar.cget("text"))
        self.click_label(b, "send")                          # a new click, a new activation
        self.assertEqual(len(self.posts()), 2)

    def test_label_click_denied_submit_sends_nothing(self):
        b = self.label_forms()
        self.click_label(b, "send-extra")
        self.assertEqual(self.posts(), [])
        self.assertIn("not sent (DENY_FIELDS", b.status_bar.cget("text"))

    def test_label_for_field_still_focuses(self):  # Q88 unchanged
        b = self.label_forms()
        self.click_label(b, "comment")
        self.assertEqual(self.posts(), [])
        self.assertEqual(b.window.focus_get(), self.widget(b, "comment").widget)

    # Q28: Enter in a text input submits; Enter in a textarea does not.
    def test_enter_key(self):
        b = self.forms()
        # Tk delivers key events to the focused widget, as for a real user.
        field = self.widget(b, "comment").widget
        field.insert(0, "via enter")
        field.focus_force()
        b.window.update()
        field.event_generate("<Return>")
        b.window.update()
        self.assertEqual([p.body for p in self.posts()], [b"comment=via+enter"])
        note = self.widget(b, "note").widget
        note.focus_force()
        b.window.update()
        note.event_generate("<Return>")
        b.window.update()
        self.assertEqual(len(self.posts()), 1)

    def test_type_button_does_not_submit(self):
        b = self.forms()
        self.click_command(b, lambda c: c.kind == "control" and c.id == "plain")
        self.assertEqual(self.posts(), [])

    # Q88: clicking a label focuses its for control.
    def test_label_focuses_control(self):
        b = self.forms()
        b.window.deiconify()
        b.window.update()
        hit = b.page.labels[0]
        b.handle_click(Event(b.canvas, hit.x + 1, hit.y + 1))
        b.window.update()
        self.assertEqual(hit.href, "comment")
        self.assertIs(b.window.focus_get(), self.widget(b, "comment").widget)


class LinksInWindow(Base):
    def bundle_page(self):
        root = os.path.join(self.tmp, "b")
        os.makedirs(root)
        with open(os.path.join(root, "a.h598"), "w", encoding="utf-8", newline="") as f:
            f.write('<h598 version="5.98" title="A"><p><a href="b.h598">to b</a> '
                    '<a href="#end">to end</a></p>' + "<p>x</p>" * 60 +
                    '<p id="end">end</p><p><a href="missing.h598">missing</a></p></h598>')
        with open(os.path.join(root, "b.h598"), "w", encoding="utf-8", newline="") as f:
            f.write('<h598 version="5.98" title="B"><p>page b</p></h598>')
        return self.open(os.path.join(root, "a.h598"), self.session(root=root))

    # §8 "External links use a separate user-activated navigation rule."
    def test_click_link_navigates(self):
        b = self.bundle_page()
        self.click_command(b, lambda c: c.kind == "text" and c.text == "to")
        self.assertEqual(b.window.title(), "B")
        self.assertEqual([c.text for c in b.page.commands if c.kind == "text"], ["page", "b"])

    def test_fragment_link_scrolls(self):  # §8 same-document fragments locally
        b = self.bundle_page()
        hit = next(h for h in b.page.links if h.href == "#end")
        b.handle_click(Event(b.canvas, hit.x + 1, hit.y + 1))
        self.assertEqual(b.scroll, min(b.page.positions["end"], b.page.height - 600))
        self.assertEqual(self.transport.requests, [])

    def test_error_page_shown_with_status(self):  # Q128
        b = self.bundle_page()
        b.scroll_by(0, 10 ** 6)
        hit = next(h for h in b.page.links if h.href == "missing.h598")
        b.handle_click(Event(b.canvas, hit.x + 1 - b.scroll_x, hit.y + 1 - b.scroll))
        b.window.update()
        self.assertEqual(b.window.title(), "Browser error")
        self.assertIn("E_NOT_FOUND", b.status_bar.cget("text"))


class ImagesInWindow(Base):
    # Q124: fallbacks immediately; worker result applied on the Tk thread.
    def test_network_image_arrives_later(self):
        self.transport.responses[("GET", "https://comments.example/img.h598")] = http_response(
            200, "OK", H598, b'<h598 version="5.98"><p><img src="https://cdn.example/a.png" '
            b'alt="wait" /></p></h598>')
        # The image response is held until the fallback has been checked, so
        # the test does not depend on worker timing.
        release = threading.Event()

        def image_response(req):
            release.wait(5)
            return http_response(200, "OK", [], png(7, 5))
        self.transport.responses[("GET", "https://cdn.example/a.png")] = image_response
        s = self.session()
        worker = ImageWorker(s.broker)
        s.image_worker = worker
        b = self.open("https://comments.example/img.h598", s)
        kinds = [b.canvas.type(i) for i in b.canvas.find_all()]
        self.assertEqual(kinds, ["rectangle", "text"])
        release.set()
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            b.window.update()
            if "image" in [b.canvas.type(i) for i in b.canvas.find_all()]:
                break
            time.sleep(0.02)
        self.assertEqual([b.canvas.type(i) for i in b.canvas.find_all()], ["image"])


if __name__ == "__main__":
    unittest.main()
