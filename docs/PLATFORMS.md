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
| macOS | macOS 26.7.1 (25G241), arm64 | CPython 3.12.13 / Tk 9.0.3 | 635, OK | 6 (Windows-only tests) | PASS: `counter.h598` read from the bundle; count 0 → 1 | Verified (fresh copy) |
| Linux | Ubuntu 24.04.5 LTS in Docker (kernel 6.12.54-linuxkit, aarch64), `xvfb-run` display | CPython 3.12.13 / Tk 9.0.4 | 635, OK | 6 (Windows-only tests) | PASS: `counter.h598` read from the bundle; count 0 → 1 | Verified (fresh copy, container); x86-64 verified in CI (`ab001ad`) |
| Windows | not run locally (no Windows machine here) | — | — | — | — | Verified in CI only (run 48694770595, below) |

## GitHub Actions

| Run | Commit | Job | OS | Python / Tk | Result |
|-----|--------|-----|----|-------------|--------|
| [48690711323](https://github.com/CSE598-Group21/asow-html598-secure-by-design/actions/runs/48690711323) | `ab001ad` | ubuntu-latest | Ubuntu 26.04.1 LTS, x86-64 | 3.12.13 / 9.0.4 | PASS: 610 tests, 6 Windows-only skips; `script allowed OK`; Tk smoke test 0 → 1 |
| same | `ab001ad` | macos-latest | macOS 26.7.3, arm64 | 3.12.13 / 9.0.4 | PASS: 610 tests, 6 Windows-only skips; `script allowed OK`; Tk smoke test 0 → 1 |
| same | `ab001ad` | windows-latest | Windows Server 2025 (10.0.26100.33828), x86-64 | 3.12.13 | FAIL: 12 test cleanup errors (R9-17); all bundle tests passed, including the six `WindowsLinks` tests; the approved-script and Tk checks did not run |
| [48694770595](https://github.com/CSE598-Group21/asow-html598-secure-by-design/actions/runs/48694770595) | `5f41159` | windows-latest | Windows Server 2025 (10.0.26100.33828), x86-64 | 3.12.13 / 8.6.12 | PASS: 614 tests, 0 failures or errors, 1 skip (`test_fifo_rejected`); all six `WindowsLinks` tests passed; `[broker] script allowed OK` for the local `examples/counter.h598`; Tk smoke test read `counter.h598` from the bundle with DukPy, count 0 → 1 |
| same | `5f41159` | ubuntu-latest | Ubuntu 26.04.1 LTS, x86-64 | 3.12.13 / 9.0.4 | PASS: 614 tests, 0 failures or errors, 6 skips (`WindowsLinks`); `[broker] script allowed OK`; Tk smoke test 0 → 1 |
| same | `5f41159` | macos-latest | macOS 26.7.2, arm64 | 3.12.13 / 9.0.4 | PASS: 614 tests, 0 failures or errors, 6 skips (`WindowsLinks`); `[broker] script allowed OK`; Tk smoke test 0 → 1 |
| [48729489078](https://github.com/CSE598-Group21/asow-html598-secure-by-design/actions/runs/48729489078) | `4be38b3` | windows-latest | Windows Server 2025 (10.0.26100.33828), x86-64 | 3.12.13 / 8.6.12 | PASS: 625 tests, 0 failures or errors, 1 skip (`test_fifo_rejected`); the R9-18 regression tests passed; `[broker] script allowed OK`; Tk smoke test 0 → 1 |
| same | `4be38b3` | ubuntu-latest | Ubuntu 26.04.1 LTS, x86-64 | 3.12.13 / 9.0.4 | PASS: 625 tests, 0 failures or errors, 6 skips (`WindowsLinks`); `[broker] script allowed OK`; Tk smoke test 0 → 1 |
| same | `4be38b3` | macos-latest | macOS 26.7.2, arm64 | 3.12.13 / 9.0.4 | PASS: 625 tests, 0 failures or errors, 6 skips (`WindowsLinks`); `[broker] script allowed OK`; Tk smoke test 0 → 1 |
| [48752904089](https://github.com/CSE598-Group21/asow-html598-secure-by-design/actions/runs/48752904089) | `83901c0` | windows-latest | Windows Server 2025 (10.0.26100.33828), x86-64 | 3.12.13 / 8.6.12 | PASS: 634 tests, 0 failures or errors, 1 skip (`test_fifo_rejected`); the R9-20 and Q183 tests passed; `[broker] script allowed OK`; Tk smoke test 0 → 1 |
| same | `83901c0` | ubuntu-latest | Ubuntu 26.04.1 LTS, x86-64 | 3.12.13 / 9.0.4 | PASS: 634 tests, 0 failures or errors, 6 skips (`WindowsLinks`); `[broker] script allowed OK`; Tk smoke test 0 → 1 |
| same | `83901c0` | macos-latest | macOS 26.7.3, arm64 | 3.12.13 / 9.0.4 | PASS: 634 tests, 0 failures or errors, 6 skips (`WindowsLinks`); `[broker] script allowed OK`; Tk smoke test 0 → 1 |
| [48757412077](https://github.com/CSE598-Group21/asow-html598-secure-by-design/actions/runs/48757412077) | `fe19917` | windows-latest | Windows Server 2025 (10.0.26100.33828), x86-64 | 3.12.13 / 8.6.12 | PASS: 635 tests, 0 failures or errors, 1 skip (`test_fifo_rejected`); the R9-21 test passed; `[broker] script allowed OK`; Tk smoke test 0 → 1 |
| same | `fe19917` | ubuntu-latest | Ubuntu 26.04.1 LTS, x86-64 | 3.12.13 / 9.0.4 | PASS: 635 tests, 0 failures or errors, 6 skips (`WindowsLinks`); `[broker] script allowed OK`; Tk smoke test 0 → 1 |
| same | `fe19917` | macos-latest | macOS 26.7.2, arm64 | 3.12.13 / 9.0.4 | PASS: 635 tests, 0 failures or errors, 6 skips (`WindowsLinks`); `[broker] script allowed OK`; Tk smoke test 0 → 1 |

Windows, Linux x86-64 and macOS are verified by run 48694770595 on commit
`5f41159`. The review fixes made after that commit (R9-18) are verified by run
48729489078 on commit `4be38b3` on all three systems, and locally on macOS and
Ubuntu ARM64 (625 tests). The R9-20 fixes (cookie Max-Age cap, README
converter example) and Q183 (label click on a button) are verified by run
48752904089 on commit `83901c0` on Windows, Linux and macOS (634 tests each),
and locally on macOS and Ubuntu ARM64. The R9-21 fix (zero-padded cookie
Max-Age) is verified by run 48757412077 on commit `fe19917` on Windows, Linux
and macOS (635 tests each), and locally on macOS and Ubuntu ARM64. On Windows, uv's Python 3.12.13 ships Tk 8.6.12 (Tk 9.0.4 on the
other two); Tk 8.6 has no `<TouchpadScroll>` event, so the browser skips that
binding there and scrolls with the mouse-wheel events.

Platform-specific skips (the only skips the acceptance checklist accepts,
R9-15):

- On macOS and Linux: the 6 tests in `tests.test_bundle.WindowsLinks`
  ("Windows junctions and handle sharing rules exist only on Windows (Q178)").
- On Windows: `tests.test_bundle.Open.test_fifo_rejected` ("Windows has no
  FIFOs"). Tests that create symlinks are skipped only if Windows refuses to
  create a symlink (no Developer Mode or administrator rights), with that
  reason in the run; GitHub's Windows runners allow symlinks.

The CI workflow runs the same steps on `windows-latest`, `ubuntu-latest`
(x86-64) and `macos-latest`, prints each OS version, lists skipped tests and
uploads the log. On Windows it also turns on `core.autocrlf=true` before the
checkout, so the run proves the approved script's bytes survive the usual
Windows Git setting.
