"""Stage 4: policy loading and validation. Spec §6; decisions Q22-Q26,
Q99-Q108 (docs/DECISIONS.md).

Spec §6: "Policy validation rejects unknown or duplicate keys, duplicate
document entries or grant IDs, unsupported values, and cross-origin grants
that request credentials. Grants support only POST. The supported credential
modes are omit and same-origin." "The operator installs the policy by passing
--policy with the reviewed JSON path and sets the local root with
--bundle-root. The browser validates the policy before opening a page."
Spec §14 scenario 9: "Invalid policies fail installation. Bundle references
that resolve outside the root are rejected."
"""
import copy
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest

from html598 import limits
from unittest import mock

from html598 import policy as P
from html598.policy import PolicyError, load_policy, parse_policy
from tests.helpers import symlink

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIGEST = "1505df2ecd07edc42d437d1df0b49de8f3c5d63f2436e8da832bdbd236ba4244"


def spec_example():
    """The installed JSON policy example from §6 of docs/DESIGN.md."""
    with open(os.path.join(ROOT, "docs", "DESIGN.md"), encoding="utf-8") as f:
        text = f.read()
    m = re.search(r"```json\n(.*?)```", text, re.S)
    return m.group(1)


def grant(**kw):
    g = {"id": "save-comment", "form": "comment-form", "method": "POST",
         "fields": ["comment"], "url": "https://comments.example/comments",
         "credentials": "same-origin"}
    g.update(kw)
    return g


def net_doc(**kw):
    d = {"documentUrl": "https://comments.example/comment.h598", "formGrants": [grant()]}
    d.update(kw)
    return d


def bundle_doc(**kw):
    d = {"bundleDocument": "counter.h598",
         "scripts": [{"asset": "counter.js", "sha256": DIGEST}]}
    d.update(kw)
    return d


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.bundle = os.path.join(self.tmp.name, "bundle")
        os.makedirs(self.bundle)

    def tearDown(self):
        self.tmp.cleanup()

    def load(self, obj, bundle=True):
        data = obj if isinstance(obj, bytes) else json.dumps(obj).encode()
        return parse_policy(data, self.bundle if bundle else None)

    def err(self, obj, code, path=None, bundle=True):
        with self.assertRaises(PolicyError, msg=obj) as ctx:
            self.load(obj, bundle)
        self.assertEqual(ctx.exception.code, code, ctx.exception)
        if path is not None:
            self.assertEqual(ctx.exception.path, path, ctx.exception)
        return ctx.exception

    def doc(self, *docs):
        return {"version": 1, "documents": list(docs)}


class SpecExample(Base):
    # §6: the example policy installs (missing files inside the bundle are
    # allowed, Q104).
    def test_spec_example_installs(self):
        pol = self.load(spec_example().encode())
        counter = pol.select_bundle("counter.h598")
        self.assertEqual([s.sha256 for s in counter.scripts], [DIGEST])
        self.assertEqual([s.asset for s in counter.scripts], ["counter.js"])
        comment = pol.select_url("https://comments.example/comment.h598")
        g = comment.grants["save-comment"]
        self.assertEqual((g.form, g.method, g.fields, g.url, g.credentials),
                         ("comment-form", "POST", ("comment",),
                          "https://comments.example/comments", "same-origin"))

    # Q108/§6 "the exact normalized network URL without its fragment".
    def test_lookup_uses_canonical_identity(self):
        pol = self.load(spec_example().encode())
        for url in ("HTTPS://Comments.Example:443/comment.h598",
                    "https://comments.example/comment.h598#section"):
            with self.subTest(url=url):
                self.assertIsNotNone(pol.select_url(url))
        self.assertIsNone(pol.select_url("https://comments.example/comment.h598?"))
        self.assertIsNone(pol.select_url("https://comments.example/other.h598"))
        self.assertIsNone(pol.select_bundle("other.h598"))

    def test_empty_documents(self):  # Q22: documents may be empty
        self.assertEqual(self.load(self.doc()).documents, {})


