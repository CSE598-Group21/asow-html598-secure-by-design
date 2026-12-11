"""Stage 2: strict native parser. Spec §7 and §10; decisions Q8-Q21 in
docs/DECISIONS.md. Every test names the sentence or decision it checks.
"""
import os
import unittest

from html598.parser import ParseError, parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGES = os.path.join(ROOT, "tests", "pages")


def doc(body, root_attrs=' version="5.98"'):
    return f"<h598{root_attrs}>{body}</h598>".encode("utf-8")


def read(name):
    with open(os.path.join(PAGES, name), "rb") as f:
        return f.read()


class Base(unittest.TestCase):
    def ok(self, body):
        return parse(doc(body) if isinstance(body, str) else body)

    def code(self, body, code):
        src = doc(body) if isinstance(body, str) else body
        with self.assertRaises(ParseError, msg=src) as ctx:
            parse(src)
        self.assertEqual(ctx.exception.code, code, ctx.exception)
        return ctx.exception


class Encoding(Base):
    # §7 "A document is UTF-8"; Q11: BOM and invalid UTF-8 rejected.
    def test_utf8_text_accepted(self):
        root = self.ok("<p>caf\u00e9 \u2713</p>")
        self.assertEqual(root.element_children()[0].text_content(), "caf\u00e9 \u2713")

    def test_bom_rejected(self):
        self.code(b"\xef\xbb\xbf" + doc(""), "E_SYNTAX")

    def test_invalid_utf8_rejected(self):
        self.code(doc("<p>x</p>").replace(b"x", b"\xff"), "E_SYNTAX")

    # Q11: CRLF becomes LF.
    def test_crlf_becomes_lf(self):
        root = self.ok(b'<h598 version="5.98">\r\n<pre>a\r\nb</pre></h598>')
        self.assertEqual(root.element_children()[0].text_content(), "a\nb")
        err = self.code(b'<h598 version="5.98">\r\n\r\n<bad></bad></h598>', "E_UNKNOWN_TAG")
        self.assertEqual((err.line, err.column), (3, 1))

    # Q11/Q62: a lone CR is also normalized to LF.
    def test_lone_cr_becomes_lf(self):
        root = self.ok(b'<h598 version="5.98">\r<pre>a\rb\r\n\rc</pre></h598>')
        self.assertEqual(root.element_children()[0].text_content(), "a\nb\n\nc")
        err = self.code(b'<h598 version="5.98">\r\r<bad></bad></h598>', "E_UNKNOWN_TAG")
        self.assertEqual((err.line, err.column), (3, 1))


class Root(Base):
    # §7 table: h598 "version, title"; "One root. version must be 5.98."
    def test_root_with_title(self):
        root = self.ok(doc("", ' version="5.98" title="T &amp; U"'))
        self.assertEqual(root.attributes, {"version": "5.98", "title": "T & U"})

    def test_version_required(self):  # Q8
        self.code(doc("", ""), "E_VERSION")

    def test_unsupported_version(self):  # §7 "rejects ... unsupported versions"
        for v in ("5.9", "5.980", "6", "", " 5.98"):
            with self.subTest(v=v):
                self.code(doc("", f' version="{v}"'), "E_VERSION")

    # §7 "The shared attributes apply to each non-root element."
    def test_shared_attributes_not_allowed_on_root(self):
        for a in ("id", "class", "style"):
            with self.subTest(a=a):
                self.code(doc("", f' version="5.98" {a}="x"'), "E_UNKNOWN_ATTR")

    def test_root_must_not_self_close(self):  # §7 grammar root-open ... root-close
        self.code(b'<h598 version="5.98"/>', "E_NESTING")

    def test_nested_root_rejected(self):  # §7 "One root."
        self.code('<div><h598 version="5.98"></h598></div>', "E_NESTING")


