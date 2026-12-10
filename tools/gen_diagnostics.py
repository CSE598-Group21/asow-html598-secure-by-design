"""Write docs/DIAGNOSTICS.md from html598/diagnostics.py (Decision Q164).

    .venv/bin/python tools/gen_diagnostics.py
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from html598.diagnostics import render_markdown  # noqa: E402

with open(os.path.join(ROOT, "docs", "DIAGNOSTICS.md"), "w", encoding="utf-8") as f:
    f.write(render_markdown())
print("wrote docs/DIAGNOSTICS.md")
