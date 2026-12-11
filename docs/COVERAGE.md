# Coverage record (Stage 9, Q170, Q173-Q182)

Measured with coverage 7.18.0 on uv CPython 3.12.13 (Tk 9.0.3), macOS, with
every requirement in `requirements-dev.txt` installed (so DukPy and html5lib
are present).

## Commands

`.coveragerc` measures `html598` and `converter` with `branch = True` and
`patch = subprocess`. The subprocess patch also sets `parallel = True`
(coverage 7.18 configuration reference), so the per-process data files are
combined before the report.

```
python -m coverage erase
python -m coverage run -m unittest discover
python -m coverage combine
python -m coverage report -m
```

On the latest run `combine` printed `Combined 51 files, skipped 17`. The skipped files are
byte-identical duplicates of files already combined (R9-2), so no
measurement is lost.

## Totals

| Run | Tests | Statements covered | Branches covered | Combined |
|-----|-------|--------------------|------------------|----------|
| Baseline (before Q173/Q174) | 562 OK | 3,750 / 3,919 = 95.69% | 1,396 / 1,510 = 92.45% (84 partial) | 94.79% |
| After Q173 removals and Q174 tests | 571 OK | 3,779 / 3,908 = 96.70% | 1,416 / 1,508 = 93.90% (74 partial) | 95.92% |
| Final (after Q177, traceability checklist and benchmark tools) | 584 OK | 3,788 / 3,915 = 96.76% | 1,420 / 1,510 = 94.04% (72 partial) | 96.00% |
| After Q178-Q182 (Windows support), macOS run | 614 OK (6 Windows-only skips) | 3,894 / 4,143 = 93.99% | 1,456 / 1,574 = 92.50% (78 partial) | 93.58% |
| After the R9-18 review fixes, macOS run | 625 OK (6 Windows-only skips) | 3,926 / 4,173 = 94.08% | 1,472 / 1,588 = 92.70% (76 partial) | 93.70% |
| After the R9-20 review fixes and Q183, macOS run | 634 OK (6 Windows-only skips) | 3,935 / 4,183 = 94.07% | 1,478 / 1,594 = 92.72% (76 partial) | 93.70% |
| After the R9-21 cookie fix, macOS run | 635 OK (6 Windows-only skips) | 3,936 / 4,184 = 94.07% | 1,478 / 1,594 = 92.72% (76 partial) | 93.70% |

Changes between the runs:

- Q173: removed `converter/repair.py` `depth_ok` and `html598/session.py`
  `submit_input`. Neither had a caller or a documented API contract.
- Q174: 9 new tests in `tests.test_converter.Repair` (4),
  `tests.test_broker.FormActivation` (4) and
  `tests.test_script.Errors.test_unexpected_host_error_is_browser_owned` (1).
  They found and fixed two defects, R9-3 (repair checked only the ancestors
  above the parent) and R9-4 (`submit_element` accepted a `textarea`).
- A stage-only mutation check (8 mutations of the fixed lines, run in a
  scratch copy outside the repository) made every targeted test fail; the
  unmutated copy passed.
- Q177 (a): `read_response` skips well-formed interim 1xx responses under one
  64 KiB header cap and the request deadline, and rejects `101` with
  `E_HTTP_STATUS`. 7 new tests (`tests.test_http.InterimResponses` and
  `LiveTransportChecks.test_101_closes_connection`); a scratch-copy mutation
  check of 4 mutations made each targeted test fail. The old line 198
  ("unexpected interim response") is gone.
- Q172 and Q52 added 6 tests for `tools/gen_traceability.py` and
  `tools/benchmark.py`. `tools/` is outside the measured source.
- `converter/mapper.py` line 338 (`a[name]` dropped) is now covered.
- Q178: `html598/winfs.py` and the Windows branches of `html598/bundle.py` run only on
  Windows, so the macOS totals fell; those lines are ENV below. `Bundle.close()`
  called twice is now covered (`test_close_releases_folder`).
- R9-18: the review-fix tests also cover a late image result for a key that is not
  pending and the trimming of trailing empty lines in layout.

## `coverage report -m` (final, macOS)

