"""Stage 8: limits. Spec §10 "Default limits": "The parser, converter, host
API, and renderer share the schema and limits below." "The browser checks
bounds before expensive work where possible." Decisions Q163, Q166, Q167.

Three kinds of evidence:
* SharedSource: patch one value in html598/limits.py and show that each
  component enforcing it changes behavior (Q163: identity is not enough).
* Boundaries: at-limit passes / over-limit fails for the cases earlier
  stages did not cover (Q166). LIMIT_MATRIX maps every §10 limit to its
  at-limit and over-limit tests across all files.
* EarlyChecks: the expensive step never starts on oversize input (Q167).
"""
import ast
import hashlib
import io
import json
import os
import shutil
import tempfile
import time
import unittest
from unittest import mock

import converter
from converter import convert_document
from html598 import cookies, limits
from html598.broker import Broker, ImageWorker, RecordingTransport
from html598.bundle import Bundle
from html598.cookies import CookieJar
from html598.http import Deadline, HTTPError, LiveTransport, Request, read_response
from html598.images import ImageStore
from html598.parser import ParseError, parse
from html598.policy import PolicyError, load_policy, parse_policy
from html598.session import Session
from tests.helpers import png, new_session
from tests.net_helpers import FakeClock, FakeSocket, http_response

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
H598 = [("Content-Type", "text/h598")]
MIB = 1024 * 1024


def patched(name, value):
    return mock.patch.object(limits, name, value)


def doc_of_size(n):
    head, tail = b'<h598 version="5.98"><p>', b"</p></h598>"
    return head + b"a" * (n - len(head) - len(tail)) + tail


def script_bundle(test, sources, body='<p id="v">x</p>', during_open=None):
    root = tempfile.mkdtemp()
    test.addCleanup(shutil.rmtree, root)
    with open(os.path.join(root, "p.h598"), "w", encoding="utf-8", newline="") as f:
        f.write(f'<h598 version="5.98">{body}</h598>')
    entries = []
    for i, src in enumerate(sources):
        name = f"s{i}.js"
        with open(os.path.join(root, name), "wb") as f:
            f.write(src)
        entries.append({"asset": name, "sha256": hashlib.sha256(src).hexdigest()})
    pol = os.path.join(root, "policy.json")
    with open(pol, "w", encoding="utf-8", newline="") as f:
        json.dump({"version": 1, "documents": [{"bundleDocument": "p.h598", "scripts": entries}]}, f)
    s = new_session(test, policy=load_policy(pol, root), bundle_root=root, transport=RecordingTransport(),
                stderr=io.StringIO())
    if during_open is not None:
        with during_open:
            s.open(os.path.join(root, "p.h598"))
    else:
        s.open(os.path.join(root, "p.h598"))
    return s


