"""Regenerate tests/TRACEABILITY.md (Decision Q172).

    .venv/bin/python tools/gen_traceability.py --stage 9

The tool runs the whole suite once in this process (the same tests as
`python -m unittest discover`) and writes the matrix. It reads only files in
the repository; nothing comes from /tmp.

Inputs:

1. Test sources `tests/test_*.py`. A test's requirement text is, in order:
   its `@checks(...)` decorator (Q165), the `#` comment lines directly above
   the `def`, and a trailing `# ...` comment on the `def` line. A test
   without its own text inherits the text of the previous commented test in
   the same class, or else the class docstring. Spec sections (`§n`) and
   decisions (`Qn`, `Rn-n`, `Reading n`) are extracted from that text.
2. `STAGES` below: the test modules that make up each stage section.
3. The hand-written Stage 1 table at the top of `tests/TRACEABILITY.md`
   (everything before the first `## Stage 2` heading). It is kept verbatim
   except that each row's PASS/FAIL cell is refreshed from this run.
4. `LIMIT_MATRIX` in `tests/test_limits.py` for the §10 limits section (Q166).
5. `docs/CORPUS.md`, written by `tools/run_corpus.py`, for the corpus row.
6. `MANUAL` below: checks that need a person. This tool never marks them
   PASS.
7. `CHECKLIST` below: the owner's final acceptance list, each item checked
   against the run or the files named in its row. The true clean-clone run
   is always NOT VERIFIED here.
"""
import argparse
import io
import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MATRIX = os.path.join(ROOT, "tests", "TRACEABILITY.md")
CORPUS = os.path.join(ROOT, "docs", "CORPUS.md")

STAGES = [
    ("Stage 2: strict parser (§7, §10)", ["test_parser"]),
    ("Stage 3: renderer, Tk painter, images (§10, §11)",
     ["test_render", "test_images", "test_tk_render"]),
    ("Stage 4: URL canonicalization and policy (§6, §8, §14 scenario 9)",
     ["test_url", "test_policy"]),
    ("Stage 5: broker, forms, cookies, images, navigation (§8, §9, §10, §14 scenarios 2-4)",
     ["test_http", "test_cookies", "test_bundle", "test_broker", "test_tk_broker", "test_cli"]),
    ("Stage 6: JS bridge, script integrity, engines (§8, §10, §11, §12, §14 scenarios 1, 5, 10)",
     ["test_script", "test_tk_script"]),
    ("Stage 7: converter, report, output invariant (§10, §13, §14 scenarios 6-8)",
     ["test_converter"]),
    ("Stage 8: limits and diagnostics (§10, §14 scenario 10)",
     ["test_limits", "test_diagnostics"]),
    ("Stage 9: setup files and tools (Q169, Q170, Q172)", ["test_setup_files"]),
    ("Stage 9: Windows, Linux and macOS portability (Q178-Q182)", ["test_portability"]),
]
STAGE1_MODULES = ["test_stage1_upstream", "test_stage1_pipeline", "test_stage1_tk_window"]

# (spec section / decision, check, how it is checked). Always NOT VERIFIED here.
MANUAL = [
    ("§11, Q66-Q91", "Human sees the Stage 3 demo page and images in the Tk window on the Mac "
     "(screenshots can confirm layout and image rendering)", "manual, owner"),
    ("Q89", "Trackpad scrolling (Tk 9 `<TouchpadScroll>`) works on the Mac",
     "manual, hands-on, owner"),
    ("§12, §14 scenario 1", "The approved counter advances when clicked, judged by eye in the "
     "Tk window", "manual, owner"),
    ("§8, Q119, Q120", "Live HTTPS form POST to a real server", "manual, live network"),
    ("§8, Q81, Q124", "Live image loading over HTTPS in the Tk window", "manual, live network"),
    ("§13, Q159", "Converted corpus pages viewed in the Tk window", "manual, owner"),
    ("App. A, Stage 9", "README steps on a true clean clone of an approved commit",
     "manual, needs an approved commit"),
]

