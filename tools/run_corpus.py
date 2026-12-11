"""Run the converter corpus check against the saved snapshots (Q159).

For every snapshot in realworld/manifest.json and both parser paths: convert,
validate with the native parser, lay out headlessly, and record the results.
Writes docs/CORPUS.md (sources and results; the snapshots stay out of Git).

    .venv/bin/python tools/run_corpus.py
"""
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from converter import convert_document  # noqa: E402
from html598 import limits  # noqa: E402
from html598.layout import layout_page  # noqa: E402
from html598.parser import parse  # noqa: E402
from converter.serialize import count_nodes  # noqa: E402


def main():
    with open(os.path.join(ROOT, "realworld", "manifest.json"), encoding="utf-8") as f:
        manifest = json.load(f)
    out_dir = os.path.join(ROOT, "realworld", "out")
    os.makedirs(out_dir, exist_ok=True)
    rows, failures = [], 0
    for entry in manifest:
        if "error" in entry:
            rows.append((entry, None, None))
            failures += 1
            continue
        with open(os.path.join(ROOT, entry["file"]), "rb") as f:
            data = f.read(limits.LEGACY_SOURCE_BYTES + 1)
        results = {}
        for parser in ("html5lib", "stdlib"):
            t0 = time.perf_counter()
            out = os.path.join(out_dir, f"{entry['id']}.{parser}.h598")
            r = convert_document(data, parser=parser, source_url=entry.get("final_url") or entry["url"],
                                 input_path=os.path.join(ROOT, entry["file"]), output_path=out)
            elapsed = time.perf_counter() - t0
            with open(out, "wb") as f:
                f.write(r.output)
            with open(out + ".report.json", "w", encoding="utf-8", newline="") as f:
                json.dump(r.report, f, indent=1, ensure_ascii=False)
            try:
                root = parse(r.output)
                page = layout_page(root)
                ok, commands, nodes = True, len(page.commands), count_nodes(root)
            except Exception as e:   # recorded as a failure
                ok, commands, nodes = False, 0, 0
                print(f"FAIL {entry['id']} {parser}: {e}", file=sys.stderr)
            failures += not ok
            s = r.report["summary"]
            results[parser] = dict(ok=ok, fallback=r.report["fallback"],
                                   encoding=r.report["encoding"]["name"], out_bytes=len(r.output),
                                   nodes=nodes, commands=commands, seconds=elapsed,
                                   truncated=("C_OUTPUT_TRUNCATED" in s) or ("C_INPUT_TRUNCATED" in s),
                                   scripts=s.get("C_SCRIPT_REMOVED", 0),
                                   urls=s.get("C_URL_REMOVED", 0),
                                   styles=s.get("C_STYLESHEET_REMOVED", 0),
                                   changes=len(r.report["changes"]))
            print(f"{'ok' if ok else 'FAIL':4s} {entry['id']:28s} {parser:8s} "
                  f"{results[parser]['fallback']:9s} {commands:6d} commands", file=sys.stderr)
        rows.append((entry, results["html5lib"], results["stdlib"]))
    write_md(rows)
    print(f"{len(rows)} pages, {failures} failures", file=sys.stderr)
    return 1 if failures else 0


def write_md(rows):
    lines = ["# Converter corpus results", "",
             "Decision Q159: real-world pages that are openly licensed or public domain. "
             "Snapshots are saved locally in `realworld/` (git-ignored) by "
             "`tools/fetch_corpus.py`; this table is produced by `tools/run_corpus.py` from those "
             "saved copies. Each output was validated with the native parser and laid out "
             "headlessly (no images).", "",
             "| # | Source | License | Input bytes | Parser | Valid + renders | Fallback | "
             "Encoding | Output bytes | Nodes | Draw commands | Truncated | Scripts removed | "
             "URLs removed | Stylesheets removed | Report entries | Seconds |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for entry, h5, sl in rows:
        if h5 is None:
            lines.append(f"| {entry['id']} | {entry['url']} | {entry['license']} | fetch failed: "
                         f"{entry['error']} | | | | | | | | | | | | | |")
            continue
        for name, r in (("html5lib", h5), ("stdlib", sl)):
            lines.append(
                f"| {entry['id']} | {entry['url']} | {entry['license']} | {entry['bytes']} | {name} | "
                f"{'PASS' if r['ok'] else 'FAIL'} | {r['fallback']} | {r['encoding']} | "
                f"{r['out_bytes']} | {r['nodes']} | {r['commands']} | {'yes' if r['truncated'] else 'no'} | "
                f"{r['scripts']} | {r['urls']} | {r['styles']} | {r['changes']} | {r['seconds']:.2f} |")
    with open(os.path.join(ROOT, "docs", "CORPUS.md"), "w", encoding="utf-8", newline="") as f:
        f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    sys.exit(main())
