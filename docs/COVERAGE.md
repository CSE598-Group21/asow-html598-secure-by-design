# Coverage record (Stage 9, Q170, Q173-Q177)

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

On the final run `combine` printed `Combined 45 files, skipped 12`. The skipped files are
byte-identical duplicates of files already combined (R9-2), so no
measurement is lost.

## Totals

| Run | Tests | Statements covered | Branches covered | Combined |
|-----|-------|--------------------|------------------|----------|
| Baseline (before Q173/Q174) | 562 OK | 3,750 / 3,919 = 95.69% | 1,396 / 1,510 = 92.45% (84 partial) | 94.79% |
| After Q173 removals and Q174 tests | 571 OK | 3,779 / 3,908 = 96.70% | 1,416 / 1,508 = 93.90% (74 partial) | 95.92% |
| Final (after Q177, traceability checklist and benchmark tools) | 584 OK | 3,788 / 3,915 = 96.76% | 1,420 / 1,510 = 94.04% (72 partial) | 96.00% |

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

## `coverage report -m` (final)

```
Name                     Stmts   Miss Branch BrPart  Cover   Missing
--------------------------------------------------------------------
converter/__init__.py      139      2     50      4    97%   86->76, 99->101, 119, 131
converter/__main__.py       53      0      8      0   100%
converter/css.py            61      3     32      2    95%   102, 106-108
converter/legacy.py        121      6     44      1    95%   80, 134-136, 159-160
converter/mapper.py        325     14    184     11    95%   102, 106, 124, 153-155, 169-170, 205->207, 221, 255-256, 312, 340, 385->388, 390
converter/repair.py        158      4     96      5    96%   16->18, 47, 61, 89->91, 109-110
converter/serialize.py      84      1     30      4    96%   80->112, 90->96, 96->99, 107
html598/__init__.py          0      0      0      0   100%
html598/__main__.py         55     12     16      3    73%   53-55, 67-75, 78->exit
html598/broker.py          239      2     70      0    99%   278-279
html598/browser.py         197     16     70     12    88%   66, 70, 74->76, 79, 85->88, 89-90, 103-104, 107->111, 141-144, 165->exit, 176, 189->188, 194->exit, 203->207, 231, 236-238, 242
html598/bundle.py           54      0     16      1    99%   32->exit
html598/controls.py         61      0     26      0   100%
html598/cookies.py         121      1     62      1    99%   66
html598/diagnostics.py      24      0      6      0   100%
html598/http.py            290     18     90      2    94%   112-113, 123, 276-281, 335, 344-347, 364, 366, 369-370
html598/ids.py               4      0      0      0   100%
html598/images.py          122      2     40      2    98%   88, 113
html598/layout.py          601     18    202      9    96%   371, 514, 539, 548, 553-554, 556, 564-573, 623->617, 741
html598/limits.py           30      0      0      0   100%
html598/painter.py          15      0     12      0   100%
html598/parser.py          240      0    134      0   100%
html598/policy.py          218      5     66      1    98%   80, 84-85, 91-92
html598/refs.py             34      0     20      0   100%
html598/schema.py           16      0      2      0   100%
html598/script.py          258      9     78      3    96%   105-106, 206-207, 233, 268, 273-274, 297
html598/session.py         183      8     56      5    95%   175, 183, 187->185, 202-203, 208-209, 211, 232
html598/style.py            32      0     12      0   100%
html598/tree.py             19      0      0      0   100%
html598/url.py             140      5     84      5    96%   127, 137, 144, 151, 181
html598/viewport.py          5      0      0      0   100%
html598/wbe.py              16      1      4      1    90%   19
--------------------------------------------------------------------
TOTAL                     3915    127   1510     72    96%
```

## Gap table

Each uncovered statement line and each missing branch appears in exactly
one row. Statuses:

- **UNTESTED**: reachable code that no test runs. These stay as they are
  (Q174).
- **DEFENSIVE (unproven)**: the line appears unreachable for the reason
  given. The reason is a reading of the code, not a proof, so the line stays
  in the totals (Q175).
