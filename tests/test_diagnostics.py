"""Stage 8: stable diagnostic codes. Spec §10: "The parser and broker expose
stable diagnostic codes, such as E_UNKNOWN_TAG, E_LIMIT, and DENY_NO_GRANT.
Tests and browser messages use the same codes." Decisions Q160-Q165.

Every code used in html598/ and converter/ is registered, documented in
docs/DECISIONS.md and docs/DIAGNOSTICS.md, and checked where it is exposed:
ui (status bar / error page), cli (stderr), log (broker log and stderr),
page (error message a page script receives), report (converter JSON).
"""
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

from html598 import diagnostics
from html598.broker import Activation, RecordingTransport
from html598.cookies import CookieJar
from html598.http import HTTPError
from html598.policy import DocumentPolicy, Grant, load_policy
from html598.session import Session
from tests.helpers import new_session
from tests.net_helpers import http_response

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGES = os.path.join(ROOT, "tests", "pages")
CODE = re.compile(r'["\']((?:E|DENY|C|IGNORED)_[A-Z_]+)["\']')
H598 = [("Content-Type", "text/h598")]
DOC_URL = "https://comments.example/request_forms.h598"
POST = ("POST", "https://comments.example/comments")


def source_codes():
    found = {}
    for d in ("html598", "converter"):
        for dirpath, _, files in os.walk(os.path.join(ROOT, d)):
            for f in files:
                if f.endswith(".py") and f != "diagnostics.py":
                    for c in CODE.findall(open(os.path.join(dirpath, f), encoding="utf-8").read()):
                        found.setdefault(c, set()).add(f)
    return found


class Registry(unittest.TestCase):
    # Q164: every code used is registered; every registered code is used.
    def test_registry_matches_source(self):
        used = set(source_codes())
        registered = set(diagnostics.CODES)
        self.assertEqual(sorted(used - registered), [])
        self.assertEqual(sorted(registered - used), [])

    # Q53/Q160-Q162: every registered code is in the decision log.
    def test_every_code_in_decision_log(self):
        with open(os.path.join(ROOT, "docs", "DECISIONS.md"), encoding="utf-8") as f:
            text = f.read()
        rows = set(re.findall(r"^\| `((?:E|DENY|C|IGNORED)_[A-Z_]+)` \|", text, re.M))
        self.assertEqual(sorted(set(diagnostics.CODES) - rows), [])

    def test_spec_codes_present(self):  # §10 names three codes
        for code in ("E_UNKNOWN_TAG", "E_LIMIT", "DENY_NO_GRANT"):
            self.assertIn(code, diagnostics.CODES)

    def test_entries_well_formed(self):
        for code, d in diagnostics.CODES.items():
            with self.subTest(code=code):
                self.assertTrue(d.description)
                self.assertTrue(d.components)
                self.assertTrue(set(d.exposures) <= {"ui", "cli", "log", "page", "report"})
                self.assertEqual(d.kind == "report", code.startswith("C_"))
                self.assertEqual(d.kind == "report", d.exposures == ("report",))

    # Q164: docs/DIAGNOSTICS.md is generated from the registry.
    def test_generated_doc_up_to_date(self):
        with open(os.path.join(ROOT, "docs", "DIAGNOSTICS.md"), encoding="utf-8") as f:
            self.assertEqual(f.read(), diagnostics.render_markdown())

    # Q165: every (code, exposure) pair has a check in Exposures below.
    def test_every_exposure_has_a_check(self):
        declared = {(c, e) for c, d in diagnostics.CODES.items() for e in d.exposures}
        self.assertEqual(sorted(declared - set(CHECKED)), [])
        self.assertEqual(sorted(set(CHECKED) - declared), [])


CHECKED = set()


def checks(code, *exposures):
    for e in exposures:
        CHECKED.add((code, e))

    def deco(fn):
        fn.exposure = (code, exposures)
        return fn
    return deco


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp)
        self.stderr = io.StringIO()

    def bundle_page(self, source, name="page.h598"):
        path = os.path.join(self.tmp, name)
        with open(path, "wb") as f:
            f.write(source if isinstance(source, bytes) else source.encode())
        return path

    def session(self, **kw):
        kw.setdefault("transport", RecordingTransport())
        kw.setdefault("stderr", self.stderr)
        kw.setdefault("jar", CookieJar())
        return new_session(self, **kw)

    def assertLog(self, code):
        self.assertRegex(self.stderr.getvalue(), r"\[broker\] \w+ \w+ " + code)


