"""Stage 1: the pinned Web Browser Engineering base.

Spec §1: "The selected base is the Python browser described in Chapter 10 of
Web Browser Engineering. The browser uses a replacement HTML parser and
renderer with the upstream window and canvas as its desktop base."
Decisions Q2, Q3.
"""
import os
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WBE = os.path.join(ROOT, "vendor", "wbe")
PIN = "6935c28b488e861292a2d48d0047b20e4df59b6a"


class PinnedUpstream(unittest.TestCase):
    # Appendix A: "Make the verified upstream checkout easy to reproduce
    # using a submodule or pinned checkout." Decision Q3.
    def test_checkout_is_at_recorded_pin(self):
        with open(os.path.join(ROOT, "vendor", "WBE_PIN"), encoding="utf-8") as f:
            recorded = f.read().strip()
        self.assertEqual(recorded, PIN)
        head = subprocess.run(["git", "-C", WBE, "rev-parse", "HEAD"],
                              capture_output=True, text=True, check=True, encoding="utf-8")
        self.assertEqual(head.stdout.strip(), PIN)
        for name in ("lab8.py", "lab10.py"):
            self.assertTrue(os.path.isfile(os.path.join(WBE, "src", name)))

    # Decision Q2: use the window and canvas from lab8.Browser (the class
    # Chapter 10 imports) without importing dukpy.
    def test_upstream_browser_loads_without_dukpy(self):
        code = (
            "import sys\n"
            "from html598.wbe import upstream_browser_class\n"
            "cls = upstream_browser_class()\n"
            "import lab8\n"
            "assert cls is lab8.Browser, cls\n"
            "assert 'dukpy' not in sys.modules\n"
            "print(cls.__module__, cls.__name__)\n")
        out = subprocess.run([sys.executable, "-c", code], cwd=ROOT,
                             capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(out.stdout.strip(), "lab7 Browser")

    # Chapter 10 imports Browser from lab8; confirm that is the class we use.
    def test_chapter10_imports_browser_from_lab8(self):
        with open(os.path.join(WBE, "src", "lab10.py"), encoding="utf-8") as f:
            src = f.read()
        self.assertIn("from lab8 import URL, Browser", src)

    # Decision Q4: --wbe-source overrides the default vendor/wbe/src.
    def test_wbe_source_override(self):
        code = ("from html598.wbe import upstream_browser_class\n"
                "import os, sys\n"
                "cls = upstream_browser_class(sys.argv[1])\n"
                "import lab8\n"
                "print(os.path.realpath(lab8.__file__))\n")
        src = os.path.join(WBE, "src")
        out = subprocess.run([sys.executable, "-c", code, src], cwd=ROOT,
                             capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(out.stdout.strip(),
                         os.path.realpath(os.path.join(src, "lab8.py")))


if __name__ == "__main__":
    unittest.main()