class Values(unittest.TestCase):
    # §10 values and the confirmed units (Stage 3) in the single source.
    def test_section_10_values(self):
        self.assertEqual(limits.NATIVE_DOCUMENT_BYTES, 1_048_576)
        self.assertEqual(limits.LEGACY_SOURCE_BYTES, 4_194_304)
        self.assertEqual((limits.NATIVE_MAX_NODES, limits.NATIVE_MAX_DEPTH,
                          limits.NATIVE_MAX_ATTRIBUTES), (10_000, 64, 16))
        self.assertEqual((limits.TEXT_UPDATE_BYTES, limits.SCRIPT_BYTES, limits.SCRIPT_TOTAL_BYTES),
                         (16_384, 262_144, 1_048_576))
        self.assertEqual((limits.IMAGE_PAYLOAD_BYTES, limits.IMAGE_MAX_SIDE, limits.IMAGE_MAX_PIXELS),
                         (2_097_152, 4096, 8_000_000))
        self.assertEqual((limits.IMAGE_MAX_LOADS, limits.IMAGE_TOTAL_PAYLOAD_BYTES,
                          limits.IMAGE_DECODED_PIXELS), (32, 16_777_216, 24_000_000))
        self.assertEqual(limits.REQUEST_DEADLINE_SECONDS, 5)

    def test_approved_non_spec_values(self):
        self.assertEqual({k: getattr(limits, k) for k in (
            "IMAGE_DISPLAY_PIXELS", "RESPONSE_HEADER_BYTES", "CHUNK_LINE_BYTES", "DNS_OUTSTANDING",
            "IMAGE_WORKER_QUEUE", "COOKIE_FIELD_BYTES", "COOKIES_PER_ORIGIN",
            "COOKIES_PER_SESSION", "COOKIE_HEADER_BYTES", "COOKIE_MAX_AGE_SECONDS", "POLICY_FILE_BYTES",
            "BROKER_LOG_ENTRIES", "CONVERTER_TITLE_CHARS", "CONVERTER_LEGACY_DEPTH")},
            {"IMAGE_DISPLAY_PIXELS": 24_000_000, "RESPONSE_HEADER_BYTES": 65_536,
             "CHUNK_LINE_BYTES": 4096, "DNS_OUTSTANDING": 4, "IMAGE_WORKER_QUEUE": 32,
             "COOKIE_FIELD_BYTES": 4096, "COOKIES_PER_ORIGIN": 16, "COOKIES_PER_SESSION": 256,
             "COOKIE_HEADER_BYTES": 8192, "COOKIE_MAX_AGE_SECONDS": 34_560_000,
             "POLICY_FILE_BYTES": 1_048_576,
             "BROKER_LOG_ENTRIES": 256, "CONVERTER_TITLE_CHARS": 1024,
             "CONVERTER_LEGACY_DEPTH": 56})

    # Q163: shared imports; no component defines its own limit constant.
    def test_components_import_the_shared_module(self):
        modules = ["html598/parser.py", "html598/script.py", "html598/images.py",
                   "html598/http.py", "html598/cookies.py", "html598/broker.py",
                   "html598/policy.py", "html598/session.py", "converter/__init__.py",
                   "converter/__main__.py", "converter/serialize.py", "converter/repair.py"]
        for path in modules:
            with self.subTest(path=path):
                tree = ast.parse(open(os.path.join(ROOT, path), encoding="utf-8").read())
                imports = [n for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)
                           and any(a.name == "limits" for a in n.names)]
                self.assertTrue(imports, f"{path} does not import limits")
                top = [t.id for n in tree.body if isinstance(n, ast.Assign) for t in n.targets
                       if isinstance(t, ast.Name)]
                self.assertEqual([t for t in top if t.startswith("MAX_") or t in (
                    "DEADLINE_SECONDS", "HEADER_CAP")], [])


