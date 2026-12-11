# HTML 5.98 Design Document

**Course:** CSE 598 ASOW, Fall 2026

**Author:** Vinay Kumar Veeramallu

**Version:** 9.0 · Design specification · November 28, 2026

## 1 Introduction

**Pages can ask. The browser decides.** This design defines HTML 5.98 as a document language that separates what a web page displays from what the browser permits it to do. A page can show content and request an action. A policy installed through the browser determines which JavaScript can run and where the page can send requests.

The selected base is the Python browser described in Chapter 10 of *Web Browser Engineering*. The browser uses a replacement HTML parser and renderer with the upstream window and canvas as its desktop base. A separate converter migrates common HTML 5.1 content. The script loader supports an existing JavaScript engine and a fixture-specific mock. [1–3]

### Security at a glance

The table maps each rule to its enforcement point and test fixtures. Section 14 defines the expected outcomes. Fixture paths are relative to the project root.

| **Security issue** | **Mechanism** | **Enforcement** | **Test case files** |
|---|---|---|---|
| Script injection through markup or DOM writes (XSS) | Exclude executable markup. Text updates create text nodes. Only approved scripts run. | Converter, parser, DOM bridge, script loader | `tests/pages/unknown_element.h598`, `tests/pages/literal_marker.h598`, `tests/pages/legacy_inert_markers.html` |
| Unauthorized requests carrying a session (CSRF scope) | Each grant binds one form and requires user activation. Session cookies require explicit same-origin permission. Image loads omit credentials. | Request broker and policy validation | `tests/pages/request_forms.h598`, `tests/pages/hidden_input.h598` |
| Tampering with an approved script | Compare the SHA-256 digest of the script bytes with the trusted policy before execution. | Script loader before JavaScript evaluation | `examples/counter.h598`, `examples/counter.js`, `examples/policy.json` |

## 2 Problem Statement

A browser must read untrusted page content while supporting useful actions such as displaying a page, responding to a button click, and submitting a form. Security depends on keeping these actions within their intended boundaries. A single document can contain text, executable instructions, and resource references, so each path that interprets content or sends a request needs a clear enforcement rule.

This project asks which rules can be built into a smaller language and its browser. The prototype must preserve common page content and useful scripting while making permissions explicit. The converter targets a documented subset of HTML 5.1 inputs.

## 3 Existing HTML Security Vulnerabilities

- **Script injection (XSS).** When untrusted data reaches an interface that parses HTML or evaluates code, data can gain executable meaning. The educational browser’s `innerHTML` implementation invokes its original HTML parser on a string. That is a separate entry point from initial page loading. [2, 4]
- **Cross-site request forgery (CSRF).** A page can cause an unwanted request in a browser that already has an authenticated session. Preventing a script from reading a response does not guarantee that the server received no request or made no state change. [3, 5]
- **Script tampering.** Access to a script file or its delivery location can let someone replace previously approved bytes. Integrity verification compares received bytes with a trusted expected digest before use. [6]

Chapter 10 of *Web Browser Engineering* implements cookies, a same-origin check for XHR, basic SameSite handling, and a simple CSP. HTML 5.98 adds a strict language with its own parser and renderer, a text-only scripting bridge, a locally installed list of script digests, and named form grants that the request broker checks. CSP, Trusted Types, and Subresource Integrity inform these design choices. [3, 4, 6, 7]

## 4 Threat Model

The threat model treats native markup, imported legacy HTML, text fields, URL references, bundle assets, and network response bytes as untrusted inputs. An attacker may alter those inputs, supply a page from another origin, or replace a script asset after review. An origin is the URL’s scheme, host, and effective port. The assets to protect are the identity of approved script bytes, session cookies, and control over outbound requests.

The threat model trusts the browser, its dependencies, the operating system, and the operator who installs a reviewed policy. Approved JavaScript is trusted application code. The browser enforces host-side rules on each DOM or request operation. A local bundle gets its own identity and no session cookies. Network URLs must use HTTPS.

## 5 Design Goals and Principles

1. Preserve readable converted pages and an interactive JavaScript example.
2. Separate document content, script approval, and network authorization. Policy-free pages can render content, load allowed images, and follow safe links on a user click. Scripts and form submissions require an installed policy.
3. Validate the entire document before scripts or subresource requests can start. Check data again when a host API mutates the document or requests a resource.
4. Show browser-owned permission decisions and pair each security rule with an allowed case and a denied case.