```
Name                     Stmts   Miss Branch BrPart  Cover   Missing
--------------------------------------------------------------------
converter/__init__.py      139      2     50      4    97%   86->76, 99->101, 119, 131
converter/__main__.py       63      0     14      1    99%   86->85
converter/css.py            61      3     32      2    95%   102, 106-108
converter/legacy.py        121      6     44      1    95%   80, 134-136, 159-160
converter/mapper.py        327     14    186     11    95%   103, 107, 125, 155-157, 171-172, 207->209, 223, 257-258, 314, 342, 387->390, 392
converter/repair.py        158      4     96      5    96%   16->18, 47, 61, 89->91, 109-110
converter/serialize.py      84      1     30      4    96%   80->112, 90->96, 96->99, 107
html598/__init__.py          0      0      0      0   100%
html598/__main__.py         59     12     20      4    75%   53-55, 68-76, 79->exit, 81->80
html598/broker.py          239      2     70      0    99%   278-279
html598/browser.py         204     17     74     12    88%   66, 70, 74->76, 79, 85->88, 89-90, 103-104, 107->111, 141-144, 165->exit, 187, 205, 206->exit, 215->219, 243, 248-250, 254
html598/bundle.py           95     19     32      4    80%   40-44, 55-57, 78, 97, 129-138
html598/controls.py         61      0     26      0   100%
html598/cookies.py         125      1     64      1    99%   66
html598/diagnostics.py      24      0      6      0   100%
html598/http.py            292     18     92      2    94%   112-113, 123, 278-283, 337, 346-349, 366, 368, 371-372
html598/ids.py               4      0      0      0   100%
html598/images.py          128      1     40      1    99%   95
html598/layout.py          614     17    210      8    96%   528, 553, 562, 567-568, 570, 578-587, 640->634, 758
html598/limits.py           31      0      0      0   100%
html598/painter.py          15      0     12      0   100%
html598/parser.py          240      0    134      0   100%
html598/paths.py            29      3     16      1    91%   22, 49-50
html598/policy.py          222      5     68      1    98%   81, 85-86, 92-93
html598/refs.py             34      0     20      0   100%
html598/schema.py           16      0      2      0   100%
html598/script.py          258      9     78      3    96%   105-106, 206-207, 233, 268, 273-274, 297
html598/session.py         192      8     58      5    95%   189, 197, 201->199, 216-217, 222-223, 225, 246
html598/style.py            32      0     12      0   100%
html598/tree.py             19      0      0      0   100%
html598/url.py             140      5     84      5    96%   127, 137, 144, 151, 181
html598/viewport.py          5      0      0      0   100%
html598/wbe.py              16      1      4      1    90%   19
html598/winfs.py           137    100     20      0    24%   42-43, 55-102, 127, 131-136, 140-146, 151-167, 171-173, 179-186, 190, 196-228
--------------------------------------------------------------------
TOTAL                     4184    248   1594     76    94%
```

## Gap table

Each uncovered statement line and each missing branch appears in exactly
one row. Statuses:

- **UNTESTED**: reachable code that no test runs. These stay as they are
  (Q174).
- **DEFENSIVE (unproven)**: the line appears unreachable for the reason
  given. The reason is a reading of the code, not a proof, so the line stays
  in the totals (Q175).
- **ENV**: needs something the macOS run does not have, such as Windows, a real
  Tk main loop, a trackpad, DNS, a missing optional dependency, or an older
  Tk.