# -- parser codes: ui (error page/status) and cli (--dump stderr) ----------
PARSER_SAMPLES = {
    "E_SYNTAX": '<p>x</h1>', "E_UNKNOWN_TAG": "<script>x</script>",
    "E_UNKNOWN_ATTR": '<p onclick="x">x</p>', "E_DUPLICATE_ATTR": '<p id="a" id="b">x</p>',
    "E_DUPLICATE_ID": '<p id="a">x</p><p id="a">y</p>',
    "E_DUPLICATE_CAP": '<form cap="c">x</form><form cap="c">y</form>',
    "E_ATTR_VALUE": '<input type="hidden" />', "E_STYLE": '<p style="display: none">x</p>',
    "E_NESTING": "<p><p>x</p></p>", "E_URL": '<a href="javascript:x">x</a>',
    "E_REFERENCE": '<a href="#gone">x</a>', "E_VERSION": None,
}


def parser_doc(code):
    if code == "E_VERSION":
        return '<h598 version="6"></h598>'
    return f'<h598 version="5.98">{PARSER_SAMPLES[code]}</h598>'


for _code in PARSER_SAMPLES:
    checks(_code, "ui", "cli")
checks("E_LIMIT", "ui", "cli", "log", "page")


class Exposures(Base):
    """Q165: each code checked where it is exposed."""

    def test_parser_codes_in_ui_and_cli(self):
        for code in PARSER_SAMPLES:
            with self.subTest(code=code):
                path = self.bundle_page(parser_doc(code))
                s = self.session(bundle_root=self.tmp)
                s.open(path)
                self.assertEqual(s.current.kind, "error")
                self.assertTrue(s.current.status.startswith(code + ":"), s.current.status)
                out = subprocess.run([sys.executable, "-m", "html598", "--dump", path], cwd=ROOT,
                                     capture_output=True, text=True, encoding="utf-8")
                self.assertEqual(out.returncode, 1)
                self.assertIn(f": {code}:", out.stderr)

    # §10/Q165: E_LIMIT checked where exposed: ui + cli (oversize document), log (network body), page (text update).
    def test_e_limit_exposures(self):
        path = self.bundle_page(b'<h598 version="5.98"><p>' + b"x" * (1024 * 1024) + b"</p></h598>")
        s = self.session(bundle_root=self.tmp)
        s.open(path)
        self.assertIn("E_LIMIT", s.current.status)
        out = subprocess.run([sys.executable, "-m", "html598", "--dump", path], cwd=ROOT,
                             capture_output=True, text=True, encoding="utf-8")
        self.assertIn("E_LIMIT", out.stderr)
        t = RecordingTransport({("GET", "https://x.example/big.h598"): http_response(
            200, "OK", H598, b"x" * (1024 * 1024 + 1))})
        s = self.session(transport=t, network=True)
        s.open("https://x.example/big.h598")
        self.assertLog("E_LIMIT")
        self.assertIn("H598 E_LIMIT:", ScriptPage(self).run(
            'ui.setText("v", new Array(16386).join("x"))'))

    POLICY_SAMPLES = {
        "E_POLICY_JSON": "{",
        "E_POLICY_KEY": '{"version": 1, "documents": [], "x": 1}',
        "E_POLICY_VALUE": '{"version": 2, "documents": []}',
        "E_POLICY_DUPLICATE": '{"version": 1, "documents": [{"documentUrl": "https://a.example/"},'
                              ' {"documentUrl": "https://A.example:443/"}]}',
        "E_POLICY_CREDENTIALS": '{"version": 1, "documents": [{"documentUrl": "https://a.example/",'
                                ' "formGrants": [{"id": "g", "form": "f", "method": "POST", '
                                '"fields": ["x"], "url": "https://b.example/", '
                                '"credentials": "same-origin"}]}]}',
        "E_POLICY_PATH": '{"version": 1, "documents": [{"bundleDocument": "../x.h598"}]}',
        "E_POLICY_LIMIT": " " * (1024 * 1024 + 1),
    }

    # §6/§10/Q165: policy codes checked where exposed (cli; exit 2 before any page, R4-4).
    def test_policy_codes_in_cli(self):
        page = self.bundle_page('<h598 version="5.98"><p>x</p></h598>')
        for code, text in self.POLICY_SAMPLES.items():
            with self.subTest(code=code):
                pol = os.path.join(self.tmp, "policy.json")
                with open(pol, "w", encoding="utf-8", newline="") as f:
                    f.write(text)
                out = subprocess.run([sys.executable, "-m", "html598", "--dump", "--policy", pol,
                                      page], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
                self.assertEqual(out.returncode, 2)
                self.assertIn(code, out.stderr)
                self.assertEqual(out.stdout, "")


for _code in Exposures.POLICY_SAMPLES:
    checks(_code, "cli")


class FormExposures(Base):
    """Broker form codes: ui (status text) and log."""

    def forms(self, responses=None, network=True):
        with open(os.path.join(PAGES, "request_forms.h598"), "rb") as f:
            page = f.read()
        r = {("GET", DOC_URL): http_response(200, "OK", H598, page),
             POST: http_response(200, "OK", [])}
        r.update(responses or {})
        self.transport = RecordingTransport(r)
        s = self.session(policy=load_policy(os.path.join(PAGES, "request_forms_policy.json")),
                         transport=self.transport, network=True)
        s.open(DOC_URL)
        s.broker.network = network
        return s

    def expect(self, status, code):
        self.assertEqual(status.code, code)
        self.assertIn(code, status.text)
        self.assertLog(code)

    @checks("DENY_NO_GRANT", "ui", "log")
    def test_no_grant(self):
        self.expect(self.forms().submit_button("send-unknown", {}, Activation()), "DENY_NO_GRANT")

    @checks("DENY_FORM_BINDING", "ui", "log")
    def test_form_binding(self):
        self.expect(self.forms().submit_button("send-other", {}, Activation()), "DENY_FORM_BINDING")

    @checks("DENY_FIELDS", "ui", "log")
    def test_fields(self):
        self.expect(self.forms().submit_button("send-extra", {}, Activation()), "DENY_FIELDS")

    @checks("DENY_ACTIVATION", "ui", "log")
    def test_activation(self):
        s, act = self.forms(), Activation()
        s.submit_button("send", {}, act)
        self.expect(s.submit_button("send", {}, act), "DENY_ACTIVATION")

    @checks("DENY_CREDENTIALS", "ui", "log")
    def test_credentials(self):
        s = self.forms()
        s.current.entry = DocumentPolicy("network", DOC_URL, grants={"save-comment": Grant(
            "save-comment", "comment-form", "POST", ("comment",), "https://evil.example/x",
            "same-origin")})
        self.expect(s.submit_button("send", {}, Activation()), "DENY_CREDENTIALS")

    @checks("DENY_NETWORK_DISABLED", "ui", "log")
    def test_network_disabled(self):
        self.expect(self.forms(network=False).submit_button("send", {}, Activation()),
                    "DENY_NETWORK_DISABLED")

    @checks("DENY_REDIRECT", "ui", "log")
    def test_redirect(self):
        s = self.forms({POST: http_response(302, "Found", [("Location", "https://x.example/")])})
        self.expect(s.submit_button("send", {}, Activation()), "DENY_REDIRECT")

    @checks("E_HTTP_STATUS", "ui", "log")
    def test_status(self):
        s = self.forms({POST: http_response(500, "Error", [])})
        self.expect(s.submit_button("send", {}, Activation()), "E_HTTP_STATUS")

    @checks("E_HTTP_FRAMING", "ui", "log")
    def test_framing(self):
        s = self.forms({POST: b"HTTP/1.1 200 OK\r\nContent-Length: 1\r\nTransfer-Encoding: chunked\r\n\r\n"})
        status = s.submit_button("send", {}, Activation())
        self.expect(status, "E_HTTP_FRAMING")
        self.assertIn("delivery unconfirmed", status.text)

    @checks("E_TIMEOUT", "ui", "log")
    def test_timeout(self):
        s = self.forms({POST: HTTPError("E_TIMEOUT", "the request deadline passed", sent=True)})
        self.expect(s.submit_button("send", {}, Activation()), "E_TIMEOUT")

    @checks("E_TRANSPORT", "ui", "log")
    def test_transport(self):
        s = self.forms({POST: HTTPError("E_TRANSPORT", "connection failed")})
        self.expect(s.submit_button("send", {}, Activation()), "E_TRANSPORT")

    @checks("DENY_NOT_PUBLIC", "ui", "log")
    def test_not_public(self):
        s = self.forms({POST: HTTPError("DENY_NOT_PUBLIC", "private address")})
        self.expect(s.submit_button("send", {}, Activation()), "DENY_NOT_PUBLIC")

    @checks("IGNORED_IN_FLIGHT", "ui", "log")
    def test_in_flight(self):
        seen = []
        s = None

        def respond(req):
            seen.append(s.submit_button("send", {}, Activation()))
            return http_response(200, "OK", [])
        s = self.forms({POST: respond})
        s.submit_button("send", {}, Activation())
        self.expect(seen[0], "IGNORED_IN_FLIGHT")


class NavigationExposures(Base):
    def site(self):
        os.makedirs(os.path.join(self.tmp, "site", "dir"))
        with open(os.path.join(self.tmp, "site", "index.h598"), "w", encoding="utf-8", newline="") as f:
            f.write('<h598 version="5.98"><p>x</p></h598>')
        with open(os.path.join(self.tmp, "site", "dir", "pic.png"), "w", encoding="utf-8", newline="") as f:
            f.write("x")
        s = self.session(bundle_root=os.path.join(self.tmp, "site"))
        s.open(os.path.join(self.tmp, "site", "index.h598"))
        return s

    @checks("DENY_PATH", "ui", "cli")
    def test_deny_path(self):
        s = self.site()
        s.follow("../outside.h598")
        self.assertTrue(s.current.status.startswith("DENY_PATH:"))
        other = os.path.join(self.tmp, "other")
        os.makedirs(other)
        out = subprocess.run([sys.executable, "-m", "html598", "--dump", "--bundle-root", other,
                              os.path.join(self.tmp, "site", "index.h598")], cwd=ROOT,
                             capture_output=True, text=True, encoding="utf-8")
        self.assertIn("DENY_PATH", out.stderr)

    @checks("DENY_EXTENSION", "ui")
    def test_deny_extension(self):
        s = self.site()
        s.follow("dir/pic.png")
        self.assertTrue(s.current.status.startswith("DENY_EXTENSION:"))

    @checks("E_NOT_FOUND", "ui")
    def test_not_found(self):
        s = self.site()
        s.follow("missing.h598")
        self.assertTrue(s.current.status.startswith("E_NOT_FOUND:"))

    @checks("E_MEDIA_TYPE", "ui", "log")
    def test_media_type(self):
        t = RecordingTransport({("GET", "https://x.example/p"): http_response(
            200, "OK", [("Content-Type", "text/html")], b"<p>x</p>")})
        s = self.session(transport=t, network=True)
        s.open("https://x.example/p")
        self.assertTrue(s.current.status.startswith("E_MEDIA_TYPE:"))
        self.assertLog("E_MEDIA_TYPE")

    @checks("DENY_NETWORK_DISABLED", "cli")
    def test_network_disabled_cli(self):
        out = subprocess.run([sys.executable, "-m", "html598", "--dump", "https://x.example/"],
                             cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
        self.assertIn("DENY_NETWORK_DISABLED", out.stderr)

    @checks("E_URL", "ui", "cli")
    def test_e_url_start(self):
        s = self.session(network=True)
        s.open("https://localhost/")
        self.assertTrue(s.current.status.startswith("E_URL:"))
        out = subprocess.run([sys.executable, "-m", "html598", "--dump", "--network",
                              "https://localhost/"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
        self.assertIn("E_URL", out.stderr)


class ScriptPage:
    """Runs one approved script on a page with <p id="v"> and returns the
    text the script saw in an error (the "page" exposure)."""

    def __init__(self, test):
        self.test = test

    def run(self, expr, body='<p id="v">x</p><input id="pw" type="password" />'):
        import hashlib
        code = ('var out = "ok"; try { ' + expr + '; } catch (e) { out = e.message; } '
                'ui.setText("v", out);\n')
        root = tempfile.mkdtemp()
        self.test.addCleanup(shutil.rmtree, root)
        with open(os.path.join(root, "p.h598"), "w", encoding="utf-8", newline="") as f:
            f.write(f'<h598 version="5.98">{body}</h598>')
        with open(os.path.join(root, "a.js"), "w", encoding="utf-8", newline="") as f:
            f.write(code)
        pol = os.path.join(root, "policy.json")
        with open(pol, "w", encoding="utf-8", newline="") as f:
            json.dump({"version": 1, "documents": [{"bundleDocument": "p.h598", "scripts": [
                {"asset": "a.js", "sha256": hashlib.sha256(code.encode()).hexdigest()}]}]}, f)
        s = new_session(self.test, policy=load_policy(pol, root), bundle_root=root,
                        transport=RecordingTransport(), stderr=io.StringIO())
        s.open(os.path.join(root, "p.h598"))
        return s.current.root.ids["v"].text_content()


class ScriptExposures(Base):
    def script_session(self, scripts, engine="dukpy", digest=None):
        import hashlib
        root = os.path.join(self.tmp, "b")
        os.makedirs(root, exist_ok=True)
        with open(os.path.join(root, "p.h598"), "w", encoding="utf-8", newline="") as f:
            f.write('<h598 version="5.98"><p id="v">x</p><button id="go" type="button">Go</button>'
                    '</h598>')
        entries = []
        for name, src in scripts:
            with open(os.path.join(root, name), "wb") as f:
                f.write(src)
            entries.append({"asset": name, "sha256": digest or hashlib.sha256(src).hexdigest()})
        pol = os.path.join(self.tmp, "p.json")
        with open(pol, "w", encoding="utf-8", newline="") as f:
            json.dump({"version": 1, "documents": [{"bundleDocument": "p.h598", "scripts": entries}]}, f)
        s = self.session(policy=load_policy(pol, root), bundle_root=root, js_engine=engine)
        s.open(os.path.join(root, "p.h598"))
        return s

    def expect(self, s, code):
        self.assertIn(code, s.current.status)
        self.assertLog(code)

    @checks("E_INTEGRITY", "ui", "log", "cli")
    def test_integrity(self):
        self.expect(self.script_session([("a.js", b"var a;\n")], digest="0" * 64), "E_INTEGRITY")
        work = os.path.join(self.tmp, "ex")
        shutil.copytree(os.path.join(ROOT, "examples"), work)
        with open(os.path.join(work, "counter.js"), "a", encoding="utf-8", newline="") as f:
            f.write("// changed\n")
        out = subprocess.run([sys.executable, "-m", "html598", "--dump", "--policy",
                              os.path.join(ROOT, "examples", "policy.json"),
                              os.path.join(work, "counter.h598")], cwd=ROOT,
                             capture_output=True, text=True, encoding="utf-8")
        self.assertIn("E_INTEGRITY", out.stderr)

    @checks("E_SCRIPT", "ui", "log")
    def test_script(self):
        self.expect(self.script_session([("a.js", b"throw new Error('x');\n")]), "E_SCRIPT")

    @checks("E_CALLBACK", "ui", "log")
    def test_callback(self):
        s = self.script_session([("a.js", b'ui.on("go", "click", function () { throw 1; });\n')])
        s.current.runtime.fire("go", "click")
        self.expect(s, "E_CALLBACK")

    @checks("E_ENGINE_UNSUPPORTED", "ui", "log")
    def test_engine_unsupported(self):
        self.expect(self.script_session([("a.js", b"var a;\n")], engine="mock"), "E_ENGINE_UNSUPPORTED")

    @checks("E_ENGINE_UNAVAILABLE", "ui", "log")
    def test_engine_unavailable(self):
        from html598 import script as S
        orig = S.DukPyEngine.available
        S.DukPyEngine.available = staticmethod(lambda: False)
        self.addCleanup(setattr, S.DukPyEngine, "available", orig)
        self.expect(self.script_session([("a.js", b"var a;\n")]), "E_ENGINE_UNAVAILABLE")

    @checks("E_HOST_TARGET", "page")
    def test_host_target(self):
        self.assertTrue(ScriptPage(self).run('ui.setText("nope", "x")').startswith("H598 E_HOST_TARGET:"))

    @checks("E_HOST_ARGUMENT", "page")
    def test_host_argument(self):
        self.assertTrue(ScriptPage(self).run('ui.setText("v", 5)').startswith("H598 E_HOST_ARGUMENT:"))

    @checks("DENY_PASSWORD", "page")
    def test_password(self):
        self.assertTrue(ScriptPage(self).run('ui.getValue("pw")').startswith("H598 DENY_PASSWORD:"))


# -- converter report codes -----------------------------------------------
REPORT_SAMPLES = {
    "C_ATTRIBUTE_DROPPED": '<p align="center">x</p>',
    "C_COLOR_NORMALIZED": '<p style="color: red">x</p>',
    "C_CONTAINER_ADDED": "<ul>text</ul>",
    "C_CONTROL_MAPPED": '<input type="checkbox">',
    "C_DEPTH_FLATTENED": "<div>" * 80 + "x",
    "C_DUPLICATE_ID": '<p id="a">x</p><p id="a">y</p>',
    "C_ELEMENT_MAPPED": "<dl><dt>x</dt></dl>",
    "C_ELEMENT_UNWRAPPED": "<font>x</font>",
    "C_EMBED_REPLACED": '<iframe src="https://a.example/"></iframe>',
    "C_ENCODING": "<p>x</p>",
    "C_EVENT_ATTR_REMOVED": '<p onclick="x">x</p>',
    "C_FALLBACK": None,
    "C_FORM_DESTINATION_REMOVED": '<form action="/post"><input></form>',
    "C_HIDDEN_INPUT_REMOVED": '<input type="hidden" name="x">',
    "C_IMPORTANT_REMOVED": '<p style="color: #000000 !important">x</p>',
    "C_INPUT_TRUNCATED": "<p>" + "x" * (4 * 1024 * 1024),
    "C_OUTPUT_TRUNCATED": "<p>x</p>" * 12000,
    "C_PARSER_FALLBACK": "<p>x</p>",
    "C_REFERENCE_DROPPED": '<a href="#gone">x</a>',
    "C_SCRIPT_REMOVED": "<script>x</script>",
    "C_STYLESHEET_REMOVED": "<style>p {}</style>",
    "C_STYLE_DECLARATION_REMOVED": '<p style="display: none">x</p>',
    "C_TABLE_SPAN_REMOVED": '<table><tr><td colspan="2">x</td></tr></table>',
    "C_URL_REMOVED": '<a href="http://a.example/">x</a>',
}
for _code in REPORT_SAMPLES:
    checks(_code, "report")


class ReportExposures(unittest.TestCase):
    # §13/Q160/Q165: every converter code checked where exposed (the JSON report and its summary).
    def test_every_converter_code_in_report(self):
        import converter
        from unittest import mock
        for code, html in REPORT_SAMPLES.items():
            with self.subTest(code=code):
                if code == "C_FALLBACK":
                    real = converter._validate

                    def fake(stage, data):
                        if stage == "mapped":
                            raise converter.ParseError("E_SYNTAX", "forced", 1, 1)
                        return real(stage, data)
                    with mock.patch.object(converter, "_validate", fake):
                        report = converter.convert_document(b"<p>x</p>").report
                else:
                    report = converter.convert_document(html.encode(), parser="stdlib").report
                self.assertIn(code, [c["code"] for c in report["changes"]])
                self.assertIn(code, report["summary"])


if __name__ == "__main__":
    unittest.main()