class Keys(Base):
    # §6 "rejects unknown or duplicate keys"; Q22 at every level.
    def test_unknown_keys(self):
        cases = [
            ({"version": 1, "documents": [], "extra": 1}, "$.extra"),
            (self.doc(net_doc(extra=1)), "$.documents[0].extra"),
            (self.doc(net_doc(formGrants=[grant(extra=1)])), "$.documents[0].formGrants[0].extra"),
            (self.doc(bundle_doc(scripts=[{"asset": "a.js", "sha256": DIGEST, "x": 1}])),
             "$.documents[0].scripts[0].x"),
        ]
        for obj, path in cases:
            with self.subTest(path=path):
                self.err(obj, "E_POLICY_KEY", path)

    def test_duplicate_keys(self):
        cases = [
            ('{"version": 1, "version": 1, "documents": []}', "$.version"),
            ('{"version": 1, "documents": [{"documentUrl": "https://a.example/",'
             ' "documentUrl": "https://b.example/"}]}', "$.documents[0].documentUrl"),
            ('{"version": 1, "documents": [{"documentUrl": "https://a.example/", "formGrants":'
             ' [{"id": "g", "id": "h", "form": "f", "method": "POST", "fields": ["a"],'
             ' "url": "https://a.example/x", "credentials": "omit"}]}]}',
             "$.documents[0].formGrants[0].id"),
        ]
        for text, path in cases:
            with self.subTest(path=path):
                self.err(text.encode(), "E_POLICY_KEY", path)

    def test_missing_keys(self):
        self.err({"documents": []}, "E_POLICY_KEY", "$.version")
        self.err({"version": 1}, "E_POLICY_KEY", "$.documents")
        for key in ("id", "form", "method", "fields", "url", "credentials"):
            with self.subTest(key=key):
                g = grant()
                del g[key]
                self.err(self.doc(net_doc(formGrants=[g])), "E_POLICY_KEY",
                         f"$.documents[0].formGrants[0].{key}")
        for key in ("asset", "sha256"):
            with self.subTest(key=key):
                s = {"asset": "a.js", "sha256": DIGEST}
                del s[key]
                self.err(self.doc(bundle_doc(scripts=[s])), "E_POLICY_KEY",
                         f"$.documents[0].scripts[0].{key}")

    def test_exactly_one_identity(self):
        both = net_doc(bundleDocument="counter.h598")
        del both["formGrants"]
        self.err(self.doc(both), "E_POLICY_KEY", "$.documents[0]")
        self.err(self.doc({"formGrants": []}), "E_POLICY_KEY", "$.documents[0]")

    # Q26: scripts only on bundleDocument entries.
    def test_scripts_on_network_document_rejected(self):
        self.err(self.doc(net_doc(scripts=[])), "E_POLICY_KEY", "$.documents[0].scripts")