class Grammar(Base):
    # §7 "Element and attribute names use lowercase ASCII." §10 "accepts only
    # exact tag names on the allowlist. It rejects invalid names without
    # repairing them."
    def test_uppercase_tag_rejected(self):
        self.code("<P>x</P>", "E_UNKNOWN_TAG")

    def test_uppercase_attribute_rejected(self):
        self.code('<p ID="a">x</p>', "E_UNKNOWN_ATTR")

    # §7 "Attribute values use double quotes."
    def test_attribute_quoting(self):
        self.ok('<p id="a">x</p>')
        for bad in ("<p id='a'>x</p>", "<p id=a>x</p>", "<p id>x</p>"):
            with self.subTest(bad=bad):
                self.code(bad, "E_SYNTAX")

    # Q9: whitespace between attributes and before "/>", none around "=".
    def test_tag_whitespace(self):
        self.ok('<p  id="a"\n class="b">x</p><br/><br />')
        for bad in ('<p id ="a">x</p>', '<p id= "a">x</p>', '<p id="a" >x</p>',
                    '<p id="a"class="b">x</p>', "</p >", "< p>x</p>"):
            with self.subTest(bad=bad):
                self.code(bad, "E_SYNTAX")

    # Q10: comments and DOCTYPE rejected.
    def test_comments_doctype_rejected(self):
        self.code("<!-- note --><p>x</p>", "E_SYNTAX")
        self.code(b'<!DOCTYPE html><h598 version="5.98"></h598>', "E_SYNTAX")
        self.code("<![CDATA[x]]>", "E_SYNTAX")
        self.code("<?xml version=\"1.0\"?>", "E_SYNTAX")

    # §7 "Paired tags must match".
    def test_end_tag_must_match(self):
        self.code("<p><b>x</p></b>", "E_SYNTAX")
        self.code("</p>", "E_SYNTAX")


class CharacterReferences(Base):
    # §7 "decodes character references once as text or attribute data.
    # Literal < and & use &lt; and &amp;, and attribute delimiters use &quot;
    # inside values." Q12: exactly these three; bare & is an error; literal >
    # is allowed in text.
    def test_three_references_in_text(self):
        root = self.ok("<p>&lt;b>-free &amp; &quot;q&quot;</p>")
        self.assertEqual(root.element_children()[0].text_content(), '<b>-free & "q"')

    def test_three_references_in_attributes(self):
        root = self.ok('<p title="&lt;&amp;&quot;>">x</p>')
        self.assertEqual(root.element_children()[0].attributes["title"], '<&">')

    def test_decoded_once(self):
        root = self.ok("<p>&amp;lt;&amp;amp;</p>")
        self.assertEqual(root.element_children()[0].text_content(), "&lt;&amp;")

    def test_other_references_rejected(self):
        for ref in ("&gt;", "&#60;", "&#x3c;", "&nbsp;", "&apos;", "&LT;", "&lt"):
            with self.subTest(ref=ref):
                self.code(f"<p>{ref}</p>", "E_SYNTAX")
                self.code(f'<p title="{ref}">x</p>', "E_SYNTAX")

    def test_bare_ampersand_rejected(self):
        err = self.code("<p>fish & chips</p>", "E_SYNTAX")
        self.assertEqual(err.column, len('<h598 version="5.98"><p>fish ') + 1)
        self.code('<p title="a & b">x</p>', "E_SYNTAX")

    def test_raw_less_than_in_attribute_rejected(self):
        self.code('<p title="a<b">x</p>', "E_SYNTAX")

    def test_decoded_text_is_not_markup(self):
        # §10 "Decoded text stays text and is never parsed again as markup."
        root = parse(read("literal_marker.h598"))
        p = root.element_children()[0]
        self.assertEqual(p.element_children(), [])
        self.assertEqual(p.text_content(),
                         "<script>window.h598_marker_executed = true;</script>")


ALL_ELEMENTS = {
    # element -> a valid snippet using it (§7 allowlist table)
    "div": "<div>x</div>", "span": "<span>x</span>",
    "section": "<section>x</section>", "nav": "<nav>x</nav>",
    "header": "<header>x</header>", "footer": "<footer>x</footer>",
    "main": "<main>x</main>", "article": "<article>x</article>",
    "aside": "<aside>x</aside>",
    "h1": "<h1>x</h1>", "h2": "<h2>x</h2>", "h3": "<h3>x</h3>",
    "h4": "<h4>x</h4>", "h5": "<h5>x</h5>", "h6": "<h6>x</h6>",
    "p": "<p>x</p>", "blockquote": "<blockquote>x</blockquote>",
    "pre": "<pre> x </pre>", "code": "<code>x</code>",
    "strong": "<strong>x</strong>", "b": "<b>x</b>", "em": "<em>x</em>",
    "i": "<i>x</i>", "br": "<br />", "hr": "<hr />",
    "ul": "<ul><li>x</li></ul>", "ol": "<ol><li>x</li></ol>",
    "li": "<ul><li>x</li></ul>",
    "table": "<table><tr><td>x</td></tr></table>",
    "tr": "<table><tr><th>x</th></tr></table>",
    "th": "<table><tr><th>x</th></tr></table>",
    "td": "<table><tr><td>x</td></tr></table>",
    "a": '<a href="https://example.com/">x</a>',
    "img": '<img src="pic.png" alt="x" width="10" height="20" />',
    "form": '<form cap="save-comment">x</form>',
    "label": '<label for="f">x</label><input id="f" />',
    "input": '<input name="n" type="password" value="v" placeholder="p" />',
    "textarea": '<textarea name="n" placeholder="p">text</textarea>',
    "button": '<button type="submit">x</button>',
}
NON_ROOT = sorted(ALL_ELEMENTS)