CITE = re.compile(r"(§\d+|Q\d+|R\d-\d|Reading \d)")
TEST_ID = re.compile(r"^test_\w+\.\w+\.test_\w+$")

# Owner's final acceptance list (Stage 9). Each entry: (item, evidence, check).
# check(ctx) returns a status; ctx has "ok", "skips", "corpus" and "read".
LAYOUT = ["html598", "converter", "vendor/WBE_PIN", "examples", "tests/pages", "tests/legacy",
          "tests/TRACEABILITY.md", "docs/DESIGN.md", "docs/DECISIONS.md", "README.md"]
SHARING = ("Sharing preference: [YES / NO] — I [do / do not] want my design and "
           "implementation shared with the rest of the class.")
SHARING_FILLED = ("YES — I want my design and implementation shared with the rest of the class.",
                  "NO — I do not want my design and implementation shared with the rest of the "
                  "class.")


def _sharing_status():
    text = _read(os.path.join(ROOT, "README.md"))
    if SHARING in text:
        return "OWNER TO FILL IN"
    return "PASS" if sum(line.strip() in SHARING_FILLED for line in text.splitlines()) == 1 \
        else "FAIL"


def _has(path, text):
    p = os.path.join(ROOT, path)
    return os.path.exists(p) and text in _read(p)


CHECKLIST = [
    ("Required layout: " + ", ".join(f"`{p}`" for p in LAYOUT) + " (`vendor/wbe/` is fetched "
     "by `tools/fetch_wbe.py`, Q169, Q180)", "files in the repository",
     lambda c: "PASS" if all(os.path.exists(os.path.join(ROOT, p)) for p in LAYOUT) else "FAIL"),
    ("`python -m unittest discover -v` with 0 failures, 0 errors, and no skips other than "
     "the platform-specific ones in `docs/PLATFORMS.md` (Q181)",
     "the stage sections above; `docs/FINAL_RUN.txt`",
     lambda c: "PASS" if c["ok"] and c["skips"] == 0 else "FAIL"),
    ("Coverage report for `html598/` and `converter/` with uncovered lines justified "
     "(Q173-Q176)", "`docs/COVERAGE.md` gap table",
     lambda c: "PASS" if _has("docs/COVERAGE.md", "## Gap table") else "FAIL"),
    ("More than 20 real pages converted (Q159)", "Stage 7 real-world corpus row; `docs/CORPUS.md`",
     lambda c: "PASS" if c["corpus"][0] > 20 and c["corpus"][1] == c["corpus"][2] else "FAIL"),
    ("Security demos record the expected diagnostic and exit code next to the observed result",
     "README \"Security demos\" table",
     lambda c: "PASS" if _has("README.md", "## Security demos") else "FAIL"),
    ("README \"Sharing preference\" line completed by the author (one YES or NO line)",
     "README.md", lambda c: _sharing_status()),
    ("DESIGN.md §14 Result column and Appendix A observed results",
     "`docs/DESIGN.md` §14 table and Appendix A",
     lambda c: "PASS" if _has("docs/DESIGN.md", "| **Result** |")
     and _has("docs/DESIGN.md", "**Final status.**") else "FAIL"),
    ("Everything not verified is listed", "Manual checks section below; README \"Not verified\"",
     lambda c: "PASS" if _has("README.md", "## Not verified") else "FAIL"),
    ("README steps exactly as written on a true clean clone of an approved commit",
     "needs an approved commit; the fresh-copy run is reported separately",
     lambda c: "NOT VERIFIED"),
]


# Skips allowed by docs/PLATFORMS.md (Q181): each must start with one of these.
PLATFORM_SKIPS = ("Windows junctions and handle sharing rules exist only on Windows",
                  "Windows has no FIFOs",
                  "Windows refused to create a symlink")


def unexpected_skips(reasons):
    """Skip reasons (test id -> reason) that are not documented platform skips."""
    return sorted(t for t, why in reasons.items() if not why.startswith(PLATFORM_SKIPS))