class Values(Base):
    # §6 "unsupported values"; Q22, Q99, Q100.
    def test_version(self):
        for v in (2, 0, 1.0, True, "1", None):
            with self.subTest(v=v):
                self.err({"version": v, "documents": []}, "E_POLICY_VALUE", "$.version")

    def test_types(self):
        self.err({"version": 1, "documents": {}}, "E_POLICY_VALUE", "$.documents")
        self.err([1], "E_POLICY_VALUE", "$")
        self.err(self.doc("x"), "E_POLICY_VALUE", "$.documents[0]")
        self.err(self.doc(net_doc(formGrants={})), "E_POLICY_VALUE", "$.documents[0].formGrants")
        self.err(self.doc(bundle_doc(scripts="a.js")), "E_POLICY_VALUE", "$.documents[0].scripts")
        self.err(self.doc(net_doc(documentUrl=5)), "E_POLICY_VALUE", "$.documents[0].documentUrl")

    # §6 "Grants support only POST."
    def test_method(self):
        for m in ("GET", "post", "PUT", "", 1):
            with self.subTest(m=m):
                self.err(self.doc(net_doc(formGrants=[grant(method=m)])), "E_POLICY_VALUE",
                         "$.documents[0].formGrants[0].method")

    # §6 "The supported credential modes are omit and same-origin."
    def test_credentials(self):
        for c in ("include", "Same-Origin", "", None):
            with self.subTest(c=c):
                self.err(self.doc(net_doc(formGrants=[grant(credentials=c)])), "E_POLICY_VALUE",
                         "$.documents[0].formGrants[0].credentials")

    def test_fields(self):  # Q99
        for f in ([], ["a", "a"], ["1bad"], ["a b"], "comment", [1], ["x" * 65]):
            with self.subTest(f=f):
                self.err(self.doc(net_doc(formGrants=[grant(fields=f)])), "E_POLICY_VALUE",
                         "$.documents[0].formGrants[0].fields")

    def test_id_and_form_syntax(self):  # Q99 (ID syntax, Q16)
        for key in ("id", "form"):
            for v in ("", "1a", "a b", "x" * 65, 3):
                with self.subTest(key=key, v=v):
                    self.err(self.doc(net_doc(formGrants=[grant(**{key: v})])), "E_POLICY_VALUE",
                             f"$.documents[0].formGrants[0].{key}")

    def test_urls(self):  # Q99: canonical HTTPS
        for u in ("http://comments.example/comments", "https://1.2.3.4/x", "comments",
                  "https://user@comments.example/", "https://comments.example/a b"):
            with self.subTest(u=u):
                self.err(self.doc(net_doc(formGrants=[grant(url=u, credentials="omit")])),
                         "E_POLICY_VALUE", "$.documents[0].formGrants[0].url")
                self.err(self.doc(net_doc(documentUrl=u, formGrants=[])), "E_POLICY_VALUE",
                         "$.documents[0].documentUrl")

    # Q25: fragments in documentUrl and grant url are stripped; spellings
    # are canonicalized.
    def test_url_canonicalized_and_fragment_stripped(self):
        pol = self.load(self.doc(net_doc(
            documentUrl="HTTPS://Comments.Example:443/comment.h598#top",
            formGrants=[grant(url="https://COMMENTS.example/comments#x")])))
        d = pol.select_url("https://comments.example/comment.h598")
        self.assertEqual(d.identity, "https://comments.example/comment.h598")
        self.assertEqual(d.grants["save-comment"].url, "https://comments.example/comments")

    def test_sha256(self):  # Q100: 64 lowercase hex
        for v in (DIGEST.upper(), DIGEST[:-1], DIGEST + "0", "g" * 64, 5):
            with self.subTest(v=v):
                self.err(self.doc(bundle_doc(scripts=[{"asset": "a.js", "sha256": v}])),
                         "E_POLICY_VALUE", "$.documents[0].scripts[0].sha256")


class Duplicates(Base):
    # §6 "duplicate document entries or grant IDs"
    def test_duplicate_network_documents(self):
        self.err(self.doc(net_doc(formGrants=[]),
                          net_doc(documentUrl="HTTPS://comments.example:443/comment.h598#a",
                                  formGrants=[])),
                 "E_POLICY_DUPLICATE", "$.documents[1].documentUrl")

    def test_duplicate_bundle_documents(self):
        self.err(self.doc(bundle_doc(), bundle_doc(bundleDocument="./counter.h598", scripts=[])),
                 "E_POLICY_DUPLICATE", "$.documents[1].bundleDocument")

    # Q106: the resolved bundle-relative identity detects aliases.
    def test_symlink_alias_is_duplicate(self):
        open(os.path.join(self.bundle, "counter.h598"), "w", encoding="utf-8", newline="").close()
        symlink(self, "counter.h598", os.path.join(self.bundle, "alias.h598"))
        self.err(self.doc(bundle_doc(), bundle_doc(bundleDocument="alias.h598", scripts=[])),
                 "E_POLICY_DUPLICATE", "$.documents[1].bundleDocument")

    # Q23: grant IDs unique across the whole policy.
    def test_duplicate_grant_ids_across_documents(self):
        other = net_doc(documentUrl="https://other.example/p.h598",
                        formGrants=[grant(form="f2", url="https://other.example/x")])
        self.err(self.doc(net_doc(), other), "E_POLICY_DUPLICATE",
                 "$.documents[1].formGrants[0].id")

    # Q101: two grants in one document naming the same form.
    def test_same_form_twice(self):
        self.err(self.doc(net_doc(formGrants=[grant(), grant(id="second")])),
                 "E_POLICY_DUPLICATE", "$.documents[0].formGrants[1].form")