class SharedSource(unittest.TestCase):
    """Q163: changing html598/limits.py changes each enforcing component."""

    def test_parser(self):
        small = b'<h598 version="5.98"><p>x</p></h598>'
        with patched("NATIVE_DOCUMENT_BYTES", len(small) - 1):
            with self.assertRaises(ParseError) as ctx:
                parse(small)
            self.assertEqual(ctx.exception.code, "E_LIMIT")
        for name, value, src in (
                ("NATIVE_MAX_NODES", 3, b'<h598 version="5.98"><p>x</p><p>y</p></h598>'),
                ("NATIVE_MAX_DEPTH", 2, b'<h598 version="5.98"><div><p>x</p></div></h598>'),
                ("NATIVE_MAX_ATTRIBUTES", 1, b'<h598 version="5.98"><p id="a" title="b">x</p></h598>')):
            with self.subTest(name=name):
                parse(src)
                with patched(name, value), self.assertRaises(ParseError) as ctx:
                    parse(src)
                self.assertEqual(ctx.exception.code, "E_LIMIT")

    def test_session_bundle_read_and_navigation_body(self):
        root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, root)
        with open(os.path.join(root, "p.h598"), "wb") as f:
            f.write(doc_of_size(200))
        reads = []
        orig = Bundle.read
        with mock.patch.object(Bundle, "read", lambda b, i, lim: reads.append(lim) or orig(b, i, lim)):
            with patched("NATIVE_DOCUMENT_BYTES", 150):
                s = new_session(self, bundle_root=root, transport=RecordingTransport(), stderr=io.StringIO())
                s.open(os.path.join(root, "p.h598"))
        self.assertEqual(reads, [150])
        self.assertIn("E_LIMIT", s.current.status)
        t = RecordingTransport({("GET", "https://x.example/p.h598"): http_response(
            200, "OK", H598, doc_of_size(200))})
        with patched("NATIVE_DOCUMENT_BYTES", 150):
            s = new_session(self, transport=t, network=True, stderr=io.StringIO())
            s.open("https://x.example/p.h598")
        self.assertEqual(t.requests[0].body_limit, 150)
        self.assertIn("E_LIMIT", s.current.status)

    def test_host_api(self):
        with patched("TEXT_UPDATE_BYTES", 3):
            s = script_bundle(self, [b'var o = "ok"; try { ui.setText("v", "abcd"); } catch (e) '
                                     b'{ o = e.message; } ui.setText("v", o.slice(0, 3));\n'])
        self.assertEqual(s.current.root.ids["v"].text_content(), "H59")

    def test_scripts(self):
        with patched("SCRIPT_BYTES", 10):
            s = script_bundle(self, [b"var a = 1; var b = 2;\n"])
        self.assertIn("E_LIMIT", s.current.status)
        with patched("SCRIPT_TOTAL_BYTES", 15):
            s = script_bundle(self, [b"var a = 1;\n", b"var b = 2;\n"])
        self.assertIn("E_LIMIT", s.current.status)

    def test_images(self):
        data = png(10, 10)
        cases = {"IMAGE_PAYLOAD_BYTES": len(data) - 1, "IMAGE_MAX_SIDE": 9,
                 "IMAGE_MAX_PIXELS": 99, "IMAGE_DECODED_PIXELS": 99,
                 "IMAGE_TOTAL_PAYLOAD_BYTES": len(data) - 1}
        for name, value in cases.items():
            with self.subTest(name=name):
                self.assertTrue(ImageStore(lambda k, lim: data).source("a").ok)
                with patched(name, value):
                    self.assertFalse(ImageStore(lambda k, lim: data).source("a").ok)
        with patched("IMAGE_MAX_LOADS", 1):
            st = ImageStore(lambda k, lim: data)
            self.assertTrue(st.source("a").ok)
            self.assertFalse(st.source("b").ok)
        with patched("IMAGE_DISPLAY_PIXELS", 150):
            st = ImageStore(lambda k, lim: data)
            self.assertTrue(st.display("a", 10, 10).ok)
            self.assertFalse(st.display("a", 10, 11).ok)

    def test_http(self):
        raw = http_response(200, "OK", [("X", "y" * 50)], b"ok")
        read_response(FakeSocket(raw), Deadline(5), None, True)
        with patched("RESPONSE_HEADER_BYTES", 40), self.assertRaises(HTTPError) as ctx:
            read_response(FakeSocket(raw), Deadline(5), None, True)
        self.assertEqual(ctx.exception.code, "E_HTTP_FRAMING")
        chunked = b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n2;ext=abcdef\r\nok\r\n0\r\n\r\n"
        read_response(FakeSocket(chunked), Deadline(5), None, True)
        with patched("CHUNK_LINE_BYTES", 4), self.assertRaises(HTTPError) as ctx:
            read_response(FakeSocket(chunked, chunk=1), Deadline(5), None, True)
        self.assertEqual(ctx.exception.code, "E_HTTP_FRAMING")

    def test_request_deadline_and_dns_slots(self):
        clock = FakeClock()

        def slow_resolver(host):
            time.sleep(0.5)
            return ["127.0.0.1"]
        with patched("REQUEST_DEADLINE_SECONDS", 0.1):
            t = LiveTransport(resolver=slow_resolver, address_ok=lambda a: True)
            start = time.monotonic()
            with self.assertRaises(HTTPError) as ctx:
                t.send(Request("GET", "https://t.example/", [], b"", "image"))
        self.assertEqual(ctx.exception.code, "E_TIMEOUT")
        self.assertLess(time.monotonic() - start, 0.4)
        with patched("DNS_OUTSTANDING", 1):
            t = LiveTransport(resolver=slow_resolver, address_ok=lambda a: True, deadline_seconds=0.05)
            with self.assertRaises(HTTPError):
                t.send(Request("GET", "https://t.example/", [], b"", "image"))
            with self.assertRaises(HTTPError) as ctx:
                t.send(Request("GET", "https://t.example/", [], b"", "image"))
            self.assertIn("outstanding", ctx.exception.reason)
        time.sleep(0.6)

    def test_cookies(self):
        origin = ("https", "a.example", 443)
        for name, value, fields, kept in (
                ("COOKIE_FIELD_BYTES", 5, ["a=123"], ["a=123"]),
                ("COOKIES_PER_ORIGIN", 1, ["a=1", "b=2"], ["a=1"]),
                ("COOKIES_PER_SESSION", 1, ["a=1", "b=2"], ["a=1"]),
                ("COOKIE_HEADER_BYTES", 3, ["a=1", "b=2"], ["a=1"])):
            with self.subTest(name=name), patched(name, value):
                jar = CookieJar()
                jar.store(origin, fields + (["toolong=1"] if name == "COOKIE_FIELD_BYTES" else []))
                self.assertEqual([f"{c.name}={c.value}" for c in jar.cookies(origin)], kept)

    def test_policy_and_log_and_worker(self):
        body = json.dumps({"version": 1, "documents": []}).encode()
        parse_policy(body)
        with patched("POLICY_FILE_BYTES", len(body) - 1), self.assertRaises(PolicyError) as ctx:
            parse_policy(body)
        self.assertEqual(ctx.exception.code, "E_POLICY_LIMIT")
        with patched("BROKER_LOG_ENTRIES", 2):
            b = Broker(RecordingTransport(), CookieJar(), False, stderr=io.StringIO())
        for _ in range(5):
            b.fetch_image("https://x.example/a.png", 10)
        self.assertEqual(len(b.log), 2)
        with patched("IMAGE_WORKER_QUEUE", 1):
            w = ImageWorker(b)
        self.addCleanup(w.stop)
        self.assertEqual(w.jobs.maxsize, 1)

    def test_converter(self):
        src = b"<title>" + b"t" * 20 + b"</title><p>" + b"x" * 200 + b"</p>"
        with patched("LEGACY_SOURCE_BYTES", 50):
            r = convert_document(src, parser="stdlib")
        self.assertIn("C_INPUT_TRUNCATED", r.report["summary"])
        with patched("CONVERTER_TITLE_CHARS", 5):
            r = convert_document(src, parser="stdlib")
        self.assertEqual(parse(r.output).attributes["title"], "ttttt")
        with patched("NATIVE_DOCUMENT_BYTES", 150):
            r = convert_document(src, parser="stdlib")
        self.assertLessEqual(len(r.output), 150)
        self.assertIn(b"[content truncated]", r.output)
        with patched("CONVERTER_LEGACY_DEPTH", 3):
            r = convert_document(b"<div><div><div><div>x</div></div></div></div>", parser="stdlib")
        self.assertIn("C_DEPTH_FLATTENED", r.report["summary"])


