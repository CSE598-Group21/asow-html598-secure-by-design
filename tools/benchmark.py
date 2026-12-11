"""Reproducible benchmark (Decision Q52, Design §14 "Performance validation").

    .venv/bin/python tools/benchmark.py              # writes docs/BENCHMARK.md
    .venv/bin/python tools/benchmark.py --runs 5 --out /tmp/b.md --no-snapshot

Cases:

- short: `tests/legacy/ordinary_article.html`, checked in.
- long article: built in memory from the same checked-in fixture by repeating
  the content of its `<main>` element inside `<section>` elements, so it is
  reproducible without extra files (R9-5). The number of copies is chosen so
  the converted page stays under 80% of the 10,000-node limit, so the long
  case is not truncated.
- snapshot (optional): `realworld/02-wikipedia-browser.html`, the saved
  Wikipedia "Web browser" page (git-ignored; skipped when absent or with
  `--no-snapshot`).

Each legacy page is converted once (timed as setup). The phases below are
then timed separately, each `--runs` times after one warm-up, and the median,
minimum and maximum are recorded:

- parsing: `html598.parser.parse` of the converted `.h598` bytes.
- hashing: reading and SHA-256 checking the approved script list of
  `examples/counter.h598` through `ScriptRuntime._read_all` (the same code
  that runs before execution). It does not depend on the page size.
- authorization: `Broker.submit_form` for the approved `comment-form` grant
  in `tests/pages/request_forms.h598`, with a transport that returns a
  prebuilt response without parsing, so only the activation, grant, field,
  credential and cookie checks are timed. It does not depend on the page
  size.
- rendering: `html598.layout.layout_page` (headless layout; the Tk painter
  is not included).
- transport (simulated): `RecordingTransport.send` of a GET for the page,
  which frames and reads the in-memory HTTP response with the same reader
  as live traffic. No socket is opened, so this is not network time.
"""
import argparse
import os
import platform
import statistics
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from converter import convert_document  # noqa: E402
from html598.broker import Activation, Broker, RecordingTransport  # noqa: E402
from html598.cookies import CookieJar  # noqa: E402
from html598.http import Request, Response  # noqa: E402
from html598.layout import layout_page  # noqa: E402
from html598.parser import parse  # noqa: E402
from html598.policy import load_policy  # noqa: E402
from html598.session import Session  # noqa: E402

SHORT = os.path.join(ROOT, "tests", "legacy", "ordinary_article.html")
SNAPSHOT = os.path.join(ROOT, "realworld", "02-wikipedia-browser.html")
PAGES = os.path.join(ROOT, "tests", "pages")
EXAMPLES = os.path.join(ROOT, "examples")
NODE_TARGET = 8000


def read(path):
    with open(path, "rb") as f:
        return f.read()


def count_nodes(node):
    total, stack = 0, [node]
    while stack:
        n = stack.pop()
        total += 1
        stack.extend(getattr(n, "children", []))
    return total


