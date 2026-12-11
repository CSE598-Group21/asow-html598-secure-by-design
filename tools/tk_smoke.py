"""Tk smoke test for any OS (Decision Q182).

    python tools/tk_smoke.py            # opens, checks and closes the window
    python tools/tk_smoke.py --hold 5   # keeps the window open 5 s to look at

Opens examples/counter.h598 with examples/policy.json in the real Tk browser
window (the upstream Web Browser Engineering base), with the approved counter
script running on DukPy. It checks that the page was read from the local
bundle and the canvas shows the count 0, clicks the "Add one" button through the browser's own click handler,
checks that the count becomes 1, then closes the window. It prints the OS,
Python and Tk versions and exits 0 on success, 1 on failure.
"""
import argparse
import os
import platform
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
EXAMPLES = os.path.join(ROOT, "examples")


class _Click:
    def __init__(self, widget, x, y):
        self.widget, self.x, self.y = widget, x, y


def texts(b):
    return [b.canvas.itemcget(i, "text") for i in b.canvas.find_all()
            if b.canvas.type(i) == "text"]


def main():
    ap = argparse.ArgumentParser(description="HTML 5.98 Tk smoke test")
    ap.add_argument("--hold", type=float, default=0.0, help="seconds to keep the window open")
    ap.add_argument("--js-engine", default="dukpy", choices=("dukpy", "mock"))
    args = ap.parse_args()
    import tkinter

    from html598.broker import RecordingTransport
    from html598.browser import open_browser
    from html598.policy import load_policy
    from html598.session import Session

    print(f"OS: {platform.platform()}")
    print(f"Python: {platform.python_version()}  Tk: {tkinter.Tcl().eval('info patchlevel')}")
    with open(os.devnull, "w", encoding="utf-8") as quiet:
        session = Session(policy=load_policy(os.path.join(EXAMPLES, "policy.json"), EXAMPLES),
                          bundle_root=EXAMPLES, js_engine=args.js_engine,
                          transport=RecordingTransport(), stderr=quiet)
        b = open_browser(os.path.join(EXAMPLES, "counter.h598"), session=session)
        try:
            b.window.update()
            before = texts(b)
            cmd = next(c for c in b.page.commands if c.kind == "control" and c.id == "add")
            b.handle_click(_Click(b.canvas, cmd.x + 1 - b.scroll_x, cmd.y + 1 - b.scroll))
            b.window.update()
            after = texts(b)
            end = time.monotonic() + args.hold
            while time.monotonic() < end:
                b.window.update()
                time.sleep(0.05)
            status = b.status_bar.cget("text")
        finally:
            b.close()
    local = session.current.kind == "bundle" and session.current.identity == "counter.h598"
    ok = (local and "0" in before and "1" in after and "1" not in before and status == "")
    print(f"local page: {session.current.kind} {session.current.identity!r} read from bundle "
          f"{session.bundle.root!r}; script engine: {args.js_engine}")
    print(f"window title: {b.page.title!r}; canvas text items: {len(before)}; "
          f"count before click: {'0' if '0' in before else '?'}; "
          f"after click: {'1' if '1' in after else '?'}; status: {status!r}")
    print("Tk smoke test:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