## 6 HTML 5.98 Design Overview

The browser handles two inputs. A `.h598` document supplies the content and presentation. A separately installed policy identifies the document and supplies its ordered script list and named request grants. A grant is a fixed permission for an operation such as submitting a form to one endpoint.

Document identity comes from the resolved local bundle and relative path, or from the exact normalized network URL without its fragment. The browser selects the matching policy entry and holds it fixed for that navigation. The operator supplies the reviewed policy independently of the page and converter output. Policy validation rejects unknown or duplicate keys, duplicate document entries or grant IDs, unsupported values, and cross-origin grants that request credentials. Grants support only `POST`. The supported credential modes are `omit` and `same-origin`.

The example below shows an installed JSON policy. The counter entry binds the example script in Section 12 to a local document. The `save-comment` grant permits `POST` to one endpoint on the comment page’s own HTTPS origin. The document, asset, and URL values are illustrative. The digest matches the Section 12 script saved as UTF-8 with LF line endings and one final LF.

```json
{
  "version": 1,
  "documents": [
    {"bundleDocument": "counter.h598", "scripts": [
      {"asset": "counter.js", "sha256":
       "1505df2ecd07edc42d437d1df0b49de8f3c5d63f2436e8da832bdbd236ba4244"}
    ]},
    {"documentUrl": "https://comments.example/comment.h598", "formGrants": [
      {"id": "save-comment", "form": "comment-form", "method": "POST",
       "fields": ["comment"],
       "url": "https://comments.example/comments", "credentials": "same-origin"}
    ]}
  ]
}
```

The operator installs the policy by passing `--policy` with the reviewed JSON path and sets the local root with `--bundle-root`. The browser validates the policy before opening a page.

## 7 HTML 5.98 Syntax and Specification

A document is UTF-8 with a single `<h598 version="5.98">` root and an optional `title`. Element and attribute names use lowercase ASCII. Attribute values use double quotes. Paired tags must match, and `img`, `input`, `br`, and `hr` use the self-closing form. The parser rejects unknown names, duplicate attributes or IDs, invalid nesting, and unsupported versions. It decodes character references once as text or attribute data. Literal `<` and `&` use `&lt;` and `&amp;`, and attribute delimiters use `&quot;` inside values.

The table is the complete native element and attribute allowlist for the first profile. The shared attributes apply to each non-root element. All other elements and attributes are invalid in native `.h598` input.

| **Allowed elements** | **Allowed attributes** | **Value or structure rules** |
|---|---|---|
| `h598` | `version`, `title` | One root. `version` must be `5.98`. |
| All non-root elements | `id`, `class`, `title`, `style` | IDs are unique. `class` is reserved for future styling. The prototype ignores it. Styles follow the rules below. |
| `div`, `span`, `section`, `nav`, `header`, `footer`, `main`, `article`, `aside` | Shared attributes | Block containers except for inline `span`. |
| `h1`, `h2`, `h3`, `h4`, `h5`, `h6`, `p`, `blockquote`, `pre`, `code`, `strong`, `b`, `em`, `i`, `br`, `hr` | Shared attributes | `pre` preserves whitespace. `br` and `hr` are self-closing. |
| `ul`, `ol`, `li`, `table`, `tr`, `th`, `td` | Shared attributes | Lists contain `li`. Tables contain rows, and rows contain cells. Formatting whitespace is allowed between children. |
| `a` | Shared attributes, `href` | Allow a fragment, a contained bundle path, or an HTTPS destination. |
| `img` | Shared attributes, `src`, `alt`, `width`, `height` | Self-closing. Source is a contained bundle path or HTTPS. `alt` is fallback text. Dimensions are bounded positive integer pixels. |
| `form`, `label` | Shared attributes, `cap` on `form`, `for` on `label` | Forms cannot nest. `cap` names a grant and must be unique among forms. `for` identifies a control. |
| `input` | Shared attributes, `name`, `type`, `value`, `placeholder` | Self-closing. Types are `text` (default) and `password`. Forms with `cap` ignore `value`. |
| `textarea` | Shared attributes, `name`, `placeholder` | Initial value is the element’s text. Forms with `cap` ignore this text. |
| `button` | Shared attributes, `type` | Types are `button` (default) and `submit`. |

### Nesting, styles, and document example