def _checklist(status, ok, skip_reasons=None):
    rows = [line.split(" | ") for line in _read(CORPUS).splitlines() if re.match(r"\| \d\d-", line)]
    reasons = skip_reasons or {t: "" for t, v in status.items() if v == "SKIP"}
    ctx = {"ok": ok, "skips": len(unexpected_skips(reasons)),
           "corpus": (len({r[0] for r in rows}), sum(r[5].strip() == "PASS" for r in rows),
                      len(rows))}
    lines = ["## Final acceptance checklist (Stage 9)", "",
             "| Item | Evidence | Status |", "|---|---|---|"]
    for item, evidence, check in CHECKLIST:
        lines.append(f"| {item} | {evidence} | {check(ctx)} |")
    return "\n".join(lines) + "\n"


def _read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def _rows_for(module, status):
    lines = _read(os.path.join(ROOT, "tests", module + ".py")).splitlines()
    rows, cls, inherited, doc = [], None, "", ""
    for i, line in enumerate(lines):
        m = re.match(r"class (\w+)\(", line)
        if m:
            cls, inherited, doc = m.group(1), "", ""
            k = i + 1
            if k < len(lines) and lines[k].strip().startswith('"""'):
                block = []
                while k < len(lines):
                    block.append(lines[k].strip().strip('"').strip())
                    one_line = k == i + 1 and lines[k].strip().count('"""') == 2
                    if one_line or (k > i + 1 and lines[k].strip().endswith('"""')):
                        break
                    k += 1
                doc = " ".join(b for b in block if b)
            continue
        m = re.match(r"    def (test_\w+)\(self\):\s*(#\s*(.*))?$", line)
        if not (m and cls):
            continue
        j, above, deco = i - 1, [], ""
        while j >= 0 and lines[j].strip().startswith(("#", "@")):
            t = lines[j].strip()
            if t.startswith("@checks("):
                args = re.findall(r'"([^"]+)"', t)
                deco = f"§10/Q165: {args[0]} checked where exposed ({', '.join(args[1:])})."
            elif t.startswith("#"):
                above.insert(0, t.lstrip("#").strip())
            j -= 1
        req = " ".join(([deco] if deco else []) + above)
        if req and not deco:
            inherited = req
        elif not req:
            req = inherited or doc
        if m.group(3):
            req = (req + " " + m.group(3)).strip()
        cites = ", ".join(sorted(set(CITE.findall(req)))) or "—"
        test_id = f"{module}.{cls}.{m.group(1)}"
        rows.append(f"| {cites} | {req.replace('|', '/')} | {test_id} | "
                    f"{status.get(test_id, 'NOT RUN')} |")
    return rows


def _stage1(status):
    text = _read(MATRIX).split("\n## Stage 2", 1)[0]
    out = []
    for line in text.splitlines():
        cells = line.split(" | ")
        if line.startswith("| ") and len(cells) >= 4 and TEST_ID.match(cells[-2].strip()):
            cells[-1] = status.get(cells[-2].strip(), "NOT RUN") + " |"
            line = " | ".join(cells)
        out.append(line)
    return "\n".join(out) + "\n"


def _corpus_row():
    rows = [line.split(" | ") for line in _read(CORPUS).splitlines() if re.match(r"\| \d\d-", line)]
    pages = len({r[0] for r in rows})
    valid = sum(r[5].strip() == "PASS" for r in rows)
    fallbacks = sum(r[6].strip() != "none" for r in rows)
    truncated = sum(r[11].strip() == "yes" for r in rows)
    ok = "PASS" if rows and valid == len(rows) else "FAIL"
    return (f"| §13, Q159 | {pages} openly licensed public pages (snapshots in git-ignored "
            f"realworld/) each convert with both parsers to a page that passes the native parser "
            f"and renders headless | tools/run_corpus.py -> docs/CORPUS.md (last corpus run): "
            f"{valid}/{len(rows)} conversions valid + renders, {fallbacks} fallbacks, "
            f"{truncated} truncated at the §10 limits | {ok} |")