class Elements(Base):
    # §7 "The table is the complete native element and attribute allowlist"
    def test_every_allowed_element_parses(self):
        for tag, snippet in ALL_ELEMENTS.items():
            with self.subTest(tag=tag):
                self.ok(snippet)

    # §7 "All other elements and attributes are invalid in native .h598
    # input." §8 "excludes frames and other embedded documents"; §14
    # "Disallowed markup, including frame elements, yields a parser error."
    def test_unknown_elements_rejected(self):
        for tag in ("script", "iframe", "frame", "frameset", "object",
                    "embed", "style", "link", "meta", "base", "title",
                    "svg", "math", "template", "select", "html", "body"):
            with self.subTest(tag=tag):
                self.code(f"<{tag}>x</{tag}>", "E_UNKNOWN_TAG")

    def test_unknown_element_fixture(self):
        # Security at a glance: tests/pages/unknown_element.h598
        err = self.code(read("unknown_element.h598"), "E_UNKNOWN_TAG")
        self.assertEqual((err.line, err.column), (3, 3))
        self.assertIn("script", err.reason)

    # §7 "img, input, br, and hr use the self-closing form"; "a void
    # element has no children".
    def test_void_elements_must_self_close(self):
        for tag in ("br", "hr"):
            with self.subTest(tag=tag):
                self.code(f"<{tag}>", "E_NESTING")
                self.code(f"<{tag}></{tag}>", "E_NESTING")
        self.code('<img src="a.png"></img>', "E_NESTING")
        self.code("<input>x</input>", "E_NESTING")

    def test_non_void_elements_must_not_self_close(self):
        for tag in ("p", "div", "span", "textarea", "button", "form", "a"):
            with self.subTest(tag=tag):
                self.code(f"<{tag} />", "E_NESTING")


