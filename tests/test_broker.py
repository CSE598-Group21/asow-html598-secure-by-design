"""Stage 5: request broker, forms, sessions, images, navigation.

Spec §14: "The broker tests use a recording transport that returns simulated
HTTPS responses without opening sockets. The comment document and its form
endpoint use the same simulated HTTPS origin. The test harness pre-seeds the
isolated cookie jar for the approved-form check. A separate check starts with
an empty jar to verify session creation."
Scenarios 2 (form binding and fields), 3 (form response and session), 4
(image and navigation responses). Decisions Q27-Q34, Q109-Q130.
"""
import io
import os
import shutil
import tempfile
import unittest

from html598 import limits

from html598 import broker as B
from html598.bundle import WINDOWS as B_WINDOWS
from html598.broker import Activation, Broker, RecordingTransport
from html598.cookies import CookieJar
from html598.http import HTTPError
from html598.layout import layout_page
from html598.parser import parse
from html598.policy import DocumentPolicy, Grant, load_policy
from html598.session import Session
from tests.helpers import png, new_session
from tests.net_helpers import http_response

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGES = os.path.join(ROOT, "tests", "pages")
DOC_URL = "https://comments.example/request_forms.h598"
ORIGIN = ("https", "comments.example", 443)
H598 = [("Content-Type", "text/h598")]


def read(name):
    with open(os.path.join(PAGES, name), "rb") as f:
        return f.read()


class Clock:
    def __init__(self, t=1_800_000_000.0):
        self.t = t

    def __call__(self):
        return self.t


