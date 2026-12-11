# Decisions log

Every question raised against the HTML 5.98 Design Document (v9.0) and the
answer given by the project owner. "PENDING" means the question is open and
no behavior depending on it has been implemented. "PROVISIONAL" means Stage 1
needed a placeholder; it is flagged in the stage report and must be confirmed.

## Answered (Stage 0 → Stage 1)

| ID | Spec text (quoted) | Decision |
|----|--------------------|----------|
| Q1 | Appendix A: "All 16 automated tests passed on Python 3.12.14." | Use uv with CPython 3.12.13. Confirm `python -m tkinter` opens a window. 3.12.14 records an earlier headless run. |
| Q2 | §12 "a pinned DukPy version"; Appendix A "separate the optional JavaScript dependency from the base installation." | Use the window and canvas from `lab8.Browser`, which Chapter 10 (`lab10.py`) imports. `dukpy==0.5.1` stays optional for the JavaScript stage. No stub. |
| Q3 | Appendix A: "Make the verified upstream checkout easy to reproduce using a submodule or pinned checkout." | Standalone detached checkout under `vendor/wbe` at `6935c28b488e861292a2d48d0047b20e4df59b6a`, verified with `git rev-parse HEAD` before recording in `vendor/WBE_PIN`. No staging, commits, or pushes without separate approval. |
| Q4 | Appendix A: "browser CLI dump", "through --wbe-source". | `--dump` gives headless output. `--wbe-source` overrides the default `vendor/wbe/src`. JavaScript and network flags deferred past Stage 1. |
| Q5 | §1: "the upstream window and canvas as its desktop base." | Reuse the upstream Tk window and canvas. Open the local fixture with our parser and renderer. Tabs, address bar, and history deferred. |
| Q6 | §11: "Layout turns the tree into drawing commands, which the tests inspect without opening a window." | Our own small drawing-command types. Tk paints the same command list that `--dump` prints as JSON. |
| Q7 | (format of docs/DESIGN.md) | Use v9 as the source. Preserve tables, examples, and Figure 1. Show the Markdown diff for review. |
| Q41 | §12: "The mock handles only the approved counter fixture." | Both: test the Python bridge directly, and use real DukPy for JavaScript callback behavior. Mock stays limited to the counter. Skipped integration checks are reported as pending. |
| Q54 | §9 "Its headless mode uses the same layout as the Tk painter." | (a) Fixed deterministic metrics in both headless and Tk (owner saw no overlap or gaps). |
| Q55 | §13 converter CLI | `python -m converter IN -o OUT`. |
| Q56 | §11 default styles | Headings bold and larger, using common browser defaults. |
| Q8 | §7 "a single <h598 version="5.98"> root" | `version="5.98"` is required on the root. |
| Q9 | §7 `Attribute = name, "=", double-quoted-value` | Whitespace allowed between attributes and before `/>`; none around `=`. |
| Q10 | §7 grammar has no comments or DOCTYPE | Comments and DOCTYPE are rejected. |
| Q11 | §7 "A document is UTF-8" | BOM and invalid UTF-8 are rejected. CRLF becomes LF, and a lone CR also becomes LF (see Q62). |
| Q12 | §7 "It decodes character references once ... Literal < and & use &lt; and &amp;, and attribute delimiters use &quot; inside values." | Exactly three references are accepted: `&lt;`, `&amp;`, `&quot;`. Bare `&` (any other `&`) is an error. Explicit cases: (1) a literal `>` is valid in text and in quoted attribute values; (2) the reference `&gt;` is rejected with `E_SYNTAX`, like every reference other than the three. The converter emits only those three escapes. Tests: `test_parser.CharacterReferences.test_three_references_in_text` (literal `>` in text), `test_three_references_in_attributes` (literal `>` in an attribute), `test_other_references_rejected` (`&gt;` in text and attribute). |
| Q13 | §7 nesting | `blockquote` may contain plain text, inline elements, and block elements. `pre`, `label`, and `a` are inline-only, subject to Q14. |
| Q14 | §7 "Links and buttons exclude interactive descendants." | Interactive = `a`, `button`, `input`, `textarea`, `label`; `a` and `button` exclude them at any depth. Final label rules: a `label` cannot contain an `input`, `textarea`, or `button` at any depth (Q59), and its `for` must name an `input`, `textarea`, or `button` (Q58). |
| Q15 | §7 controls outside forms | Allowed; a submit button outside a form is inert. |
| Q16 | §7 "IDs are unique", "cap names a grant" | `id` and `cap` values match `[A-Za-z][A-Za-z0-9_-]*`, at most 64 characters. |
| Q17 | §7 "for identifies a control"; `a` "Allow a fragment" | `for` targets and same-document `#fragment` targets are checked after parsing the full document; a missing target is a parse error. Fragments in links to other documents are checked when the target page loads. |
| Q18 | §7 `a`/`img` "contained bundle path" | The parser checks link syntax only; containment and `.h598` are checked at navigation/load time. |
| Q19 | §7 "Dimensions are bounded positive integer pixels"; style "single bounded nonnegative px value" | `img` `width`/`height` are unitless integers 1–4096 (e.g. `width="640"`). CSS lengths require `px` (e.g. `padding: 8px`): `font-size` 1–128px, `margin`/`padding` 0–256px, integers only. |
| Q20 | §7 style rules | `prop: value` pairs separated by `;`, lowercase property names, optional trailing `;`, no duplicate properties; hex colors in either case. |
| Q21 | §10 "10,000 nodes, depth 64" | Count every node retained in the tree, including whitespace-only text nodes. Discarded formatting whitespace does not count. Root depth is 1. |
| Q53 | §10 "stable diagnostic codes" | New codes are proposed at the start of each stage, in this file, before use. |
| E_SYNTAX | §7 grammar errors | Approved. |
| S1-tests | (owner instruction) | Stage 1 adds a case that starts from HTML 5.1 input and verifies the converted page displays its original heading and paragraph. The real Tk window check is recorded separately from the headless result. |

## Stage 3 renderer decisions (approved)

| ID | Topic | Decision |
|----|-------|----------|
| Q65 | Pillow | `pillow==13.0.0` is a base dependency (CPython 3.12 macOS arm64 wheel published; Tk 9.0.3 `ImageTk.PhotoImage` smoke test passed). |
| Q66 | Headings | All bold. h1 32px, h2 24px, h3 19px, h4 16px, h5 13px, h6 11px. |
| Q67 | Base text | 16px, normal, `#000000` on white; line height 1.25 × size; page 800px wide with 13px side margins (upstream). |
| Q68 | Element defaults | `strong`/`b` bold; `em`/`i` italic; `code`/`pre` monospace; links `#0000EE` with underline. |
| Q69 | Vertical spacing | 1em top and bottom margin on `p`, `blockquote`, `pre`, `ul`, `ol`, `table`, `form`; headings use em-based browser defaults; adjacent margins collapse to the larger one. |
| Q70 | Whitespace | Outside `pre`, whitespace runs collapse to one space. `pre` keeps spaces and newlines, expands tabs to 8-column stops, and does not wrap. |
| Q71 | blockquote, hr | `blockquote` indented 40px on both sides; `hr` is a 1px gray line across the content width with 8px vertical margins. |
| Q72 | Long words | Changed: overlong words wrap (are broken) in ordinary text and table cells. `pre` stays unwrapped, with horizontal scrolling. |
| Q73 | Inheritance | `color`, `font-size`, `font-weight`, `font-style`, `text-align` inherit; `background-color`, `margin`, `padding` do not. |
| Q74 | Block boxes | `margin`/`padding` on all four sides; `background-color` fills the padding box; `text-align` positions each line. |
| Q75 | Inline boxes | `margin`/`padding` add horizontal space only; `background-color` paints behind the element's text on each line. |
| Q76 | Lists | `ul` markers by depth: `•`, `◦`, `▪` (3+). `ol` markers `1.`, `2.`, numbering restarts per list. 40px indent per level; marker right-aligned in the indent. |
| Q77 | Tables | Changed: column count = most cells in any row; columns stay equal width; text wraps in cells; short rows leave empty slots; row height = tallest cell. The table grows when a fixed-size control, image, or `pre` block needs room. |
| Q78 | Cell look | 4px cell padding; `th` bold and centered; 1px `#808080` cell borders. |
| Q79 | Image sizing | Both dimensions → exact; one → keep aspect ratio; neither → decoded size shrunk to fit the content width. Images flow inline; a line grows to its tallest image. Changed: the final bitmap dimensions are checked before resizing or creating a Tk image; the fallback is used if either side exceeds 4,096px or the bitmap exceeds 8,000,000 pixels. |
| Q80 | Unavailable images | Gray outlined box with the `alt` text; sized by `width`/`height` if given, otherwise by the text. No or empty `alt` → `[image]`. |
| Q81 | Decoder | Order: payload ≤ 2 MiB; formats PNG/GIF/JPEG only (`Image.open(..., formats=[...])`); decompression-bomb warnings are made errors before calling `Image.open`, because Pillow can raise the warning during that call; header dimensions (≤ 4,096 per side, ≤ 8,000,000 pixels) and the remaining decoded-pixel budget are checked before pixels load; animated GIFs show the first frame. |
| Q82 | Budget | Changed: each distinct image attempt counts once toward the 32 loads, including failures. Bundle and network images both count. Scaled images are reused by source and target size. Retained display bitmaps are capped at 24,000,000 pixels per navigation. Once a budget is used up, later images show the fallback. |
| Q83 | Stage 3 scope | Decoder, budget, and drawing work on image bytes; tests use in-memory Pillow images. Bundle reads and network fetches go through the broker in Stage 5. |
| Q84 | input | 200px wide, one line high, gray border; Tk `Entry` on the canvas; password `show="•"`. Placeholders are display-only. |
| Q85 | textarea | 200 × 60px box with a Tk `Text` widget; initial text is the element's text. Placeholders are display-only. |
| Q86 | Initial values | Fields in a form with `cap` start empty; others use `value` or the textarea text. |
| Q87 | button | Drawn, not a Tk widget: `#E0E0E0` box, 1px border, 4px padding, button text. Clicks hit-tested in Stage 6. |
| Q88 | label | Plain inline text; focusing the `for` control is deferred to Stage 5/6. |
| Q89 | Scrolling | Changed: keep ↓ (100px), add ↑, the mouse wheel, and horizontal scrolling; clamp scrolling to the content bounds. |
| Q90 | Window title | Root `title`, else the file name. |
| Q91 | Dump format | New kinds `rect`, `line`, `image` (key, x, y, w, h), `control` (kind, id, x, y, w, h, masked, placeholder, initial). Changed: for password fields `--dump` includes `masked: true` and omits `initial`; Tk reads the actual value from private control state. |
| Limits | §10 units | Confirmed: 8 million = 8,000,000 pixels; 16 MiB = 16,777,216 bytes; 24 million = 24,000,000 pixels; 2 MiB = 2,097,152 bytes. |

