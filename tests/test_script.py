"""Stage 6: JS bridge, script integrity, mock engine, DukPy adapter.

Spec §8 "Script integrity": "HTML 5.98 checks the file's SHA-256 against the
installed policy and refuses to run application scripts when any approved
file is missing or changed. The page stays visible. The loader verifies the
full ordered list before execution, then uses the same in-memory contents."
Spec §12: ui.on / ui.setText / ui.getValue; "The Python bridge checks the
target's tag and element ID when it handles each call." "Page scripts receive
no network or module loading API." "The runtime catches exceptions from
approved scripts and callbacks and reports a browser-owned error."
§14 scenarios 1, 5, 10. Decisions Q37-Q43, Q131-Q142 (docs/DECISIONS.md).
"""
import hashlib
import io
import json
import os
import shutil
import tempfile
import unittest

from html598 import limits

from html598 import script as S
from html598.broker import RecordingTransport
from html598.policy import load_policy
from html598.session import Session
from tests.helpers import new_session
from html598.tree import Element

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXAMPLES = os.path.join(ROOT, "examples")
SPEC_DIGEST = "1505df2ecd07edc42d437d1df0b49de8f3c5d63f2436e8da832bdbd236ba4244"
COUNTER_JS = os.path.join(EXAMPLES, "counter.js")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def counter_source():
    with open(COUNTER_JS, encoding="utf-8") as f:
        return f.read()


def texts(doc):
    return [c.text for c in doc.page.commands if c.kind == "text"]