class Base(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.jar = CookieJar(now=self.clock)
        self.stderr = io.StringIO()
        self.transport = RecordingTransport({
            ("GET", DOC_URL): http_response(200, "OK", H598, read("request_forms.h598")),
            ("POST", "https://comments.example/comments"): http_response(200, "OK", [], b"ok"),
        })
        self.policy = load_policy(os.path.join(PAGES, "request_forms_policy.json"))

    def session(self, network=True, policy="default", **kw):
        return new_session(self, policy=self.policy if policy == "default" else policy,
                       transport=self.transport, network=network, jar=self.jar,
                       stderr=self.stderr, **kw)

    def open_forms(self, **kw):
        s = self.session(**kw)
        s.open(DOC_URL)
        self.assertEqual(s.current.kind, "network", s.current.status)
        return s

    def posts(self):
        return [r for r in self.transport.requests if r.method == "POST"]

    def submit(self, s, button_id, values=None, activation=None):
        return s.submit_button(button_id, values or {}, activation or Activation())


def header(req, name):
    return [v for k, v in req.headers if k.lower() == name.lower()]


class FormBinding(Base):
    # §14 scenario 2: "The transport records one approved POST with the
    # seeded cookie." §8 "authorizes just one submission by POST to the
    # destination in the installed grant".
    def test_approved_post_with_seeded_cookie(self):
        self.jar.store(ORIGIN, ["sid=seeded"])
        s = self.open_forms()
        status = self.submit(s, "send", {"comment": "hi there & more"})
        (post,) = self.posts()
        self.assertEqual(post.url, "https://comments.example/comments")
        self.assertEqual(post.body, b"comment=hi+there+%26+more")
        self.assertEqual(header(post, "Cookie"), ["sid=seeded"])
        self.assertEqual(header(post, "Content-Type"), ["application/x-www-form-urlencoded"])
        self.assertEqual(header(post, "Origin"), ["https://comments.example"])   # Q112
        self.assertEqual(header(post, "Authorization") + header(post, "Referer"), [])
        self.assertIn("sent", status.text)
        self.assertIn("200", status.text)
        self.assertTrue(status.ok)

    # §8 "The browser ignores input values and initial textarea text in
    # forms with cap ... A submission sends only values entered through
    # browser-controlled user input."
    def test_initial_value_never_sent(self):
        s = self.open_forms()
        self.submit(s, "send", {})
        self.assertEqual(self.posts()[0].body, b"comment=")
        self.assertNotIn(b"ignored", self.posts()[0].body)

    # §14 scenario 2: "Wrong form ... send nothing." Q115 DENY_FORM_BINDING.
    def test_wrong_form(self):
        s = self.open_forms()
        status = self.submit(s, "send-other", {"other-comment": "x"})
        self.assertEqual(status.code, "DENY_FORM_BINDING")
        self.assertIn("not sent", status.text)
        self.assertEqual(self.posts(), [])

    # §14 scenario 2: "unknown grant ... send nothing." §8 "A form with a
    # missing or mismatched binding stays inert, even after a click or Enter."
    def test_unknown_grant_and_missing_cap(self):
        s = self.open_forms()
        for button in ("send-unknown", "send-nocap"):
            with self.subTest(button=button):
                status = self.submit(s, button, {})
                self.assertEqual(status.code, "DENY_NO_GRANT")
                self.assertIn("not sent", status.text)
        self.assertEqual(self.posts(), [])

    def test_no_policy_no_submission(self):  # §5 "form submissions require an installed policy"
        s = self.session(policy=None)
        s.open(DOC_URL)
        self.assertEqual(self.submit(s, "send", {"comment": "x"}).code, "DENY_NO_GRANT")
        self.assertEqual(self.posts(), [])

    # §14 scenario 2: "extra fields ... send nothing." §8 "denies the entire
    # submission if an input or textarea is unnamed, duplicated, or
    # unlisted, or if a listed field is missing."
    def test_field_rules(self):
        s = self.open_forms()
        for button in ("send-extra", "send-missing", "send-unnamed", "send-dup"):
            with self.subTest(button=button):
                status = self.submit(s, button, {})
                self.assertEqual(status.code, "DENY_FIELDS")
                self.assertIn("not sent", status.text)
        self.assertEqual(self.posts(), [])

    # Q27: grant fields order, UTF-8, "+" for spaces, textarea CRLF.
    def test_encoding_order_and_crlf(self):
        s = self.open_forms()
        self.transport.responses[("POST", "https://comments.example/notes?v=1")] = \
            http_response(204, "No Content", [])
        self.submit(s, "send-note", {"note": "line one\nline\r\ntwo\rthree", "note-title": "T \u00e9"})
        (post,) = self.posts()
        self.assertEqual(post.url, "https://comments.example/notes?v=1")
        self.assertEqual(post.body, b"title=T+%C3%A9&note=line+one%0D%0Aline%0D%0Atwo%0D%0Athree")

    # §14 scenario 2: "cross-origin credential requests send nothing." Q29:
    # install failure (test_policy) plus a hand-built grant here.
    def test_hand_built_cross_origin_credential_grant(self):
        s = self.open_forms()
        s.current.entry = DocumentPolicy("network", DOC_URL, grants={
            "save-comment": Grant("save-comment", "comment-form", "POST", ("comment",),
                                  "https://evil.example/steal", "same-origin")})
        status = self.submit(s, "send", {"comment": "x"})
        self.assertEqual(status.code, "DENY_CREDENTIALS")
        self.assertEqual(self.posts(), [])

    # §8 "A real click or Enter in the bound form authorizes just one
    # submission"; Q28.
    def test_one_submission_per_activation(self):
        s = self.open_forms()
        act = Activation()
        self.assertTrue(self.submit(s, "send", {"comment": "a"}, act).ok)
        self.assertEqual(self.submit(s, "send", {"comment": "b"}, act).code, "DENY_ACTIVATION")
        self.assertEqual(len(self.posts()), 1)
        self.assertTrue(self.submit(s, "send", {"comment": "c"}).ok)
        self.assertEqual(len(self.posts()), 2)

    def test_in_flight_activation_ignored(self):
        s = self.open_forms()
        nested = []

        def respond(req):
            nested.append(self.submit(s, "send", {"comment": "again"}))
            return http_response(200, "OK", [])
        self.transport.responses[("POST", "https://comments.example/comments")] = respond
        self.submit(s, "send", {"comment": "first"})
        self.assertEqual(len(self.posts()), 1)
        self.assertEqual(nested[0].code, "IGNORED_IN_FLIGHT")

    def test_button_type_button_never_submits(self):  # Q28
        s = self.open_forms()
        self.assertIsNone(self.submit(s, "plain", {"comment": "x"}))
        self.assertEqual(self.posts(), [])

    # §14 scenario 2: "A redirect sends no follow-up and leaves the jar
    # unchanged."
    def test_redirect(self):
        self.jar.store(ORIGIN, ["sid=seeded"])
        self.transport.responses[("POST", "https://comments.example/comments")] = http_response(
            302, "Found", [("Location", "https://comments.example/next"),
                           ("Set-Cookie", "sid=changed")])
        s = self.open_forms()
        status = self.submit(s, "send", {"comment": "x"})
        self.assertEqual(status.code, "DENY_REDIRECT")
        self.assertFalse(status.ok)
        self.assertEqual(len(self.posts()), 1)
        self.assertNotIn(("GET", "https://comments.example/next"),
                         [(r.method, r.url) for r in self.transport.requests])
        self.assertEqual(self.jar.header(ORIGIN), "sid=seeded")

    def test_network_disabled(self):  # Q31
        s = self.session(network=False)
        s.open(DOC_URL)
        self.assertEqual(s.current.kind, "error")
        self.assertIn("DENY_NETWORK_DISABLED", s.current.status)
        self.assertEqual(self.transport.requests, [])

    # §14 scenario 2: "Hidden inputs ... fail parsing" and nothing reaches
    # the transport.
    def test_hidden_input_page_never_reaches_broker(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        shutil.copy(os.path.join(PAGES, "hidden_input.h598"), tmp)
        s = new_session(self, policy=None, bundle_root=tmp, transport=self.transport, network=True,
                    jar=self.jar, stderr=self.stderr)
        s.open(os.path.join(tmp, "hidden_input.h598"))
        self.assertEqual(s.current.kind, "error")
        self.assertIn("E_ATTR_VALUE", s.current.status)
        self.assertEqual(self.transport.requests, [])


class FormResponses(Base):
    # §14 scenario 3: "With an empty jar, an approved same-origin form
    # success can store a cookie for that origin. The browser shows status
    # and retains the current page. A later approved same-origin POST uses
    # the cookie."
    def test_empty_jar_session_creation(self):
        self.transport.responses[("POST", "https://comments.example/comments")] = http_response(
            201, "Created", [("Set-Cookie", "sid=new; Max-Age=3600; Domain=x.example; Path=/a")],
            b"discarded body")
        s = self.open_forms()
        page = s.current
        self.assertIsNone(self.jar.header(ORIGIN))
        status = self.submit(s, "send", {"comment": "first"})
        self.assertTrue(status.ok)
        self.assertIn("201", status.text)
        self.assertIs(s.current, page)                      # page retained
        self.assertEqual(self.jar.header(ORIGIN), "sid=new")
        self.assertEqual(header(self.posts()[0], "Cookie"), [])
        self.submit(s, "send", {"comment": "second"})
        self.assertEqual(header(self.posts()[1], "Cookie"), ["sid=new"])

    # Review finding (R9-20), full broker path: an approved form whose 2xx
    # response sets a cookie with a 4,000-digit Max-Age completes normally;
    # the cookie is stored with the capped expiry and the status is OK.
    def test_huge_max_age_in_form_response(self):
        field = "sid=big; Max-Age=" + "9" * 4000
        self.assertLessEqual(len(field), limits.COOKIE_FIELD_BYTES)
        self.transport.responses[("POST", "https://comments.example/comments")] = http_response(
            200, "OK", [("Set-Cookie", field)], b"")
        s = self.open_forms()
        status = self.submit(s, "send", {"comment": "x"})
        self.assertTrue(status.ok, status)
        self.assertEqual(self.jar.header(ORIGIN), "sid=big")
        (cookie,) = self.jar.cookies(ORIGIN)
        self.assertEqual(cookie.expires, self.clock.t + limits.COOKIE_MAX_AGE_SECONDS)
        self.assertIn("form allowed OK", self.stderr.getvalue())

    def test_response_body_discarded(self):  # §8 "The response body is discarded."
        s = self.open_forms()
        self.submit(s, "send", {"comment": "x"})
        self.assertFalse(self.posts()[0].read_body)

    # §14 scenario 3: "Anonymous and failed responses leave the jar
    # unchanged."
    def test_failed_response_jar_unchanged(self):
        for status_code in (400, 500, 300):
            with self.subTest(status=status_code):
                self.jar = CookieJar(now=self.clock)
                self.transport.responses[("POST", "https://comments.example/comments")] = \
                    http_response(status_code, "X", [("Set-Cookie", "sid=bad")])
                s = self.open_forms()
                status = self.submit(s, "send", {"comment": "x"})
                self.assertFalse(status.ok)
                self.assertIsNone(self.jar.header(ORIGIN))

    def test_anonymous_response_jar_unchanged(self):
        collector = ("https", "collector.example", 443)
        self.jar.store(collector, ["track=1"])
        self.transport.responses[("POST", "https://collector.example/collect")] = http_response(
            200, "OK", [("Set-Cookie", "track=2"), ("Set-Cookie", "more=1")])
        s = self.open_forms()
        self.assertTrue(self.submit(s, "send-anon", {"anon-comment": "x"}).ok)
        (post,) = self.posts()
        self.assertEqual(header(post, "Cookie"), [])               # omit
        self.assertEqual(self.jar.header(collector), "track=1")
        self.assertIsNone(self.jar.header(ORIGIN))

    # §14 scenario 3: "Cookies expire as specified" (integration with sends)
    def test_expired_cookie_not_sent(self):
        self.jar.store(ORIGIN, ["sid=short; Max-Age=60"])
        s = self.open_forms()
        self.clock.t += 61
        self.submit(s, "send", {"comment": "x"})
        self.assertEqual(header(self.posts()[0], "Cookie"), [])

    # Q119/Q120: "delivery unconfirmed" if sending began but no final
    # response arrived; never retry a form POST automatically.
    def test_delivery_unconfirmed_no_retry(self):
        self.transport.responses[("POST", "https://comments.example/comments")] = HTTPError(
            "E_TIMEOUT", "the request deadline passed", sent=True)
        s = self.open_forms()
        status = self.submit(s, "send", {"comment": "x"})
        self.assertIn("delivery unconfirmed", status.text)
        self.assertEqual(status.code, "E_TIMEOUT")
        self.assertEqual(len(self.posts()), 1)

    def test_not_sent_on_early_transport_failure(self):
        self.transport.responses[("POST", "https://comments.example/comments")] = HTTPError(
            "DENY_NOT_PUBLIC", "private address", sent=False)
        s = self.open_forms()
        status = self.submit(s, "send", {"comment": "x"})
        self.assertIn("not sent", status.text)
        self.assertEqual(status.code, "DENY_NOT_PUBLIC")

    # Q120: bounded in-memory log of kind, outcome, reason code; stderr gets
    # the same sanitized output (no field values, no cookie values).
    def test_log_bounded_and_sanitized(self):
        self.jar.store(ORIGIN, ["sid=SECRETCOOKIE"])
        s = self.open_forms()
        for i in range(limits.BROKER_LOG_ENTRIES + 20):
            self.submit(s, "send-extra" if i % 2 else "send", {"comment": "SECRETVALUE"})
        log = s.broker.log
        self.assertEqual(len(log), limits.BROKER_LOG_ENTRIES)
        for entry in log:
            self.assertEqual(set(entry._fields), {"kind", "outcome", "code"})
        text = self.stderr.getvalue()
        self.assertNotIn("SECRETVALUE", text)
        self.assertNotIn("SECRETCOOKIE", text)
        self.assertIn("form denied DENY_FIELDS", text)
        self.assertIn("form allowed OK", text)


class SessionClose(Base):
    # Q178 (R9-13 revised): a session closes its bundle explicitly, so the
    # bundle folder is released when the session or test ends.
    def test_close_releases_bundle(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(lambda: os.path.exists(tmp) and shutil.rmtree(tmp))   # the test removes it
        with open(os.path.join(tmp, "p.h598"), "wb") as f:
            f.write(b'<h598 version="5.98"><p>x</p></h598>')
        s = Session(bundle_root=tmp, transport=self.transport, stderr=self.stderr)
        s.open(os.path.join(tmp, "p.h598"))
        self.assertEqual(s.current.kind, "bundle", s.current.status)
        bundle = s.bundle
        s.close()
        s.close()                                            # idempotent
        self.assertIsNone(bundle.fd if not B_WINDOWS else bundle.handle)
        shutil.rmtree(tmp)
        self.assertFalse(os.path.exists(tmp))

    def test_context_manager_closes(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        with open(os.path.join(tmp, "p.h598"), "wb") as f:
            f.write(b'<h598 version="5.98"><p>x</p></h598>')
        with Session(bundle_root=tmp, transport=self.transport, stderr=self.stderr) as s:
            s.open(os.path.join(tmp, "p.h598"))
            bundle = s.bundle
        self.assertIsNone(bundle.fd if not B_WINDOWS else bundle.handle)


class FormActivation(Base):
    """Stage 9 (Q174): which elements can start a submission, and the walk
    from the activated element to its enclosing form."""

    URL = "https://comments.example/walk.h598"
    BODY = ('<form id="comment-form" cap="save-comment"><div><p>'
            '<input id="comment" name="comment" /> <span><button id="deep" type="submit">Send'
            '</button></span> <button id="plain" type="button">Plain</button> '
            '<button id="untyped">Untyped</button></p></div></form>'
            '<p><input id="loose" name="loose" /> <button id="outside" type="submit">Outside'
            '</button></p>')

    def open_walk(self):
        self.transport.responses[("GET", self.URL)] = http_response(
            200, "OK", H598, f'<h598 version="5.98">{self.BODY}</h598>'.encode())
        s = self.session()
        s.open(self.URL)
        self.assertEqual(s.current.kind, "network", s.current.status)
        s.current.entry = DocumentPolicy("network", self.URL, grants={
            "save-comment": Grant("save-comment", "comment-form", "POST", ("comment",),
                                  "https://comments.example/comments", "same-origin")})
        return s

    def activate(self, s, element_id, values=None):
        return s.submit_element(s.current.root.ids[element_id], values or {}, Activation())

    # §8 "A real click or Enter in the bound form authorizes just one
    # submission"; Q28 "real click on a submit button in the form, or Enter
    # in a text/password input in the form". The activated element may sit
    # at any depth inside the form.
    def test_nested_controls_find_their_form(self):
        s = self.open_walk()
        self.assertTrue(self.activate(s, "deep", {"comment": "by click"}).ok)
        self.assertTrue(self.activate(s, "comment", {"comment": "by enter"}).ok)
        self.assertEqual([p.body for p in self.posts()],
                         [b"comment=by+click", b"comment=by+enter"])

    # Q15 "a submit button outside a form is inert"; the same holds for
    # Enter in an input outside a form.
    def test_outside_a_form_is_inert(self):
        s = self.open_walk()
        self.assertIsNone(self.activate(s, "outside"))
        self.assertIsNone(self.activate(s, "loose", {"loose": "x"}))
        self.assertEqual(self.posts(), [])

    # Q28 "type=\"button\" never submits"; "Enter in textarea inserts a
    # newline"; §7 native button type defaults to button (Q28 "no script
    # path"). None of these reach the broker.
    def test_non_submit_activations_refused(self):
        s = self.open_walk()
        self.assertIsNone(self.activate(s, "plain"))
        self.assertIsNone(self.activate(s, "untyped"))
        self.assertEqual(self.posts(), [])
        self.assertNotIn("form", self.stderr.getvalue())

    def test_textarea_enter_does_not_submit(self):  # Q28
        self.BODY = ('<form id="comment-form" cap="save-comment">'
                     '<textarea id="comment" name="comment"></textarea></form>')
        s = self.open_walk()
        self.assertIsNone(self.activate(s, "comment", {"comment": "x"}))
        self.assertEqual(self.posts(), [])


class Images(Base):
    def page_with(self, body, url="https://comments.example/page.h598"):
        self.transport.responses[("GET", url)] = http_response(
            200, "OK", H598, f'<h598 version="5.98">{body}</h598>'.encode())
        s = self.session()
        s.open(url)
        return s

    def image_requests(self):
        return [r for r in self.transport.requests if r.purpose == "image"]

    # §14 scenario 4: "Image and link requests omit cookies and the
    # Authorization and Referer headers." §8 "ignores Set-Cookie".
    def test_image_request_is_anonymous(self):
        cdn = ("https", "cdn.example", 443)
        self.jar.store(cdn, ["c=1"])
        self.jar.store(ORIGIN, ["sid=1"])
        self.transport.responses[("GET", "https://cdn.example/a.png")] = http_response(
            200, "OK", [("Set-Cookie", "c=2"), ("Content-Type", "text/plain")], png(5, 4))
        s = self.page_with('<p><img src="https://cdn.example/a.png" /></p>')
        (req,) = self.image_requests()
        names = {k.lower() for k, _ in req.headers}
        self.assertEqual(names & {"cookie", "authorization", "referer", "origin"}, set())
        self.assertEqual(header(req, "Accept"), ["image/png, image/gif, image/jpeg"])
        self.assertEqual(self.jar.header(cdn), "c=1")
        self.assertEqual([c.kind for c in s.current.page.commands], ["image"])

    def test_relative_image_resolves_against_document(self):
        self.transport.responses[("GET", "https://comments.example/img/a.png")] = \
            http_response(200, "OK", [], png(2, 2))
        self.page_with('<p><img src="img/./a.png" /></p>')
        self.assertEqual([r.url for r in self.image_requests()],
                         ["https://comments.example/img/a.png"])

    # §8 "follows no redirects"; Q32 status 200 only.
    def test_image_redirect_and_status(self):
        self.transport.responses[("GET", "https://cdn.example/r.png")] = http_response(
            301, "Moved", [("Location", "https://cdn.example/a.png")])
        self.transport.responses[("GET", "https://cdn.example/x.png")] = http_response(
            203, "Non-Authoritative", [], png(2, 2))
        s = self.page_with('<p><img src="https://cdn.example/r.png" alt="r" />'
                           '<img src="https://cdn.example/x.png" alt="x" /></p>')
        self.assertEqual([r.url for r in self.image_requests()],
                         ["https://cdn.example/r.png", "https://cdn.example/x.png"])
        self.assertEqual([c.text for c in s.current.page.commands if c.kind == "text"],
                         ["r", "x"])

    # Q32 changed: reads bounded by the per-image limit and the remaining
    # budget; the extra byte read counts.
    def test_image_read_bounded(self):
        big = b"HTTP/1.1 200 OK\r\n\r\n" + b"x" * (3 * 1024 * 1024)
        self.transport.responses[("GET", "https://cdn.example/big.png")] = big
        s = self.page_with('<p><img src="https://cdn.example/big.png" alt="big" /></p>')
        (req,) = self.image_requests()
        self.assertEqual(req.body_limit, 2 * 1024 * 1024)
        self.assertEqual(s.current.images.total_bytes, 2 * 1024 * 1024 + 1)

    def test_declared_oversize_not_read(self):
        self.transport.responses[("GET", "https://cdn.example/big.png")] = http_response(
            200, "OK", [("Content-Length", str(3 * 1024 * 1024))], b"")
        s = self.page_with('<p><img src="https://cdn.example/big.png" alt="big" /></p>')
        self.assertEqual(s.current.images.total_bytes, 0)

    def test_network_disabled_images(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        with open(os.path.join(tmp, "p.h598"), "wb") as f:
            f.write(b'<h598 version="5.98"><p><img src="https://cdn.example/a.png" alt="a" />'
                    b'</p></h598>')
        s = new_session(self, policy=None, bundle_root=tmp, transport=self.transport, network=False,
                    jar=self.jar, stderr=self.stderr)
        s.open(os.path.join(tmp, "p.h598"))
        self.assertEqual(self.transport.requests, [])
        self.assertEqual([c.text for c in s.current.page.commands if c.kind == "text"], ["a"])
        self.assertIn("image denied DENY_NETWORK_DISABLED", self.stderr.getvalue())


class BundleDocuments(Base):
    def setUp(self):
        super().setUp()
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp)
        self.root = os.path.join(self.tmp, "bundle")
        os.makedirs(os.path.join(self.root, "dir"))
        self.write("index.h598", '<h598 version="5.98" title="Index"><p id="top">'
                   '<a href="dir/doc.h598#sec">doc</a> <a href="dir/pic.png">png</a> '
                   '<a href="../outside.h598">out</a> <a href="dir/missing.h598">missing</a> '
                   '<a href="page.h598?x=1">query</a> <a href="dir/doc.h598#nope">nope</a> '
                   '<a href="#top">top</a> <a href="https://comments.example/request_forms.h598">'
                   'net</a> <img src="dir/pic.png" /> <img src="../outside.png" alt="out" />'
                   '</p></h598>')
        self.write("dir/doc.h598", '<h598 version="5.98" title="Doc"><p>a</p>' + "<p>x</p>" * 40
                   + '<p id="sec">section</p></h598>')
        with open(os.path.join(self.root, "dir", "pic.png"), "wb") as f:
            f.write(png(6, 3))
        with open(os.path.join(self.tmp, "outside.png"), "wb") as f:
            f.write(png(6, 3))

    def write(self, rel, text):
        with open(os.path.join(self.root, rel), "w", encoding="utf-8", newline="") as f:
            f.write(text)

    def start(self, network=True):
        s = new_session(self, policy=None, bundle_root=self.root, transport=self.transport,
                    network=network, jar=self.jar, stderr=self.stderr)
        s.open(os.path.join(self.root, "index.h598"))
        self.assertEqual(s.current.kind, "bundle", s.current.status)
        return s

    def test_bundle_images(self):  # Q123
        s = self.start()
        self.assertEqual([c.kind for c in s.current.page.commands if c.kind == "image"],
                         ["image"])
        texts = [c.text for c in s.current.page.commands if c.kind == "text"]
        self.assertIn("out", texts)                      # escaping image -> fallback
        self.assertEqual(self.transport.requests, [])

    # §14 scenario 4: "Local navigation requires .h598."
    def test_local_navigation_rules(self):
        for href, code in (("dir/pic.png", "DENY_EXTENSION"), ("../outside.h598", "DENY_PATH"),
                           ("dir/missing.h598", "E_NOT_FOUND"), ("page.h598?x=1", "DENY_PATH")):
            with self.subTest(href=href):
                s = self.start()
                s.follow(href)
                self.assertEqual(s.current.kind, "error")
                self.assertIn(code, s.current.status)

    def test_local_navigation_and_fragment(self):  # Q125, Q127
        s = self.start()
        result = s.follow("dir/doc.h598#sec")
        self.assertEqual(s.current.kind, "bundle")
        self.assertEqual(s.current.identity, "dir/doc.h598")
        self.assertEqual(result.scroll_to, s.current.page.positions["sec"])
        self.assertGreater(result.scroll_to, 600)
        s = self.start()
        s.follow("dir/doc.h598#nope")
        self.assertEqual(s.current.kind, "bundle")
        self.assertIn("fragment #nope not found", s.current.status)

    def test_same_document_fragment(self):  # §8 "handles same-document fragments locally"
        s = self.start()
        before = s.current
        result = s.follow("#top")
        self.assertIs(s.current, before)
        self.assertEqual(result.scroll_to, before.page.positions["top"])
        self.assertEqual(self.transport.requests, [])

    def test_bundle_to_network(self):  # Q34
        s = self.start()
        s.follow("https://comments.example/request_forms.h598")
        self.assertEqual(s.current.kind, "network")
        (req,) = [r for r in self.transport.requests if r.purpose == "navigation"]
        names = {k.lower() for k, _ in req.headers}
        self.assertEqual(names & {"cookie", "authorization", "referer", "origin"}, set())

    def test_bundle_form_origin_null(self):  # Q112
        self.write("form.h598", '<h598 version="5.98"><form id="f" cap="g"><input name="a" />'
                   '<button id="go" type="submit">Go</button></form></h598>')
        pol_path = os.path.join(self.tmp, "p.json")
        with open(pol_path, "w", encoding="utf-8", newline="") as f:
            f.write('{"version": 1, "documents": [{"bundleDocument": "form.h598", "formGrants": '
                    '[{"id": "g", "form": "f", "method": "POST", "fields": ["a"], '
                    '"url": "https://comments.example/comments", "credentials": "omit"}]}]}')
        s = new_session(self, policy=load_policy(pol_path, self.root), bundle_root=self.root,
                    transport=self.transport, network=True, jar=self.jar, stderr=self.stderr)
        s.open(os.path.join(self.root, "form.h598"))
        self.assertTrue(s.submit_button("go", {}, Activation()).ok)
        self.assertEqual(header(self.posts()[0], "Origin"), ["null"])

    def test_start_outside_bundle(self):  # Q129
        s = new_session(self, policy=None, bundle_root=os.path.join(self.root, "dir"),
                    transport=self.transport, network=False, jar=self.jar, stderr=self.stderr)
        s.open(os.path.join(self.root, "index.h598"))
        self.assertEqual(s.current.kind, "error")
        self.assertIn("DENY_PATH", s.current.status)


class Navigation(Base):
    def serve(self, path, body, headers=H598, status=200):
        url = "https://comments.example/" + path
        self.transport.responses[("GET", url)] = http_response(status, "X", list(headers), body)
        return url

    # §14 scenario 4: "A native navigation response goes to the parser."
    # "Neither network response updates the cookie jar."
    def test_text_h598_parsed_and_jar_unchanged(self):
        url = self.serve("next.h598", b'<h598 version="5.98" title="Next"><p>hello</p></h598>',
                         H598 + [("Set-Cookie", "nav=1")])
        s = self.open_forms()
        s.follow("next.h598")
        self.assertEqual((s.current.kind, s.current.identity), ("network", url))
        self.assertEqual([c.text for c in s.current.page.commands if c.kind == "text"], ["hello"])
        self.assertIsNone(self.jar.header(ORIGIN))
        req = self.transport.requests[-1]
        self.assertEqual(header(req, "Accept"), ["text/h598"])
        names = {k.lower() for k, _ in req.headers}
        self.assertEqual(names & {"cookie", "authorization", "referer", "origin"}, set())

    # §9 "accepts an omitted charset or UTF-8"; Q33.
    def test_media_types(self):
        good = ("text/h598", "TEXT/H598", "text/h598;charset=utf-8", 'text/h598; charset="UTF-8"',
                "text/h598 ; Charset=Utf-8")
        bad = (None, "text/html", "text/h598; charset=latin-1", "text/h598; foo=bar",
               "text/h598x", "text/h598; charset=utf-8; charset=utf-8", "text/h598;", "h598")
        for ct in good + bad:
            with self.subTest(ct=ct):
                headers = [] if ct is None else [("Content-Type", ct)]
                self.serve("t.h598", b'<h598 version="5.98"><p>x</p></h598>', headers)
                s = self.open_forms()
                s.follow("t.h598")
                if ct in good:
                    self.assertEqual(s.current.kind, "network", s.current.status)
                else:
                    self.assertEqual(s.current.kind, "error")
                    self.assertIn("E_MEDIA_TYPE", s.current.status)
                    self.assertIn("python -m converter", s.current.status)   # §9 hint

    def test_two_content_type_headers(self):
        self.serve("t.h598", b'<h598 version="5.98"></h598>', H598 + H598)
        s = self.open_forms()
        s.follow("t.h598")
        self.assertIn("E_MEDIA_TYPE", s.current.status)

    def test_navigation_redirect_not_followed(self):  # §8 "follows no redirects"
        self.serve("r.h598", b"", [("Location", "https://comments.example/next.h598")], 302)
        s = self.open_forms()
        s.follow("r.h598")
        self.assertIn("DENY_REDIRECT", s.current.status)
        self.assertEqual([r.url for r in self.transport.requests][-1],
                         "https://comments.example/r.h598")

    def test_navigation_status_and_size(self):
        self.serve("404.h598", b"nope", H598, 404)
        s = self.open_forms()
        s.follow("404.h598")
        self.assertIn("E_HTTP_STATUS", s.current.status)
        self.serve("big.h598", b"x" * (1024 * 1024 + 1))
        s.open("https://comments.example/big.h598")
        self.assertIn("E_LIMIT", s.current.status)

    # §14 scenario 6 (native part): "Malformed native markup stops before
    # page actions" — no image requests from a document that fails parsing.
    def test_parse_failure_stops_page_actions(self):
        self.serve("bad.h598", b'<h598 version="5.98"><img src="https://cdn.example/a.png" />'
                   b'<script>x</script></h598>')
        s = self.open_forms()
        s.follow("bad.h598")
        self.assertEqual(s.current.kind, "error")
        self.assertIn("E_UNKNOWN_TAG", s.current.status)
        self.assertNotIn("https://cdn.example/a.png", [r.url for r in self.transport.requests])

    def test_policy_reselected_per_navigation(self):  # §6 "holds it fixed"
        url = self.serve("plain.h598", b'<h598 version="5.98"><p>x</p></h598>')
        s = self.open_forms()
        self.assertIsNotNone(s.current.entry)
        s.follow(url)
        self.assertIsNone(s.current.entry)

    def test_new_image_budget_per_navigation(self):  # §10 "per navigation"
        url = self.serve("plain.h598", b'<h598 version="5.98"><p>x</p></h598>')
        s = self.open_forms()
        first = s.current.images
        s.follow(url)
        self.assertIsNot(s.current.images, first)


class ImageWorker(Base):
    # Q124 changed: fallbacks immediately; one bounded worker; results applied
    # on the UI thread; results from an earlier navigation discarded.
    def setUp(self):
        super().setUp()
        self.transport.responses[("GET", "https://cdn.example/a.png")] = http_response(
            200, "OK", [], png(5, 4))
        self.transport.responses[("GET", "https://comments.example/img.h598")] = http_response(
            200, "OK", H598, b'<h598 version="5.98"><p><img src="https://cdn.example/a.png" '
            b'alt="loading" /></p></h598>')
        self.transport.responses[("GET", "https://comments.example/other.h598")] = http_response(
            200, "OK", H598, b'<h598 version="5.98"><p>other</p></h598>')

    # Q124 changed: fallbacks immediately; one bounded worker; results applied on the UI thread.
    def test_fallback_then_image(self):
        worker = B.ImageWorker(Broker(self.transport, self.jar, True, stderr=self.stderr))
        self.addCleanup(worker.stop)
        s = self.session(image_worker=worker)
        s.open("https://comments.example/img.h598")
        self.assertEqual([c.kind for c in s.current.page.commands], ["rect", "text"])
        self.assertTrue(worker.wait_idle(5))
        self.assertTrue(s.apply_image_results())
        self.assertEqual([c.kind for c in s.current.page.commands], ["image"])

    # Q124 changed: results from an earlier navigation are discarded.
    def test_stale_results_discarded(self):
        worker = B.ImageWorker(Broker(self.transport, self.jar, True, stderr=self.stderr))
        self.addCleanup(worker.stop)
        s = self.session(image_worker=worker)
        s.open("https://comments.example/img.h598")
        s.follow("https://comments.example/other.h598")
        self.assertTrue(worker.wait_idle(5))
        self.assertFalse(s.apply_image_results())
        self.assertEqual([c.text for c in s.current.page.commands if c.kind == "text"], ["other"])

    # Q124 changed: one bounded worker queue (32 = §10 distinct image loads).
    def test_queue_bounded(self):
        self.assertEqual(limits.IMAGE_WORKER_QUEUE, 32)


if __name__ == "__main__":
    unittest.main()