**Nesting.** The root, block containers, form, list item, and table cells allow ordinary block and inline content, subject to the structural rules in the table. A list item must be inside a list, a row inside a table, and a cell inside a row. Paragraphs, headings, and inline elements accept only text and inline descendants, so nested paragraphs and blocks inside a span or link are invalid. Inline content includes simple formatting, images, line breaks, and controls. Links and buttons exclude interactive descendants. A textarea accepts text only, and a void element has no children.

`style` accepts `color`, `background-color`, `font-size`, `font-weight`, `font-style`, `text-align`, `margin`, and `padding`. Colors use `#RRGGBB`. Font size, margin, and padding each accept a single bounded nonnegative `px` value. The remaining values are `normal` or `bold` for weight, `normal` or `italic` for style, and `left`, `center`, or `right` for alignment. Native documents have no script tags, inline event handlers, frames, refresh instructions, executable URL schemes, or CSS resource loads. A form may use `cap="save-comment"` to request the grant in Section 6.

The structural grammar below is supplemented by the allowed element and attribute rules.

```ebnf
Document  = optional-space, root-open, node*, root-close, optional-space
Node      = text | start-tag, node*, matching-end-tag | self-closing-tag
Attribute = name, "=", double-quoted-value
```

```html
<h598 version="5.98" title="Counter example">
  <h1>A small interactive page</h1>
  <p>Count: <span id="value">0</span></p>
  <button id="add" type="button">Add one</button>
  <p>&lt;script> is displayed as text here.</p>
</h598>
```

## 8 Security Features and Enforcement Mechanisms

These examples show how the browser enforces each protection.

**Markup and DOM injection.** Mallory submits a comment that looks like markup. A legacy page that feeds the comment to `innerHTML` asks its parser to interpret it. In HTML 5.98, `ui.setText` displays the comment as characters. The Python bridge validates the target and stores a text node. The native parser rejects executable markup and checks links after entity decoding and URL normalization. Approved scripts that dynamically evaluate untrusted strings remain outside this protection.

**Request broker.** The broker is the part of the browser that applies network rules. Before sending a request from a form, image, or link, it checks the rule for that action. If the rule permits the request, the browser sends it with the permitted credentials. If the rule denies it, no request is sent.

**Request and credential control.** The broker binds each grant to the active document, one form ID, and the grant ID named by `cap`. A form with a missing or mismatched binding stays inert, even after a click or Enter. The parser rejects duplicate IDs and duplicate `cap` use. A real click on a submit button or Enter in a text or password input of the bound form authorizes just one submission by POST to the destination in the installed grant; Enter in a textarea inserts a newline. A real click on a label whose `for` names a button performs that button's click action, so a label for a submit button submits with the same single-use activation and grant checks. The browser ignores `input` values and initial `textarea` text in forms with `cap`, so these editable fields start empty. A submission sends only values entered through browser-controlled user input. Script text updates cannot change form field values. The parser rejects hidden inputs. The broker denies the entire submission if an input or textarea is unnamed, duplicated, or unlisted, or if a listed field is missing. Session cookies require an exact origin match. Redirects are denied. Servers still need their own protections. [3, 5]

**Image and navigation requests.** The broker allows bounded, anonymous GET requests for public HTTPS raster images when networking is enabled, including cross-origin images. It requires no per-page image grant. External links use a separate user-activated navigation rule. For both remote image loads and link navigation, the broker connects to a checked public address, omits cookies and the `Authorization` and `Referer` headers, ignores `Set-Cookie`, and follows no redirects. For local documents and assets, the browser resolves each path, including symlinks, and rejects targets outside the selected bundle before opening them. The same rule holds on Windows, Linux and macOS: each path component is opened relative to its parent directory without following a link created after resolution, and names that Windows would read as a device, a drive, a data stream or a different file are rejected on every system. On Windows the browser also holds the bundle folder open for the whole session, so the folder cannot be moved or replaced while it is in use. Remote image loads and link navigation are sent only when the operator starts the browser with `--network`; otherwise the broker denies them with `DENY_NETWORK_DISABLED` and sends nothing. Anonymous third-party images can still disclose the viewer’s IP address and request timing.

