"""Stage 4: network URL canonicalization. Spec §8 "Network URL matching";
decisions Q92-Q98 and Q35a-Q35f (docs/DECISIONS.md).

Spec §8: "The browser resolves relative references first and uses one
canonical HTTPS URL for authorization and transport. It lowercases the scheme
and DNS host, omits port 443, uses / for an empty path, and removes fragments
from the request and policy key. It handles same-document fragments locally.
It accepts ASCII DNS names, including valid already-encoded IDNA names, and
rejects raw Unicode hosts, IP literals, trailing dots in hosts, user
information, invalid ports, backslashes, spaces, control characters, and
malformed percent escapes. In the path, it uppercases percent escapes,
decodes only unreserved characters, rejects encoded path separators, and
removes dot segments. It preserves the exact query and parameter order for
policy matching."
"""
import unittest

from html598.url import URLError, canonicalize, origin

BASE = "https://a.example/dir/page.h598?q=1"


class Accepts(unittest.TestCase):
    def same(self, ref, expected, base=None):
        self.assertEqual(canonicalize(ref, base), expected)

    # §8 "lowercases the scheme and DNS host"
    def test_lowercase_scheme_and_host(self):
        self.same("HTTPS://Example.COM/Path", "https://example.com/Path")

    # §8 "omits port 443"; other ports kept (Q35c)
    def test_default_port_omitted(self):
        self.same("https://example.com:443/a", "https://example.com/a")
        self.same("https://example.com:8443/a", "https://example.com:8443/a")
        self.same("https://example.com:65535/", "https://example.com:65535/")
        self.same("https://example.com:1/", "https://example.com:1/")

    # §8 "uses / for an empty path"
    def test_empty_path(self):
        self.same("https://example.com", "https://example.com/")
        self.same("https://example.com?x", "https://example.com/?x")

    # §8 "removes fragments from the request and policy key"
    def test_fragment_removed(self):
        self.same("https://example.com/a#frag", "https://example.com/a")
        self.same("https://example.com/a?b=1#frag", "https://example.com/a?b=1")

    # Q93/Q35f: empty "?" is distinct from no query.
    def test_empty_query_preserved(self):
        self.same("https://example.com/a?", "https://example.com/a?")
        self.same("https://example.com/a", "https://example.com/a")
        self.same("https://example.com/a?#f", "https://example.com/a?")

    # §8 "preserves the exact query and parameter order"; Q35f escape case
    # unchanged.
    def test_query_exact(self):
        q = "?b=%2f&a=1&a=2&c=%7e&d=%41"
        self.same("https://example.com/p" + q, "https://example.com/p" + q)

    # §8 "uppercases percent escapes, decodes only unreserved characters"
    def test_path_escapes(self):
        self.same("https://example.com/%c3%a9", "https://example.com/%C3%A9")
        self.same("https://example.com/%41%7e%2d%2E%5f%30", "https://example.com/A~-._0")
        self.same("https://example.com/a%20b", "https://example.com/a%20b")
        self.same("https://example.com/%3f", "https://example.com/%3F")

    # §8 "removes dot segments"; Q35e: decode unreserved first, then remove;
    # ".." above the root stays at "/".
    def test_dot_segments(self):
        self.same("https://example.com/a/./b/../c", "https://example.com/a/c")
        self.same("https://example.com/a/%2E%2E/b", "https://example.com/b")
        self.same("https://example.com/a/%2e/b", "https://example.com/a/b")
        self.same("https://example.com/../../x", "https://example.com/x")
        self.same("https://example.com/a/..", "https://example.com/")

    # §8 "accepts ASCII DNS names, including valid already-encoded IDNA
    # names"; Q35a: IDNA2008 via the idna package.
    def test_idna_labels(self):
        self.same("https://xn--bcher-kva.example/", "https://xn--bcher-kva.example/")
        self.same("https://XN--BCHER-KVA.Example/", "https://xn--bcher-kva.example/")
        self.same("https://a-b.c0.example/", "https://a-b.c0.example/")

    # Q94 length limits: label 63, host 253.
    def test_length_limits(self):
        label63 = "a" * 63
        self.same(f"https://{label63}.example/", f"https://{label63}.example/")
        host253 = ".".join(["a" * 63] * 3 + ["b" * 61])
        self.assertEqual(len(host253), 253)
        self.same(f"https://{host253}/", f"https://{host253}/")

    # §14 scenario 9: "Equivalent HTTPS host case and default port match."
    def test_equivalent_forms_match(self):
        self.assertEqual(canonicalize("https://Comments.Example:443/comments"),
                         canonicalize("https://comments.example/comments"))

    # §14 scenario 9: "A different method, path, or query does not." (method
    # is checked by the broker in Stage 5)
    def test_different_path_or_query_differs(self):
        a = canonicalize("https://comments.example/comments")
        for other in ("https://comments.example/comments/", "https://comments.example/Comments",
                      "https://comments.example/comments?", "https://comments.example/comments?x=1",
                      "https://comments.example/comments?b=1&a=1"):
            with self.subTest(other=other):
                self.assertNotEqual(canonicalize(other), a)
        self.assertNotEqual(canonicalize("https://c.example/p?a=1&b=1"),
                            canonicalize("https://c.example/p?b=1&a=1"))

    def test_origin(self):
        self.assertEqual(origin("https://a.example:8443/x"), ("https", "a.example", 8443))
        self.assertEqual(origin("https://a.example/x"), ("https", "a.example", 443))


