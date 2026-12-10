"""Load the pinned Web Browser Engineering window.

Spec §1: "The browser uses a replacement HTML parser and renderer with the
upstream window and canvas as its desktop base."
Decision Q2: use lab8.Browser (the class Chapter 10's lab10.py imports) so the
base install does not need dukpy. Decision Q4: --wbe-source overrides the
default vendor/wbe/src.
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_SOURCE = os.path.join(ROOT, "vendor", "wbe", "src")


def upstream_browser_class(source=None):
    source = os.path.abspath(source or DEFAULT_SOURCE)
    if not os.path.isfile(os.path.join(source, "lab8.py")):
        raise FileNotFoundError(f"lab8.py not found in WBE source {source}")
    if source not in sys.path:
        sys.path.insert(0, source)
    # Upstream lab6.py and lab8.py open browser6.css / browser8.css relative
    # to the working directory at import time; import from inside the source
    # directory instead of editing upstream files.
    previous = os.getcwd()
    os.chdir(source)
    try:
        import lab8
    finally:
        os.chdir(previous)
    return lab8.Browser