## Stage 3 readings (owner review)

| Reading | Decision |
|---------|----------|
| R1 | Approved: decoded source pixels (§10, 24,000,000) and retained display bitmaps (Q82, 24,000,000) are separate budgets. |
| R2 | Changed: bytes actually read count toward the 16 MiB navigation budget, even if the image is later rejected for exceeding 2 MiB. If Stage 5 rejects an image before reading its body, it uses zero payload bytes. Failed attempts still count toward the 32-attempt limit. Tests: `test_oversize_payload_bytes_count_toward_budget`, `test_unread_rejection_uses_no_bytes`. |
| R3 | Approved: margins collapse only between sibling blocks, not parent and child. |
| R4 | Approved: `margin`/`padding` on `tr` are ignored; `tr` `background-color` is painted. |
| R5 | Approved: nested lists also get the 1em `ul`/`ol` margins. |
| R6 | Approved: input height = line height + 4px; button content on one line; underline 1.1 × font size below the text top. |
| R7 | Approved: mouse wheel 40px per notch; arrow keys 100px (upstream). |

## Stage 4 decisions: URL canonicalization (§8) and policy (§6)

| ID | Topic | Decision |
|----|-------|----------|
| Q92 | URL parsing | Changed: use `urllib.parse.urlsplit` to separate components, with strict validation around it. Only `https` output; scheme matched case-insensitively and lowercased. |
| Q93 | Resolution | Changed: validate the reference after HTML entity decoding and before resolution or fragment removal; resolve relative references (RFC 3986 §5.2) against the document's canonical URL; then validate the resolved HTTPS URL. Preserve the distinction between an empty `?` and no query. The same canonical URL is used for policy matching and transport. |
| Q98 | Parser link check | Changed (as Q93): the parser's HTTPS `href`/`src` check calls the canonicalizer, so a bad HTTPS link is `E_URL` at parse time. |
| Q35a | IDNA | Changed: the `idna` package validates existing `xn--` labels under IDNA2008; pinned `idna==3.21` (tested: rejects `xn--ls8h`, which a Punycode round trip accepts). Raw Unicode hosts stay rejected. |
| Q94 | DNS host rules | Approved: LDH labels 1-63, no leading/trailing hyphen, host ≤ 253, lowercased; reject empty hosts and trailing dots; require at least one dot (reject single-label hosts such as `localhost`). |
| Q35b | IP literals | Approved: reject `[...]` and use the WHATWG "ends in a number" rule (last label all digits or `0x` hex). |
| Q35c | Ports | Approved: digits only, 1-65535; reject empty, leading zeros, `0`; omit `:443`. |
| Q95 | User info | Approved: any `@` in the authority is rejected. |
| Q96 | Characters | Approved: reject ≤ 0x20, 0x7F, backslashes, characters outside the RFC 3986 set, and raw non-ASCII anywhere. |
| Q35d | Percent escapes | Approved: `%` needs two hex digits everywhere; path escapes uppercased, unreserved decoded; `%2F`/`%5C` in the path rejected. |
| Q35e | Dot segments | Approved: decode unreserved first, then remove dot segments (RFC 3986 §6.2.2); `..` above the root stays at `/`. |
| Q35f | Query | Approved: preserved exactly (escape case unchanged); malformed escapes and forbidden characters still rejected; empty `?` kept. |
| Q97 | Fragment | Approved: removed from the canonical URL; characters still validated. |
| Q22 | Policy schema | Approved as proposed (top level, document entries, scripts, grants; unknown/duplicate keys rejected at every level; strict types). |
| Q99 | Grant values | Approved: id/form ID syntax; method `"POST"`; credentials `"omit"`/`"same-origin"`; url canonical HTTPS; fields non-empty, Q63 syntax, no duplicates. |
| Q100 | sha256 | Approved: 64 lowercase hex characters only. |
| Q23 | Grant ID scope | Approved: unique across the whole policy. |
| Q101 | Same form twice | Approved: two grants in one document naming the same form is an install error. |
| Q24 | Bundle credentials | Approved: `same-origin` on a `bundleDocument` grant is an install error. |
| Q102 | Cross-origin credentials | Approved: `same-origin` with a different grant URL origin is an install error; `omit` cross-origin is allowed. |
| Q25 | Duplicates, fragments | Approved: duplicates detected after canonicalization; fragments in `documentUrl`/grant `url` are stripped; non-canonical spellings are canonicalized. |
| Q103 | bundleDocument path | Changed: POSIX relative path from the bundle root, normalized; reject leading `/`, `..`, backslashes, empty segments, `?query`, fragments (`#`), and anything not ending in `.h598`. |
| Q26 | Scripts | Approved: `scripts` only on `bundleDocument` entries; `asset` is relative to the bundle document's folder (consistent with Q61) and must stay inside the bundle. Changed (Q103): fragments rejected in local policy paths. |
| Q104 | Containment | Changed: resolve existing ancestors and symlinks even when the final file is missing; a target outside the root is an install error; missing files inside the bundle are allowed and containment is rechecked when they are opened. |
| Q105 | Policy file | Changed: UTF-8 without BOM, strict JSON (no NaN/Infinity/trailing data). 1 MiB (1,048,576 bytes) limit enforced before parsing. Excessive nesting is an install error. Limit violations use `E_POLICY_LIMIT`. |
| Q106 | CLI | Changed: `--policy PATH`, `--bundle-root DIR`; no `--policy` = policy-free. The bundle root defaults to the opened local document's folder and is resolved once at startup and then fixed. The same resolved bundle-relative identity is used for duplicate detection and lookup. |
| Q107 | Install failure | Changed: report the code and reason, with a JSON path for schema errors and line/column for syntax errors when available; exit non-zero before opening any page. |
| Q108 | Lookup | Changed (Q106): `select(identity)` with the resolved bundle-relative path or the canonical URL without fragment; held fixed for the navigation. |

## Stage 4 readings (owner review)

| Reading | Decision |
|---------|----------|
| R4-1 | Approved: script asset paths may contain `..` if the resolved target stays inside the bundle; containment is rechecked when the asset is opened. `bundleDocument` still rejects `..`. |
| R4-2 | Approved: an invalid explicit `--bundle-root` produces `E_POLICY_PATH`, even for a network-only policy. |
| R4-3 | Approved: a document or asset path that resolves to the bundle directory itself is rejected. |
| R4-4 | Approved: exit code 2 for policy failures, 1 for page parse failures. |
| R4-5 | Approved for Stage 7: the converter strips URLs the canonicalizer rejects, preserves the link text or image fallback, and reports the removal. |
| R4-6 | Approved: Stage 4 installs the policy; the broker enforces it in Stage 5; the script loader uses it in Stage 6. |

## Stage 5 decisions: request broker (§8, §9, §10, §14)