**Form responses and sessions.** A form submission leaves the current document open and shows a browser-owned success or failure status. The response body is discarded. A form response succeeds on HTTP status 200–299. The browser treats 3xx as failure and follows no redirect. These status rules apply to the final response: the browser skips well-formed interim 1xx responses without acting on their headers, counts all status lines and headers toward one 64 KiB limit within the same 5-second deadline, and rejects `101 Switching Protocols` as an error. A successful response to an approved same-origin HTTPS form can create or update a cookie when the grant permits credentials, even if the request carried no cookie. Cookies are host-only and scoped to the exact origin. The browser ignores `Domain` and `Path`, honors a valid `Max-Age` ahead of a valid `Expires`, and keeps a cookie for the browser session when neither is valid. An elapsed expiry removes the cookie. Later sends still require a matching same-origin grant. Other responses, including navigation and images, cannot set cookies.

**Script integrity.** Mallory replaces a reviewed script with a different file of the same name. On the next load, HTML 5.98 checks the file’s SHA-256 against the installed policy and refuses to run application scripts when any approved file is missing or changed. The page stays visible. The loader verifies the full ordered list before execution, then uses the same in-memory contents. Only the operator can approve updated code.

### Additional protections by construction

**Frame-based clickjacking.** The HTML 5.98 browser excludes frames and other embedded documents. A page cannot use a frame to overlay another document’s controls inside this browser. [19]

**Cookie-based tracking.** Remote image loads and link navigation neither send nor store cookies. They also omit `Referer`, which can identify the referring page. Third-party servers can still see the request URL, the viewer’s IP address, and request timing. [20]

### Network URL matching

The browser resolves relative references first and uses one canonical HTTPS URL for authorization and transport. It lowercases the scheme and DNS host, omits port `443`, uses `/` for an empty path, and removes fragments from the request and policy key. It handles same-document fragments locally. It accepts ASCII DNS names, including valid already-encoded IDNA names, and rejects raw Unicode hosts, IP literals, trailing dots in hosts, user information, invalid ports, backslashes, spaces, control characters, and malformed percent escapes. In the path, it uppercases percent escapes, decodes only unreserved characters, rejects encoded path separators, and removes dot segments. It preserves the exact query and parameter order for policy matching. The broker compares the entire canonical URL and method against the grant. [15, 16]

## 9 System Architecture

The converter produces `.h598` bytes for the same parser used by native pages. The browser identifies network documents by the `text/h598` media type and accepts an omitted charset or UTF-8. A missing or different type produces a browser-owned error with a conversion hint. For local navigation, the browser requires a `.h598` extension and a resolved path inside the bundle. The browser validates the whole document before enabling scripts or page-triggered requests. Its headless mode uses the same layout as the Tk painter. The browser enables live HTTPS to public IPv4 addresses only when the operator selects `--network`.

![Figure 1. Conversion and browser flow](figure1.png)

***Figure 1.** Conversion and browser flow. Dashed outlines mark trust boundaries. Blue marks browser-controlled state, tan marks error or denial outcomes, and gray marks untrusted sources. Both panels show the same installed policy. Navigation responses enter a type check before parsing.*

### End-to-end example

1. **Convert.** The converter keeps supported parts of a legacy comment page and removes its scripts and form destination. It writes a `.h598` file.
2. **Validate and display.** The parser checks the converted markup and the renderer displays the content. The form cannot submit without an installed grant. To enable interactivity, the author gives the form an ID and a named `cap`, and the operator separately installs a policy with the reviewed bundled script’s digest and a grant tied to that form and its HTTPS destination.
3. **Check the policy and script.** On the next load, the browser validates the page and selects its policy. The loader runs the bundled script only when its bytes match the approved digest.
4. **Submit.** The user types a comment and selects Submit. The broker checks the activation, form ID, grant, and field names. A match permits one POST to the approved destination. The local page uses the `omit` credential mode.
5. **Show the result.** The browser displays a success or failure message and keeps the comment page open. It discards the response body.

## 10 Parser Design

A tokenizer and stack-based tree builder enforce size and nesting bounds and return a validated tree or an error with a source location and reason. The parser builds the tree when the browser loads a document. The host API updates text nodes directly. Legacy parsing belongs to the converter.

The parser accepts only exact tag names on the allowlist. It rejects invalid names without repairing them. Decoded text stays text and is never parsed again as markup.

### Default limits

The parser, converter, host API, and renderer share the schema and limits below.