class Attributes(Base):
    # §7 "All non-root elements: id, class, title, style"
    def test_shared_attributes_on_every_non_root_element(self):
        for tag, snippet in ALL_ELEMENTS.items():
            with self.subTest(tag=tag):
                shared = f' id="s-{tag}" class="any thing" title="t" style="color: #000000"'
                self.ok(snippet.replace(f"<{tag}", f"<{tag}{shared}", 1))

    def test_element_specific_attributes_only_where_listed(self):
        for bad in ('<p href="#x">x</p>', '<div cap="c">x</div>',
                    '<span for="x">x</span>', '<a src="x.png">x</a>',
                    '<button name="b">x</button>', '<textarea value="v"></textarea>',
                    '<input alt="a" />', '<img src="a.png" href="b" />',
                    '<p version="5.98">x</p>'):
            with self.subTest(bad=bad):
                self.code(bad, "E_UNKNOWN_ATTR")

    # §7 "Native documents have no ... inline event handlers"
    def test_event_handler_attributes_rejected(self):
        for bad in ('<button onclick="x()">x</button>', '<p onmouseover="x">x</p>',
                    '<img src="a.png" onerror="x" />'):
            with self.subTest(bad=bad):
                self.code(bad, "E_UNKNOWN_ATTR")

    # §7 "The parser rejects ... duplicate attributes"
    def test_duplicate_attribute_rejected(self):
        self.code('<p title="a" title="b">x</p>', "E_DUPLICATE_ATTR")

    # §7 "IDs are unique." Q16 syntax.
    def test_id_syntax(self):
        for good in ("a", "Z9", "a-b_c", "a" * 64):
            with self.subTest(good=good):
                self.ok(f'<p id="{good}">x</p>')
        for bad in ("", "1a", "-a", "a b", "a.b", "a:b", "\u00e9", "a" * 65):
            with self.subTest(bad=bad):
                self.code(f'<p id="{bad}">x</p>', "E_ATTR_VALUE")

    def test_duplicate_id_rejected(self):
        err = self.code('<p id="a">x</p>\n<span id="a">y</span>', "E_DUPLICATE_ID")
        self.assertEqual(err.line, 2)

    # §7 "cap names a grant and must be unique among forms." Q16 syntax.
    def test_cap_syntax_and_uniqueness(self):
        self.ok('<form cap="save-comment">x</form><form>y</form>')
        self.code('<form cap="save comment">x</form>', "E_ATTR_VALUE")
        self.code('<form cap="c">x</form><form cap="c">y</form>', "E_DUPLICATE_CAP")

    # §7 input "Types are text (default) and password." §8 "The parser
    # rejects hidden inputs."
    def test_input_types(self):
        for good in ("<input />", '<input type="text" />', '<input type="password" />'):
            with self.subTest(good=good):
                self.ok(good)
        for bad in ("hidden", "checkbox", "submit", "file", "TEXT", ""):
            with self.subTest(bad=bad):
                self.code(f'<input type="{bad}" />', "E_ATTR_VALUE")

    def test_hidden_input_fixture(self):
        # Security at a glance: tests/pages/hidden_input.h598
        err = self.code(read("hidden_input.h598"), "E_ATTR_VALUE")
        self.assertEqual(err.line, 5)
        self.assertIn("hidden", err.reason)

    # §7 button "Types are button (default) and submit."
    def test_button_types(self):
        for good in ("<button>x</button>", '<button type="button">x</button>',
                     '<button type="submit">x</button>'):
            with self.subTest(good=good):
                self.ok(good)
        for bad in ("reset", "Submit", ""):
            with self.subTest(bad=bad):
                self.code(f'<button type="{bad}">x</button>', "E_ATTR_VALUE")

    # §7 "Dimensions are bounded positive integer pixels." Q19: unitless
    # integers 1-4096.
    def test_image_dimensions(self):
        for good in ("1", "640", "4096"):
            with self.subTest(good=good):
                self.ok(f'<img src="a.png" width="{good}" height="{good}" />')
        for bad in ("0", "4097", "640px", "06", "-1", "1.5", "", " 5", "1e3"):
            with self.subTest(bad=bad):
                self.code(f'<img src="a.png" width="{bad}" />', "E_ATTR_VALUE")
                self.code(f'<img src="a.png" height="{bad}" />', "E_ATTR_VALUE")

    # Q63: when present, name follows the id/cap syntax and 64-character
    # limit. The attribute remains optional.
    def test_name_syntax(self):
        self.ok('<input /><textarea></textarea>')
        for good in ("comment", "a-b_c", "Z" * 64):
            with self.subTest(good=good):
                self.ok(f'<input name="{good}" /><textarea name="{good}x"></textarea>'
                        .replace(f'name="{good}x"', 'name="other"'))
        for bad in ("", "1a", "a b", "a.b", "a[]", "Z" * 65):
            with self.subTest(bad=bad):
                self.code(f'<input name="{bad}" />', "E_ATTR_VALUE")
                self.code(f'<textarea name="{bad}"></textarea>', "E_ATTR_VALUE")

    # §7 "class is reserved for future styling. The prototype ignores it."
    def test_class_accepts_any_text(self):
        root = self.ok('<p class="x  y &amp; z">x</p>')
        self.assertEqual(root.element_children()[0].attributes["class"], "x  y & z")