class Credentials(Base):
    # §6 "cross-origin grants that request credentials"; Q102.
    def test_cross_origin_credentials_rejected(self):
        for url in ("https://evil.example/comments", "https://comments.example:8443/comments",
                    "https://sub.comments.example/comments"):
            with self.subTest(url=url):
                self.err(self.doc(net_doc(formGrants=[grant(url=url)])), "E_POLICY_CREDENTIALS",
                         "$.documents[0].formGrants[0].credentials")

    def test_cross_origin_omit_allowed(self):
        pol = self.load(self.doc(net_doc(formGrants=[
            grant(url="https://evil.example/comments", credentials="omit")])))
        self.assertEqual(pol.select_url("https://comments.example/comment.h598")
                         .grants["save-comment"].credentials, "omit")

    def test_same_origin_with_equivalent_spelling(self):
        self.load(self.doc(net_doc(formGrants=[grant(url="https://COMMENTS.example:443/c")])))

    # Q24: same-origin on a bundle document grant is an install error.
    def test_bundle_document_credentials(self):
        g = grant(credentials="same-origin")
        self.err(self.doc(bundle_doc(formGrants=[g])), "E_POLICY_CREDENTIALS",
                 "$.documents[0].formGrants[0].credentials")
        self.load(self.doc(bundle_doc(formGrants=[grant(credentials="omit")])))