| ID | Topic | Decision |
|----|-------|----------|
| Q109 | Transport | Approved: `transport.send(request)`; `RecordingTransport` for tests (no sockets, §14); `LiveTransport` for `--network`. |
| Q31 | No `--network` | Approved: every network request denied with `DENY_NETWORK_DISABLED`; nothing sent; image fallbacks; link clicks show a browser error. |
| Q110 | Public IPv4 | Approved: `getaddrinfo(AF_INET)`; every address must be `is_global` and not multicast (`DENY_NOT_PUBLIC`); connect to the checked address; TLS with SNI and hostname verification; no IPv6. |
| Q111 | Wire format | Changed: HTTP/1.1, `Connection: close`, `Accept-Encoding: identity`. Reject any other `Content-Encoding` before reading a body. Bodies by `Content-Length`, chunked, or read-until-close; reject malformed framing, including both `Transfer-Encoding` and `Content-Length`. |
| Q112 | Headers | Approved: `Host`, `User-Agent: HTML598/1.0`; image/navigation `Accept`; forms `Content-Type`, `Content-Length`, and `Origin` (document origin, or `null` for bundle documents). Cookies only for same-origin credential grants. Never `Authorization` or `Referer`. |
| Q113 | Deadline | Changed: one monotonic 5-second deadline across DNS, connect, TLS, send, and response reads. Outstanding DNS work is bounded and results that arrive after the deadline are discarded. (A socket timeout alone applies per operation and does not enforce the overall deadline.) |
| Q114 | Header cap | Changed: 64 KiB cap for the status line and headers combined. |
| Q118 | CA certificates | Approved: `certifi==2026.11.20` base dependency; TLS certificate and hostname verification enabled. |
| Q28 | Activation | Approved: real click on a submit button in the form, or Enter in a text/password input in the form; Enter in textarea inserts a newline; `type="button"` never submits; one POST per activation; activations during an in-flight submission are ignored; no script path. |
| Q115 | Binding | Approved: grant `id` = form `cap` and grant `form` = form `id` in the active document's entry; otherwise inert. `DENY_NO_GRANT` (no policy/entry/grant) or `DENY_FORM_BINDING` (grant ID matches, form ID does not). |
| Q116 | Fields | Approved: every input/textarea in the form named, unique, and exactly the grant's fields, else `DENY_FIELDS`; values only from browser-controlled input. |
| Q27 | Encoding | Approved: `application/x-www-form-urlencoded`, UTF-8, `+` for spaces, grant `fields` order; textarea newlines sent as CRLF. |
| Q117 | Credentials | Approved: `same-origin` sends unexpired exact-origin cookies; `omit` sends none; the broker rechecks same-origin before attaching cookies (defense in depth). |
| Q29 | Cross-origin credential test | Approved: install-failure test plus a broker test with a hand-built cross-origin credential grant showing zero requests. |
| Q119 | Responses | Changed: 2xx success; 3xx failure, never followed (`DENY_REDIRECT`); others `E_HTTP_STATUS`; body never read; page stays open. Never retry a form POST automatically. Updated by Q177: these status rules apply to the final response; well-formed interim 1xx responses are skipped first, and `101` is `E_HTTP_STATUS`. |
| Q120 | Status and logs | Changed: browser-owned status bar (Tk `Label` under the canvas). "not sent" for denials before transmission; "delivery unconfirmed" if sending began but no final response arrived. A bounded in-memory log records request kind, outcome, and reason code; stderr gets the same sanitized output. |
| Q30 | Set-Cookie | Changed: RFC 6265 §5.2 parsing; validate both cookie names (token) and values (cookie-octets, optionally quoted); `Max-Age` `-?[0-9]+`, ≤ 0 deletes; `Expires` by the RFC 6265 §5.1.1 cookie-date algorithm, past deletes; `Domain`, `Path`, `Secure`, `HttpOnly`, `SameSite`, unknown attributes ignored; Max-Age over Expires; neither valid → session cookie. |
| Q121 | Jar | Changed: in memory per run; keyed by exact origin then name; expiry removed before every send (injectable clock); creation order in the `Cookie` header. Caps: `Set-Cookie` 4 KiB per field; 16 cookies per origin; 256 per session; 8 KiB per outgoing `Cookie` header. Expire old entries first, then reject additions that exceed a cap. |
| Q122 | Who may set cookies | Approved: only a 2xx response to an approved `same-origin` form grant on an HTTPS document. |
| Q123 | Bundle images | Changed: `src` relative to the document folder; reject leading `/`, `?query`, `#fragment`; `..` allowed inside the bundle. Resolve legitimate in-bundle symlinks, then open the resolved path relative to the fixed bundle directory without following new symlinks; read regular files only. |
| Q32 | Network images | Changed: credential-free `GET`, cross-origin allowed, only with `--network`; status 200 only; `Content-Type` ignored, format from Pillow (PNG/GIF/JPEG); `Content-Length` over the limit rejected before reading (zero bytes). Reads are bounded by both the per-image limit and the remaining navigation budget; any extra byte read to detect oversize counts. `Set-Cookie` ignored; cache key is the canonical URL or resolved bundle path. |
| Q124 | Image loading | Changed: display fallbacks immediately; one bounded worker loads network images; results are applied on the Tk thread; results from an earlier navigation are discarded. |
| Q125 | Link clicks | Approved: real click only; `#x` scrolls locally with no request; other links replace the page; new image budget and policy entry per navigation; no history (Q5). |
| Q34 | Link direction | Approved: bundle → HTTPS allowed with `--network`; relative links in network pages resolve to HTTPS. |
| Q126 | Local navigation | Changed (as Q123): same path and open rules; resolved file must end in `.h598` (`DENY_EXTENSION`); outside the bundle `DENY_PATH`; missing file → browser error. |
| Q33 | Network documents | Approved: status 200 only; `text/h598` case-insensitive with only a `charset=utf-8` parameter (any case, optionally quoted); else `E_MEDIA_TYPE` with the conversion hint; body ≤ 1 MiB (`E_LIMIT`); identity = request URL; `Set-Cookie` ignored. |
| Q127 | Cross-document fragment | Approved: missing target → page shown at top; status `fragment #x not found`. |
| Q128 | Error pages | Approved: browser-owned error page with code and reason. |
| Q129 | Start document | Approved: local path or `https://` URL (URL needs `--network`); a local start file outside the bundle root exits 1 with `DENY_PATH`. |
| Q130 | Link hit regions | Approved: `Page.links` hit boxes, not drawing commands. |
| Q88 | Labels | Approved: clicking a label focuses its `for` control. |
| Fixtures | request_forms.h598 | Changed: the bound and wrong-form cases use distinct `cap` values so the wrong-form case reaches the broker and yields `DENY_FORM_BINDING`. The hidden-input case stays a parser rejection with zero transport calls. |

## Stage 5 readings (owner review)

| Reading | Decision |
|---------|----------|
| R5-1 | Approved with clarification: the budget counts body payload consumed by the reader. Chunk framing and incidental read-ahead before a header-only rejection are outside that accounting. A zero charge does not mean zero bytes arrived over TLS. |
| R5-2 | Approved: local paths stay literal, including `%20`. Fragments are split from navigation links before the path is resolved. Fragments on image sources are rejected. |
| R5-3 | Approved: synchronous form POST is acceptable for this prototype; the possible five-second UI pause is recorded. A denial consumes its activation. |
| R5-4 | Approved with clarification: compare settled `--dump` and Tk drawing commands using identical inputs and recorded responses. |
| R5-5 | Approved: an HTTPS start URL without `--network` exits 1 with `DENY_NETWORK_DISABLED`. |
| Evidence | 377 passing tests and one live TLS GET (`https://example.org/`) that reached the media-type check. Mac visual and trackpad checks, live POSTs, and live image loading stay NOT VERIFIED. |

## Known limitation (recorded per R5-3)

Form POSTs run synchronously on the Tk thread; a slow server can pause the UI for up to the 5-second request deadline (§10).

## Stage 6 decisions: JS bridge and script integrity (§8, §10, §11, §12)