class Boundaries(unittest.TestCase):
    """Q166: at-limit passes and over-limit fails, for the remaining gaps."""

    def test_network_document_at_and_over(self):
        for size, ok in ((limits.NATIVE_DOCUMENT_BYTES, True), (limits.NATIVE_DOCUMENT_BYTES + 1, False)):
            with self.subTest(size=size):
                t = RecordingTransport({("GET", "https://x.example/p.h598"): http_response(
                    200, "OK", H598, doc_of_size(size))})
                s = new_session(self, transport=t, network=True, stderr=io.StringIO())
                s.open("https://x.example/p.h598")
                self.assertEqual(s.current.kind == "network", ok, s.current.status)
                if not ok:
                    self.assertIn("E_LIMIT", s.current.status)

    def test_bundle_document_at_and_over(self):
        root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, root)
        for size, ok in ((limits.NATIVE_DOCUMENT_BYTES, True), (limits.NATIVE_DOCUMENT_BYTES + 1, False)):
            with self.subTest(size=size):
                with open(os.path.join(root, "p.h598"), "wb") as f:
                    f.write(doc_of_size(size))
                s = new_session(self, bundle_root=root, transport=RecordingTransport(), stderr=io.StringIO())
                s.open(os.path.join(root, "p.h598"))
                self.assertEqual(s.current.kind == "bundle", ok, s.current.status)
                if not ok:
                    self.assertIn("E_LIMIT", s.current.status)

    # Q166: below (4.9 s), exactly (5.0 s), and over (5.1 s) the deadline on a
    # fake clock. Existing cutoff behavior: the deadline is exclusive — a
    # response whose final read completes when 5.0 s have elapsed is a
    # timeout (Deadline.remaining() requires time left > 0).
    def deadline_case(self, seconds):
        clock = FakeClock()
        sock = FakeSocket(http_response(200, "OK", [], b"done"), delays=seconds, clock=clock)
        return read_response(sock, Deadline(limits.REQUEST_DEADLINE_SECONDS, clock), None, True)

    def test_deadline_below(self):
        self.assertEqual(self.deadline_case(4.9).body, b"done")

    def test_deadline_exactly(self):
        with self.assertRaises(HTTPError) as ctx:
            self.deadline_case(5.0)
        self.assertEqual(ctx.exception.code, "E_TIMEOUT")

    def test_deadline_over(self):
        with self.assertRaises(HTTPError) as ctx:
            self.deadline_case(5.1)
        self.assertEqual(ctx.exception.code, "E_TIMEOUT")

    def test_converter_output_at_and_over(self):
        def out_len(n):
            return len(convert_document(b"<p>" + b"a" * n, parser="stdlib").output)
        overhead = out_len(10) - 10
        at = limits.NATIVE_DOCUMENT_BYTES - overhead
        r = convert_document(b"<p>" + b"a" * at, parser="stdlib")
        self.assertEqual(len(r.output), limits.NATIVE_DOCUMENT_BYTES)
        self.assertNotIn("C_OUTPUT_TRUNCATED", r.report["summary"])
        r = convert_document(b"<p>" + b"a" * (at + 1), parser="stdlib")
        self.assertIn("C_OUTPUT_TRUNCATED", r.report["summary"])
        self.assertLessEqual(len(r.output), limits.NATIVE_DOCUMENT_BYTES)
        parse(r.output)

    def test_converter_title_at_and_over(self):
        for n, cut in ((1024, False), (1025, True)):
            with self.subTest(n=n):
                r = convert_document(b"<title>" + b"t" * n + b"</title><p>x</p>", parser="stdlib")
                self.assertEqual(len(parse(r.output).attributes["title"]), min(n, 1024))
                truncated = [c for c in r.report["changes"] if c["code"] == "C_OUTPUT_TRUNCATED"]
                self.assertEqual(bool(truncated), cut)

    # R7-3: depth 56 kept, 57 flattened (stdlib tree: #document > div...).
    def test_converter_depth_at_and_over(self):
        for n, flat in ((56, False), (57, True)):
            with self.subTest(n=n):
                r = convert_document(b"<div>" * n + b"x", parser="stdlib")
                self.assertEqual("C_DEPTH_FLATTENED" in r.report["summary"], flat)
                parse(r.output)
        # html5lib adds html and body, so its threshold is two divs lower.
        for n, flat in ((54, False), (55, True)):
            with self.subTest(parser="html5lib", n=n):
                r = convert_document(b"<div>" * n + b"x", parser="html5lib")
                self.assertEqual("C_DEPTH_FLATTENED" in r.report["summary"], flat)

    # §10 16 KiB text update, through the Tk window (the page sees E_LIMIT).
    def test_text_update_in_window(self):
        from html598.browser import open_browser
        code = (b'ui.on("go", "click", function () { var o = "applied"; try { '
                b'ui.setText("v", new Array(Number(ui.getValue("n")) + 1).join("x")); } '
                b'catch (e) { o = e.message; } ui.setText("r", o.slice(0, 14)); });\n')
        s = script_bundle(self, [code], body='<p id="v">x</p><p id="r">-</p><p><input id="n" /></p>'
                                            '<button id="go" type="button">Go</button>')
        b = open_browser(s.current.identity and os.path.join(s.bundle.root, "p.h598"), session=s)
        self.addCleanup(b.close)
        field = next(iter(b.widgets.values()))
        for n, expected in ((16384, "applied"), (16385, "H598 E_LIMIT: ")):
            with self.subTest(n=n):
                field.widget.delete(0, "end")
                field.widget.insert(0, str(n))
                cmd = next(c for c in b.page.commands if c.kind == "control" and c.id == "go")

                class E:
                    widget, x, y = b.canvas, cmd.x + 1, cmd.y + 1
                b.handle_click(E())
                b.window.update()
                self.assertEqual(s.current.root.ids["r"].text_content(), expected)