| **Resource** | **Default limit** |
|---|---|
| Input and output | Native document, 1 MiB. Legacy source, 4 MiB: the converter processes the first 4 MiB of a larger input and reports the truncation (`C_INPUT_TRUNCATED`). |
| Native tree | 10,000 nodes, depth 64, and 16 attributes per element. |
| Text updates and scripts | 16 KiB of UTF-8 per text update. 256 KiB per bundled script and 1 MiB total approved script source per navigation. |
| Image payload | 2 MiB per image. 4,096 pixels per side and 8 million pixels per decoded image. |
| Image budget | 32 distinct image loads, 16 MiB of image payload, and 24 million decoded pixels per navigation. |
| Network deadline | 5 seconds per request, including connection and response reading. |

The browser checks bounds before expensive work where possible. Oversize documents produce a diagnostic. Denied images display fallbacks. The image loader rejects images that exceed the decoded dimensions or trigger Pillow’s decompression-bomb protection. The parser and broker expose stable diagnostic codes, such as `E_UNKNOWN_TAG`, `E_LIMIT`, and `DENY_NO_GRANT`. Tests and browser messages use the same codes. [18]

## 11 Renderer Design

The renderer lays out the typed tree and applies validated `style` values to text, spacing, alignment, and backgrounds. Its table layout uses a simple grid with wrapping cells. The Tk painter creates editable text controls and masks password fields. The image loader uses Pillow for PNG, GIF, and JPEG. The painter uses `ImageTk.PhotoImage` and displays alternate text or a placeholder when an image is unavailable. [11, 12]

Layout turns the tree into drawing commands, which the tests inspect without opening a window. The Tk painter uses those commands. The prototype relayouts the page after a change and groups updates from one event into a single redraw. The browser reuses bounded image results by canonical URL or resolved bundle path during a navigation.

## 12 JavaScript Integration

The JavaScript host API exposes the three operations below. The Python bridge checks the target’s tag and element ID when it handles each call.

| **Function** | **Behavior** |
|---|---|
| `ui.on(id, event, callback)` | Register a callback for `click` on a supported button or `input` on an editable field. The browser supplies the events. |
| `ui.setText(id, text)` | Replace a supported text container’s contents with plain text and request a repaint. |
| `ui.getValue(id)` | Read the current text of a supported non-password field. |

Browser-controlled handlers use the broker for link clicks, form submissions, and image loads. Page scripts receive no network or module loading API. The ES5-style counter below illustrates the intended interaction.

```javascript
var count = 0;
ui.on("add", "click", function () {
  count += 1;
  ui.setText("value", String(count));
});
```

The engine adapter supports a pinned DukPy version and an explicitly selected mock with the same digest and host API checks. The mock handles only the approved counter fixture. The runtime catches exceptions from approved scripts and callbacks and reports a browser-owned error. The first profile sets no JavaScript execution time limit. A long-running approved callback can stall the UI. [2, 8, 13]

## 13 HTML 5.1 to HTML 5.98 Converter Design

The converter passes legacy file bytes to html5lib when installed. Its standard-library fallback reports simpler recovery and handles common encodings, including Windows-1252. Both paths serialize native pages as UTF-8. The converter extracts the title, unwraps `html` and `body`, and turns table section wrappers into rows. It keeps visible text and supported descendants of unsupported passive elements in document order. It adds a `div` or `span` where the native parent needs a valid container. [9, 10, 17]

**IDs and legacy mappings.** The converter keeps the first occurrence of each valid ID and reports later duplicates. Fragment and label references keep their first target. The converter drops and reports references whose target cannot be preserved. It maps submit inputs to buttons with their label or the default “Submit.” It preserves checkbox and radio state and labels as text and shows a select’s visible option labels as text. It maps `dl`, `dt`, and `dd` to blocks, `sup` and `sub` to inline text, and `figure` and `figcaption` to a section and paragraph. It keeps supported form controls visible without a submission grant and reports the removal of hidden inputs, `colspan`, and `rowspan`.

**Styles and resources.** The converter removes and reports stylesheet links and `style` blocks. It normalizes supported named colors and three-integer `rgb()` values with channels from 0 to 255 to `#RRGGBB`. It keeps other declarations that satisfy the native rules and reports unsupported declarations individually. It resolves local references within the selected bundle and relative remote references against the supplied source URL. It keeps allowed local and HTTPS targets. For HTTP and unsupported targets, it preserves the link label or image alt text and provides a placeholder when no alt text exists. [14]