class Styles(Base):
    def style(self, value):
        return f'<p style="{value}">x</p>'

    # §7 "style accepts color, background-color, font-size, font-weight,
    # font-style, text-align, margin, and padding." Q19, Q20.
    def test_each_property_accepted(self):
        root = self.ok(self.style(
            "color: #a0B1c2; background-color: #FFFFFF; font-size: 12px; "
            "font-weight: bold; font-style: italic; text-align: center; "
            "margin: 0px; padding: 256px;"))
        self.assertEqual(root.element_children()[0].style, {
            "color": "#a0B1c2", "background-color": "#FFFFFF",
            "font-size": "12px", "font-weight": "bold", "font-style": "italic",
            "text-align": "center", "margin": "0px", "padding": "256px"})

    # Review finding 1 (R9-18): px values are bounded by digit count before
    # int(), so an overlong value is E_STYLE, not an uncaught ValueError.
    def test_overlong_px_value_is_style_error(self):
        for prop in ("font-size", "margin", "padding"):
            for digits in ("9" * 5000, "9" * 4300, "10000", "00012"):
                with self.subTest(prop=prop, digits=len(digits)):
                    self.code(self.style(f"{prop}: {digits}px"), "E_STYLE")
        self.ok(self.style("font-size: 128px; margin: 256px; padding: 0px"))

    # Q60: color:#000000 (no space) is allowed; empty and whitespace-only
    # style values are rejected.
    def test_spacing_and_empty_style(self):
        self.ok(self.style("color:#000000"))
        self.ok(self.style("color:#000000;font-size:12px"))
        for v in ("", " ", "   ", "\t"):
            with self.subTest(v=v):
                self.code(self.style(v), "E_STYLE")

    # Q20: optional trailing ";".
    def test_trailing_semicolon_optional(self):
        self.ok(self.style("color: #000000"))
        self.ok(self.style("color: #000000;"))

    # §7 "normal or bold for weight, normal or italic for style, and left,
    # center, or right for alignment."
    def test_keyword_values(self):
        for v in ("font-weight: normal", "font-weight: bold", "font-style: normal",
                  "font-style: italic", "text-align: left", "text-align: center",
                  "text-align: right"):
            with self.subTest(v=v):
                self.ok(self.style(v))
        for v in ("font-weight: 700", "font-weight: bolder", "font-style: oblique",
                  "text-align: justify", "text-align: LEFT"):
            with self.subTest(v=v):
                self.code(self.style(v), "E_STYLE")

    # §7 "Colors use #RRGGBB."
    def test_colors(self):
        for v in ("#abc", "red", "rgb(1, 2, 3)", "#GGGGGG", "#1234567", "transparent"):
            with self.subTest(v=v):
                self.code(self.style(f"color: {v}"), "E_STYLE")
                self.code(self.style(f"background-color: {v}"), "E_STYLE")

    # §7 "Font size, margin, and padding each accept a single bounded
    # nonnegative px value." Q19 ranges: font-size 1-128px, margin and
    # padding 0-256px, integers with px.
    def test_lengths(self):
        cases = {"font-size": (("1px", "128px"), ("0px", "129px")),
                 "margin": (("0px", "256px"), ("257px",)),
                 "padding": (("0px", "256px"), ("257px",))}
        for prop, (goods, out_of_range) in cases.items():
            for v in goods:
                with self.subTest(prop=prop, v=v):
                    self.ok(self.style(f"{prop}: {v}"))
            for v in out_of_range + ("-1px", "12", "12.5px", "1em", "10%",
                                     "1px 2px", "012px", "px"):
                with self.subTest(prop=prop, v=v):
                    self.code(self.style(f"{prop}: {v}"), "E_STYLE")

    # §7 "Native documents have no ... CSS resource loads."
    def test_unknown_properties_rejected(self):
        for v in ("display: none", "background-image: url(https://e.example/x.png)",
                  "background: #000000", "position: fixed", "COLOR: #000000"):
            with self.subTest(v=v):
                self.code(self.style(v), "E_STYLE")

    def test_duplicate_property_rejected(self):  # Q20
        self.code(self.style("color: #000000; color: #FFFFFF"), "E_STYLE")

    def test_malformed_declarations_rejected(self):  # Q20
        for v in ("color #000000", "color: #000000;;", ";color: #000000",
                  "color: #000000 !important"):
            with self.subTest(v=v):
                self.code(self.style(v), "E_STYLE")


