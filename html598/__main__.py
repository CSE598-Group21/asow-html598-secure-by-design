"""Browser command line.

Decision Q4: --dump prints the headless drawing commands as JSON; without it
the page opens in the upstream Tk window. --wbe-source overrides the default
vendor/wbe/src.
Spec §6: "The operator installs the policy by passing --policy with the
reviewed JSON path and sets the local root with --bundle-root. The browser
validates the policy before opening a page." Spec §9: "The browser enables
live HTTPS to public IPv4 addresses only when the operator selects
--network." Decisions Q106/Q107 (policy, bundle root), Q129 (start document:
local path or https:// URL), R4-4 (exit 2 for policy failures, 1 for start
document failures such as parse errors and denials).
"""
import argparse
import json
import os
import sys

from .policy import PolicyError, load_policy
from .session import Session

EXIT_PAGE = 1
EXIT_POLICY = 2


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m html598")
    ap.add_argument("target", help="local .h598 file or https:// URL")
    ap.add_argument("--dump", action="store_true",
                    help="print drawing commands as JSON instead of opening a window")
    ap.add_argument("--wbe-source", help="Web Browser Engineering src directory")
    ap.add_argument("--policy", help="installed policy JSON (§6)")
    ap.add_argument("--bundle-root", help="local bundle root (default: the page's folder)")
    ap.add_argument("--network", action="store_true",
                    help="enable live HTTPS to public IPv4 addresses (§9)")
    ap.add_argument("--js-engine", choices=("dukpy", "mock"), default="dukpy",
                    help="engine for approved scripts (§12); the mock runs only the counter")
    args = ap.parse_args(argv)
    is_url = args.target[:6].lower() == "https:"
    bundle_root = args.bundle_root or (None if is_url else
                                       os.path.dirname(os.path.abspath(args.target)))
    policy = None
    if args.policy:
        try:
            policy = load_policy(args.policy, bundle_root)
        except (PolicyError, OSError) as e:
            print(f"{args.policy}: {e}", file=sys.stderr)
            return EXIT_POLICY
    image_worker = None
    session = Session(policy=policy, network=args.network, bundle_root=bundle_root,
                      js_engine=args.js_engine)
    if not args.dump and args.network:
        from .broker import ImageWorker
        image_worker = ImageWorker(session.broker)      # Q124
        session.image_worker = image_worker
    with session:                                   # Q178: the bundle is released at the end
        if args.dump:
            session.open(args.target)
            doc = session.current
            if doc.kind == "error":
                print(f"{args.target}: {doc.status}", file=sys.stderr)
                return EXIT_PAGE
            if doc.status:
                print(f"{args.target}: {doc.status}", file=sys.stderr)   # page stays visible
            json.dump([c.to_json() for c in doc.page.commands], sys.stdout, indent=1)
            print()
            return 0
        from .browser import open_browser
        import tkinter
        browser = open_browser(args.target, args.wbe_source, session=session)
        if session.current.kind == "error":
            print(f"{args.target}: {session.current.status}", file=sys.stderr)
        tkinter.mainloop()
        if image_worker is not None:
            image_worker.stop()
        return 0 if browser else EXIT_PAGE


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):          # same bytes on every OS
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    sys.exit(main())