class Resolution(unittest.TestCase):
    # §8 "The browser resolves relative references first"; Q93 RFC 3986 §5.2
    # against the document's canonical URL.
    def test_relative_references(self):
        cases = {
            "other.h598": "https://a.example/dir/other.h598",
            "sub/x.h598": "https://a.example/dir/sub/x.h598",
            "../up.h598": "https://a.example/up.h598",
            "../../../up.h598": "https://a.example/up.h598",
            "/root.h598": "https://a.example/root.h598",
            "?x=1": "https://a.example/dir/page.h598?x=1",
            "?": "https://a.example/dir/page.h598?",
            "": "https://a.example/dir/page.h598?q=1",
            "#frag": "https://a.example/dir/page.h598?q=1",
            "//b.example/x": "https://b.example/x",
            "HTTPS://C.example": "https://c.example/",
            "./a%2e%2e/b": "https://a.example/dir/a../b",
        }
        for ref, expected in cases.items():
            with self.subTest(ref=ref):
                self.assertEqual(canonicalize(ref, BASE), expected)

    def test_relative_without_base_rejected(self):
        with self.assertRaises(URLError):
            canonicalize("other.h598")

    # Q93: the reference is validated before resolution or fragment removal.
    def test_reference_validated_before_resolution(self):
        for ref in ("a b.h598", "%zz", "a\\b", "page.h598#a b", "#%zz", "#\u00e9",
                    "x\ty.h598", "x\ny.h598", "\u00e9.h598", "a<b"):
            with self.subTest(ref=ref), self.assertRaises(URLError):
                canonicalize(ref, BASE)

    # Q93: the resolved HTTPS URL is validated too.
    def test_resolved_url_validated(self):
        for ref in ("//1.2.3.4/x", "//user@b.example/", "//b.example:0/", "//localhost/",
                    "//b.example./", "http://b.example/"):
            with self.subTest(ref=ref), self.assertRaises(URLError):
                canonicalize(ref, BASE)