class Links(Base):
    # §7 a: "Allow a fragment, a contained bundle path, or an HTTPS
    # destination." img: "Source is a contained bundle path or HTTPS."
    # §8 "checks links after entity decoding". Q18: syntax only here.
    def test_allowed_href_forms(self):
        for href in ("#top", "page.h598", "dir/page.h598", "other.h598#part",
                     "https://example.com/", "HTTPS://Example.com/a?b=1#c"):
            with self.subTest(href=href):
                self.ok(f'<p id="top">x</p><a href="{href}">x</a>')

    def test_rejected_href_forms(self):
        # §7 "Native documents have no ... executable URL schemes"
        for href in ("javascript:alert(1)", "JavaScript:alert(1)", "data:text/html,x",
                     "vbscript:x", "http://example.com/", "ftp://example.com/",
                     "file:///etc/passwd", "//example.com/x", "", "a\\b",
                     " https://example.com/", "https://example.com/a b",
                     "page.h598\t", "x:y", "https:example.com", "#", "#1bad"):
            with self.subTest(href=href):
                self.code(f'<a href="{href}">x</a>', "E_URL")

    # Q98/§8 "checks links after entity decoding and URL normalization": the
    # parser's HTTPS check uses the §8 canonicalizer.
    def test_https_links_use_canonicalizer(self):
        for url in ("https://1.2.3.4/", "https://user@example.com/", "https://example.com:0/",
                    "https://localhost/", "https://example.com./", "https://xn--ls8h.example/",
                    "https://example.com/a%2Fb", "https://example.com/%zz",
                    "https://example.com/a&lt;b"):
            with self.subTest(url=url):
                self.code(f'<a href="{url}">x</a>', "E_URL")
                self.code(f'<img src="{url}" />', "E_URL")
        self.ok('<a href="HTTPS://Example.COM:443/a/../b?q=%2f#frag">x</a>')

    def test_scheme_checked_after_entity_decoding(self):
        self.code('<a href="javascript&amp;:x">x</a>', "E_URL")
        self.code('<a href="&quot;javascript:x">x</a>', "E_URL")

    def test_image_sources(self):
        for src in ("pic.png", "img/pic.png", "https://example.com/p.png"):
            with self.subTest(src=src):
                self.ok(f'<img src="{src}" />')
        for src in ("#x", "data:image/png;base64,AAAA", "http://example.com/p.png",
                    "javascript:x", ""):
            with self.subTest(src=src):
                self.code(f'<p id="x">x</p><img src="{src}" />', "E_URL")


class References(Base):
    # Q17: for and same-document fragment targets are checked after the full
    # document is parsed; links to other documents are checked on load.
    def test_forward_references_resolved_after_parse(self):
        self.ok('<a href="#later">x</a><label for="f">L</label><p id="later">y</p>'
                '<input id="f" />')

    def test_missing_label_target(self):
        err = self.code('<p>\n<label for="nope">L</label></p>', "E_REFERENCE")
        self.assertEqual(err.line, 2)

    # Q58: a label's for may point to an input, textarea, or button.
    def test_label_for_target_must_be_a_control(self):
        for target in ('<input id="t" />', '<textarea id="t"></textarea>',
                       '<button id="t">b</button>'):
            with self.subTest(target=target):
                self.ok(f'<label for="t">L</label>{target}')
        for target in ('<p id="t">x</p>', '<span id="t">x</span>',
                       '<form id="t">x</form>', '<label id="t">x</label>',
                       '<img id="t" src="a.png" />'):
            with self.subTest(target=target):
                self.code(f'<label for="t">L</label>{target}', "E_REFERENCE")

    def test_missing_fragment_target(self):
        self.code('<a href="#nope">x</a>', "E_REFERENCE")

    def test_other_document_fragment_not_checked_now(self):
        self.ok('<a href="other.h598#nope">x</a>')