def _limits(status):
    sys.path.insert(0, ROOT)
    from tests.test_limits import LIMIT_MATRIX
    lines = ["## §10 limits: at-limit and over-limit evidence (Q166)", "",
             "| §10 limit | Component | At-limit (passes) | Over-limit (fails) | Status |",
             "|---|---|---|---|---|"]
    for limit, component, at, over in LIMIT_MATRIX:
        ok = status.get(at) == status.get(over) == "PASS"
        st = "PASS" if ok else (status.get(at) or "NOT RUN")
        lines.append(f"| {limit} | {component} | {at} | {over} | {st} |")
    return "\n".join(lines) + "\n"


def render(status, total, stage, ok=True, skip_reasons=None):
    """Build the matrix text. status maps 'module.Class.test' to PASS/FAIL/SKIP."""
    head = _stage1(status)
    head = re.sub(r"Stage \d: \d+ tests, (OK|FAILED)\)\.",
                  f"Stage {stage}: {total} tests, {'OK' if ok else 'FAILED'}).", head)
    parts = [head]
    header = "| Spec § / decision | Requirement (quoted or decision) | Test | Status |\n|---|---|---|---|\n"
    for title, modules in STAGES:
        rows = [r for m in modules for r in _rows_for(m, status)]
        parts.append(f"\n## {title}\n\n" + header + "\n".join(rows) + "\n")
    parts.append("\n## Stage 7: real-world corpus (Q159)\n\n"
                 "| Spec § / decision | Requirement | Check | Status |\n|---|---|---|---|\n"
                 + _corpus_row() + "\n")
    parts.append("\n" + _limits(status))
    parts.append("\n" + _checklist(status, ok, skip_reasons))
    parts.append("\n## Manual checks\n\n| Spec § / decision | Check | Test | Status |\n|---|---|---|---|\n"
                 + "\n".join(f"| {s} | {c} | {how} | NOT VERIFIED |" for s, c, how in MANUAL) + "\n")
    return "".join(parts)


def _flatten(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from _flatten(item)
        else:
            yield item


def _discover():
    return unittest.defaultTestLoader.discover(ROOT, pattern="test*.py", top_level_dir=ROOT)


def discover_ids():
    """'module.Class.test' for every test `unittest discover` finds."""
    return [t.id().split(".", 1)[1] for t in _flatten(_discover())]


def row_ids(text):
    """Test IDs in the four-column rows (the limits table has five columns)."""
    out = []
    for line in text.splitlines():
        cells = [c.strip() for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]
        if len(cells) == 4 and TEST_ID.match(cells[2]):
            out.append(cells[2])
    return out


def run_suite():
    suite = _discover()
    result = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(suite)
    status = {t.id().split(".", 1)[1]: "PASS" for t in _flatten(_discover())}
    for test, _ in result.failures + result.errors:
        status[test.id().split(" ")[0].split(".", 1)[1]] = "FAIL"
    reasons = {}
    for test, why in result.skipped:
        tid = test.id().split(" ")[0].split(".", 1)[1]
        status[tid] = "SKIP"
        reasons[tid] = why
    return status, result, reasons


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--stage", type=int, required=True, help="stage number for the header line")
    args = p.parse_args()
    os.chdir(ROOT)
    status, result, reasons = run_suite()
    text = render(status, result.testsRun, args.stage, result.wasSuccessful(), reasons)
    with open(MATRIX, "w", encoding="utf-8") as f:
        f.write(text)
    counts = {k: sum(v == k for v in status.values()) for k in ("PASS", "FAIL", "SKIP")}
    uncited = sum(1 for line in text.splitlines() if line.startswith("| — |"))
    missing = sorted(set(status) - set(row_ids(text)))
    print(f"wrote tests/TRACEABILITY.md: {result.testsRun} tests run, {counts}, "
          f"{len(row_ids(text))} test rows, {uncited} uncited, unmapped tests: {missing}")
    bad_skips = unexpected_skips(reasons)
    print(f"skips: {len(reasons)} platform-specific, unexpected: {bad_skips}")
    return 0 if result.wasSuccessful() and not missing and not uncited and not bad_skips else 1


if __name__ == "__main__":
    sys.exit(main())