**Active content.** The converter removes script elements and their source text, inline event attributes, executable URL targets, and legacy form destinations. It replaces unsupported embeds with visible placeholders and records each change in the conversion report. The operator supplies any approved scripts and policy entries separately.

**Output invariant.** Every successfully read input yields a page that passes the native parser when the output can be written. The converter serializes and validates the mapped tree. If validation fails, it simplifies invalid structures and attributes and checks the result again. As a fallback, it normalizes and escapes visible text and truncates it to the limits in Section 10. It validates the text-only page and uses a fixed, valid diagnostic page when it cannot recover usable content. The report records losses, truncations, and fallback choices. Read and write errors remain operational failures.

## 14 Testing and Validation Strategy

The broker tests use a recording transport that returns simulated HTTPS responses without opening sockets. The comment document and its form endpoint use the same simulated HTTPS origin. The test harness pre-seeds the isolated cookie jar for the approved-form check. A separate check starts with an empty jar to verify session creation. Harmless markers test whether execution occurs. Live TLS and network behavior require separate integration checks.

| **Test scenario** | **Expected outcome** | **Result** |
|---|---|---|
| Disallowed native markup and approved text update | Disallowed markup, including frame elements, yields a parser error. The approved update displays the marker as plain text and creates no new element. An unsupported host operation leaves the tree unchanged. | PASS (automated). `test_parser` Elements, Nesting, Links; `test_script` HostApi. |
| Form binding and field validation | The transport records one approved POST with the seeded cookie. Wrong form, unknown grant, extra fields, and cross-origin credential requests send nothing. Hidden inputs, duplicate IDs, and duplicate grant use fail parsing. A redirect sends no follow-up and leaves the jar unchanged. | PASS (automated, simulated transport). `test_broker` FormBinding, FormActivation; `test_parser` Attributes, References. |
| Form response and session creation | With an empty jar, an approved same-origin form success can store a cookie for that origin. The browser shows status and retains the current page. A later approved same-origin POST uses the cookie. Anonymous and failed responses leave the jar unchanged. Cookies expire as specified, stay scoped to the exact origin, and ignore `Domain` and `Path`. | PASS (automated, simulated transport). `test_broker` FormResponses; `test_cookies`. Live form POST: NOT VERIFIED. |
| Image and navigation responses | Image and link requests omit cookies and the `Authorization` and `Referer` headers. A native navigation response goes to the parser. Wrong or missing media type produces a conversion hint. Local navigation requires `.h598`. Neither network response updates the cookie jar. | PASS (automated, simulated transport). `test_broker` Images, Navigation, BundleDocuments; `test_http` ResponseFraming, InterimResponses. Live image loading: NOT VERIFIED. |
| Unchanged and modified counter script | The approved counter updates the display. Changing its bytes without updating the policy produces an integrity error and no update. | PASS (automated, mock and DukPy 0.5.1). `test_script` Counter, Integrity; `test_tk_script` CounterWindow. Counter judged by eye: NOT VERIFIED. |
| Invalid native input and legacy conversion fallback | Malformed native markup stops before page actions. Ordinary and malformed legacy inputs both produce valid, renderable native pages. Unsupported wrapper text survives and the report identifies fallback and losses. | PASS (automated). `test_converter` Invariant, Repair, Fallbacks; corpus 50/50 conversions valid, 0 fallbacks. |
| Legacy active content | A legacy page with inert markers in a script element, event attribute, and executable URL keeps its visible text after conversion. The converter strips the active features and grants no script approval. | PASS (automated). `test_converter` ActiveContent. |
| Legacy styles and HTTP references | Named and supported RGB colors become hex. Unsupported CSS is reported. HTTP link labels and image alt text remain visible without any request to those destinations. | PASS (automated). `test_converter` Styles, Links. |
| URL and policy validation | Equivalent HTTPS host case and default port match. A different method, path, or query does not. Invalid policies fail installation. Bundle references that resolve outside the root are rejected. | PASS (automated). `test_url`; `test_policy`. |
| Limits and callback errors | Oversize inputs follow the specified diagnostic or fallback path. An exception from an approved callback produces a browser error. Multiple text updates from one event produce a single repaint. | PASS (automated). `test_limits` (31 at-limit/over-limit rows); `test_script` Errors; `test_tk_script` Repaint. |