class Nesting(Base):
    # §7 "Paragraphs, headings, and inline elements accept only text and
    # inline descendants, so nested paragraphs and blocks inside a span or
    # link are invalid."
    def test_blocks_inside_inline_only_elements(self):
        for outer in ("p", "h1", "h6", "span", "strong", "b", "em", "i", "code",
                      "pre", "label"):
            for inner in ("<p>x</p>", "<div>x</div>", "<ul><li>x</li></ul>",
                          "<hr />", "<blockquote>x</blockquote>", "<form>x</form>"):
                with self.subTest(outer=outer, inner=inner):
                    self.code(f"<{outer}>{inner}</{outer}>", "E_NESTING")
        self.code('<a href="#t"><div id="t">x</div></a>', "E_NESTING")
        self.code("<button><p>x</p></button>", "E_NESTING")

    # §7 "Inline content includes simple formatting, images, line breaks,
    # and controls."
    def test_inline_content_inside_paragraph(self):
        self.ok('<p>t <span>s</span><strong>a</strong><b>b</b><em>c</em><i>d</i>'
                '<code>e</code><a href="https://e.example/">f</a><img src="g.png" />'
                '<br /><input /><textarea>h</textarea><button>i</button>'
                '<label>j</label></p>')

    # Q13: blockquote takes text, inline, and block content; pre, label, and
    # a are inline-only.
    def test_blockquote_takes_flow_content(self):
        self.ok("<blockquote>t <span>s</span><p>p</p><div>d</div>"
                "<blockquote>q</blockquote></blockquote>")

    def test_pre_takes_inline_content(self):
        self.ok("<pre>a <b>b</b> <code>c</code></pre>")

    # §7 "The root, block containers, form, list item, and table cells allow
    # ordinary block and inline content"
    def test_flow_containers(self):
        for outer in ("div", "section", "nav", "header", "footer", "main",
                      "article", "aside", "form"):
            with self.subTest(outer=outer):
                self.ok(f"<{outer}>t <span>s</span><p>p</p><div>d</div></{outer}>")
        self.ok("<ul><li>t <span>s</span><p>p</p><ul><li>n</li></ul></li></ul>")
        self.ok("<table><tr><td>t<p>p</p><table><tr><td>n</td></tr></table></td>"
                "<th><div>d</div></th></tr></table>")
        self.ok("text <span>at</span> root <p>p</p>")

    # §7 "Lists contain li. Tables contain rows, and rows contain cells.
    # Formatting whitespace is allowed between children." "A list item must
    # be inside a list, a row inside a table, and a cell inside a row."
    def test_structural_rules(self):
        self.ok("<ul>\n  <li>a</li>\n  <li>b</li>\n</ul>")
        self.ok("<table>\n <tr>\n  <td>a</td>\n  <th>b</th>\n </tr>\n</table>")
        for bad in ("<li>x</li>", "<div><li>x</li></div>", "<ul>x<li>a</li></ul>",
                    "<ul><p>x</p></ul>", "<ol><span>x</span></ol>",
                    "<tr><td>x</td></tr>", "<td>x</td>", "<table><td>x</td></table>",
                    "<table>x</table>", "<table><tr>x</tr></table>",
                    "<table><tr><li>x</li></tr></table>",
                    "<table><tr><td>a</td></tr><p>x</p></table>"):
            with self.subTest(bad=bad):
                self.code(bad, "E_NESTING")

    # §7 "Links and buttons exclude interactive descendants." Q14:
    # interactive = a, button, input, textarea, label.
    def test_interactive_descendants(self):
        for outer in ('a href="https://e.example/"', "button"):
            tag = outer.split()[0]
            for inner in ('<a href="https://e.example/">x</a>', "<button>x</button>",
                          "<input />", "<textarea>x</textarea>", "<label>x</label>"):
                with self.subTest(outer=tag, inner=inner):
                    self.code(f"<{outer}>{inner}</{tag}>", "E_NESTING")
                    self.code(f"<{outer}><span><b>{inner}</b></span></{tag}>", "E_NESTING")
        self.ok('<a href="https://e.example/"><img src="a.png" /><b>x</b></a>')

    # Q14, Q59: a label cannot contain an input, textarea, or button at any
    # depth.
    def test_label_cannot_contain_controls(self):
        for inner in ("<input />", "<textarea>t</textarea>", "<button>b</button>"):
            with self.subTest(inner=inner):
                self.code(f"<label>Name {inner}</label>", "E_NESTING")
                self.code(f"<label><span><b>{inner}</b></span></label>", "E_NESTING")
        self.ok('<label>Name <b>bold</b> <img src="a.png" /></label>')

    # §7 "Forms cannot nest."
    def test_forms_cannot_nest(self):
        self.code("<form><form>x</form></form>", "E_NESTING")
        self.code("<form><div><form>x</form></div></form>", "E_NESTING")

    # §7 "A textarea accepts text only"
    def test_textarea_text_only(self):
        self.ok("<textarea>line1\nline2</textarea>")
        self.code("<textarea><b>x</b></textarea>", "E_NESTING")

    def test_formatting_whitespace_is_discarded(self):  # Q21
        root = self.ok("<ul>\n <li>a</li>\n</ul><div> <p>x</p> </div>")
        ul, div = root.element_children()
        self.assertEqual(len(ul.children), 1)          # whitespace discarded
        self.assertEqual(len(div.children), 3)         # whitespace retained


