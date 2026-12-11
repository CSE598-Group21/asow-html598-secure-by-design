# HTML 5.98: secure by design

CSE 598 ASOW bonus project. HTML 5.98 is a small document language and browser
in which pages can ask and the browser decides: a page shows content and
requests actions, and an operator-installed policy decides which JavaScript
runs and where forms may send data. The design is in
[`docs/DESIGN.md`](docs/DESIGN.md) (v9.0); every decision made while building
it is in [`docs/DECISIONS.md`](docs/DECISIONS.md).

- `html598/`: strict parser, layout, Tk painter, URL canonicalizer, policy,
  request broker, cookie jar, bundle reader, JavaScript bridge.
- `converter/`: HTML 5.1 → HTML 5.98 converter with a JSON report.
- `vendor/WBE_PIN`: the pinned [Web Browser Engineering](https://github.com/browserengineering/book)
  commit whose Chapter 10 window and canvas (`lab8.Browser`) are the desktop base.
- `examples/`: the counter page, script, and policy from the design.
- `tests/`: the `unittest` suite, fixtures, and the traceability matrix.

YES — I want my design and implementation shared with the rest of the class.

## Setup

The project runs natively on Windows, Linux and macOS with the same features
and protections. You need `git` and [uv](https://docs.astral.sh/uv/). The
pinned Python is 3.12.13 (`.python-version`); uv's build includes Tk on all
three systems. Platform verification status is in
[Platforms](#platforms) below.

Clone the repository after `.gitattributes` was added (Q179): it makes Git
check out identical bytes on every OS, which the approved script digest
depends on. A clone made with an older commit on Windows should be cloned
again.

### macOS and Linux (bash or zsh)

```sh
curl -LsSf https://astral.sh/uv/install.sh | sh   # if uv is not installed
uv python install 3.12.13
uv venv --python 3.12.13 .venv
source .venv/bin/activate
uv pip install -r requirements-dev.txt
python tools/fetch_wbe.py
```

On Linux the Tk window needs a desktop session (X11, or Wayland with
XWayland). On a machine without a display, run the tests under a virtual X
server, for example `xvfb-run -a python -m unittest discover -v`.

### Windows (PowerShell)

Install [Git for Windows](https://git-scm.com/download/win) and uv, then:

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"   # if uv is not installed
uv python install 3.12.13
uv venv --python 3.12.13 .venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass   # lets this window run the activation script
.venv\Scripts\Activate.ps1
uv pip install -r requirements-dev.txt
python tools\fetch_wbe.py
```

In Command Prompt (`cmd.exe`) use `.venv\Scripts\activate.bat` instead of the
two activation lines. All later commands in this README are the same on every
OS; paths may use `/` on Windows too.

### What setup installs

`requirements-dev.txt` installs everything: the base requirements
(`requirements.txt`: Pillow, idna, certifi), the optional converter parser
(`requirements-converter.txt`: html5lib), the optional JavaScript engine
(`requirements-js.txt`: DukPy 0.5.1, with wheels for Windows, Linux and
macOS), and coverage. For a minimal install use
`uv pip install -r requirements.txt`; the converter then uses its
standard-library parser and approved scripts need `--js-engine mock` (counter
only) or DukPy.

`tools/fetch_wbe.py` clones the book repository into `vendor/wbe` (ignored by
Git) at the SHA in `vendor/WBE_PIN`. If `vendor/wbe` already exists at another
SHA, it reports the mismatch and stops without changing anything.

Check that Tk works:

```sh
python -m tkinter          # a small demo window opens; close it to continue
python tools/tk_smoke.py   # opens the counter page, clicks "Add one", checks 0 -> 1, closes
```

## Running the browser

```sh
python -m html598 tests/pages/minimal.h598  # opens a Tk window
python -m html598 --dump tests/pages/minimal.h598
```

The first command opens the page in the upstream Tk window: arrow keys and the
mouse wheel scroll (Shift for horizontal), links and buttons respond to clicks,
and a status bar shows browser messages. `--dump` prints the same drawing
commands as JSON without opening a window.

| Flag | Meaning |
|---|---|
| `TARGET` | A local `.h598` file, or an `https://` URL (needs `--network`). |
| `--dump` | Print the settled drawing commands as JSON instead of opening a window. |
| `--policy PATH` | Install a policy (§6). It is validated before any page opens; an invalid policy exits 2. |
| `--bundle-root DIR` | The local bundle directory (default: the page's folder). Local paths and script assets must resolve inside it, symlinks included. |
| `--network` | Enable live HTTPS to public IPv4 addresses (§9). Without it, no network request is sent. |
| `--js-engine dukpy\|mock` | Engine for approved scripts (default `dukpy`). The mock runs only the approved counter. |
| `--wbe-source DIR` | Use a different Web Browser Engineering `src` directory (default `vendor/wbe/src`). |

Exit codes: 0 when the page loaded (including a page whose scripts were
refused, which stays visible), 1 when the start page fails (parse error,
denial, network failure), 2 when the policy fails to install.

Browser messages use stable codes such as `E_UNKNOWN_TAG`, `E_LIMIT`, and
`DENY_NO_GRANT`; the full list is in [`docs/DIAGNOSTICS.md`](docs/DIAGNOSTICS.md).

## The counter example

`examples/counter.js` is approved in `examples/policy.json` by its SHA-256
digest. The browser checks the digest before running any script.

```sh
python -m html598 --policy examples/policy.json examples/counter.h598  # opens a Tk window
python -m html598 --dump --policy examples/policy.json examples/counter.h598
python tools/demo_setup.py   # prints the SHA-256 of examples/counter.js
```

In the window, click **Add one**: the count goes from 0 to 1, then 2. The
`--dump` output shows the settled page (count 0) and the line
`<script> is displayed as text here.` as plain text. The digest printed by
`tools/demo_setup.py` matches `examples/policy.json`:
`1505df2ecd07edc42d437d1df0b49de8f3c5d63f2436e8da832bdbd236ba4244`.

To see the integrity check refuse a changed script (the page stays visible and
the status bar shows `E_INTEGRITY`):

```sh
python tools/demo_setup.py   # writes demo-out/tampered/ (counter.js + one line) and demo-out/bad-policy.json
python -m html598 --dump --policy examples/policy.json demo-out/tampered/counter.h598
```

`demo-out/` is ignored by Git; `tools/demo_setup.py` recreates it each time.

## The converter

```sh
python tools/demo_setup.py   # creates demo-out/ (ignored by Git)
python -m converter tests/legacy/ordinary_article.html -o demo-out/article.h598
python -m html598 --dump demo-out/article.h598
```

`python -m converter IN -o OUT [--source-url URL] [--bundle-root DIR] [--parser auto|html5lib|stdlib] [--encoding LABEL] [--report PATH]`

- Writes a validated `.h598` page and a JSON report (default
  `OUT.report.json`) listing every change with a `C_*` code (see
  [`docs/DIAGNOSTICS.md`](docs/DIAGNOSTICS.md)). The report never contains
  script bodies, event-handler values, form values, or URL queries.
- `--parser auto` uses html5lib when installed and the standard-library
  parser otherwise; `--parser html5lib` without html5lib is an error.
- Encoding: a BOM wins, then `--encoding`, then detection.
- `--source-url` resolves relative references against the original URL;
  otherwise local references resolve from the input file, must stay inside the
  bundle (default: the output's folder), and are rewritten relative to the
  output. `.html` links become `.h598` only when that page exists.
- Input over 4 MiB: the converter converts a bounded input prefix (the first
  4,194,304 bytes) and records the truncation in the report.
- If the mapped page cannot be validated, the converter uses one
  simplification pass, then a text-only page, and finally a fixed diagnostic
  page. The report names the pass used.
- Exit codes: 0 when the page and report are written (including fallback
  pages), 1 for read or write errors, 2 for configuration errors (path
  collisions between input, output, and report; unknown encoding; missing
  html5lib).

[`docs/CORPUS.md`](docs/CORPUS.md) records 25 openly licensed real-world
pages converted with both parsers (`tools/fetch_corpus.py` saves the snapshots
into the ignored `realworld/` folder; `tools/run_corpus.py` checks them).

## Security demos

Run these from the project folder after the setup above and after
`python tools/demo_setup.py`, which creates `demo-out/`. Each command is
headless and the same on every OS.

| Protection | Fixture | Command | Expected |
|---|---|---|---|
| Disallowed markup is a parser error | `tests/pages/unknown_element.h598` | `python -m html598 --dump tests/pages/unknown_element.h598` | exit 1; stderr `E_UNKNOWN_TAG` at line 3, column 3 |
| Markup in text stays text | `tests/pages/literal_marker.h598` | `python -m html598 --dump tests/pages/literal_marker.h598` | exit 0; the text `<script>window.h598_marker_executed` is drawn as words, no element |
| Hidden inputs are rejected | `tests/pages/hidden_input.h598` | `python -m html598 --dump tests/pages/hidden_input.h598` | exit 1; stderr `E_ATTR_VALUE` at line 5 |
| Legacy active content is stripped | `tests/pages/legacy_inert_markers.html` | `python -m converter tests/pages/legacy_inert_markers.html -o demo-out/inert.h598` | exit 0; report has 2× `C_SCRIPT_REMOVED`, 2× `C_EVENT_ATTR_REMOVED`, 2× `C_URL_REMOVED` (executable); the output contains no `MARKER` |
| Legacy HTTP references make no request | `tests/legacy/styles_http.html` | `python -m converter tests/legacy/styles_http.html -o demo-out/styles.h598` | exit 0; report has `C_URL_REMOVED` (http) and `C_COLOR_NORMALIZED`; link labels and alt text stay visible |
| Form grants bind one form and its fields | `tests/pages/request_forms.h598` with `tests/pages/request_forms_policy.json` | `python -m unittest tests.test_broker.FormBinding tests.test_broker.FormResponses -v` | `OK`: one approved POST with the seeded cookie; `DENY_FORM_BINDING`, `DENY_NO_GRANT`, `DENY_FIELDS`, `DENY_REDIRECT` send nothing (simulated HTTPS, no sockets) |
| A changed approved script never runs | `examples/counter.js` | `python -m html598 --dump --policy examples/policy.json demo-out/tampered/counter.h598` (after `python tools/demo_setup.py`) | exit 0; stderr `E_INTEGRITY`; the page shows count 0 |
| An invalid policy stops the browser | `demo-out/bad-policy.json` (from `tools/demo_setup.py`) | `python -m html598 --dump --policy demo-out/bad-policy.json tests/pages/minimal.h598` | exit 2; stderr `E_POLICY_VALUE at $.version`; nothing printed on stdout |
| No network without `--network` | — | `python -m html598 --dump https://example.org/` | exit 1; stderr `DENY_NETWORK_DISABLED` |

With `--network`, the browser checks the media type of network documents. An
HTML page gets a browser error with a conversion hint (this one makes a live
HTTPS request):

```sh
python -m html598 --network --dump https://example.org/  # live network
```

Expected: exit 1, stderr `E_MEDIA_TYPE` with "Convert it with: python -m converter".

## Platforms

| OS | Status |
|---|---|
| macOS | Verified: fresh copy on macOS 26.7.1 (ARM64), and the `macos-latest` CI job (macOS 26.7.2, ARM64, Tk 9.0.4) passed on `5f41159`. |
| Linux | Verified: fresh copy in an Ubuntu 24.04 container (ARM64), and the `ubuntu-latest` CI job (Ubuntu 26.04.1, x86-64, Tk 9.0.4) passed on `5f41159`. |
| Windows | Verified: the `windows-latest` CI job (Windows Server 2025, x86-64, Tk 8.6.12) passed on `5f41159`: full suite, the local counter page with its approved script, and the Tk counter 0 → 1. Local files are opened by `html598/winfs.py` (Decision Q178). |

Run: [48694770595](https://github.com/CSE598-Group21/asow-html598-secure-by-design/actions/runs/48694770595) on `5f41159`. Each OS ran 614 tests with 0 failures or errors. The review
fixes (Decision R9-18) in `4be38b3` then passed run [48729489078](https://github.com/CSE598-Group21/asow-html598-secure-by-design/actions/runs/48729489078) on all
three: 625 tests each, with the same documented skips, the approved script loaded,
and the Tk counter 0 → 1. The only
skips are the documented platform-specific ones: the 6 Windows-only
`tests.test_bundle.WindowsLinks` tests on macOS and Linux, and
`tests.test_bundle.Open.test_fifo_rejected` on Windows (Windows has no FIFOs).
On Windows, uv's Python 3.12.13 ships Tk 8.6.12, which has no `<TouchpadScroll>`
event; trackpad scrolling there uses the mouse-wheel events (trackpad behaviour
is a manual check and is NOT VERIFIED on any OS).

`.github/workflows/ci.yml` runs the setup steps above, the full suite and
`tools/tk_smoke.py` on Windows, Linux and macOS for every push. Each run
uploads its test log.

## Tests

```sh
python -m unittest discover -v
```

The suite uses Python's `unittest`; with `requirements-dev.txt` installed the
only skips are the documented platform-specific ones (6 Windows-only tests on
macOS and Linux, 1 FIFO test on Windows; see `docs/PLATFORMS.md`). Some tests
open real Tk windows briefly. Broker tests use
a recording transport that returns simulated HTTPS responses without opening
sockets; the TLS tests use a local server and the test-only certificate in
`tests/certs/` (its private key protects nothing).

Coverage for `html598/` and `converter/` (subprocesses included):

```sh
coverage erase
coverage run -m unittest discover
coverage combine
coverage report -m
```

Regenerate the derived documents:

```sh
python tools/gen_diagnostics.py           # docs/DIAGNOSTICS.md
python tools/gen_traceability.py --stage 9   # tests/TRACEABILITY.md (runs the suite)
python tools/benchmark.py                 # docs/BENCHMARK.md (transport timings are simulated)
python tools/run_corpus.py                # docs/CORPUS.md (needs the saved realworld/ snapshots)
```

[`tests/TRACEABILITY.md`](tests/TRACEABILITY.md) maps each requirement to its
tests. The final recorded run is in [`docs/FINAL_RUN.txt`](docs/FINAL_RUN.txt),
coverage and every uncovered line in [`docs/COVERAGE.md`](docs/COVERAGE.md),
and the benchmark in [`docs/BENCHMARK.md`](docs/BENCHMARK.md).

## Known limitations

- Form submissions run on the Tk thread: a slow server can pause the window
  for up to the 5-second request deadline.
- Approved scripts have no execution time limit (§12); a long callback stalls
  the window.
- DukPy re-installs its `call_python` function on every evaluation, so page
  scripts can reach it; the browser allows only the three host functions and
  one internal event function, enforced in Python and tested against DukPy
  0.5.1.
- No tabs, address bar, or history (the upstream chrome is not used).
- `realworld/` snapshots are not part of the repository.

## Not verified

These have not been checked by a person, or need a live service:

- The Tk window's appearance on the Mac, and trackpad scrolling.
- The counter in the window by eye.
- Live form POSTs and live image loading over HTTPS (one live GET reached the
  media-type check).
- Converted corpus pages viewed in the Tk window (checked headless only).
- A run from a true clean clone of a committed repository.
