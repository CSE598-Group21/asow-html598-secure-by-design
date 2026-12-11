"""Fetch the pinned Web Browser Engineering checkout into vendor/wbe.

Spec §1 / Appendix A: pin the upstream source at a fixed commit.
Decision Q169: clone github.com/browserengineering/book into vendor/wbe at
the SHA in vendor/WBE_PIN. If vendor/wbe already exists, accept it only if
HEAD is exactly the pin; otherwise report the mismatch and stop without
changing anything. Decision Q180: a Python script, so the same command works
on Windows, Linux and macOS (it needs only Python and git).

    python tools/fetch_wbe.py
"""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
URL = "https://github.com/browserengineering/book"
DIR = os.path.join("vendor", "wbe")


def git(*args, cwd=None, check=True):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True,
                          encoding="utf-8", check=check)


def fail(message):
    print(f"fetch_wbe: {message}", file=sys.stderr)
    return 1


def main():
    os.chdir(ROOT)
    with open(os.path.join("vendor", "WBE_PIN"), encoding="utf-8") as f:
        pin = f.read().strip()
    shown = DIR.replace(os.sep, "/")
    if os.path.lexists(DIR):
        top = git("rev-parse", "--show-toplevel", cwd=DIR, check=False)
        head = git("rev-parse", "HEAD", cwd=DIR, check=False)
        real = os.path.normcase(os.path.realpath(DIR))
        if (top.returncode or head.returncode
                or os.path.normcase(os.path.realpath(top.stdout.strip())) != real):
            return fail(f"{shown} exists but is not a git checkout; stopping without changes")
        head = head.stdout.strip()
        if head == pin:
            print(f"fetch_wbe: {shown} already at {pin}")
            return 0
        return fail(f"SHA mismatch: {shown} is at {head}, expected {pin}; "
                    "stopping without changes")
    for args in (("clone", "--quiet", "--filter=blob:none", "--no-checkout", URL, DIR),
                 ("-C", DIR, "-c", "advice.detachedHead=false", "checkout", "--quiet", pin)):
        r = git(*args, check=False)
        if r.returncode:
            return fail(f"git {args[0]} failed: {r.stderr.strip()}")
    head = git("rev-parse", "HEAD", cwd=DIR).stdout.strip()
    if head != pin:
        return fail(f"SHA mismatch after checkout: {head}, expected {pin}")
    print(f"fetch_wbe: {shown} at {pin}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