- **ENV**: needs something the automated run does not have, such as a real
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
| converter/mapper.py | 102 | 101->102 | Empty URL removed | UNTESTED | |
| converter/mapper.py | 106 | 104->106 | Invalid fragment, or a fragment-only `src` | UNTESTED | |
| converter/mapper.py | 124 | 123->124 | `//host` reference without a source URL | UNTESTED | |
| converter/mapper.py | 153-155 | 152->153 | Bundle path that refs `classify` rejects | UNTESTED | |
| converter/mapper.py | 169-170 | | HTTPS URL whose fragment fails canonicalization | UNTESTED | |
| converter/mapper.py | | 205->207 | Second `<title>` ignored | UNTESTED | |
| converter/mapper.py | 221 | 220->221 | `noscript` inside `head` | UNTESTED | |
| converter/mapper.py | 255-256 | 254->255 | Legacy `<h598>` element unwrapped | UNTESTED | |
| converter/mapper.py | 312 | 311->312 | Legacy `class`/`title` attributes kept | UNTESTED | |
| converter/mapper.py | 340 | 339->340 | Legacy `button[type]` mapped | UNTESTED | |
| converter/mapper.py | | 385->388 | `img` without `src` | UNTESTED | |
| converter/mapper.py | 390 | 389->390 | `on*` attribute on an `img` whose `src` is removed | UNTESTED | |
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
| html598/\_\_main\_\_.py | 67-75 | 56->67, 70->71, 70->72, 73->74, 73->75 | Interactive window: `open_browser`, `mainloop`, worker stop | ENV | Needs a Tk main loop; checked by hand in Stages 1 and 3. |
| html598/\_\_main\_\_.py | | 78->exit | Module imported rather than run | UNTESTED | CLI tests run `python -m html598`. |
| html598/broker.py | 278-279 | | Image job queue full | UNTESTED | |
| html598/browser.py | 66 | | `root` property | UNTESTED | |
| html598/browser.py | 70 | 69->70 | Destroying widgets on navigation | UNTESTED | |
| html598/browser.py | | 74->76 | New document without a script runtime | UNTESTED | |
| html598/browser.py | 79 | 78->79 | Fragment scroll when a new document opens | UNTESTED | |
| html598/browser.py | | 85->88 | Image poll with nothing to apply | UNTESTED | |
| html598/browser.py | 89-90 | | `TclError` after the window closes | ENV | Needs a closed real window during a poll. |
| html598/browser.py | 103-104 | | Tk without `<TouchpadScroll>` | ENV | This machine has Tk 9.0.3. |
| html598/browser.py | | 107->111 | Cached `PhotoImage` reused | UNTESTED | |
| html598/browser.py | 141-144 | 138->141, 141->142, 141->144, 142->141, 142->143 | `_value_of` fallback for a control without a widget | UNTESTED | |
| html598/browser.py | | 165->exit | `_status(None)` | UNTESTED | |
| html598/browser.py | 176 | 175->176 | Click on a widget other than the canvas | UNTESTED | |
| html598/browser.py | | 189->188 | Click outside every label | UNTESTED | |
| html598/browser.py | | 194->exit | Click outside every link | UNTESTED | |
| html598/browser.py | | 203->207 | Same-page follow without a fragment target | UNTESTED | |
| html598/browser.py | 231 | 230->231 | Shift-wheel horizontal scroll | UNTESTED | |
| html598/browser.py | 236, 238 | | Trackpad handler | ENV | Needs real trackpad events; the trackpad check stays NOT VERIFIED. |
| html598/browser.py | 242 | | `handle_key` stub (address bar deferred, Q5) | UNTESTED | |
| html598/bundle.py | | 32->exit | `close()` called twice | UNTESTED | |
| html598/cookies.py | 66 | 65->66 | Two-digit years 00-69 become 20xx | UNTESTED | |
| html598/http.py | 112-113 | | `recv` raising `OSError`/`SSLError` | UNTESTED | Tests use in-memory sockets that do not raise. |
| html598/http.py | 123 | 122->123 | Connection closed in the middle of a chunk line | UNTESTED | |
| html598/http.py | 276-281 | 278->279, 278->281, 279->278, 279->280 | System DNS resolver | ENV | Tests inject a resolver; the README live GET ran outside coverage. |
| html598/http.py | 335 | | Connect timeout | UNTESTED | Real-socket path. |
| html598/http.py | 344-347 | | Send timeout and send `OSError` | UNTESTED | Real-socket path. |
| html598/http.py | 364, 366 | 365->366 | TLS handshake wants write; handshake deadline passes | UNTESTED | Real-socket path. |
| html598/http.py | 369-370 | | TLS handshake `SSLError`/`OSError` other than certificate failure | UNTESTED | Real-socket path. |
| html598/images.py | 88 | 87->88 | Same image requested again while it is loading | UNTESTED | |
| html598/images.py | 113 | 112->113 | Late result for a key that is not pending | UNTESTED | |
| html598/layout.py | 371 | 370->371 | Trailing empty lines trimmed | UNTESTED | |
| html598/layout.py | 514 | 513->514 | Table with no cells | UNTESTED | |
| html598/layout.py | 539 | 538->539 | Row `background-color` | UNTESTED | |
| html598/layout.py | 548 | 547->548 | `fixed_width` of a text node | DEFENSIVE (unproven) | Every caller passes an `Element` (cells from `element_children()`, children filtered by `isinstance`). |
| html598/layout.py | 553-554 | 552->553 | Fixed width of `img[width]` in a table cell | UNTESTED | |
| html598/layout.py | 556 | 555->556 | Fixed width of a `button` in a table cell | UNTESTED | |
| html598/layout.py | 564-573 | 563->564, 567->568, 567->573, 569->567, 569->570 | Fixed width of a nested table | UNTESTED | |
| html598/layout.py | | 623->617 | Empty segment between newlines in `pre` | UNTESTED | |
| html598/layout.py | 741 | 740->741 | Shifting a `line` command | UNTESTED | |
| html598/policy.py | 80 | 79->80 | `select_bundle` without a bundle root | UNTESTED | |
| html598/policy.py | 84-85 | | `select_bundle` with an invalid path | UNTESTED | |
| html598/policy.py | 91-92 | | `select_url` with an invalid URL | UNTESTED | |
| html598/script.py | 105-106 | | Text that cannot be encoded as UTF-8 | DEFENSIVE (unproven) | The JavaScript prelude rejects lone surrogates before `h598_setText` is called, and the mock engine sends only digits. |
| html598/script.py | 206-207 | | DukPy not installed | ENV | This environment has `dukpy==0.5.1`; the unavailable path is tested by stubbing `available()`. |
| html598/script.py | 233 | 232->233 | DukPy sandbox self-check fails | DEFENSIVE (unproven) | The prelude deletes the hooks just before the check. |
| html598/script.py | 268 | 267->268 | Mock dispatch with a rejected token | UNTESTED | |
| html598/script.py | 273-274 | | Mock callback raising `HostError` | UNTESTED | |
| html598/script.py | 297 | 294->297 | `_initial_value` with no matching control | UNTESTED | |
| html598/session.py | 175 | 173->175 | Image worker queue full gives `E_LIMIT` | UNTESTED | |
| html598/session.py | 183 | 182->183 | `apply_image_results` without a worker | UNTESTED | |
| html598/session.py | | 187->185 | Background result that changes nothing | UNTESTED | |
| html598/session.py | 202-203 | | Invalid URL followed from a network page | UNTESTED | |
| html598/session.py | 208-209 | | Invalid HTTPS URL followed from a bundle page | UNTESTED | |
| html598/session.py | 211 | 204->211 | `follow` from a browser error page | DEFENSIVE (unproven) | The error page (`_error`) is fixed markup with an `h1` and a `p` and no links. |
| html598/session.py | 232 | 231->232 | Enter in an input whose type is not text or password | DEFENSIVE (unproven) | The native parser rejects every other input type (`E_ATTR_VALUE`). |
| html598/url.py | 127 | 126->127 | Trailing `.` segment | UNTESTED | |
| html598/url.py | 137 | 136->137 | Leading `/` restored after dot removal | DEFENSIVE (unproven) | The first empty segment is always kept (`out.pop()` needs more than one entry), so the result keeps its leading `/`. |
| html598/url.py | 144 | 143->144 | Merge with an empty base path | UNTESTED | |
| html598/url.py | 151 | 150->151 | Non-string reference | UNTESTED | |
| html598/url.py | 181 | 180->181 | Leading `/` added to a normalized path | DEFENSIVE (unproven) | Paths with an authority are empty or start with `/`, and `_merge` with an empty base adds one. |
| html598/wbe.py | 19 | 18->19 | WBE checkout without `lab8.py` | UNTESTED | |