**Performance validation.** The browser parses and validates the page once per load and reuses the validated tree for rendering. It verifies exact script bytes before execution and indexes grants while checking each outbound request. The benchmark compares a small ordinary page with a long converted article. It measures parsing, hashing, authorization, rendering, and transport separately and records page size. It labels simulated transport timings.

## 15 Critical Design Decisions and Trade-offs

| **Decision** | **Benefit** | **Trade-off** |
|---|---|---|
| Strict native syntax and a separate tolerant importer | Gives the browser one validated representation and allows legacy input to be normalized before loading. | Some pages lose styling or unsupported behavior. The converter must report the loss. |
| Installed policy and verified scripts | The operator controls approvals, so a modified page cannot grant itself authority. | Script changes require a reviewed digest update. Initial setup takes an explicit installation step. |
| Small JavaScript API and host-side enforcement | Keeps the counter and form interaction useful while giving the browser a short list of operations to validate. | Legacy scripts that use unsupported DOM or network APIs require manual migration. |
| Exact request grants with no automatic redirects | Makes it possible to explain why a request was sent and verify that a denied request never left the browser. | Redirect-dependent endpoints and arbitrary query destinations fall outside the first profile. Granted forms cannot use server-side CSRF tokens carried in hidden fields. |
| Anonymous navigation and public images | Converted pages can keep public raster images without per-page grants. Page-triggered link and image requests cannot carry session cookies. | Logged-in browsing through links is unsupported. Images that require login or redirects use the fallback text. Public image servers can still observe connection metadata. |

## 16 Limitations and Future Improvements

The prototype targets a documented subset of HTML 5.1. Arbitrary legacy scripts, rich CSS layouts, and reverse conversion are outside the first implementation. The design assumes trusted installed policies and does not cover native engine defects, phishing, or application bugs in approved code. A fully replaced page can reuse an approved form ID or misrepresent a form’s purpose. The binding limits which form can submit and how its values are collected, and does not authenticate page content. A future engine worker could enforce an execution deadline. Per-origin policy files, signed policy distribution, verified remote scripts, and richer styles are future options. Each addition would need its own enforcement rules and acceptance tests.

## 17 Conclusion

HTML 5.98 separates content, approved code, and request permissions. The converter preserves supported content, the parser enforces the document rules, and the browser checks installed permissions before executing scripts or sending form requests.

## 18 References

[1] Web Browser Engineering. *Source repository and running instructions.* https://github.com/browserengineering/book

[2] Web Browser Engineering. *Running Interactive Scripts.* https://browser.engineering/scripts.html

[3] Web Browser Engineering. *Keeping Data Private.* https://browser.engineering/security.html

[4] W3C. *Trusted Types.* https://www.w3.org/TR/trusted-types/

[5] OWASP Foundation. *Cross-Site Request Forgery Prevention Cheat Sheet.* https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html

[6] W3C. *Subresource Integrity.* https://www.w3.org/TR/sri/

[7] W3C. *Content Security Policy Level 3.* https://www.w3.org/TR/CSP3/

[8] DukPy maintainers. *DukPy repository and documentation.* https://github.com/amol-/dukpy

[9] html5lib maintainers. *Overview.* https://html5lib.readthedocs.io/en/latest/

[10] W3C. *HTML 5.1 Second Edition.* https://www.w3.org/TR/2017/REC-html51-20171003/

[11] Python Software Foundation. *Tkinter image support.* https://docs.python.org/3/library/tkinter.html#images

[12] Pillow maintainers. *ImageTk module.* https://pillow.readthedocs.io/en/stable/reference/ImageTk.html

[13] DukPy maintainers. *DukPy release files.* https://pypi.org/project/dukpy/#files

[14] W3C. *CSS Color Module Level 4.* https://www.w3.org/TR/css-color-4/

[15] WHATWG. *URL Standard.* https://url.spec.whatwg.org/

[16] IETF. *RFC 3986 Uniform Resource Identifier.* https://www.rfc-editor.org/rfc/rfc3986.html

[17] html5lib maintainers. *The moving parts.* https://html5lib.readthedocs.io/en/latest/movingparts.html

[18] Pillow maintainers. *Image module.* https://pillow.readthedocs.io/en/stable/reference/Image.html

[19] OWASP Foundation. *Clickjacking Defense Cheat Sheet.* https://cheatsheetseries.owasp.org/cheatsheets/Clickjacking_Defense_Cheat_Sheet.html