| ID | Topic | Decision |
|----|-------|----------|
| Q131 | §7 example vs Q12 | (a) The §7 example line and `examples/counter.h598` use exactly `<p>&lt;script> is displayed as text here.</p>`. Q12 is unchanged: the opening `<` is escaped and the literal `>` is valid text. The counter script's digest is unaffected. Owner-authorized edit to docs/DESIGN.md §7 (one line). |
| Q132 | Script source | Approved: only the policy's ordered `scripts` list on bundle documents; network documents never run scripts. |
| Q133 | Integrity | Changed: after parsing, read every asset through the bundle reader (containment recheck, no new symlinks, regular files), verify the SHA-256 of the exact bytes and decode the entire list as strict UTF-8 before running any script; missing, changed, or invalidly encoded scripts → `E_INTEGRITY`, no app scripts run, page stays visible; execute the same in-memory contents. |
| Q134 | Limits | Changed: 262,144 bytes per script and 1,048,576 bytes total per navigation; either limit → `E_LIMIT`, no scripts run. |
| Q135 | Encoding | Approved: strict UTF-8; a BOM is rejected (`E_INTEGRITY`). |
| Q40 | Startup | Changed (Stage 6 close, reading 1): scripts run in one shared global scope in policy order after validation and before the first visible paint; the settled page is painted once. If startup fails, stop the remaining scripts, discard startup text changes and callbacks, and paint the restored static page. |
| Q136 | Navigation | Approved: each navigation discards the old interpreter; callbacks from an earlier page never run. |
| Q43 | Engine selection | Approved: `--js-engine dukpy|mock`, default `dukpy`; if DukPy is missing, no scripts run (`E_ENGINE_UNAVAILABLE`); never a silent fallback to the mock. `dukpy==0.5.1` is optional, in `requirements-js.txt`. |
| Q42 | Mock | Changed: the mock holds a fixed, trusted reference digest. A test hashes the shipped `examples/counter.js` against it. Changing both the bundle script and its policy digest must still fail the mock check (`E_ENGINE_UNSUPPORTED`). The mock uses the same bridge calls and checks. |
| Q137 | JS environment | Changed: enforce the callable allowlist in Python, including engine defaults. Disable module-loading and logging hooks (DukPy's defaults also expose `process.env`; that is not installed either). Any dispatch helper may consume only a pending browser event for the active page. Verified against real DukPy. |
| Q37 | `ui.on` | Approved: `"click"` on `type="button"` buttons only; `"input"` on text inputs and textareas (not password); after each user edit; no callback arguments; multiple callbacks in registration order; `E_HOST_TARGET` / `E_HOST_ARGUMENT`. |
| Q38 | `ui.setText` | Changed: listed targets only, and only when empty or containing text only (preserving descendant IDs, anchors, and controls); 16 KiB UTF-8 update limit and the document's 10,000-node limit (`E_LIMIT`); one text node, never parsed as markup; tree unchanged on failure. |
| Q39 | `ui.getValue` | Approved: text input or textarea current user value; placeholders never returned; password → `DENY_PASSWORD`; others `E_HOST_TARGET`. |
| Q138 | Errors | Changed: stable error codes and browser-owned messages. Raw exception text, tracebacks, and field values stay out of the status bar and logs. Uncaught exceptions → `E_SCRIPT` (startup) / `E_CALLBACK` (events). |
| Q139 | Repaint | Changed: during an event, keep successful updates made before a callback throws, run the remaining callbacks, and redraw at most once. |
| Q140 | Time limit | Approved: none (§12); a long-running callback can stall the UI (recorded limitation). |
| Q141 | `--dump` | Approved: runs scripts with the selected engine and dumps the settled page. |
| Q142 | Examples | Approved: `examples/counter.js` exact §12 text (UTF-8, LF, one final LF); `examples/policy.json` the exact §6 example; `examples/counter.h598` the §7 example with the Q131 line; a test computes the digest. |
| Q143 | Dump vs window | Approved (R5-4): compare settled `--dump` and Tk drawing commands using identical inputs and recorded responses. |

## Known limitation (Q140)

Approved scripts have no execution time limit (§12). A long-running callback stalls the Tk window.

## Stage 6 readings (owner review)

| Reading | Decision |
|---------|----------|
| R6-1 | Keep the current timing; Q40 updated: scripts run after validation and before the first visible paint; the settled page is painted once; a failed startup paints the restored static page. |
| R6-2 | Accept the pinned DukPy 0.5.1 adapter and its tested allowlist. Keep the page static if the adapter cannot establish that allowlist (`E_ENGINE_UNAVAILABLE`). Test: `test_allowlist_not_established_keeps_page_static`. |
| R6-3 | Approved: the mock reproduces the counter through the same bridge. |
| R6-4 | Changed: input events cover mouse paste as well as keyboard edits; they fire only when a user edit changes the value; initial values and placeholders trigger no event. Tests: `test_tk_script.InputEvents`. |
| R6-5 | Approved: callbacks require an element ID. |

## Stage 7 decisions: converter (§13, §10, §14 scenarios 6-8)

| ID | Topic | Decision |
|----|-------|----------|
| Q144 | Dependencies | Approved: optional `requirements-converter.txt` with `html5lib==1.1`, `six==1.17.0`, `webencodings==0.6.1` (tested set); both parser paths tested. |
| Q145 | Parser | Approved: `--parser auto|html5lib|stdlib` (auto = html5lib when installed); stdlib path uses `html.parser` with simple recovery and the report records the fallback. Changed: an explicit `--parser html5lib` without the dependency is an error. |
| Q45 | Encoding | Changed: BOM first, then `--encoding`, then parser detection (html5lib's own detection; stdlib: meta prescan of the first 1,024 bytes, strict UTF-8, then Windows-1252). The report records the encoding actually used. |
| Q46 | Over 4 MiB | Approved: convert a bounded input prefix (the first 4,194,304 bytes) with a truncation report (`C_INPUT_TRUNCATED` and a stderr notice). Wording clarified in Stage 9 (Q171). |
| Q44 | CLI | Changed: `python -m converter IN -o OUT [--source-url] [--bundle-root] [--parser] [--encoding] [--report]` (report default `OUT.report.json`, summary on stderr). Reject collisions between input, output, and report paths before writing. Exit 0 once the validated page and report are written, including fallback pages; read/write errors are operational failures (exit 1). |
| Q146 | Report | Changed: JSON report of what changed and why. Diagnostics omit script bodies, event-handler values, form values, and URL queries. |
| Q147 | Structure | Changed: extract the title and discard non-display head content, while still reporting stylesheet removals; html/head/body unwrapped; table section wrappers unwrapped; caption → p before the table; colgroup/col dropped; dl/dt/dd → div; sup/sub → span; figure/figcaption → section/p. |
| Q148 | Passive elements | Approved: inline-display elements unwrapped; block-level → div; menu/dir → ul; noscript content kept; template dropped. |
| Q149 | Embeds, active content | Approved: embeds → `[embedded content removed: tag]`; scripts with their text, `on*` attributes, executable URLs, and form destinations removed; each change reported. |
| Q150 | Valid containers | Approved as proposed. |
| Q50 | Legacy forms | Changed: forms kept without action/method; `cap` is always stripped from converted forms. |
| Q48 | Inputs | Approved as proposed. |
| Q47 | Text formats | Approved: `[x] `/`[ ] `, `(•) `/`( ) `, `[A | *B | C]`, `[file upload removed]`, `[embedded content removed: tag]`, `[image]`. |
| Q151 | Attributes | Approved as proposed (presentational attributes dropped and reported). |
| Q152 | IDs | Approved as proposed. |
| Q49 | Styles | Changed: at most one declaration per native property; the winner is selected among supported declarations (later wins; `!important` beats normal), then `!important` is stripped and reported. Named colors (148 CSS Color 4 keywords minus transparent/currentcolor) and three-integer `rgb()` → `#RRGGBB`; `#rgb` dropped; unsupported declarations reported individually. |
| Q153 | URLs | Changed: local references resolve relative to the input file, are checked for bundle containment, then rewritten relative to the output file. Keep valid link fragments. Legacy `<base>` elements are ignored. HTTP, unsupported, executable, and canonicalizer-rejected targets are stripped with the label or alt text kept. No network requests. |
| Q51 | .html links | Changed: rewrite `.html`/`.htm` to `.h598` only when the contained `.h598` counterpart exists or is the output being written; otherwise preserve the label and report the removed target. |
| Q154 | Stripped images | Approved: replaced by the alt text or `[image]`. |
| Q155 | Valid output | Changed: one simplification pass before the text-only and diagnostic fallbacks; every page is validated before it is written. |
| Q156 | Limits | Changed: the text fallback is built from already filtered content; truncation reserves room for the marker, measures the final escaped UTF-8 output, and rechecks references after truncation. Depth over 64 unwrapped. |
| Q157 | Text | Approved: comments/DOCTYPE/PIs dropped; only `&lt;`, `&amp;`, `&quot;` emitted. |
| Q158 | Fixtures | Approved as proposed. |
| Q159 | Real-world corpus | Approved: roughly 25 varied public pages that are openly licensed or that we have permission to save; snapshots kept out of Git; source URLs and results recorded; corpus checks run against the saved copies. |

## Stage 7 readings (owner review)

| Reading | Decision |
|---------|----------|
| R7-1 | Approved: converted titles are capped at 1,024 characters and the truncation is reported; the final output still has to fit the 1 MiB limit. |
| R7-2 | Approved: converter exit 2 for configuration errors, including path collisions; exit 1 for read or write failures. |
| R7-3 | Approved: depth 56 is converter headroom for repair; flattening is reported; the native parser limit stays 64. |
| R7-4 | Approved: a legacy button with no type maps to `type="submit"` (HTML 5.1); it stays inert in a converted form without a grant. |
| R7-5 | Approved: a valid legacy anchor `name` becomes `id` when the anchor has no ID, subject to the duplicate-ID rule. |
| Evidence | 488 passing tests; 50 successful headless conversions across 25 saved pages (both parsers), with two truncations (the Wikipedia "HTML" article, both parsers, 10,000-node cap) and zero fallbacks. One intermittent Stage 5 test (`test_network_image_arrives_later`, a race in the test) was made deterministic; 15 repeated runs passed. Manual Tk checks stay NOT VERIFIED. |

## Stage 8 decisions: limits and diagnostics (§10, §14 scenario 10)

| ID | Topic | Decision |
|----|-------|----------|
| Q160 | Converter codes | Keep all 24 `C_*` codes as converter report entries (not browser errors). They were introduced in Stage 7 and added to this decision log in Stage 8 (see the table below). |
| Q161 | Chunk lines | Approved: the existing 4,096-byte cap per chunk-size and trailer line, enforced with `E_HTTP_FRAMING`. |
| Q162 | Spec codes | Add table rows for `E_UNKNOWN_TAG`, `E_LIMIT`, and `DENY_NO_GRANT`. |
| Q163 | Shared limits | `html598/limits.py` is the single source. Limits with different purposes keep separate names even when their values match. Verify shared imports and boundary behavior; integer object identity is insufficient evidence. |
| Q164 | Registry | `html598/diagnostics.py` registry; `docs/DIAGNOSTICS.md` is generated from it; tests check that every code used is registered and documented and every registered code is used. |
| Q165 | Exposure | Check each code where it is exposed: UI (status bar, error page, page text), CLI (stderr), converter report, or log. |
| Q166 | Limit matrix | Reuse existing tests and fill the gaps. The deadline cases are labelled below (4.9 s) and over (5.1 s), plus an exact 5.0 s fake-clock case that documents the existing cutoff behavior. For attributes, keep the Q64 evidence. |
| Q167 | Early checks | Approved, including for images: check the remaining budget before fetching and reject an oversized declared length before reading the body. |
| Q168 | Scenario 10 | Approved: evidence table in the Stage 8 report. |

## Documented behavior (Q166): the request deadline cutoff

The 5-second deadline is exclusive. `Deadline.remaining()` raises `E_TIMEOUT` when no time is left (`left <= 0`), and the reader checks it before and after every read. A response whose final read completes when exactly 5.0 s have elapsed is a timeout; 4.9 s passes; 5.1 s is a timeout. Tests: `test_limits.Boundaries.test_deadline_below`, `test_deadline_exactly`, `test_deadline_over`.

## Converter report codes (Q160: introduced in Stage 7, recorded in Stage 8)

These are report entries in the converter's JSON report, not browser errors.

| Code | Meaning |
|------|---------|
| `C_ATTRIBUTE_DROPPED` | Unsupported or invalid attribute dropped (counted per attribute name; includes presentational attributes, invalid `id`/`name`, `cap`). |
| `C_COLOR_NORMALIZED` | Named or `rgb()` color rewritten to `#RRGGBB`. |
| `C_CONTAINER_ADDED` | `li`/`tr`/`td`/`ul`/`table` added so the native parent has a valid container. |
| `C_CONTROL_MAPPED` | Form control mapped (submit/image/reset/button inputs to buttons; checkbox, radio, select, file to text; other input types to text inputs). |
| `C_DEPTH_FLATTENED` | Legacy nesting deeper than the converter headroom (56) flattened to text. |
| `C_DUPLICATE_ID` | Later duplicate ID removed; the first is kept. |
| `C_ELEMENT_MAPPED` | Element mapped to a native element (dl/dt/dd, sup/sub, figure, caption, block-in-inline to span, `a[name]` to id, ...). |
| `C_ELEMENT_UNWRAPPED` | Unsupported element unwrapped; its text and supported descendants kept. |
| `C_EMBED_REPLACED` | Embed (iframe, frame, object, video, ...) replaced by a visible placeholder. |
| `C_ENCODING` | Encoding actually used and its source (bom, override, meta, utf-8, windows-1252, html5lib). |
| `C_EVENT_ATTR_REMOVED` | Inline event attribute removed (name only, never the value). |
| `C_FALLBACK` | Fallback pass used (simplified, text-only, diagnostic). |
| `C_FORM_DESTINATION_REMOVED` | Legacy form `action`/`method` removed (URL without query). |
| `C_HIDDEN_INPUT_REMOVED` | Hidden input removed (no name or value). |
| `C_IMPORTANT_REMOVED` | `!important` stripped from the winning declaration. |
| `C_INPUT_TRUNCATED` | Legacy input over 4 MiB; only the first 4,194,304 bytes converted. |
| `C_OUTPUT_TRUNCATED` | Output truncated to the §10 limits (content with marker, or title at 1,024 characters). |
| `C_PARSER_FALLBACK` | Standard-library parser used; simpler error recovery. |
| `C_REFERENCE_DROPPED` | Fragment or label reference whose target cannot be preserved. |
| `C_SCRIPT_REMOVED` | Script element and its text removed (no body). |
| `C_STYLESHEET_REMOVED` | Style block or stylesheet link removed. |
| `C_STYLE_DECLARATION_REMOVED` | One unsupported, malformed, or overridden CSS declaration removed (property and reason only). |
| `C_TABLE_SPAN_REMOVED` | `colspan`/`rowspan` removed. |
| `C_URL_REMOVED` | URL stripped (executable, http, unsupported scheme, invalid https, query string, absolute path, outside the bundle, not an .h598 document, no converted counterpart, ...); label or alt kept. |

## Stage 8 baseline (owner review)

| Item | Record |
|------|--------|
| Baseline | 554 passing tests, zero skips; 31 §10 limit checks documented in `tests/TRACEABILITY.md` (at-limit and over-limit evidence per limit and component). |
| Converter wording | The over-4 MiB case is described as conversion of a bounded input prefix (the first 4,194,304 bytes) with a truncation report (`C_INPUT_TRUNCATED` plus a stderr notice). "Diagnostic page" is reserved for the fallback that actually emits `DIAGNOSTIC_PAGE` (`C_FALLBACK` with pass `diagnostic`). |
| Pending checks | Mac visual and trackpad checks, the counter by eye, live form POSTs, live image loading, and corpus pages in the Tk window stay NOT VERIFIED. |

## Stage 9 decisions: documentation and verification

| ID | Topic | Decision |
|----|-------|----------|
| Q52 | Benchmark | (a) Reproducible benchmark using the checked-in short and long fixtures; the saved Wikipedia snapshot may be an additional case. `docs/BENCHMARK.md` records fixture sizes, run count, and median timings, measured separately for parsing, hashing, authorization, rendering, and transport. RecordingTransport timings are labelled simulated (§14 "Performance validation"). |
| Q169 | WBE checkout | (a) `tools/fetch_wbe.sh` clones the book repository into `vendor/wbe` at the SHA in `vendor/WBE_PIN`; `vendor/wbe/` is git-ignored; `vendor/WBE_PIN` is part of the intended commit. If an existing checkout has the wrong SHA, the script reports the mismatch and stops before changing it. Updated by Q180: the script is now `tools/fetch_wbe.py`. |
| Q170 | Dev setup | `.python-version` with `3.12.13`; `requirements-dev.txt` with the base, converter, and JS requirements plus `coverage==7.18.0`. With `patch = subprocess`, run `coverage combine` after the test run and before `coverage report -m`. |
| Q171 | Wording | Q46 is edited directly to "bounded input prefix with a truncation report"; the test is renamed `test_oversize_input_prefix_and_truncation_report` and both traceability rows updated. This clarifies the existing behavior. |
| Q172 | Tools | `tools/gen_traceability.py` with documented inputs regenerates the matrix without `/tmp` files. Mutation scripts stay out of the repository. |
| Process | DESIGN.md | `docs/DESIGN.md` diffs (§14 Result column, Appendix A) are sent for approval before they are applied. The fresh-copy result is reported separately; the true clean-clone run stays NOT VERIFIED until there is an approved commit to clone. |
| R9-1 | `.coveragerc` | `[run] source = html598, converter`, `branch = True`, `patch = subprocess`. No explicit `parallel = True`: the coverage 7.18 configuration reference says "The `subprocess` patch sets parallel = True and will require combining data files before reporting." |
| R9-2 | `coverage combine` "skipped 12" | Observed fact, not a decision: coverage skips a data file whose content hash matches one already combined (`DataFileClassifier.classify` in `coverage/data.py`). An isolated rerun had 56 per-process files with 44 distinct arc sets and 12 duplicates, which matches "Combined 44 files, skipped 12". No measurement is lost. |

## Stage 9 coverage questions (answered by the owner)

Baseline before these changes: 562 tests passing, 95.69% statement coverage, 92.45% branch coverage.

| ID | Question | Decision |
|----|----------|----------|
| Q173 | Dead code found by coverage: `converter/repair.py` `depth_ok` (lines 198-206) and `html598/session.py` `submit_input` (lines 221-225). | (a) Remove both after confirming neither has a caller or a documented API contract. Confirmed: a search of the repository (excluding `.venv`, `vendor`, `realworld`, `__pycache__`) found only the definitions and this table; neither name is in `converter.__all__`, `docs/DESIGN.md`, `README.md` or the dynamic lookups in `tests/test_limits.py`. Both removed. |
| Q174 | Which uncovered, reachable lines get new tests? | (a), with an addition: focused tests for the spec-linked gaps in converter repair (Q14/Q150 interactive unwrap, nested `form`, §7 structural wrapping), form submission (Q15 inert outside a form, nested-button form walk, non-submit refusals) and HTTP interim responses. Also cover Q138 by injecting a harmless host error and checking that JavaScript receives only the browser-owned message. Every other reachable gap stays marked UNTESTED. |
| Q175 | Lines that appear unreachable by construction. | (a) They stay in the coverage totals. `docs/COVERAGE.md` explains why each appears unreachable and labels that judgment as unproven. |
| Q176 | Where the coverage result is recorded. | (a) `docs/COVERAGE.md` with the commands, totals and the gap table, without duplicated rows. |

### Defects found by the Q174 tests (fixed under TDD)

| ID | Finding | Fix |
|----|---------|-----|
| R9-3 | §7 "Links and buttons exclude interactive descendants" and "Forms cannot nest": `repair()` checked only the ancestors above the parent, not the parent itself. A direct child (`<a><button>`, `<button><input>`, `<a><textarea>`, `<a><label>`, `<form><form>` with the stdlib parser) reached the native parser, failed with `E_NESTING`, and the page fell back to the "simplified" pass. Deeper descendants were already unwrapped. | The check uses `ancestors | {el.tag}`. The new `tests.test_converter.Repair` tests failed before the fix (9 failures, all `'simplified' != 'none'`) and pass after it. |
| R9-4 | Q28 "Enter in textarea inserts a newline": `Session.submit_element` refused non-submit buttons and non-text inputs but passed any other element (for example a `textarea`) to the broker, which sent the POST. The Tk window binds Enter only on `input` and `password` controls, so this was reachable only through the session API. | `submit_element` refuses every element other than a submit `button` or a text/password `input`. `test_textarea_enter_does_not_submit` failed before the fix (`Status(ok=True ...) is not None`) and passes after it. |

### Benchmark inputs (Q52 implementation detail)

| ID | Topic | Choice |
|----|-------|--------|
| R9-5 | Q52 "the checked-in short and long fixtures" | No long legacy fixture was checked in, so `tools/benchmark.py` builds the long article in memory from the checked-in `tests/legacy/ordinary_article.html` by repeating its `<main>` content until the converted page reaches about 8,000 nodes (64 copies, 6,739 nodes, 57,978 output bytes), below the 10,000-node limit so it is not truncated. The short case is `ordinary_article.html` itself. The optional snapshot is `realworld/02-wikipedia-browser.html` rather than the "HTML" article (`01-wikipedia-html`), because the latter reaches the node cap and is truncated, so its timings would describe a truncated page. Hashing and authorization do not depend on the page and are measured once each. Flagged for owner review in the Stage 9 report. |

## Stage 9 question Q177 (answered by the owner)

| ID | Question | Decision |
|----|----------|----------|
| Q177 | HTTP interim (1xx) responses. Q119 said "others `E_HTTP_STATUS`", but `read_response` raised `E_HTTP_FRAMING` "unexpected interim response" for any status below 200. RFC 9110 §15.2: "A client MUST be able to parse one or more 1xx responses received prior to a final response, even if the client does not expect one. A user agent MAY ignore unexpected 1xx responses." | (a) Parse and skip well-formed interim 1xx responses without acting on their headers. All interim and final status lines and headers count toward one 64 KiB cap (Q114), and the same 5-second request deadline (Q113) applies throughout. `101 Switching Protocols` is rejected with `E_HTTP_STATUS` and the connection is closed. A malformed interim response is `E_HTTP_FRAMING`. Q119's status rules apply to the final response. Tests: `tests.test_http.InterimResponses` (6) and `LiveTransportChecks.test_101_closes_connection`; they failed before the change (4 failures, 5 errors) and pass after it. A scratch-copy mutation check (101 treated as interim, cap reset per head, leftover bytes dropped, interim headers kept) made each targeted test fail. |

## Windows and Linux support

Owner requirement (changed): native support on Windows, Linux and macOS, with the same features and security protections on all three. Q179-Q182 approved as option (a); Q178 needs a design proposal before implementation. Setup instructions for each OS; fresh-clone test results and a Tk smoke test reported per platform, with platform-specific skips and OS versions.

Owner request: the project must reproduce on Windows (the professor's system), Linux and macOS. Findings from a read-only scan of the code: `html598/bundle.py` uses `os.O_DIRECTORY`, `os.O_NOFOLLOW`, `os.O_NONBLOCK` and `os.open(..., dir_fd=...)`, none of which exist on Windows; the repository has no `.gitattributes`, and Git for Windows usually checks files out with CRLF line endings, which would change the bytes of `examples/counter.js` and break its approved SHA-256; the setup uses `sh tools/fetch_wbe.sh`, `source .venv/bin/activate` and `shasum`; tests create symlinks (Windows needs Developer Mode or admin rights), a FIFO (`os.mkfifo`, not on Windows), and call `sh` and `/dev/null`. DukPy 0.5.1 publishes `win_amd64` and Linux wheels for CPython 3.12.

| ID | Question | Options (recommendation first) |
|----|----------|--------------------------------|
| Q178 | How the bundle keeps symlink protection on Windows (Q123, Q126). | (a) Windows path: resolve the path, check each component with `os.lstat` and reject symlinks and junctions (reparse points), open the file, then compare `os.fstat` of the open file with the checked `lstat` (same volume and file index) so a swap between check and open is detected; document the remaining narrow race. POSIX keeps the current `O_NOFOLLOW`/`dir_fd` path unchanged. (b) Use the Win32 `CreateFileW` API through `ctypes` with `FILE_FLAG_OPEN_REPARSE_POINT` on each component (closer to `O_NOFOLLOW`, more code). (c) Support Windows only through WSL. |
| Q179 | Line endings. | (a) Add `.gitattributes` that checks out every text file with LF and marks images and keys binary, so file bytes and digests are identical on every OS. (b) Leave Git defaults and document `core.autocrlf=false`. |
| Q180 | Setup commands. | (a) Replace `tools/fetch_wbe.sh` with a cross-platform `tools/fetch_wbe.py` (same pin check and stop-on-mismatch behaviour) and give the README separate macOS/Linux and Windows PowerShell steps. (b) Keep the shell script and require Git Bash on Windows. |
| Q181 | Tests that need symlinks or FIFOs on Windows, given the "0 skips" acceptance rule. | (a) Keep the POSIX tests; add Windows tests for the Q178 checks (junctions need no special rights); skip a symlink test on Windows only when the OS refuses to create symlinks, and report every skip. (b) Require Developer Mode on Windows so symlink tests run. |
| Q182 | How Windows and Linux are verified (no Windows machine is available here). | (a) A GitHub Actions workflow running the README steps and the suite on `windows-latest`, `ubuntu-latest` (with `xvfb-run` for the Tk tests) and `macos-latest`; the owner commits and pushes it; each OS stays NOT VERIFIED until its job passes. (b) The professor or owner runs the steps on their own machines. |

### Q179-Q182 implementation (owner approved option (a))

| ID | Change |
|----|--------|
| R9-6 | Q179: `.gitattributes` stores and checks out text with LF; `examples/`, `tests/legacy/`, `tests/pages/` and `tests/certs/` are never converted; images are binary. `tests.test_portability.LineEndings` checks the attributes and that `examples/counter.js` matches its policy digest. |
| R9-7 | Q180: `tools/fetch_wbe.py` replaces `tools/fetch_wbe.sh` with the same pin check and stop-on-mismatch behaviour (the five `FetchWbe` tests now run the Python script; the existing-checkout test uses a local `git clone --shared` instead of a symlink). `tools/demo_setup.py` replaces the README's `rm`/`cp`/`printf`/`shasum` demo commands and writes the git-ignored `demo-out/`. The README has macOS/Linux and Windows PowerShell setup. |
| R9-8 | Found by the new source rule: 79 text-mode `open()` and `subprocess` calls in `tools/` and `tests/` relied on the platform default encoding (the ANSI code page on Windows). All now pass `encoding="utf-8"`; text writes also pass `newline=""` so file sizes do not change on Windows. `tests.test_portability.SourceRules` keeps it that way and rejects `sh` and `/dev/null` in Python code. |
| R9-9 | The `python -m html598` and `python -m converter` entry points write stdout and stderr as UTF-8 (`errors="backslashreplace"`), so messages are the same bytes when Windows redirects them with a legacy code page. `tests.test_portability.CliOutput` simulates that with `PYTHONIOENCODING=cp1252`; both tests failed before the change. |
| R9-10 | Q181: test symlinks go through `tests.helpers.symlink`, which passes `target_is_directory` and skips the test only when Windows refuses symlink creation (`ERROR_PRIVILEGE_NOT_HELD`, 1314), with that reason in the run. The FIFO check moved to `test_fifo_rejected`, skipped on Windows only ("Windows has no FIFOs"); the Windows equivalents come with Q178. |
| R9-11 | Q182: `.github/workflows/ci.yml` runs the README setup, the full suite and `tools/tk_smoke.py` on `windows-latest` (with `core.autocrlf=true`), `ubuntu-latest` (under `xvfb-run`) and `macos-latest`, prints the OS version, lists skipped tests and uploads the log. Actions are pinned to commit SHAs; the token is read-only. `tools/tk_smoke.py` opens the counter page in the real Tk window, clicks "Add one" and checks 0 then 1. |

### Q178 design: Windows file opening (owner approved; implemented, see R9-12 to R9-14)

The protections to keep, as on POSIX today (§8, §9, Q106, Q123, Q126): (1) the target must resolve inside the bundle; (2) the file is opened from the bundle directory fixed at startup, component by component, and a symlink or other link created after resolution is never followed; (3) only regular files are read; (4) the same paths are accepted and rejected on every OS.

Proposed design, `html598/winfs.py` used by `Bundle` only on Windows (POSIX keeps the current `O_NOFOLLOW`/`dir_fd` code unchanged):

1. **Pinned root.** At startup open the bundle directory with `CreateFileW(FILE_FLAG_BACKUP_SEMANTICS | FILE_FLAG_OPEN_REPARSE_POINT)` and share mode read/write without `FILE_SHARE_DELETE`, so the directory cannot be renamed or deleted while the browser runs (the Windows counterpart of the POSIX root descriptor). Reject the root if it is itself a reparse point after resolution, and record its volume serial number and 128-bit file ID (`GetFileInformationByHandleEx(FileIdInfo)`).
2. **Relative, no-follow opens.** Open each path component relative to the parent directory handle with `NtCreateFile`, passing the parent handle as `RootDirectory` in `OBJECT_ATTRIBUTES` (the counterpart of `openat(dir_fd)`) and `FILE_OPEN_REPARSE_POINT` (the counterpart of `O_NOFOLLOW`: a symlink, junction or mount point is opened as itself, not followed). Directories use `FILE_DIRECTORY_FILE`, the last component `FILE_NON_DIRECTORY_FILE`; share mode never includes `FILE_SHARE_DELETE`, so no opened component can be renamed or replaced while the walk holds it.
3. **Checks on every handle.** `GetFileInformationByHandleEx(FileAttributeTagInfo)`: any `FILE_ATTRIBUTE_REPARSE_POINT` → `DENY_PATH` (covers symlinks, junctions, mount points and other reparse types). The last component must be a disk file (`GetFileType == FILE_TYPE_DISK`, not a directory) → otherwise `DENY_PATH`. At each read, the root handle's file ID is compared with the recorded one.
4. **Reading.** The file is read through its handle (`msvcrt.open_osfhandle` + `os.read`), at most `limit + 1` bytes as today; all handles are closed in `finally`. OS error text never reaches messages (Q138); `ERROR_FILE_NOT_FOUND`/`ERROR_PATH_NOT_FOUND` → `E_NOT_FOUND`, everything else → `DENY_PATH`.
5. **Same path rules on every OS.** Windows path syntax that could name something other than the intended file is rejected in `Bundle.resolve`, policy bundle paths and converter references on all three systems, so a bundle that works on one OS works on the others: `:` (drive letters, alternate data streams), reserved device names (`CON`, `PRN`, `AUX`, `NUL`, `COM1`-`COM9`, `LPT1`-`LPT9`, with any extension), components ending in a dot or space, and the characters `< > " | ? *`. This is a small behaviour change on macOS and Linux (such names become `DENY_PATH`). `os.path.commonpath` raising `ValueError` for paths on different drives is caught and reported as `DENY_PATH`.
6. **Resolution step.** `os.path.realpath` (Python 3.12 resolves symlinks and junctions on Windows and returns the stored case) stays as the first, path-level check; the identity used for policy lookup is taken from the resolved path with `/` separators, as today.
7. **Tests (Windows-only, run in CI).** Junctions (created with `_winapi.CreateJunction`, no special rights) pointing outside the bundle, created before and after resolution; a junction swapped in for a directory between `resolve` and `read`; a directory named `x.h598`; reserved device names; alternate data streams; root renamed while open (must fail); file symlinks when Windows allows them (otherwise skipped with the R9-10 reason). The new path rules (step 5) get cross-platform tests.

Remaining limits, documented rather than hidden: hard links to files outside the bundle are not detected (the same as on POSIX today); the design relies on documented Win32/NT semantics that are verified only by the CI tests, not by a proof.

Alternatives considered: (a') `os.lstat` checks plus comparing `os.fstat` with `os.lstat` file IDs, using only the standard library, has a check-to-use race when a parent directory is swapped between checks, so it does not give the POSIX guarantee; (c) WSL-only support does not meet the native-support requirement.

### Q178 implementation

| ID | Change |
|----|--------|
| R9-12 | `html598/winfs.py` implements steps 2-4: each component is opened with `NtCreateFile` relative to the parent handle with `FILE_OPEN_REPARSE_POINT`; any reparse point, a directory as the last component, or a non-disk file is `DENY_PATH`; the file is read through its handle, at most `limit + 1` bytes. `html598/bundle.py` uses it only on Windows; the POSIX code is unchanged. |
| R9-13 | Owner decision (revised): the original Q178 steps 1-2 stand. The Windows bundle folder handle is opened when the session first uses the bundle, held for the whole session without delete sharing, and used as the starting point of every local read; component handles do not grant delete sharing either. `Bundle.close()` releases it and is idempotent; `Session.close()` (also a context manager) closes the bundle; the Tk window's `close()`, the `python -m html598` run, `tools/tk_smoke.py` and `tools/benchmark.py` close their sessions; every test session is created through `tests.helpers.new_session`, which registers `session.close` as a test cleanup, so cleanup can delete the folder. While a session holds the folder, Windows refuses to rename or delete it (`test_root_fixed_at_startup`, `WindowsLinks.test_root_cannot_be_replaced_while_open`); POSIX keeps reading the original directory through its descriptor. An earlier draft that reopened the root on each read and compared file IDs was not adopted. |
| R9-14 | Step 5: `html598/paths.py` rejects non-portable names on every OS in bundle references and identities (`DENY_PATH`), policy paths (`E_POLICY_PATH`) and converter local references (`C_URL_REMOVED`, reason "not a portable file name"); `inside()` treats paths on different drives as outside. Tests: `test_bundle` `test_windows_unsafe_names_rejected_on_every_os` and `test_similar_ordinary_names_allowed`, `test_policy` path rules, `test_converter` `test_windows_unsafe_local_names_removed`; all failed before the change. Windows-only tests: `tests.test_bundle.WindowsLinks` (6: junction escape, in-bundle junction, directory swapped for a junction after resolution, junction as the last component, directory named like a document, root replaced by a junction); the existing symlink-swap tests also run on Windows through `tests.helpers.symlink`. |
| R9-15 | Owner approved. Q181 acceptance change: the checklist item "0 skips" now reads "no skips other than the platform-specific ones in `docs/PLATFORMS.md`"; `tools/gen_traceability.py` fails the item for any other skip reason. On macOS and Linux the 6 `WindowsLinks` tests are skipped; on Windows `test_fifo_rejected` is skipped. |
| R9-16 | Defect found while adding `Session.close`: after `Bundle.close()`, the POSIX `read()` called `os.open(..., dir_fd=None)`, which opens relative to the current working directory instead of the bundle. A closed bundle now refuses every read with `DENY_PATH` (`test_close_releases_folder` failed before the fix with `E_NOT_FOUND`). |
| R9-17 | First GitHub Actions run (`ab001ad`, run 48690711323): Linux x86-64 and macOS passed; Windows failed with 12 errors, all in test cleanup, none in assertions. (1) 11 `tests.test_tk_render.TkPainter` tests closed the window with `window.destroy()`, so the session kept the bundle folder open (R9-13) and the temporary folder could not be deleted (WinError 32); `tearDown` now calls `b.close()`. (2) `FetchWbe.test_wrong_sha_stops_without_changes` could not delete Git's read-only object files (WinError 5); temporary Git repositories are now removed with `tests.helpers.rmtree_git_repo`, which retries only a `PermissionError` on a read-only file inside a `.git` directory and raises every other error (`tests.test_portability.GitRepoCleanup`, 4 tests, failed first). Cleanups added this stage that ignored errors now raise them. (3) The Windows CI job is split into setup, suite, approved-script and Tk smoke-test steps; the last two run whenever setup succeeded, and any failing step still fails the job. |
| R9-18 | External review of `5f41159` (owner-relayed). Fixed under TDD; each fix's test failed first, and a scratch-copy mutation check undoing each fix (8 mutations) made its test fail. (1) Parser: a `px` value with more than 4,300 digits reached `int()` and raised `ValueError`; `px` values now allow at most 4 digits, so overlong values are `E_STYLE`. (2) Converter (Q44): a hard link from output or report to the input (or to each other) was not a collision and the write truncated the input; existing paths are now also compared with `os.path.samefile`. (3) Images (§10, Q124): queued background requests did not count toward the 16 MiB navigation budget; each queued request now reserves its byte limit, and `complete()` replaces the reservation with the bytes actually read (also on failure). (4) Layout (Q125, Q127): an empty inline element with an `id`, such as a converted `<a name="target"></a>`, had no scroll position; it now records the top of its line as its position, without drawing anything or changing spacing or click regions. (5) HTTP (Q161): a chunk-size or trailer line over 4,096 bytes passed when its CRLF arrived in the same read; the complete line is now checked. Found while checking (1): a Content-Length with more than 4,300 digits raised `ValueError`; Content-Length now allows at most 18 digits (`E_HTTP_FRAMING` otherwise). (6) Policy: an escaped lone surrogate in a policy path raised `UnicodeEncodeError`; `html598/paths.py` now rejects lone surrogates in every bundle path (`E_POLICY_PATH` in policies, `DENY_PATH` for pages, a removed reference in the converter). Docs: the README sentence "runs with no skips" now names the documented platform-specific skips. |
| R9-19 | Verification and a documented limit. Run 48729489078 on commit `4be38b3` passed on Windows Server 2025 x86-64 (Tk 8.6.12), Ubuntu 26.04.1 x86-64 and macOS 26.7.2 ARM64 (Tk 9.0.4): 625 tests each, 0 failures or errors, only the documented skips, the approved script loaded and the Tk counter went from 0 to 1, so the R9-18 fixes are verified on all three; the `5f41159` results stay recorded as they were. Documented limit (owner-relayed review): to detect an oversized body, the HTTP and bundle readers read at most `limit + 1` bytes (R2), while a queued image request reserves `limit`. The bytes counted toward the 16 MiB navigation budget can therefore exceed it by at most one byte per oversized response, and that response is rejected. The budget is not changed to reserve the extra byte, because that would stop eight full 2 MiB images from fitting in 16 MiB. |
| R9-20 | Second review (owner-relayed). (1) A `Set-Cookie` field within the 4 KiB cap with a 4,000-digit `Max-Age` made the expiry arithmetic raise `OverflowError` on the approved form-response path (`Broker.submit_form` -> `CookieJar.store`). `Max-Age` is now bounded before `int()` (more than 12 digits means the cap, or deletion if negative) and clamped to `limits.COOKIE_MAX_AGE_SECONDS` = 400 days, the RFC 6265bis cookie lifetime cap; the jar is in memory per run, so the cap does not shorten any session. Tests: `test_cookies.Expiry` `test_huge_max_age_capped`, `test_max_age_at_and_over_cap`, `test_max_age_digit_bound_before_int`, and the full broker path `test_broker.FormResponses.test_huge_max_age_in_form_response`; they failed first, and a scratch-copy mutation check (no digit bound, no clamp) made them fail. The cap is pinned in `test_limits` and has a §10 matrix row. (2) The README converter example wrote to `demo-out/` without creating it; the block now starts with `python tools/demo_setup.py`, and `tests.test_portability.ReadmeExamples` checks every README block that uses `demo-out/`. |
| R9-21 | Third review (owner-relayed): the R9-20 digit bound counted leading zeros, so `Max-Age=0000000000000` (13 zeros) was treated as a huge age and stored the cookie for 400 days, while `Max-Age=0` deletes it; a server ending a session with the padded value would not clear it. A zero-padded small value (`000000000000060`) was also capped instead of meaning 60 seconds. Leading zeros are now stripped before the bound and only the significant digits are converted, which also keeps a zero-padded value of any length below `int()`'s digit limit. Test: `test_cookies.Expiry.test_zero_padded_max_age` (13 and 4,000 zeros delete, `-` padded zeros delete, padded 60 means 60 s); it failed first, and a scratch-copy mutation (leading zeros counted again) made it fail. This does not affect form grants. |

## Stage 9 question Q183 (answered by the owner)

| ID | Question | Decision |
|----|----------|----------|
| Q183 | Clicking a label whose `for` names a button did nothing (painted buttons have no Tk widget to focus). | (a) HTML 5.98 rule: a real click on a label whose `for` names a button performs that button's click action, through the same handler as clicking the button. A `type="submit"` button submits its form with a fresh, single-use activation and the broker still requires a valid grant (Q28, Q115, Q116); any other button fires its approved `click` callbacks. A label for an input or textarea still focuses it (Q88). Tests: `tests.test_tk_broker.FormsInWindow` `test_label_click_submits_approved_form` (one POST per label click), `test_label_click_denied_submit_sends_nothing` (`DENY_FIELDS`), `test_label_for_field_still_focuses`, and `tests.test_tk_script.LabelForButton.test_label_click_fires_button_callback`; the three new behaviours failed first, and a scratch-copy mutation check (labels ignore buttons; one activation reused across clicks) made them fail. |

## Owner verification

| Item | Result |
|------|--------|
| Stage 3 manual checks | Not performed: the reviewer's workspace runs Linux and did not contain the Stage 3 demo. The Mac visual check and the trackpad check stay NOT VERIFIED. Screenshots can confirm layout and image rendering; trackpad scrolling needs a separate hands-on check. |
| Stage 1 manual checks: `python -m tkinter`, `python -m html598 tests/pages/minimal.h598`, converted `ordinary_simple.html` in the window, `python -m unittest discover -v` | Owner reported all worked correctly; words looked normal (no overlap or large gaps). |

## Stage 0 questions: resolution

Every question asked in the Stage 0 reply has been answered. The rows below point to the decision entries (updated in Stage 9; this section previously listed them as pending).

| Stage 0 question | Topic | Answered in |
|---|---|---|
| Q22 | Policy schema | Q22 |
| Q23 | Grant ID scope | Q23 |
| Q24 | Bundle credentials | Q24 |
| Q25 | Canonical duplicates, fragments | Q25 |
| Q26 | Scripts on network documents | Q26 |
| Q27 | POST encoding | Q27 |
| Q28 | Submission count, Enter | Q28 |
| Q29 | Cross-origin credential test path | Q29 |
| Q30 | Cookie parsing | Q30 |
| Q31 | Behavior without --network | Q31 |
| Q32 | Image response checks | Q32 |
| Q33 | Media type parsing | Q33 |
| Q34 | Link direction | Q34 |
| Q35 | URL edge cases | Q35a, Q35b, Q35c, Q35d, Q35e, Q35f |
| Q36 | Default styles | Q56, Q66, Q67, Q68, Q73 |
| Q37 | Event names, callbacks | Q37 |
| Q38 | setText targets | Q38 |
| Q39 | Host API errors | Q39, Q138 |
| Q40 | Script execution model | Q40 |
| Q42 | Mock behavior | Q42 |
| Q43 | Engine default | Q43 |
| Q44 | Converter CLI and report | Q55, Q44, Q146 |
| Q45 | Encoding detection | Q45 |
| Q46 | Oversize legacy input | Q46 |
| Q47 | Placeholder text | Q47 |
| Q48 | Submit label, input types | Q48 |
| Q49 | Named colors, CSS | Q49 |
| Q50 | Legacy forms | Q50 |
| Q51 | .html links | Q51 |
| Q52 | Benchmark scope | Q52 |
| Q53 | Diagnostic code list | Q53 |

## New questions raised during Stage 1

| ID | Spec text (quoted) | Options | Status |
|----|--------------------|---------|--------|
| Q54 | §9 "Its headless mode uses the same layout as the Tk painter." §11 "which the tests inspect without opening a window." | (a) Layout uses fixed deterministic text metrics in both headless and Tk, so commands are identical by construction and tests need no display; real glyphs may be narrower or wider than the estimate. (b) Layout uses Tk font metrics in both, so `--dump` needs a Tk interpreter (withdrawn root, no visible window) and results vary by platform fonts. (c) Pluggable measurer, (a) for tests and (b) for the window, which breaks "same commands". | Decided (a). Advance = 0.6 × font size per character, line height = 1.25 × font size (upstream lab3 factor). |
| Q55 | §13 converter CLI is not specified (same as Q44). | See Q44. | Decided. No report yet (report is Stage 7). |
| Q56 | §11 default styles not specified (same as Q36). | See Q36. | Decided: headings bold and larger (implemented in Stage 3, renderer). |

## Questions raised during Stage 2 (answered)

| ID | Spec text (quoted) | Decision |
|----|--------------------|----------|
| Q57 | §10 "depth 64"; Q21 "Root depth is 1." | Keep current behavior. Only elements count toward depth, with the root at depth 1. Retained text still counts toward the 10,000-node limit. |
| Q58 | §7 "for identifies a control." | (b) A label's `for` may point to an `input`, `textarea`, or `button`. Any other target is `E_REFERENCE`. |
| Q59 | Q14 banned only `input` inside `label`. | (a) A label cannot contain an `input`, `textarea`, or `button` at any depth (`E_NESTING`). |
| Q60 | Q20 style grammar | Keep current behavior. `color:#000000` (no space) is allowed. Empty and whitespace-only style values are rejected (`E_STYLE`). |
| Q61 | §7 "a contained bundle path"; Q18 syntax-only parser check | Local bundle paths are relative to the current document. At navigation or load time, reject a leading `/` and query strings. Allow `..` only when the resolved target stays inside the bundle. (Parser unchanged; enforced in Stage 5.) |
| Q62 | Q11 covered CRLF only | Confirmed. Normalize both CRLF and lone CR to LF before parsing. |
| Q63 | §7 input/textarea `name` has no value rule | When present, `name` follows the same syntax and 64-character limit as `id` and `cap` (`E_ATTR_VALUE`). The attribute remains optional. |
| Q64 | §10 "16 attributes per element"; the largest allowlisted set is 8 | Boundary evidence accepted: the largest valid attribute set passes, 16 distinct attributes including unknown names yield `E_UNKNOWN_ATTR`, and 17 yield `E_LIMIT`. |

## Document review (Stage 2 close)

| Item | Result |
|------|--------|
| `docs/DESIGN.md` list numbering in §5, the §9 walkthrough, and Appendix A | Fixed: the .docx paragraphs carry their own "N.<tab>" text, which the converter had doubled ("1. 1."). 12 items corrected. |
| Figure path | The file beside DESIGN.md is `docs/figure1.png` (PNG, 2691 x 2441, extracted from the .docx). The link `figure1.png` matches it. No `.webp` exists in the repository. |
| Code fence languages | Restored: `json` (policy), `ebnf` (grammar), `html` (document example), `javascript` (counter). |

## Diagnostic codes

Codes named by the spec (§10): `E_UNKNOWN_TAG`, `E_LIMIT`, `DENY_NO_GRANT`.

Proposed additions (listed before use, owner approval pending):

| Code | Used for | Stage |
|------|----------|-------|
| `E_UNKNOWN_TAG` | Element not in the §7 allowlist (spec code, §10). | 2 |
| `E_LIMIT` | §10 limits (spec code): native document 1 MiB (parser, bundle reader, network navigation), nodes 10,000, depth 64, attributes 16 (parser); text update 16 KiB and node limit (host API); script 256 KiB / total 1 MiB (script loader); image 2 MiB and budgets (image loader); response body limits (HTTP client). | 2-6 |
| `DENY_NO_GRANT` | Form without an installed grant matching its `cap` (spec code, §10, Q115). | 5 |
| `E_SYNTAX` | Grammar violations of §7: mismatched or unclosed tags, content outside the single root, malformed tags, comments/DOCTYPE, BOM, invalid UTF-8, bare `&`, raw `<` in attribute values. | 1 (approved) |
| `E_VERSION` | Root `version` missing or not `5.98` (§7, Q8). | 2 |
| `E_UNKNOWN_ATTR` | Attribute not in the §7 allowlist for that element. | 2 |
| `E_DUPLICATE_ATTR` | Same attribute twice on one element (§7 "rejects ... duplicate attributes"). | 2 |
| `E_DUPLICATE_ID` | Same `id` on two elements (§7, §8). | 2 |
| `E_DUPLICATE_CAP` | Same `cap` on two forms (§7 "must be unique among forms", §8). | 2 |
| `E_ATTR_VALUE` | Attribute value outside its §7 rule (id/cap/name syntax, input/button `type`, including `type="hidden"`, img dimensions). | 2 |
| `E_STYLE` | `style` declaration outside the §7 property/value rules (Q20). | 2 |
| `E_NESTING` | Content-model violation (§7 "Nesting", Q13–Q14), void element with children, wrong self-closing form. | 2 |
| `E_URL` | `href`/`src` outside §7 forms: not a fragment, relative bundle path, or HTTPS URL; executable schemes. | 2 |
| `E_REFERENCE` | `for` or same-document `#fragment` naming no target (Q17), or `for` naming a non-control (Q58). | 2 |
| `E_POLICY_JSON` | Policy file is not UTF-8, has a BOM, or is not strict JSON (Q105). | 4 |
| `E_POLICY_KEY` | Unknown, duplicate, missing, or conflicting key (Q22). | 4 |
| `E_POLICY_VALUE` | Unsupported value or type, including a URL that fails canonicalization (Q22, Q99). | 4 |
| `E_POLICY_DUPLICATE` | Duplicate document entries, grant IDs, or two grants for one form (Q23, Q25, Q101). | 4 |
| `E_POLICY_CREDENTIALS` | Cross-origin or bundle grant requesting credentials (Q24, Q102). | 4 |
| `E_POLICY_PATH` | Bundle path invalid or resolving outside the bundle, including through symlinks; missing bundle root (Q103, Q104, Q106). | 4 |
| `E_POLICY_LIMIT` | Policy file over 1 MiB or nested too deeply (Q105). | 4 |
| `DENY_FORM_BINDING` | Grant ID matches the form's `cap` but the grant's form ID does not match (Q115). | 5 |
| `DENY_FIELDS` | Unnamed, duplicate, unlisted, or missing form field (Q116). | 5 |
| `DENY_REDIRECT` | 3xx response; not followed (§8, Q119). | 5 |
| `DENY_NETWORK_DISABLED` | Network request without `--network` (Q31). | 5 |
| `DENY_NOT_PUBLIC` | Resolved address is not public IPv4 (Q110). | 5 |
| `DENY_PATH` | Bundle path outside the root, with a leading `/`, `?`, or `#`, or not a regular file (Q123, Q126). | 5 |
| `DENY_EXTENSION` | Local navigation target is not `.h598` (§9, Q126). | 5 |
| `E_MEDIA_TYPE` | Missing or wrong network document media type; shown with the conversion hint (§9, Q33). | 5 |
| `E_HTTP_STATUS` | Unexpected HTTP status of the final response (Q32, Q33, Q119), or `101 Switching Protocols` (Q177). | 5 |
| `E_HTTP_FRAMING` | Malformed response framing (including a malformed interim response, Q177), unsupported encoding, header cap exceeded (Q111, Q114; interim and final heads share the cap, Q177), or a chunk-size/trailer line over 4,096 bytes (Q161). | 5 |
| `E_TIMEOUT` | The 5-second request deadline passed (§10, Q113). | 5 |
| `E_TRANSPORT` | Connect, TLS, or I/O failure (Q110). | 5 |
| `E_NOT_FOUND` | Bundle document or image file does not exist (Q126 "missing file → browser error"). | 5 |
| `DENY_ACTIVATION` | Form submission without an unused user activation (§8 "A real click or Enter ... authorizes just one submission", Q28). | 5 |
| `DENY_CREDENTIALS` | Broker-time recheck: a credential grant whose document and URL are not the same HTTPS origin (Q117 defense in depth). | 5 |
| `IGNORED_IN_FLIGHT` | Outcome code (not an error): a form activation arrived while a submission was in flight and was ignored (Q28). | 5 |
| `E_INTEGRITY` | Approved script missing, changed (digest mismatch), or not strict UTF-8 (§8, Q133, Q135). | 6 |
| `E_SCRIPT` | Uncaught exception in top-level script code (§12, Q40). | 6 |
| `E_CALLBACK` | Uncaught exception in an approved callback (§12, §14 scenario 10). | 6 |
| `E_HOST_TARGET` | Host API call on an unknown ID or unsupported element (§12, Q37-Q39). | 6 |
| `E_HOST_ARGUMENT` | Bad event name, callback, or text argument (Q37, Q38). | 6 |
| `DENY_PASSWORD` | `ui.getValue` on a password field (§12). | 6 |
| `E_ENGINE_UNAVAILABLE` | DukPy selected but not installed (Q43). | 6 |
| `E_ENGINE_UNSUPPORTED` | The mock refused a script that is not the reference counter (Q42). | 6 |
| `E_LIMIT` | §10 limits: 1 MiB native document, 10,000 nodes, depth 64, 16 attributes per element. | 2 (spec code) |