class BundlePaths(Base):
    # Q103: bundleDocument path rules.
    def test_bundle_document_path_rules(self):
        for path in ("/abs.h598", "../x.h598", "a/../x.h598", "a\\b.h598", "a//b.h598",
                     "x.h598?q", "x.h598#f", "x.html", "", "dir/", "x.H598", 7,
                     "CON.h598", "a:b.h598", "x.h598.", "dir /x.h598", "a|b.h598"):  # Q178
            with self.subTest(path=path):
                code = "E_POLICY_VALUE" if not isinstance(path, str) else "E_POLICY_PATH"
                self.err(self.doc(bundle_doc(bundleDocument=path, scripts=[])), code,
                         "$.documents[0].bundleDocument")

    # Review finding 6 (R9-18): an escaped lone surrogate in a policy path is
    # E_POLICY_PATH, not an uncaught UnicodeEncodeError.
    def test_lone_surrogate_paths_rejected(self):
        for field, raw in (
                ("$.documents[0].bundleDocument",
                 b'{"version": 1, "documents": [{"bundleDocument": "a\\ud800.h598", "scripts": []}]}'),
                ("$.documents[0].scripts[0].asset",
                 b'{"version": 1, "documents": [{"bundleDocument": "p.h598", "scripts": '
                 b'[{"asset": "x\\udc00.js", "sha256": "' + b"a" * 64 + b'"}]}]}')):
            with self.subTest(field=field):
                with self.assertRaises(PolicyError) as ctx:
                    parse_policy(raw, self.bundle)
                self.assertEqual((ctx.exception.code, ctx.exception.path), ("E_POLICY_PATH", field))

    def test_bundle_document_normalized(self):
        pol = self.load(self.doc(bundle_doc(bundleDocument="./sub/./page.h598", scripts=[])))
        self.assertIsNotNone(pol.select_bundle("sub/page.h598"))

    # Q26/Q103: asset rules; relative to the document's folder; ".." only
    # when the target stays inside the bundle.
    def test_asset_path_rules(self):
        for asset in ("/abs.js", "a\\b.js", "x.js#f", "x.js?q", "a//b.js", "", "../x.js",
                      "aux.js", "x.js:s", "x.js "):                          # Q178
            with self.subTest(asset=asset):
                self.err(self.doc(bundle_doc(scripts=[{"asset": asset, "sha256": DIGEST}])),
                         "E_POLICY_PATH", "$.documents[0].scripts[0].asset")

    def test_asset_relative_to_document_folder(self):
        pol = self.load(self.doc(bundle_doc(bundleDocument="app/page.h598", scripts=[
            {"asset": "main.js", "sha256": DIGEST},
            {"asset": "../lib/util.js", "sha256": DIGEST}])))
        d = pol.select_bundle("app/page.h598")
        self.assertEqual([s.identity for s in d.scripts], ["app/main.js", "lib/util.js"])
        self.assertEqual(d.scripts[0].path, os.path.join(pol.bundle_root, "app", "main.js"))

    # §8 "resolves each path, including symlinks, and rejects targets outside
    # the selected bundle"; Q104: existing ancestors and symlinks resolved
    # even when the final file is missing.
    def test_symlinks_escaping_root(self):
        outside = os.path.join(self.tmp.name, "outside")
        os.makedirs(outside)
        open(os.path.join(outside, "evil.h598"), "w", encoding="utf-8", newline="").close()
        open(os.path.join(outside, "evil.js"), "w", encoding="utf-8", newline="").close()
        symlink(self, outside, os.path.join(self.bundle, "linkdir"))
        symlink(self, os.path.join(outside, "evil.h598"), os.path.join(self.bundle, "file.h598"))
        for path in ("linkdir/evil.h598", "file.h598", "linkdir/missing.h598"):
            with self.subTest(path=path):
                self.err(self.doc(bundle_doc(bundleDocument=path, scripts=[])),
                         "E_POLICY_PATH", "$.documents[0].bundleDocument")
        for asset in ("linkdir/evil.js", "linkdir/missing.js"):
            with self.subTest(asset=asset):
                self.err(self.doc(bundle_doc(scripts=[{"asset": asset, "sha256": DIGEST}])),
                         "E_POLICY_PATH", "$.documents[0].scripts[0].asset")

    def test_symlink_resolving_to_non_h598_rejected(self):
        open(os.path.join(self.bundle, "real.txt"), "w", encoding="utf-8", newline="").close()
        symlink(self, "real.txt", os.path.join(self.bundle, "page.h598"))
        self.err(self.doc(bundle_doc(bundleDocument="page.h598", scripts=[])),
                 "E_POLICY_PATH", "$.documents[0].bundleDocument")

    def test_symlink_inside_bundle_allowed(self):
        os.makedirs(os.path.join(self.bundle, "real"))
        open(os.path.join(self.bundle, "real", "p.h598"), "w", encoding="utf-8", newline="").close()
        symlink(self, "real", os.path.join(self.bundle, "alias"))
        pol = self.load(self.doc(bundle_doc(bundleDocument="alias/p.h598", scripts=[])))
        self.assertIsNotNone(pol.select_bundle("real/p.h598"))

    def test_missing_files_inside_bundle_allowed(self):  # Q104
        self.load(self.doc(bundle_doc(bundleDocument="not/yet/here.h598")))

    # Q106: bundle root fixed (resolved) at startup; required for bundle docs.
    def test_bundle_root(self):
        symlink(self, self.bundle, os.path.join(self.tmp.name, "rootlink"))
        pol = parse_policy(json.dumps(self.doc(bundle_doc())).encode(),
                           os.path.join(self.tmp.name, "rootlink"))
        self.assertEqual(pol.bundle_root, os.path.realpath(self.bundle))
        self.err(self.doc(bundle_doc()), "E_POLICY_PATH", "$.documents[0].bundleDocument",
                 bundle=False)
        with self.assertRaises(PolicyError) as ctx:
            parse_policy(json.dumps(self.doc()).encode(), os.path.join(self.tmp.name, "nope"))
        self.assertEqual(ctx.exception.code, "E_POLICY_PATH")
        self.load(self.doc(net_doc()), bundle=False)   # network-only needs no root