class Limits(Base):
    # §10 "Native document, 1 MiB." "Oversize documents produce a diagnostic."
    def sized(self, n):
        head, tail = b'<h598 version="5.98"><p>', b"</p></h598>"
        return head + b"a" * (n - len(head) - len(tail)) + tail

    # §10 "Native document, 1 MiB." (1,048,576 bytes passes)
    def test_document_size_at_limit(self):
        src = self.sized(1024 * 1024)
        self.assertEqual(len(src), 1048576)
        self.ok(src)

    # §10 "Oversize documents produce a diagnostic." (1,048,577 bytes)
    def test_document_size_over_limit(self):
        self.code(self.sized(1024 * 1024 + 1), "E_LIMIT")

    # §10 "10,000 nodes". Q21: every retained node counts, including
    # whitespace-only text; discarded formatting whitespace does not.
    def test_node_count_at_and_over_limit(self):
        root_open, root_close = '<h598 version="5.98">', "</h598>"
        at = (root_open + "<br />" * 9999 + root_close).encode()   # 1 + 9,999
        self.ok(at)
        self.code((root_open + "<br />" * 10000 + root_close).encode(), "E_LIMIT")

    def test_retained_whitespace_counts(self):
        # root + 4,999 x (br, " ") + br = 10,000 nodes; one more " " = 10,001
        body = "<br /> " * 4999 + "<br />"
        self.ok(body)
        self.code(body + " ", "E_LIMIT")

    def test_discarded_formatting_whitespace_does_not_count(self):
        # root + ul + 9,998 li = 10,000; the 9,999 whitespace runs are discarded
        self.ok("<ul>" + "\n<li></li>" * 9998 + "\n</ul>")
        self.code("<ul>" + "\n<li></li>" * 9999 + "\n</ul>", "E_LIMIT")

    # §10 "depth 64". Q21: root depth is 1.
    def test_depth_at_and_over_limit(self):
        self.ok("<div>" * 63 + "</div>" * 63)      # root + 63 = depth 64
        self.code("<div>" * 64 + "</div>" * 64, "E_LIMIT")

    # Q57: only elements count toward depth; text inside the element at
    # depth 64 is allowed. Retained text still counts toward the node limit.
    def test_text_does_not_add_depth(self):
        self.ok("<div>" * 63 + "deepest text" + "</div>" * 63)
        self.code("<div>" * 63 + "<br />" + "</div>" * 63, "E_LIMIT")

    # §10 "16 attributes per element." No allowlisted element has 16 distinct
    # attributes, so 16 attributes fails for another reason, never E_LIMIT.
    # Q64: the largest valid attribute sets pass; 16 distinct attributes
    # including unknown names yield E_UNKNOWN_ATTR; 17 yield E_LIMIT.
    def test_attribute_count_at_and_over_limit(self):
        shared = 'id="i" class="c" title="t" style="color: #000000"'
        self.ok(f'<input {shared} name="n" type="text" value="v" placeholder="p" />')
        self.ok(f'<img {shared.replace('id="i"', 'id="j"')} src="a.png" alt="a" '
                'width="1" height="1" />')
        valid8 = f'{shared} name="n" type="text" value="v" placeholder="p"'
        unknown = [f'u{i}="x"' for i in range(9)]
        self.code(f"<input {valid8} {' '.join(unknown[:8])} />", "E_UNKNOWN_ATTR")
        self.code(f"<input {valid8} {' '.join(unknown[:9])} />", "E_LIMIT")
        attrs16 = " ".join(f'a{i}="x"' for i in range(16))
        attrs17 = " ".join(f'a{i}="x"' for i in range(17))
        self.code(f"<p {attrs16}>x</p>", "E_UNKNOWN_ATTR")
        self.code(f"<p {attrs17}>x</p>", "E_LIMIT")


class Tree(Base):
    # §10 "return a validated tree"; later stages look elements up by ID.
    def test_ids_indexed(self):
        root = self.ok('<p id="a">x<span id="b">y</span></p>')
        self.assertEqual(root.ids["b"].tag, "span")
        self.assertEqual(sorted(root.ids), ["a", "b"])


if __name__ == "__main__":
    unittest.main()