def long_article():
    src = read(SHORT).decode("utf-8")
    head, rest = src.split("<main>", 1)
    main, tail = rest.split("</main>", 1)
    one = count_nodes(parse(convert_document(
        (head + "<main><section>" + main + "</section></main>" + tail).encode()).output))
    copies = max(1, NODE_TARGET // one)
    body = "".join(f"<section>{main}</section>" for _ in range(copies))
    return (head + "<main>" + body + "</main>" + tail).encode("utf-8"), copies


def timed(fn, runs):
    fn()                                          # warm-up
    out = []
    for _ in range(runs):
        start = time.perf_counter_ns()
        fn()
        out.append((time.perf_counter_ns() - start) / 1e6)
    return statistics.median(out), min(out), max(out)


class _FixedTransport:
    """Returns a prebuilt Response so only the broker's checks are timed."""

    def send(self, req):
        return Response(200, "OK", [])


def hashing_case():
    s = Session(policy=load_policy(os.path.join(EXAMPLES, "policy.json"), EXAMPLES),
                bundle_root=EXAMPLES, network=False, js_engine="mock",
                transport=RecordingTransport(), stderr=open(os.devnull, "w", encoding="utf-8", newline=""))
    s.open(os.path.join(EXAMPLES, "counter.h598"))
    runtime = s.current.runtime
    size = sum(len(read(os.path.join(EXAMPLES, sc.asset))) for sc in s.current.entry.scripts)
    return runtime._read_all, size, s


def authorization_case():
    url = "https://comments.example/request_forms.h598"
    t = RecordingTransport({("GET", url): _http(read(os.path.join(PAGES, "request_forms.h598")))})
    s = Session(policy=load_policy(os.path.join(PAGES, "request_forms_policy.json")),
                transport=t, network=True, jar=CookieJar(), stderr=open(os.devnull, "w", encoding="utf-8", newline=""))
    s.open(url)
    doc = s.current
    form = doc.root.ids["comment-form"]
    broker = Broker(_FixedTransport(), CookieJar(), network=True, stderr=open(os.devnull, "w", encoding="utf-8", newline=""))

    def run():
        status = broker.submit_form(doc, form, {"comment": "benchmark"}, Activation())
        assert status.ok, status
    return run


def _http(body):
    head = (f"HTTP/1.1 200 OK\r\nContent-Type: text/h598\r\nContent-Length: {len(body)}\r\n\r\n")
    return head.encode("latin-1") + body


def page_case(name, legacy, runs):
    start = time.perf_counter_ns()
    result = convert_document(legacy)
    convert_ms = (time.perf_counter_ns() - start) / 1e6
    h598 = result.output
    root = parse(h598)
    page = layout_page(root)
    url = "https://bench.example/page.h598"
    transport = RecordingTransport({("GET", url): _http(h598)})
    req = Request("GET", url, [], b"", "navigation")
    assert transport.send(req).body == h598          # the timed call reads the whole body
    phases = {
        "parsing": timed(lambda: parse(h598), runs),
        "rendering": timed(lambda: layout_page(root), runs),
        "transport (simulated)": timed(lambda: transport.send(req), runs),
    }
    info = {"name": name, "input": len(legacy), "output": len(h598), "nodes": count_nodes(root),
            "commands": len(page.commands), "convert_ms": convert_ms,
            "truncated": any(c["code"] == "C_INPUT_TRUNCATED" or
                             (c["code"] == "C_OUTPUT_TRUNCATED" and c.get("part") == "content")
                             for c in result.report["changes"]),
            "fallback": result.report["fallback"]}
    return info, phases


def render(cases, shared, runs, script_bytes, copies):
    lines = ["# Benchmark (Decision Q52)", "",
             "Produced by `tools/benchmark.py`; see its docstring for what each phase "
             "measures. Timings are wall-clock milliseconds from `time.perf_counter_ns` on one "
             "machine and vary between runs and machines.", "",
             f"- Python: {platform.python_implementation()} {platform.python_version()}",
             f"- Platform: {platform.platform()}",
             f"- Runs per measurement: {runs} (after one warm-up); median, minimum and maximum "
             "are reported.",
             "- Transport timings use the `RecordingTransport` (simulated in-memory HTTPS "
             "responses, no sockets, no network). They measure response framing and reading "
             "only, not network latency.", "",
             "## Pages", "",
             "| Case | Input bytes | Output .h598 bytes | Nodes | Draw commands | Fallback | "
             "Truncated | Conversion (setup, ms) |",
             "|---|---|---|---|---|---|---|---|"]
    for info, _ in cases:
        lines.append(f"| {info['name']} | {info['input']} | {info['output']} | {info['nodes']} | "
                     f"{info['commands']} | {info['fallback']} | "
                     f"{'yes' if info['truncated'] else 'no'} | {info['convert_ms']:.2f} |")
    lines += ["", f"The long article repeats the `<main>` content of "
              f"`tests/legacy/ordinary_article.html` {copies} times. Pages are converted "
              "without a source URL, so the snapshot's output size differs from the "
              "`docs/CORPUS.md` run, which passes the page's source URL.", "",
              "## Page-dependent phases (ms)", "",
              "| Case | Phase | Median | Min | Max |", "|---|---|---|---|---|"]
    for info, phases in cases:
        for phase, (med, lo, hi) in phases.items():
            lines.append(f"| {info['name']} | {phase} | {med:.3f} | {lo:.3f} | {hi:.3f} |")
    lines += ["", "## Page-independent phases (ms)", "",
              "| Phase | Median | Min | Max | Input |", "|---|---|---|---|---|"]
    for phase, ((med, lo, hi), what) in shared.items():
        lines.append(f"| {phase} | {med:.3f} | {lo:.3f} | {hi:.3f} | {what} |")
    return "\n".join(lines) + "\n"


def main():
    p = argparse.ArgumentParser(description="HTML 5.98 benchmark (Q52)")
    p.add_argument("--runs", type=int, default=25)
    p.add_argument("--out", default=os.path.join(ROOT, "docs", "BENCHMARK.md"))
    p.add_argument("--no-snapshot", action="store_true", help="skip the optional snapshot")
    args = p.parse_args()
    long_bytes, copies = long_article()
    cases = [page_case("short: tests/legacy/ordinary_article.html", read(SHORT), args.runs),
             page_case("long article (generated from ordinary_article.html)", long_bytes,
                       args.runs)]
    if not args.no_snapshot and os.path.exists(SNAPSHOT):
        cases.append(page_case("snapshot: realworld/02-wikipedia-browser.html (optional)",
                               read(SNAPSHOT), args.runs))
    read_all, script_bytes, hash_session = hashing_case()
    shared = {
        "hashing": (timed(read_all, args.runs),
                    f"approved scripts of examples/counter.h598 ({script_bytes} bytes)"),
        "authorization": (timed(authorization_case(), args.runs),
                          "comment-form grant in tests/pages/request_forms.h598"),
    }
    hash_session.close()                          # Q178: release the bundle folder
    text = render(cases, shared, args.runs, script_bytes, copies)
    with open(args.out, "w", encoding="utf-8") as f:
        f.write(text)
    print(f"wrote {os.path.relpath(args.out, ROOT) if args.out.startswith(ROOT) else args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