class JsonAndLimits(Base):
    # Q105: UTF-8 without BOM, strict JSON; Q107 line and column for syntax.
    def test_json_errors(self):
        for data in (b"\xff{}", b"\xef\xbb\xbf{}", b'{"version": 1, "documents": [NaN]}',
                     b'{"version": Infinity, "documents": []}', b'{"version": 1} x',
                     b"", b"{'version': 1}"):
            with self.subTest(data=data):
                self.err(data, "E_POLICY_JSON")

    def test_syntax_error_location(self):
        e = self.err(b'{\n  "version": 1,\n  "documents": [,]\n}', "E_POLICY_JSON")
        self.assertEqual((e.line, e.column), (3, 17))

    # Q105: 1 MiB limit enforced before parsing.
    def test_size_at_and_over_limit(self):
        body = json.dumps(self.doc()).encode()
        at = body + b" " * (limits.POLICY_FILE_BYTES - len(body))
        self.assertEqual(len(at), 1_048_576)
        self.load(at)
        with mock.patch.object(P.json, "loads", side_effect=AssertionError("parsed")):
            self.err(at + b" ", "E_POLICY_LIMIT")

    def test_excessive_nesting(self):  # Q105
        self.err(b"[" * 200_000 + b"]" * 200_000, "E_POLICY_LIMIT")


class Reporting(Base):
    # Q107: code, reason, and JSON path for schema errors.
    def test_message_contains_code_path_reason(self):
        e = self.err(self.doc(net_doc(formGrants=[grant(method="GET")])), "E_POLICY_VALUE")
        text = str(e)
        self.assertIn("E_POLICY_VALUE", text)
        self.assertIn("$.documents[0].formGrants[0].method", text)
        self.assertIn("POST", text)

    def test_load_policy_from_file(self):
        path = os.path.join(self.tmp.name, "policy.json")
        with open(path, "w", encoding="utf-8", newline="") as f:
            json.dump(self.doc(bundle_doc()), f)
        self.assertIsNotNone(load_policy(path, self.bundle).select_bundle("counter.h598"))


class Cli(Base):
    # §6 "The browser validates the policy before opening a page." Q106,
    # Q107: exit non-zero before opening any page.
    def run_cli(self, *args):
        return subprocess.run([sys.executable, "-m", "html598", *args], cwd=ROOT,
                              capture_output=True, text=True, encoding="utf-8")

    def write(self, name, obj):
        path = os.path.join(self.tmp.name, name)
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(obj if isinstance(obj, str) else json.dumps(obj))
        return path

    # §6 "The browser validates the policy before opening a page." Q106
    # (default bundle root), Q107 (code, location, reason; non-zero exit).
    def test_invalid_policy_stops_before_page(self):
        page = os.path.join(self.bundle, "page.h598")
        with open(page, "w", encoding="utf-8", newline="") as f:
            f.write('<h598 version="5.98"><p>x</p></h598>')
        bad = self.write("bad.json", self.doc(net_doc(formGrants=[grant(method="GET")])))
        out = self.run_cli("--dump", "--policy", bad, page)
        self.assertNotEqual(out.returncode, 0)
        self.assertEqual(out.stdout, "")
        self.assertIn("E_POLICY_VALUE", out.stderr)
        self.assertIn("$.documents[0].formGrants[0].method", out.stderr)
        syntax = self.write("syntax.json", '{\n "version": 1,\n}')
        out = self.run_cli("--dump", "--policy", syntax, page)
        self.assertNotEqual(out.returncode, 0)
        self.assertEqual(out.stdout, "")
        self.assertRegex(out.stderr, r"E_POLICY_JSON.*3:1")

    # §6 "The browser validates the policy before opening a page." Q106
    # (default bundle root), Q107 (code, location, reason; non-zero exit).
    def test_valid_policy_and_default_bundle_root(self):
        page = os.path.join(self.bundle, "counter.h598")
        with open(page, "w", encoding="utf-8", newline="") as f:
            f.write('<h598 version="5.98"><p>x</p></h598>')
        good = self.write("good.json", self.doc(bundle_doc()))
        out = self.run_cli("--dump", "--policy", good, page)        # root = page folder
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(json.loads(out.stdout)[0]["text"], "x")
        out = self.run_cli("--dump", "--policy", good, "--bundle-root", self.bundle, page)
        self.assertEqual(out.returncode, 0, out.stderr)
        escaping = self.write("esc.json", self.doc(bundle_doc(bundleDocument="../x.h598")))
        out = self.run_cli("--dump", "--policy", escaping, page)
        self.assertNotEqual(out.returncode, 0)
        self.assertIn("E_POLICY_PATH", out.stderr)


if __name__ == "__main__":
    unittest.main()