class Bundle(unittest.TestCase):
    """A temporary bundle with a page, scripts, and a matching policy."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp)
        self.root = os.path.join(self.tmp, "bundle")
        os.makedirs(self.root)
        self.stderr = io.StringIO()

    def write(self, rel, data):
        path = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(data if isinstance(data, bytes) else data.encode("utf-8"))
        return path

    def page(self, body, scripts, digests=None, engine="dukpy", name="page.h598"):
        self.write(name, f'<h598 version="5.98" title="T">{body}</h598>')
        entries = []
        for i, (rel, src) in enumerate(scripts):
            if src is not None:
                self.write(rel, src)
            digest = (digests or {}).get(rel) or sha(src if isinstance(src, bytes)
                                                     else (src or "").encode("utf-8"))
            entries.append({"asset": rel, "sha256": digest})
        policy_path = os.path.join(self.tmp, "policy.json")
        with open(policy_path, "w", encoding="utf-8", newline="") as f:
            json.dump({"version": 1, "documents": [
                {"bundleDocument": name, "scripts": entries}]}, f)
        return self.open(policy_path, engine, name)

    def open(self, policy_path, engine="dukpy", name="page.h598", root=None):
        root = root or self.root
        s = new_session(self, policy=load_policy(policy_path, root), bundle_root=root,
                    transport=RecordingTransport(), network=False, stderr=self.stderr,
                    js_engine=engine)
        s.open(os.path.join(root, name))
        return s

    def runtime(self, s):
        return s.current.runtime


class Examples(unittest.TestCase):
    # User requirement + §6/§12: compute the SHA-256 of examples/counter.js
    # (UTF-8, LF endings, one final LF) and compare it with examples/policy.json.
    def test_counter_digest_matches_policy(self):
        with open(COUNTER_JS, "rb") as f:
            data = f.read()
        self.assertTrue(data.endswith(b"\n") and not data.endswith(b"\n\n"))
        self.assertNotIn(b"\r", data)
        data.decode("utf-8")
        with open(os.path.join(EXAMPLES, "policy.json"), encoding="utf-8") as f:
            policy = json.load(f)
        counter = next(d for d in policy["documents"] if d.get("bundleDocument") == "counter.h598")
        self.assertEqual(counter["scripts"], [{"asset": "counter.js", "sha256": sha(data)}])
        self.assertEqual(sha(data), SPEC_DIGEST)       # the digest printed in §6

    # Q42: the mock holds a fixed trusted reference digest; the shipped
    # counter.js hashes to it.
    def test_mock_reference_digest(self):
        with open(COUNTER_JS, "rb") as f:
            self.assertEqual(sha(f.read()), S.MockEngine.REFERENCE_SHA256)

    # Q131/Q142: counter.h598 is the §7 example with the Q131 line.
    def test_counter_page(self):
        with open(os.path.join(ROOT, "docs", "DESIGN.md"), encoding="utf-8") as f:
            design = f.read()
        with open(os.path.join(EXAMPLES, "counter.h598"), encoding="utf-8") as f:
            page = f.read()
        self.assertIn(page, design)
        self.assertIn("<p>&lt;script> is displayed as text here.</p>", page)


class Counter(Bundle):
    """§14 scenario 5 with the shipped examples."""

    def copy_examples(self):
        for name in ("counter.h598", "counter.js"):
            shutil.copy(os.path.join(EXAMPLES, name), self.root)
        return os.path.join(EXAMPLES, "policy.json")

    # §14 scenario 5: "The approved counter updates the display."
    def test_counter_updates_with_each_engine(self):
        for engine in ("dukpy", "mock"):
            with self.subTest(engine=engine):
                s = self.open(self.copy_examples(), engine, "counter.h598")
                self.assertEqual(s.current.status, "")
                self.assertIn("0", texts(s.current))
                self.runtime(s).fire("add", "click")
                self.assertIn("1", texts(s.current))
                self.assertNotIn("0", texts(s.current))
                self.runtime(s).fire("add", "click")
                self.assertIn("2", texts(s.current))

    # §14 scenario 5: "Changing its bytes without updating the policy
    # produces an integrity error and no update." §8 "The page stays visible."
    def test_modified_counter_integrity_error(self):
        for engine in ("dukpy", "mock"):
            with self.subTest(engine=engine):
                policy = self.copy_examples()
                with open(os.path.join(self.root, "counter.js"), "ab") as f:
                    f.write(b"// tampered\n")
                s = self.open(policy, engine, "counter.h598")
                self.assertIn("E_INTEGRITY", s.current.status)
                self.assertEqual(s.current.kind, "bundle")              # page visible
                self.assertIn("0", texts(s.current))
                self.assertIsNone(self.runtime(s).engine)
                with self.assertRaises(S.ScriptError):
                    self.runtime(s).fire("add", "click")
                self.assertIn("0", texts(s.current))

    # §8 "refuses to run application scripts when any approved file is missing"; user requirement: no scripts run, page stays visible.
    def test_missing_counter(self):
        policy = self.copy_examples()
        os.remove(os.path.join(self.root, "counter.js"))
        s = self.open(policy, "dukpy", "counter.h598")
        self.assertIn("E_INTEGRITY", s.current.status)
        self.assertIn("missing", s.current.status)
        self.assertIn("A small interactive page".split()[0], texts(s.current))

    # Q42: changing both the bundle script and its policy digest must still
    # fail the mock check (DukPy runs operator-approved code).
    def test_mock_refuses_reapproved_changes(self):
        changed = counter_source().replace("count += 1", "count += 2")
        s = self.page('<p><span id="value">0</span></p><button id="add" type="button">+</button>',
                      [("counter.js", changed)], engine="mock")
        self.assertIn("E_ENGINE_UNSUPPORTED", s.current.status)
        s = self.page('<p><span id="value">0</span></p><button id="add" type="button">+</button>',
                      [("counter.js", changed)], engine="dukpy")
        self.assertEqual(s.current.status, "")
        self.runtime(s).fire("add", "click")
        self.assertIn("2", texts(s.current))

    def test_mock_requires_exactly_the_counter(self):  # Q42
        src = counter_source()
        s = self.page('<p><span id="value">0</span></p><button id="add" type="button">+</button>',
                      [("counter.js", src), ("extra.js", "var x = 1;\n")], engine="mock")
        self.assertIn("E_ENGINE_UNSUPPORTED", s.current.status)


class Integrity(Bundle):
    # §8 "The loader verifies the full ordered list before execution": a bad
    # later script prevents the first from running.
    def test_full_list_verified_before_any_runs(self):
        s = self.page('<p id="t">before</p>', [("a.js", 'ui.setText("t", "ran");\n'),
                                               ("b.js", "var b = 1;\n")],
                      digests={"b.js": "0" * 64})
        self.assertIn("E_INTEGRITY", s.current.status)
        self.assertIn("b.js", s.current.status)
        self.assertEqual(texts(s.current), ["before"])

    # Q133/Q135: invalidly encoded scripts and BOMs are E_INTEGRITY.
    def test_encoding(self):
        for src in (b"var x = '\xff';\n", b"\xef\xbb\xbfvar x = 1;\n"):
            with self.subTest(src=src):
                s = self.page('<p id="t">x</p>', [("a.js", src)])
                self.assertIn("E_INTEGRITY", s.current.status)

    # §10 "256 KiB per bundled script and 1 MiB total approved script source
    # per navigation"; Q134 E_LIMIT; at-limit passes.
    def test_per_script_limit(self):
        at = b'ui.setText("t", "ok");' + b" " * (limits.SCRIPT_BYTES - 22)
        self.assertEqual(len(at), 262144)
        s = self.page('<p id="t">x</p>', [("a.js", at)])
        self.assertEqual((s.current.status, texts(s.current)), ("", ["ok"]))
        s = self.page('<p id="t">x</p>', [("a.js", at + b" ")])
        self.assertIn("E_LIMIT", s.current.status)
        self.assertEqual(texts(s.current), ["x"])

    def test_total_limit(self):
        quarter = b"var a = 1;" + b" " * (limits.SCRIPT_BYTES - 10)
        four = [(f"s{i}.js", quarter) for i in range(4)]            # exactly 1 MiB
        s = self.page('<p id="t">x</p>', four)
        self.assertEqual(s.current.status, "")
        s = self.page('<p id="t">x</p>', four + [("s4.js", b";")])
        self.assertIn("E_LIMIT", s.current.status)
        self.assertEqual(limits.SCRIPT_TOTAL_BYTES, 1048576)

    # §8 "then uses the same in-memory contents": replacing the file after
    # verification does not change what runs.
    def test_same_in_memory_contents(self):
        good = 'ui.setText("t", "verified");\n'
        self.write("page.h598", '<h598 version="5.98"><p id="t">x</p></h598>')
        self.write("a.js", good)
        policy_path = os.path.join(self.tmp, "p.json")
        with open(policy_path, "w", encoding="utf-8", newline="") as f:
            json.dump({"version": 1, "documents": [{"bundleDocument": "page.h598",
                       "scripts": [{"asset": "a.js", "sha256": sha(good.encode())}]}]}, f)
        reads = []
        orig = S.ScriptRuntime._read_all

        def spy(runtime):
            out = orig(runtime)
            reads.append(1)
            self.write("a.js", 'ui.setText("t", "swapped");\n')
            return out
        S.ScriptRuntime._read_all = spy
        self.addCleanup(setattr, S.ScriptRuntime, "_read_all", orig)
        s = self.open(policy_path)
        self.assertEqual((reads, texts(s.current)), ([1], ["verified"]))

    def test_policy_free_page_runs_nothing(self):  # §5
        self.write("page.h598", '<h598 version="5.98"><p id="t">x</p></h598>')
        s = new_session(self, bundle_root=self.root, transport=RecordingTransport(), stderr=self.stderr)
        s.open(os.path.join(self.root, "page.h598"))
        self.assertIsNone(s.current.runtime.engine)
        self.assertEqual(s.current.status, "")


class HostApi(Bundle):
    BODY = ('<p id="value">0</p><p id="mixed">a <b id="inner">b</b></p><p id="empty"></p>'
            '<div id="box">text</div><a id="link" href="#value">l</a><img id="pic" src="m.png" />'
            '<form><input id="name" value="Ada" /><input id="pw" type="password" value="s" />'
            '<textarea id="note">hello</textarea><button id="go" type="button">Go</button>'
            '<button id="sub" type="submit">Sub</button></form><ul id="list"><li>x</li></ul>')

    def run_js(self, code):
        s = self.page(self.BODY, [("a.js", code)])
        return s

    def result(self, expr):
        code = ('var out; try { out = "ok:" + String(' + expr + '); } catch (e) { out = "err:" + e.message; }'
                ' ui.setText("value", out);\n')
        s = self.run_js(code)
        return s.current.root.ids["value"].text_content(), s

    # §8 "ui.setText displays the comment as characters ... stores a text
    # node." §14 scenario 1: "The approved update displays the marker as
    # plain text and creates no new element."
    def test_set_text_marker_is_plain_text(self):
        marker = "<script>window.h598_marker_executed = true;</script><b>bold</b>&amp;"
        s = self.run_js(f"ui.setText('value', {json.dumps(marker)});\n")
        value = s.current.root.ids["value"]
        self.assertEqual(value.text_content(), marker)
        self.assertEqual(value.element_children(), [])
        self.assertNotIn("script", s.current.root.ids)
        self.assertIn(marker.split()[0], " ".join(texts(s.current)))

    # Q38 changed: only empty or text-only targets.
    def test_set_text_targets(self):
        for target in ("value", "empty", "box"):
            with self.subTest(target=target):
                got, _ = self.result(f'(ui.setText("{target}", "new"), "done")') if target != "value" \
                    else ("ok:done", None)
                self.assertEqual(got, "ok:done")
        for target, code in (("mixed", "E_HOST_TARGET"), ("link", "E_HOST_TARGET"),
                             ("pic", "E_HOST_TARGET"), ("name", "E_HOST_TARGET"),
                             ("note", "E_HOST_TARGET"), ("go", "E_HOST_TARGET"),
                             ("list", "E_HOST_TARGET"), ("nope", "E_HOST_TARGET")):
            with self.subTest(target=target):
                got, s = self.result(f'ui.setText("{target}", "x")')
                self.assertEqual(got, f"err:H598 {code}: " + got.split(": ", 1)[1])
                self.assertIn("inner", s.current.root.ids)

    # §14 scenario 1: "An unsupported host operation leaves the tree
    # unchanged." Q38: tree unchanged on failure.
    def test_unsupported_operation_leaves_tree_unchanged(self):
        before = self.page(self.BODY, [("a.js", "var a = 1;\n")]).current.root
        shape = lambda r: [(e.tag, e.text_content()) for e in r.ids.values()]
        for code in ('ui.setHTML("value", "<b>x</b>");\n', 'ui.innerHTML = "<b>x</b>";\n',
                     'ui.setText("mixed", "x");\n', 'ui.setText("pic", "x");\n'):
            with self.subTest(code=code):
                s = self.run_js(code)
                self.assertEqual(shape(s.current.root), shape(before))

    # §10 "16 KiB of UTF-8 per text update"
    def test_text_update_limit(self):
        got, _ = self.result('(ui.setText("empty", new Array(16385).join("x")), "done")')
        self.assertEqual(got, "ok:done")
        got, _ = self.result('(ui.setText("empty", new Array(5462).join("\\u20ac") + "x"), "done")')
        self.assertEqual(got, "ok:done")                          # 5,461 x 3 + 1 = 16,384
        got, _ = self.result('ui.setText("empty", new Array(16386).join("x"))')
        self.assertTrue(got.startswith("err:H598 E_LIMIT:"))
        got, _ = self.result('ui.setText("empty", new Array(5462).join("\\u20ac") + "xx")')
        self.assertTrue(got.startswith("err:H598 E_LIMIT:"))

    # Q38: the document's 10,000-node limit.
    def test_node_limit(self):
        # root + p#value + its text + p#empty + 9,996 br = 10,000 nodes; filling
        # the empty paragraph would add node 10,001.
        body = '<p id="value">0</p><p id="empty"></p>' + "<br />" * 9996
        self.write("page.h598", f'<h598 version="5.98">{body}</h598>')
        policy = os.path.join(self.tmp, "n.json")
        src = ('var out; try { ui.setText("empty", "x"); out = "ok"; } catch (e) { out = e.message; }'
               ' ui.setText("value", out);\n')
        self.write("a.js", src)
        with open(policy, "w", encoding="utf-8", newline="") as f:
            json.dump({"version": 1, "documents": [{"bundleDocument": "page.h598", "scripts": [
                {"asset": "a.js", "sha256": sha(src.encode())}]}]}, f)
        s = self.open(policy)
        self.assertTrue(s.current.root.ids["value"].text_content().startswith("H598 E_LIMIT:"))

    def test_set_text_arguments(self):  # Q38 strings only, no lone surrogates
        for expr in ('ui.setText("empty", 5)', 'ui.setText("empty")', 'ui.setText(1, "x")',
                     'ui.setText("empty", "\\ud800")'):
            with self.subTest(expr=expr):
                got, _ = self.result(expr)
                self.assertTrue(got.startswith("err:H598 E_HOST_ARGUMENT:"), got)

    # §12 "Read the current text of a supported non-password field."
    def test_get_value(self):
        self.assertEqual(self.result('ui.getValue("name")')[0], "ok:Ada")
        self.assertEqual(self.result('ui.getValue("note")')[0], "ok:hello")
        got, _ = self.result('ui.getValue("pw")')
        self.assertTrue(got.startswith("err:H598 DENY_PASSWORD:"), got)
        for target in ("value", "go", "nope"):
            with self.subTest(target=target):
                self.assertTrue(self.result(f'ui.getValue("{target}")')[0]
                                .startswith("err:H598 E_HOST_TARGET:"))

    # Q37: click on type="button" buttons; input on text fields/textareas.
    def test_on_targets(self):
        cases = {'ui.on("go", "click", function () {})': "ok",
                 'ui.on("name", "input", function () {})': "ok",
                 'ui.on("note", "input", function () {})': "ok",
                 'ui.on("sub", "click", function () {})': "E_HOST_TARGET",
                 'ui.on("pw", "input", function () {})': "E_HOST_TARGET",
                 'ui.on("value", "click", function () {})': "E_HOST_TARGET",
                 'ui.on("go", "input", function () {})': "E_HOST_TARGET",
                 'ui.on("nope", "click", function () {})': "E_HOST_TARGET",
                 'ui.on("go", "dblclick", function () {})': "E_HOST_ARGUMENT",
                 'ui.on("go", "click", "alert(1)")': "E_HOST_ARGUMENT"}
        for expr, want in cases.items():
            with self.subTest(expr=expr):
                got, _ = self.result(f"({expr}, 'registered')")
                if want == "ok":
                    self.assertEqual(got, "ok:registered")
                else:
                    self.assertTrue(got.startswith(f"err:H598 {want}:"), got)

    def test_callbacks_in_order_without_arguments(self):  # Q37
        s = self.run_js('var log = []; ui.on("go", "click", function () { log.push(arguments.length); '
                        'ui.setText("value", "first:" + log.join(",")); });'
                        'ui.on("go", "click", function () { ui.setText("value", '
                        'ui.getValue("note") + "+second"); });\n')
        self.runtime(s).fire("go", "click")
        self.assertEqual(s.current.root.ids["value"].text_content(), "hello+second")

    # §12 "The browser supplies the events": input events after user edits.
    def test_input_event_reads_user_value(self):
        s = self.run_js('ui.on("name", "input", function () { ui.setText("value", '
                        '"typed:" + ui.getValue("name")); });\n')
        rt = self.runtime(s)
        rt.value_of = lambda el: "Grace" if el.attributes.get("id") == "name" else ""
        rt.fire("name", "input")
        self.assertEqual(s.current.root.ids["value"].text_content(), "typed:Grace")


class Errors(Bundle):
    # §12 "The runtime catches exceptions from approved scripts and callbacks
    # and reports a browser-owned error." §14 scenario 10. Q138: stable codes,
    # browser-owned messages, no raw exception text.
    def test_callback_exception_is_browser_error(self):
        s = self.page('<p id="v">0</p><button id="go" type="button">Go</button>',
                      [("a.js", 'ui.on("go", "click", function () { throw new Error("SECRET-RAW"); });\n')])
        self.runtime(s).fire("go", "click")
        status = s.current.status
        self.assertIn("E_CALLBACK", status)
        self.assertNotIn("SECRET-RAW", status)
        self.assertNotIn("Traceback", status)
        self.assertNotIn("SECRET-RAW", self.stderr.getvalue())

    # Q139 changed: keep updates before a throw, run the remaining
    # callbacks, redraw at most once.
    def test_event_keeps_updates_runs_rest_one_redraw(self):
        s = self.page('<p id="a">0</p><p id="b">0</p><p id="c">0</p>'
                      '<button id="go" type="button">Go</button>',
                      [("a.js", 'ui.on("go", "click", function () { ui.setText("a", "1"); '
                                'ui.setText("b", "1"); throw new Error("x"); });'
                                'ui.on("go", "click", function () { ui.setText("c", "1"); });\n')])
        rt = self.runtime(s)
        before = rt.relayouts
        rt.fire("go", "click")
        self.assertEqual(texts(s.current), ["1", "1", "1", "Go"])
        self.assertEqual(rt.relayouts - before, 1)
        self.assertIn("E_CALLBACK", s.current.status)

    # §11 "groups updates from one event into a single redraw"
    def test_multiple_updates_single_repaint(self):
        s = self.page('<p id="a">0</p><button id="go" type="button">Go</button>',
                      [("a.js", 'ui.on("go", "click", function () { for (var i = 0; i < 50; i++) '
                                '{ ui.setText("a", String(i)); } });\n')])
        rt = self.runtime(s)
        before = rt.relayouts
        rt.fire("go", "click")
        self.assertEqual((rt.relayouts - before, texts(s.current)[0]), (1, "49"))

    def test_no_change_no_repaint(self):
        s = self.page('<p id="a">0</p><button id="go" type="button">Go</button>',
                      [("a.js", 'ui.on("go", "click", function () {});\n')])
        rt = self.runtime(s)
        before = rt.relayouts
        rt.fire("go", "click")
        self.assertEqual(rt.relayouts, before)

    # Q40 changed: if startup fails, stop the remaining scripts and discard
    # startup text changes and callbacks; keep the parsed page visible.
    def test_startup_failure_discards_changes(self):
        s = self.page('<p id="a">orig</p><button id="go" type="button">Go</button>',
                      [("one.js", 'ui.setText("a", "changed"); ui.on("go", "click", '
                                  'function () { ui.setText("a", "clicked"); });\n'),
                       ("two.js", 'throw new Error("RAW-STARTUP");\n'),
                       ("three.js", 'ui.setText("a", "three ran");\n')])
        self.assertIn("E_SCRIPT", s.current.status)
        self.assertIn("two.js", s.current.status)
        self.assertNotIn("RAW-STARTUP", s.current.status)
        self.assertEqual(texts(s.current), ["orig", "Go"])
        # The tree itself is restored and the callbacks are discarded, so a
        # later relayout (for example an image arriving) cannot reveal them.
        self.assertEqual(s.current.root.ids["a"].text_content(), "orig")
        self.assertEqual(self.runtime(s).bridge.handlers, {})
        s.relayout()
        self.assertEqual(texts(s.current), ["orig", "Go"])
        with self.assertRaises(S.ScriptError):
            self.runtime(s).fire("go", "click")
        self.assertEqual(texts(s.current), ["orig", "Go"])

    def test_startup_single_relayout(self):  # Q139 applied to startup
        s = self.page('<p id="a">0</p>', [("a.js", 'ui.setText("a", "1"); ui.setText("a", "2");\n'),
                                          ("b.js", 'ui.setText("a", "3");\n')])
        self.assertEqual((self.runtime(s).relayouts, texts(s.current)), (1, ["3"]))

    def test_shared_global_scope_in_order(self):  # Q40
        s = self.page('<p id="a">0</p>', [("a.js", "var shared = 'from a';\n"),
                                          ("b.js", 'ui.setText("a", shared + " then b");\n')])
        self.assertEqual(texts(s.current), ["from", "a", "then", "b"])

    # Q138 "stable error codes and browser-owned messages. Raw exception
    # text, tracebacks, and field values stay out of the status bar and
    # logs." Stage 9 (Q174): a host function that fails with an unexpected
    # (non-HostError) exception reaches JavaScript only as the browser-owned
    # message. The injected error is harmless: it only raises.
    def test_unexpected_host_error_is_browser_owned(self):
        def broken(self, element_id):
            raise RuntimeError("SECRET-RAW-HOST /private/path")
        orig = S.Bridge.get_value
        S.Bridge.get_value = broken
        self.addCleanup(setattr, S.Bridge, "get_value", orig)
        code = ('var seen = []; '
                'try { ui.getValue("f"); } catch (e) { seen.push(String(e.message)); } '
                'var r = call_python("h598_getValue"); seen.push(r && r.error); '   # bad arity
                'ui.setText("v", seen.join("|"));\n')
        s = self.page('<p id="v">x</p><input id="f" name="f" />', [("a.js", code)])
        self.assertEqual(s.current.status, "")
        shown = s.current.root.ids["v"].text_content()
        self.assertEqual(shown, "H598 E_HOST_ARGUMENT: invalid arguments|"
                                "H598 E_HOST_ARGUMENT: invalid arguments")
        for where in (shown, s.current.status, self.stderr.getvalue()):
            self.assertNotIn("SECRET-RAW-HOST", where)
            self.assertNotIn("RuntimeError", where)
            self.assertNotIn("Traceback", where)


class DukPyRestrictions(Bundle):
    """Q137 verified against real DukPy 0.5.1."""

    def probe(self, expr):
        code = ('var out; try { out = String(' + expr + '); } catch (e) { out = "threw"; }'
                ' ui.setText("v", out);\n')
        s = self.page('<p id="v">x</p><button id="go" type="button">Go</button>', [("a.js", code)])
        self.assertEqual(s.current.status, "")
        return s.current.root.ids["v"].text_content()

    # Q137: restrictions verified against real DukPy (§12 pinned DukPy; Q2 dukpy==0.5.1).
    def test_engine_is_real_dukpy(self):
        import dukpy
        rt_engine = S.DukPyEngine()
        self.assertIsInstance(rt_engine.ctx, dukpy.JSInterpreter)

    # §12 "no network or module loading API"; Q137 disable module-loading and
    # logging hooks.
    def test_no_module_loading_or_logging(self):
        self.assertEqual(self.probe("typeof require"), "undefined")
        self.assertEqual(self.probe("typeof console"), "undefined")
        self.assertEqual(self.probe("typeof process"), "undefined")
        self.assertEqual(self.probe("typeof XMLHttpRequest + typeof fetch"), "undefinedundefined")
        self.assertEqual(self.probe('Duktape.modSearch === undefined'), "true")

    # Q137: the callable allowlist is enforced in Python, including engine
    # defaults.
    def test_engine_default_callables_blocked(self):
        for name in ("dukpy.lookup_module", "dukpy.log.info", "dukpy.log.error", "anything"):
            with self.subTest(name=name):
                self.assertEqual(self.probe(f'call_python("{name}", "x")'), "threw")
        self.assertEqual(sorted(S.DukPyEngine.ALLOWED), ["h598_getValue", "h598_on",
                                                         "h598_setText", "h598_take_event"])

    def test_environment_not_exposed(self):
        os.environ["H598_TEST_SECRET"] = "leak-me"
        self.addCleanup(os.environ.pop, "H598_TEST_SECRET")
        self.assertEqual(self.probe("typeof process"), "undefined")
        self.assertNotIn("leak-me", self.probe("JSON.stringify(this)"))

    def test_ui_frozen(self):
        self.assertEqual(self.probe('(ui.setText = 1, typeof ui.setText)'), "function")
        self.assertEqual(self.probe('(ui.extra = 1, typeof ui.extra)'), "undefined")
        self.assertEqual(self.probe('(delete this.ui, typeof ui)'), "object")
        self.assertEqual(self.probe("Object.keys(ui).sort().join(',')"), "getValue,on,setText")

    # Q137: the dispatch helper may consume only a pending browser event for
    # the active page.
    def test_forged_dispatch_runs_nothing(self):
        code = ('var hits = 0; ui.on("go", "click", function () { hits += 1; '
                'ui.setText("v", "hits:" + hits); });'
                'try { __h598_dispatch("forged-token"); } catch (e) {}'
                'try { call_python("h598_take_event", "forged-token"); } catch (e) {}'
                'try { __h598_dispatch = function () {}; } catch (e) {}\n')
        s = self.page('<p id="v">x</p><button id="go" type="button">Go</button>', [("a.js", code)])
        self.assertEqual(texts(s.current)[0], "x")
        rt = self.runtime(s)
        rt.fire("go", "click")
        self.assertEqual(texts(s.current)[0], "hits:1")            # helper not replaced

    def test_token_from_old_page_rejected(self):  # Q136
        s = self.page('<p id="v">x</p><button id="go" type="button">Go</button>',
                      [("a.js", 'ui.on("go", "click", function () { ui.setText("v", "ran"); });\n')])
        rt = self.runtime(s)
        token = rt.bridge.pend_event(["0"])
        rt.bridge.generation_active = False
        self.assertFalse(rt.bridge.take_event(token)["ok"])


class EngineSelection(Bundle):
    # Q43: never a silent fallback; E_ENGINE_UNAVAILABLE when DukPy is missing.
    def test_dukpy_unavailable(self):
        orig = S.DukPyEngine.available
        S.DukPyEngine.available = staticmethod(lambda: False)
        self.addCleanup(setattr, S.DukPyEngine, "available", orig)
        s = self.page('<p id="v">x</p>', [("a.js", 'ui.setText("v", "ran");\n')])
        self.assertIn("E_ENGINE_UNAVAILABLE", s.current.status)
        self.assertEqual(texts(s.current), ["x"])

    # Reading 2 (Stage 6 close): keep the page static if the adapter cannot
    # establish the tested allowlist.
    def test_allowlist_not_established_keeps_page_static(self):
        import dukpy

        class NoTable(dukpy.JSInterpreter):
            def __init__(self):
                super().__init__()
                del self._funcs

            def _call_python(self, func, json_args):     # keep dukpy working
                return None

        class StickyTable(dict):
            def clear(self):
                pass                                     # defaults survive

        class Sticky(dukpy.JSInterpreter):
            def __init__(self):
                super().__init__()
                self._funcs = StickyTable(self._funcs)

        for cls in (NoTable, Sticky):
            with self.subTest(cls=cls.__name__):
                orig = dukpy.JSInterpreter
                dukpy.JSInterpreter = cls
                try:
                    s = self.page('<p id="v">x</p>', [("a.js", 'ui.setText("v", "ran");\n')])
                finally:
                    dukpy.JSInterpreter = orig
                self.assertIn("E_ENGINE_UNAVAILABLE", s.current.status)
                self.assertEqual(texts(s.current), ["x"])
                self.assertIsNone(self.runtime(s).engine)

    def test_unknown_engine_rejected(self):
        with self.assertRaises(ValueError):
            new_session(self, js_engine="v8")


if __name__ == "__main__":
    unittest.main()
