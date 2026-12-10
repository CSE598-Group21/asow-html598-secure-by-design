# Benchmark (Decision Q52)

Produced by `tools/benchmark.py`; see its docstring for what each phase measures. Timings are wall-clock milliseconds from `time.perf_counter_ns` on one machine and vary between runs and machines.

- Python: CPython 3.12.13
- Platform: macOS-26.7.1-arm64-arm-64bit
- Runs per measurement: 25 (after one warm-up); median, minimum and maximum are reported.
- Transport timings use the `RecordingTransport` (simulated in-memory HTTPS responses, no sockets, no network). They measure response framing and reading only, not network latency.

## Pages

| Case | Input bytes | Output .h598 bytes | Nodes | Draw commands | Fallback | Truncated | Conversion (setup, ms) |
|---|---|---|---|---|---|---|---|
| short: tests/legacy/ordinary_article.html | 1428 | 1133 | 123 | 86 | none | no | 1.34 |
| long article (generated from ordinary_article.html) | 67597 | 57978 | 6739 | 4874 | none | no | 80.60 |
| snapshot: realworld/02-wikipedia-browser.html (optional) | 421822 | 264213 | 6753 | 7246 | none | no | 310.27 |

The long article repeats the `<main>` content of `tests/legacy/ordinary_article.html` 64 times. Pages are converted without a source URL, so the snapshot's output size differs from the `docs/CORPUS.md` run, which passes the page's source URL.

## Page-dependent phases (ms)

| Case | Phase | Median | Min | Max |
|---|---|---|---|---|
| short: tests/legacy/ordinary_article.html | parsing | 0.181 | 0.175 | 0.412 |
| short: tests/legacy/ordinary_article.html | rendering | 0.342 | 0.336 | 0.357 |
| short: tests/legacy/ordinary_article.html | transport (simulated) | 0.003 | 0.003 | 0.007 |
| long article (generated from ordinary_article.html) | parsing | 39.700 | 36.703 | 51.581 |
| long article (generated from ordinary_article.html) | rendering | 22.078 | 21.236 | 47.851 |
| long article (generated from ordinary_article.html) | transport (simulated) | 0.007 | 0.006 | 0.011 |
| snapshot: realworld/02-wikipedia-browser.html (optional) | parsing | 191.262 | 185.288 | 228.565 |
| snapshot: realworld/02-wikipedia-browser.html (optional) | rendering | 36.882 | 36.053 | 48.931 |
| snapshot: realworld/02-wikipedia-browser.html (optional) | transport (simulated) | 0.020 | 0.019 | 0.029 |

## Page-independent phases (ms)

| Phase | Median | Min | Max | Input |
|---|---|---|---|---|
| hashing | 0.011 | 0.011 | 0.018 | approved scripts of examples/counter.h598 (107 bytes) |
| authorization | 0.036 | 0.035 | 0.046 | comment-form grant in tests/pages/request_forms.h598 |