| File | Lines | Branches | What it is | Status | Reason |
|------|-------|----------|------------|--------|--------|
| converter/\_\_init\_\_.py | 119 | 118->119 | Final paragraph flush in the text-only fallback | DEFENSIVE (unproven) | The root is not inline, so it pushes a closing break that is popped last and already flushes `current`. |
| converter/\_\_init\_\_.py | 131 | 130->131 | Unknown `parser=` value through the API | UNTESTED | The CLI restricts the choices; the API check has no test. |
| converter/\_\_init\_\_.py | | 86->76 | Simplified fallback drops `input`/`textarea` | UNTESTED | |
| converter/\_\_init\_\_.py | | 99->101 | Text-only fallback for a page without a title | UNTESTED | |
| converter/css.py | 102 | 101->102 | Empty declaration (`;;`) skipped | UNTESTED | |
| converter/css.py | 106, 108 | 105->106 | Declaration without a colon reported as `C_STYLE_DECLARATION_REMOVED` | UNTESTED | |
| converter/legacy.py | 80 | 79->80 | Comments and processing instructions in the html5lib tree skipped | UNTESTED | |
| converter/legacy.py | 134-136 | 135->exit, 135->136 | Self-closing non-void tag (`<div/>`) with the stdlib parser | UNTESTED | |
| converter/legacy.py | 159-160 | | Unknown `<meta charset>` label with the stdlib parser | UNTESTED | |
| converter/mapper.py | 103 | 102->103 | Empty URL removed | UNTESTED | |
| converter/mapper.py | 107 | 105->107 | Invalid fragment, or a fragment-only `src` | UNTESTED | |
| converter/mapper.py | 125 | 124->125 | `//host` reference without a source URL | UNTESTED | |
| converter/mapper.py | 155-157 | 154->155 | Bundle path that refs `classify` rejects | UNTESTED | |
| converter/mapper.py | 171-172 |  | HTTPS URL whose fragment fails canonicalization | UNTESTED | |
| converter/mapper.py |  | 207->209 | Second `<title>` ignored | UNTESTED | |
| converter/mapper.py | 223 | 222->223 | `noscript` inside `head` | UNTESTED | |
| converter/mapper.py | 257-258 | 256->257 | Legacy `<h598>` element unwrapped | UNTESTED | |
| converter/mapper.py | 314 | 313->314 | Legacy `class`/`title` attributes kept | UNTESTED | |
| converter/mapper.py | 342 | 341->342 | Legacy `button[type]` mapped | UNTESTED | |
| converter/mapper.py |  | 387->390 | `img` without `src` | UNTESTED | |
| converter/mapper.py | 392 | 391->392 | `on*` attribute on an `img` whose `src` is removed | UNTESTED | |
| converter/repair.py | | 16->18 | `flatten_legacy` called with an explicit limit | UNTESTED | The only caller uses the default. |
| converter/repair.py | 47 | 46->47 | `script`/`style`/`template` under the depth flattener | UNTESTED | |
| converter/repair.py | 61 | 59->61 | Label-control search below the first level | UNTESTED | |
| converter/repair.py | | 89->91 | `flush()` for a parent that is not `ul`, `ol`, `table` or `tr` | DEFENSIVE (unproven) | `pending` is filled only when the parent is in `schema.STRUCTURAL`, which is exactly those four tags. |
| converter/repair.py | 109-110 | 108->109 | Element child of a text-only parent | DEFENSIVE (unproven) | `TEXT_ONLY` is `{"textarea"}`, and the mapper builds every `textarea` with a single text child. |
| converter/serialize.py | | 80->112 | Truncation copy runs out of nodes before a budget is hit | DEFENSIVE (unproven) | `truncate` runs only when the tree exceeds a limit, and the copy's budgets are below those limits. |
| converter/serialize.py | | 90->96 | Every character of an over-budget text fits | DEFENSIVE (unproven) | `esc_text` escapes per character, so the character costs add up to the text's cost, which exceeds the room. |
| converter/serialize.py | | 96->99 | Over-budget text where not even the first character fits | UNTESTED | |
| converter/serialize.py | 107 | 106->107 | Truncation stops on an element | UNTESTED | Only the text case is tested. |
| html598/\_\_main\_\_.py | 53-55 | 52->53 | Background image worker for an interactive `--network` window | ENV | Interactive window path only. |
| html598/\_\_main\_\_.py | 68-76 | 57->68, 71->72, 71->73, 74->75, 74->76 | Interactive window: `open_browser`, `mainloop`, worker stop | ENV | Needs a Tk main loop; checked by hand in Stages 1 and 3. |
| html598/\_\_main\_\_.py |  | 79->exit | Module imported rather than run | UNTESTED | CLI tests run `python -m html598`. |
| html598/broker.py | 278-279 | | Image job queue full | UNTESTED | |
| html598/browser.py | 66 |  | `root` property | UNTESTED | |
| html598/browser.py | 70 | 69->70 | Destroying widgets on navigation | UNTESTED | |
| html598/browser.py |  | 74->76 | New document without a script runtime | UNTESTED | |
| html598/browser.py | 79 | 78->79 | Fragment scroll when a new document opens | UNTESTED | |
| html598/browser.py |  | 85->88 | Image poll with nothing to apply | UNTESTED | |
| html598/browser.py | 89-90 |  | `TclError` after the window closes | ENV | Needs a closed real window during a poll. |
| html598/browser.py | 103-104 |  | Tk without `<TouchpadScroll>` | ENV | This machine has Tk 9.0.3. |
| html598/browser.py |  | 107->111 | Cached `PhotoImage` reused | UNTESTED | |
| html598/browser.py | 141-144 | 138->141, 141->142, 141->144, 142->141, 142->143 | `_value_of` fallback for a control without a widget | UNTESTED | |
| html598/browser.py |  | 165->exit | `_status(None)` | UNTESTED | |
| html598/browser.py | 187 | 186->187 | Click on a widget other than the canvas | UNTESTED | |
| html598/browser.py | 205 | 200->205 | Label click whose target has no widget yet and is not a button (for example a field whose widget was never painted) | UNTESTED | |
| html598/browser.py |  | 206->exit | Click outside every link | UNTESTED | |
| html598/browser.py |  | 215->219 | Same-page follow without a fragment target | UNTESTED | |
| html598/browser.py | 243 | 242->243 | Shift-wheel horizontal scroll | UNTESTED | |
| html598/browser.py | 248, 250 |  | Trackpad handler | ENV | Needs real trackpad events; the trackpad check stays NOT VERIFIED. |
| html598/browser.py | 254 |  | `handle_key` stub (address bar deferred, Q5) | UNTESTED | |
| html598/cookies.py | 66 | 65->66 | Two-digit years 00-69 become 20xx | UNTESTED | |
| html598/http.py | 112-113 |  | `recv` raising `OSError`/`SSLError` | UNTESTED | Tests use in-memory sockets that do not raise. |
| html598/http.py | 123 | 122->123 | Connection closed in the middle of a chunk line | UNTESTED | |
| html598/http.py | 278-283 | 280->281, 280->283, 281->280, 281->282 | System DNS resolver | ENV | Tests inject a resolver; the README live GET ran outside coverage. |
| html598/http.py | 337 |  | Connect timeout | UNTESTED | Real-socket path. |
| html598/http.py | 346-349 |  | Send timeout and send `OSError` | UNTESTED | Real-socket path. |
| html598/http.py | 366, 368 | 367->368 | TLS handshake wants write; handshake deadline passes | UNTESTED | Real-socket path. |
| html598/http.py | 371-372 |  | TLS handshake `SSLError`/`OSError` other than certificate failure | UNTESTED | Real-socket path. |
| html598/images.py | 95 | 94->95 | Same image requested again while it is loading | UNTESTED | |
| html598/layout.py | 528 | 527->528 | Table with no cells | UNTESTED | |
| html598/layout.py | 553 | 552->553 | Row `background-color` | UNTESTED | |
| html598/layout.py | 562 | 561->562 | `fixed_width` of a text node | DEFENSIVE (unproven) | Every caller passes an `Element` (cells from `element_children()`, children filtered by `isinstance`). |
| html598/layout.py | 567-568 | 566->567 | Fixed width of `img[width]` in a table cell | UNTESTED | |
| html598/layout.py | 570 | 569->570 | Fixed width of a `button` in a table cell | UNTESTED | |
| html598/layout.py | 578-587 | 577->578, 581->582, 581->587, 583->581, 583->584 | Fixed width of a nested table | UNTESTED | |
| html598/layout.py |  | 640->634 | Empty segment between newlines in `pre` | UNTESTED | |
| html598/layout.py | 758 | 757->758 | Shifting a `line` command | UNTESTED | |
| html598/policy.py | 81 | 80->81 | `select_bundle` without a bundle root | UNTESTED | |
| html598/policy.py | 85-86 |  | `select_bundle` with an invalid path | UNTESTED | |
| html598/policy.py | 92-93 |  | `select_url` with an invalid URL | UNTESTED | |
| html598/script.py | 105-106 | | Text that cannot be encoded as UTF-8 | DEFENSIVE (unproven) | The JavaScript prelude rejects lone surrogates before `h598_setText` is called, and the mock engine sends only digits. |
| html598/script.py | 206-207 | | DukPy not installed | ENV | This environment has `dukpy==0.5.1`; the unavailable path is tested by stubbing `available()`. |
| html598/script.py | 233 | 232->233 | DukPy sandbox self-check fails | DEFENSIVE (unproven) | The prelude deletes the hooks just before the check. |
| html598/script.py | 268 | 267->268 | Mock dispatch with a rejected token | UNTESTED | |
| html598/script.py | 273-274 | | Mock callback raising `HostError` | UNTESTED | |
| html598/script.py | 297 | 294->297 | `_initial_value` with no matching control | UNTESTED | |
| html598/session.py | 189 | 187->189 | Image worker queue full gives `E_LIMIT` | UNTESTED | |
| html598/session.py | 197 | 196->197 | `apply_image_results` without a worker | UNTESTED | |
| html598/session.py |  | 201->199 | Background result that changes nothing | UNTESTED | |
| html598/session.py | 216-217 |  | Invalid URL followed from a network page | UNTESTED | |
| html598/session.py | 222-223 |  | Invalid HTTPS URL followed from a bundle page | UNTESTED | |
| html598/session.py | 225 | 218->225 | `follow` from a browser error page | DEFENSIVE (unproven) | The error page (`_error`) is fixed markup with an `h1` and a `p` and no links. |
| html598/session.py | 246 | 245->246 | Enter in an input whose type is not text or password | DEFENSIVE (unproven) | The native parser rejects every other input type (`E_ATTR_VALUE`). |
| html598/url.py | 127 | 126->127 | Trailing `.` segment | UNTESTED | |
| html598/url.py | 137 | 136->137 | Leading `/` restored after dot removal | DEFENSIVE (unproven) | The first empty segment is always kept (`out.pop()` needs more than one entry), so the result keeps its leading `/`. |
| html598/url.py | 144 | 143->144 | Merge with an empty base path | UNTESTED | |
| html598/url.py | 151 | 150->151 | Non-string reference | UNTESTED | |
| html598/url.py | 181 | 180->181 | Leading `/` added to a normalized path | DEFENSIVE (unproven) | Paths with an authority are empty or start with `/`, and `_merge` with an empty base adds one. |
| html598/\_\_main\_\_.py | | 81->80 | Output stream without `reconfigure` | DEFENSIVE (unproven) | `python -m html598` always has text streams that support `reconfigure` (R9-9). |
| converter/\_\_main\_\_.py |  | 86->85 | Output stream without `reconfigure` | DEFENSIVE (unproven) | Same as above for `python -m converter`. |
| html598/bundle.py | 40-44 | 39->40 | Windows root handle opened for the session (Q178, R9-13) | ENV | Runs only on Windows; covered by the Windows CI job. |
| html598/bundle.py | 55-57 | 54->55 | Windows root handle released by `close()` | ENV | Runs only on Windows. |
| html598/bundle.py | 78 | 77->78 | A reference that resolves (through an in-bundle link) to a non-portable name | UNTESTED | |
| html598/bundle.py | 97 | 96->97 | Windows read path (Q178) | ENV | Runs only on Windows. |
| html598/bundle.py | 129-135, 137-138 | 133->134, 133->135 | Windows read and error mapping (Q178) | ENV | Runs only on Windows. |
| html598/paths.py | 22 | 21->22 | Empty path component | DEFENSIVE (unproven) | Every caller rejects empty segments (`//`, leading `/`, empty reference) before calling it. |
| html598/paths.py | 49-50 |  | Paths on different drives | ENV | `os.path.commonpath` raises `ValueError` only on Windows. |
| html598/winfs.py | 42-43, 55-58, 60-61, 64-65, 70-71, 73-74, 76-79, 83-84, 86-89, 91-92, 94-102, 127, 131-132, 135-136, 140, 143-146, 151-156, 158-160, 162, 165-167, 171-173, 179-186, 190, 196-208, 210-223, 225, 227-228 | 55->56, 55->57, 132->135, 132->136, 143->144, 143->146, 153->154, 153->155, 165->166, 165->167, 172->exit, 172->173, 201->202, 201->205, 208->210, 208->211, 217->218, 217->223, 219->220, 219->221 | Windows system calls (Q178) | ENV | The module imports on every OS; its system calls run only on Windows and are exercised by the Windows CI job. Its status mapping (`status_kind`) is tested on every OS. |
| html598/wbe.py | 19 | 18->19 | WBE checkout without `lab8.py` | UNTESTED | |