[20] MDN Web Docs. *Referer header.* https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Referer

## Appendix A. Implementation status

This appendix records the observed results of the final implementation run.

**Final status.** macOS ARM64 and Ubuntu ARM64 each ran 635 automated tests: 629 passed, 6 Windows-only tests were skipped, and there were 0 failures or errors (`python -m unittest discover -v` on uv CPython 3.12.13; macOS 26.7.1 with Tk 9.0.3, 2026-12-11, log in `docs/FINAL_RUN.txt`; Ubuntu 24.04 with Tk 9.0.4; `docs/PLATFORMS.md`). GitHub Actions run 48694770595 on commit `5f41159` passed on Windows Server 2025 x86-64 (Tk 8.6.12), Ubuntu 26.04.1 x86-64 (Tk 9.0.4) and macOS 26.7.2 ARM64 (Tk 9.0.4): each ran 614 tests with 0 failures or errors; the only skips were the documented platform-specific ones (the six Windows-only `WindowsLinks` tests on Linux and macOS, `test_fifo_rejected` on Windows). On each OS the local counter page loaded with its approved script and the Tk counter went from 0 to 1. After the review fixes (Decision R9-18), run 48729489078 on commit `4be38b3` passed on the same three systems: each ran 625 tests with 0 failures or errors and the same documented skips, the approved script loaded, and the Tk counter went from 0 to 1. Coverage of `html598/` and `converter/` on macOS was 94.07% of statements and 92.72% of branches, lower than before because the Windows file-opening code runs only on Windows; `docs/COVERAGE.md` lists every uncovered line with its status. The `tests/TRACEABILITY.md` matrix maps each test to the section or decision it checks.

**Observed results.** The ordinary legacy fixtures convert to valid native pages with both the html5lib and standard-library parsers. The real-world corpus of 25 openly licensed pages produced 50/50 valid, renderable conversions with 0 fallbacks; 2 conversions reached the 10,000-node limit and were truncated with a visible marker (`docs/CORPUS.md`). The simulated transport verified exact form binding, field restrictions, single submission per activation, cookie creation and expiry, redirect denial, and the handling of interim 1xx and `101` responses. With the mock engine and with DukPy 0.5.1, the approved counter advanced and a modified copy produced an integrity error. `shasum -a 256 examples/counter.js` gives `1505df2ecd07edc42d437d1df0b49de8f3c5d63f2436e8da832bdbd236ba4244`, which matches the policy digest in Section 6. `docs/BENCHMARK.md` records the benchmark; its transport timings are simulated.

### Implementation plan

1. Start with one simple page. Convert it, validate it with the parser, and display it.
2. Add one example at a time for rejecting executable markup, checking an approved script, and enforcing a form grant.
3. Verify the desktop browser and collect the test evidence for the final submission.

### Validation status

- Done: the Tk window and Web Browser Engineering integration through `--wbe-source`, with the upstream checkout pinned in `vendor/WBE_PIN` and fetched by `tools/fetch_wbe.py`. One live HTTPS GET was run from the command line.
- Done: the html5lib path on 25 real pages. DukPy 0.5.1 checked on the target machine with an ES5 expression and a host callback; it is installed separately through `requirements-js.txt`.
- Done: the Section 14 Result column, the README security demo table and counter instructions. The author completed the README class-sharing statement.
- Done: the same features and protections on macOS and Linux (Decisions Q178-Q182), verified by fresh-copy runs and the Tk smoke test on macOS ARM64 and Ubuntu ARM64 (`docs/PLATFORMS.md`); `.github/workflows/ci.yml` runs the same steps on Windows, Linux and macOS.
- Done: native Windows, verified by the GitHub Actions run of commit `5f41159` on Windows Server 2025 x86-64 with Tk 8.6.12, together with Linux x86-64 and macOS, and the review fixes by run 48729489078 on commit `4be38b3` (`docs/PLATFORMS.md`).
- NOT VERIFIED: the Mac visual check of the Stage 3 demo, trackpad scrolling, the counter judged by eye, live HTTPS form POSTs, live image loading, corpus pages viewed in the Tk window, and the README steps on a true clean clone of an approved commit.

Background image loading is implemented: network images load on a worker thread and are applied on the Tk thread (Decision Q124). Directory conversion and the Page Permissions panel remain optional extensions.