class EarlyChecks(unittest.TestCase):
    """Q167: bounds checked before the expensive step."""

    def test_document_size_before_decoding(self):
        class NoDecode(bytes):
            def decode(self, *a, **k):
                raise AssertionError("decoded")
        with self.assertRaises(ParseError) as ctx:
            parse(NoDecode(doc_of_size(limits.NATIVE_DOCUMENT_BYTES + 1)))
        self.assertEqual(ctx.exception.code, "E_LIMIT")

    def test_policy_size_before_parsing(self):  # see also test_policy size test
        with mock.patch("html598.policy.json.loads", side_effect=AssertionError("parsed")):
            with self.assertRaises(PolicyError) as ctx:
                parse_policy(b" " * (limits.POLICY_FILE_BYTES + 1))
        self.assertEqual(ctx.exception.code, "E_POLICY_LIMIT")

    def test_script_size_before_hashing(self):
        hashed = []
        real = hashlib.sha256

        def spy(data=b""):
            hashed.append(len(data))
            return real(data)
        src = b"var a = 1;" + b" " * limits.SCRIPT_BYTES
        s = script_bundle(self, [src],
                          during_open=mock.patch("html598.script.hashlib.sha256", spy))
        self.assertIn("E_LIMIT", s.current.status)
        self.assertEqual(hashed, [])

    def test_bundle_document_read_bounded(self):
        root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, root)
        with open(os.path.join(root, "p.h598"), "wb") as f:
            f.write(doc_of_size(3 * MIB))
        got = []
        orig = Bundle.read

        def spy(b, identity, lim):
            data = orig(b, identity, lim)
            got.append(len(data))
            return data
        with mock.patch.object(Bundle, "read", spy):
            new_session(self, bundle_root=root, transport=RecordingTransport(),
                    stderr=io.StringIO()).open(os.path.join(root, "p.h598"))
        self.assertEqual(got, [limits.NATIVE_DOCUMENT_BYTES + 1])

    # Q167 changed: images check the remaining budget before fetching (§10 image budget).
    def test_image_budget_before_fetching(self):
        fetched = []
        st = ImageStore(lambda key, lim: fetched.append(lim) or png(1, 1))
        st.total_bytes = limits.IMAGE_TOTAL_PAYLOAD_BYTES
        self.assertFalse(st.source("a").ok)
        self.assertEqual(fetched, [])
        st.total_bytes = limits.IMAGE_TOTAL_PAYLOAD_BYTES - 10
        st.source("b")
        self.assertEqual(fetched, [10])

    # Q167 changed: images reject an oversized declared length before reading the body (§10 "checks bounds before expensive work").
    def test_image_declared_length_before_body(self):
        sock = FakeSocket(http_response(200, "OK", [("Content-Length", str(limits.IMAGE_PAYLOAD_BYTES + 1))],
                                        b"", length=False) + b"x" * 100)
        with self.assertRaises(HTTPError) as ctx:
            read_response(sock, Deadline(5), limits.IMAGE_PAYLOAD_BYTES, True)
        self.assertEqual((ctx.exception.code, ctx.exception.bytes_read), ("E_LIMIT", 0))
        t = RecordingTransport({("GET", "https://i.example/a.png"): http_response(
            200, "OK", [("Content-Length", str(3 * MIB))], b"", length=False)})
        b = Broker(t, CookieJar(), True, stderr=io.StringIO())
        st = ImageStore(b.fetch_image)
        self.assertFalse(st.source("https://i.example/a.png").ok)
        self.assertEqual(st.total_bytes, 0)


