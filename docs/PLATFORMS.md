# Platform verification (Decisions Q178-Q182)

Owner requirement: native support on Windows, Linux and macOS with the same
features and security protections. Each run below copies the working tree
(no `.venv`, `vendor/wbe`, `realworld/`, `.git` or coverage files), follows the
README setup for that OS, and runs `python -m unittest discover -v`,
`python tools/tk_smoke.py` and
`python -m html598 --dump --policy examples/policy.json examples/counter.h598`.
These are fresh copies of uncommitted work; a clean clone of a pushed commit
is recorded separately.

| OS | Version tested | Python / Tk | Tests | Skips | Tk smoke test (local page, counter click) | Status |
|----|----------------|-------------|-------|-------|-------------------------------------------|--------|
| macOS | macOS 26.7.1 (25G241), arm64 | CPython 3.12.13 / Tk 9.0.3 | 610, OK | 6 (Windows-only tests) | PASS: `counter.h598` read from the bundle; count 0 → 1 | Verified (fresh copy) |
| Linux | Ubuntu 24.04.5 LTS in Docker (kernel 6.12.54-linuxkit, aarch64), `xvfb-run` display | CPython 3.12.13 / Tk 9.0.4 | 610, OK | 6 (Windows-only tests) | PASS: `counter.h598` read from the bundle; count 0 → 1 | Verified (fresh copy, container); x86_64 NOT VERIFIED |
| Windows | — | — | — | — | — | NOT VERIFIED until the `windows-latest` job of `.github/workflows/ci.yml` passes |

Platform-specific skips (the only skips the acceptance checklist accepts,
R9-15):

- On macOS and Linux: the 6 tests in `tests.test_bundle.WindowsLinks`
  ("Windows junctions and handle sharing rules exist only on Windows (Q178)").
- On Windows: `tests.test_bundle.Open.test_fifo_rejected` ("Windows has no
  FIFOs"). Tests that create symlinks are skipped only if Windows refuses to
  create a symlink (no Developer Mode or administrator rights), with that
  reason in the run; GitHub's Windows runners allow symlinks.

The CI workflow runs the same steps on `windows-latest`, `ubuntu-latest`
(x86_64) and `macos-latest`, prints each OS version, lists skipped tests and
uploads the log. On Windows it also turns on `core.autocrlf=true` before the
checkout, so the run proves the approved script's bytes survive the usual
Windows Git setting.