class Rejects(unittest.TestCase):
    def bad(self, *urls):
        for url in urls:
            with self.subTest(url=url), self.assertRaises(URLError):
                canonicalize(url)

    def test_only_https(self):  # §8 "one canonical HTTPS URL"
        self.bad("http://example.com/", "HTTP://example.com/", "ftp://example.com/",
                 "javascript:alert(1)", "data:text/html,x", "https:example.com",
                 "https:/example.com", "https:///x", "https://")

    def test_raw_unicode_host(self):  # §8 "rejects raw Unicode hosts"
        self.bad("https://b\u00fccher.example/", "https://\u0430pple.example/")

    def test_invalid_idna(self):  # Q35a: IDNA2008, not a Punycode round trip
        self.bad("https://xn--ls8h.example/", "https://xn--abc.example/",
                 "https://xn--bcher-kva-.example/", "https://xn--.example/")

    def test_ip_literals(self):  # §8 "IP literals"; Q35b
        self.bad("https://1.2.3.4/", "https://[::1]/", "https://[2001:db8::1]:443/",
                 "https://0x7f.1/", "https://2130706433/", "https://example.123/",
                 "https://example.0x1f/", "https://127.1/")
        for url in ("https://1.2.3.4/", "https://0x7f.1/", "https://2130706433/"):
            with self.subTest(url=url), self.assertRaisesRegex(URLError, "IP literal"):
                canonicalize(url)

    def test_trailing_dot(self):  # §8 "trailing dots in hosts"
        self.bad("https://example.com./", "https://example.com../")
        with self.assertRaisesRegex(URLError, "trailing dot"):
            canonicalize("https://example.com./")

    def test_host_rules(self):  # Q94
        self.bad("https://localhost/", "https://-a.example/", "https://a-.example/",
                 "https://a_b.example/", "https://a..example/", "https://.example/",
                 "https://" + "a" * 64 + ".example/",
                 "https://" + ".".join(["a" * 63] * 3 + ["b" * 62]) + "/",
                 "https://ex%61mple.com/", "https://exa*mple.com/")

    def test_user_information(self):  # §8 "user information"; Q95
        self.bad("https://user@example.com/", "https://user:pw@example.com/",
                 "https://@example.com/", "https://example.com@evil.example/")
        with self.assertRaisesRegex(URLError, "user information"):
            canonicalize("https://user@example.com/")

    def test_invalid_ports(self):  # §8 "invalid ports"; Q35c
        self.bad("https://example.com:/", "https://example.com:0/", "https://example.com:65536/",
                 "https://example.com:0443/", "https://example.com:44a/",
                 "https://example.com:-1/", "https://example.com:443:443/",
                 "https://example.com: 443/")
        for url in ("https://example.com:0/", "https://example.com:0443/", "https://example.com:/"):
            with self.subTest(url=url), self.assertRaisesRegex(URLError, "invalid port"):
                canonicalize(url)

    def test_backslashes(self):  # §8 "backslashes"
        self.bad("https://example.com\\a", "https:\\\\example.com/", "https://example.com/a\\b",
                 "https://example.com/?a\\b")

    def test_spaces_and_controls(self):  # §8 "spaces, control characters"
        self.bad(" https://example.com/", "https://example.com/ ", "https://exa mple.com/",
                 "https://example.com/a b", "https://example.com/?a b",
                 "https://exa\tmple.com/", "https://example.com/\n", "https://example.com/\r",
                 "https://example.com/\x00", "https://example.com/\x7f",
                 "https://example.com/#a b")

    def test_malformed_percent_escapes(self):  # §8 "malformed percent escapes"
        self.bad("https://example.com/%", "https://example.com/%G0", "https://example.com/%2",
                 "https://example.com/?a=%", "https://example.com/?a=%zz",
                 "https://example.com/#%g1")

    def test_encoded_path_separators(self):  # §8 "rejects encoded path separators"
        self.bad("https://example.com/a%2Fb", "https://example.com/a%2fb",
                 "https://example.com/a%5Cb", "https://example.com/a%5cb")

    # Q35d limits the separator rule to the path; Q35f keeps the query exact.
    def test_query_separators_allowed(self):
        self.assertEqual(canonicalize("https://example.com/?a=%2F"),
                         "https://example.com/?a=%2F")

    def test_non_ascii_anywhere(self):  # Q96
        self.bad("https://example.com/\u00e9", "https://example.com/?q=\u00e9",
                 "https://example.com/#\u00e9")

    def test_characters_outside_rfc3986(self):  # Q96
        for ch in '<>"{}|^`':
            self.bad(f"https://example.com/a{ch}b", f"https://example.com/?a{ch}b")


if __name__ == "__main__":
    unittest.main()