# §10 limit -> (component, at-limit test, over-limit test). Rendered into
# tests/TRACEABILITY.md; test_matrix_references_exist keeps it honest.
LIMIT_MATRIX = [
    ("Native document 1 MiB", "parser", "test_parser.Limits.test_document_size_at_limit",
     "test_parser.Limits.test_document_size_over_limit"),
    ("Native document 1 MiB", "bundle reader / session", "test_limits.Boundaries.test_bundle_document_at_and_over",
     "test_limits.Boundaries.test_bundle_document_at_and_over"),
    ("Native document 1 MiB", "network navigation", "test_limits.Boundaries.test_network_document_at_and_over",
     "test_limits.Boundaries.test_network_document_at_and_over"),
    ("Native document 1 MiB", "converter output", "test_limits.Boundaries.test_converter_output_at_and_over",
     "test_limits.Boundaries.test_converter_output_at_and_over"),
    ("Legacy source 4 MiB (bounded input prefix with a truncation report)", "converter",
     "test_converter.Limits.test_input_limit",
     "test_converter.Cli.test_oversize_input_prefix_and_truncation_report"),
    ("10,000 nodes", "parser", "test_parser.Limits.test_node_count_at_and_over_limit",
     "test_parser.Limits.test_node_count_at_and_over_limit"),
    ("10,000 nodes", "host API", "test_script.HostApi.test_node_limit",
     "test_script.HostApi.test_node_limit"),
    ("10,000 nodes", "converter output", "test_converter.Limits.test_node_limit_truncation",
     "test_converter.Limits.test_node_limit_truncation"),
    ("Depth 64", "parser", "test_parser.Limits.test_depth_at_and_over_limit",
     "test_parser.Limits.test_depth_at_and_over_limit"),
    ("Depth 56 headroom (R7-3)", "converter", "test_limits.Boundaries.test_converter_depth_at_and_over",
     "test_limits.Boundaries.test_converter_depth_at_and_over"),
    ("16 attributes (Q64 evidence)", "parser", "test_parser.Limits.test_attribute_count_at_and_over_limit",
     "test_parser.Limits.test_attribute_count_at_and_over_limit"),
    ("16 KiB text update", "host API", "test_script.HostApi.test_text_update_limit",
     "test_script.HostApi.test_text_update_limit"),
    ("16 KiB text update", "Tk window", "test_limits.Boundaries.test_text_update_in_window",
     "test_limits.Boundaries.test_text_update_in_window"),
    ("256 KiB per script", "script loader", "test_script.Integrity.test_per_script_limit",
     "test_script.Integrity.test_per_script_limit"),
    ("1 MiB total script", "script loader", "test_script.Integrity.test_total_limit",
     "test_script.Integrity.test_total_limit"),
    ("2 MiB per image", "image loader", "test_images.Decoder.test_payload_at_and_over_limit",
     "test_images.Decoder.test_payload_at_and_over_limit"),
    ("4,096 px per side", "image loader", "test_images.Decoder.test_side_limit",
     "test_images.Decoder.test_side_limit"),
    ("8 million px per image", "image loader", "test_images.Decoder.test_pixel_limit",
     "test_images.Decoder.test_pixel_limit"),
    ("Final bitmap side/pixels (Q79)", "image loader", "test_images.DisplayBitmaps.test_final_bitmap_limits",
     "test_images.DisplayBitmaps.test_final_bitmap_limits"),
    ("32 distinct loads", "image budget", "test_images.Budget.test_load_count_at_and_over_limit",
     "test_images.Budget.test_load_count_at_and_over_limit"),
    ("16 MiB payload", "image budget", "test_images.Budget.test_payload_budget_at_and_over_limit",
     "test_images.Budget.test_payload_budget_at_and_over_limit"),
    ("24 million decoded px", "image budget", "test_images.Budget.test_decoded_pixel_budget",
     "test_images.Budget.test_decoded_pixel_budget"),
    ("24 million display px (Q82)", "image budget", "test_images.DisplayBitmaps.test_display_pixel_cap",
     "test_images.DisplayBitmaps.test_display_pixel_cap"),
    ("5 s deadline (below 4.9 s / exactly 5.0 s / over 5.1 s)", "HTTP client",
     "test_limits.Boundaries.test_deadline_below", "test_limits.Boundaries.test_deadline_over"),
    ("5 s deadline, exact 5.0 s cutoff", "HTTP client", "test_limits.Boundaries.test_deadline_below",
     "test_limits.Boundaries.test_deadline_exactly"),
    ("64 KiB headers (Q114)", "HTTP client", "test_http.ResponseFraming.test_header_cap",
     "test_http.ResponseFraming.test_header_cap"),
    ("Response body bounded reads (Q32, R2)", "HTTP client", "test_http.ResponseFraming.test_body_limit",
     "test_http.ResponseFraming.test_body_limit"),
    ("1 MiB policy file (Q105)", "policy", "test_policy.JsonAndLimits.test_size_at_and_over_limit",
     "test_policy.JsonAndLimits.test_size_at_and_over_limit"),
    ("Cookie caps (Q121)", "cookie jar", "test_cookies.Caps.test_per_origin_cap",
     "test_cookies.Caps.test_header_cap"),
    ("Cookie field 4 KiB (Q121)", "cookie jar", "test_cookies.Parsing.test_field_cap",
     "test_cookies.Parsing.test_field_cap"),
    ("Cookie Max-Age 400 days (R9-20)", "cookie jar", "test_cookies.Expiry.test_max_age_at_and_over_cap",
     "test_cookies.Expiry.test_huge_max_age_capped"),
    ("Title 1,024 chars (R7-1)", "converter", "test_limits.Boundaries.test_converter_title_at_and_over",
     "test_limits.Boundaries.test_converter_title_at_and_over"),
]


class Matrix(unittest.TestCase):
    # Q166: every §10 limit row references existing at-limit and over-limit tests.
    def test_matrix_references_exist(self):
        import importlib
        for limit, component, at, over in LIMIT_MATRIX:
            for ref in (at, over):
                with self.subTest(ref=ref):
                    mod, cls, fn = ref.split(".")
                    module = importlib.import_module("tests." + mod)
                    self.assertTrue(callable(getattr(getattr(module, cls), fn)))


if __name__ == "__main__":
    unittest.main()
