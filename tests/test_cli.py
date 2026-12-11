"""Stage 5: command line. Spec §6 (--policy, --bundle-root), §9 (--network:
"The browser enables live HTTPS to public IPv4 addresses only when the
operator selects --network"). Decisions Q106, Q129, R4-4. No test here opens
a network socket.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

from tests.helpers import png

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def run(*args):
    return subprocess.run([sys.executable, "-m", "html598", *args], cwd=ROOT,
                          capture_output=True, text=True, encoding="utf-8")


class Cli(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp)
        self.bundle = os.path.join(self.tmp, "bundle")
        os.makedirs(os.path.join(self.bundle, "img"))
        with open(os.path.join(self.bundle, "img", "a.png"), "wb") as f:
            f.write(png(9, 4))
        self.page = os.path.join(self.bundle, "page.h598")
        with open(self.page, "w", encoding="utf-8", newline="") as f:
            f.write('<h598 version="5.98"><p><img src="img/a.png" />'
                    '<img src="https://cdn.example/x.png" alt="net" /></p></h598>')

    # Q123: --dump loads bundle images; network images need --network (Q31).
    def test_dump_with_bundle_image(self):
        out = run("--dump", self.page)
        self.assertEqual(out.returncode, 0, out.stderr)
        cmds = json.loads(out.stdout)
        self.assertEqual([c["kind"] for c in cmds], ["image", "rect", "text"])
        self.assertEqual((cmds[0]["w"], cmds[0]["h"]), (9, 4))
        self.assertIn("image denied DENY_NETWORK_DISABLED", out.stderr)

    # Q129: a local start file outside the bundle root exits 1 with DENY_PATH.
    def test_start_outside_bundle(self):
        other = os.path.join(self.tmp, "other")
        os.makedirs(other)
        out = run("--dump", "--bundle-root", other, self.page)
        self.assertEqual(out.returncode, 1)
        self.assertIn("DENY_PATH", out.stderr)
        self.assertEqual(out.stdout, "")

    # §9: live HTTPS only with --network; without it nothing is sent.
    def test_https_start_needs_network(self):
        out = run("--dump", "https://comments.example/page.h598")
        self.assertEqual(out.returncode, 1)
        self.assertIn("DENY_NETWORK_DISABLED", out.stderr)

    # R4-4: parse failures exit 1; §10 error with a source location and reason.
    def test_parse_failure_exit_code(self):
        bad = os.path.join(self.bundle, "bad.h598")
        with open(bad, "w", encoding="utf-8", newline="") as f:
            f.write('<h598 version="5.98"><script>x</script></h598>')
        out = run("--dump", bad)
        self.assertEqual(out.returncode, 1)
        self.assertIn("E_UNKNOWN_TAG", out.stderr)
        self.assertIn("line 1, column 22", out.stderr)

    # Q141: --dump runs the scripts and dumps the settled page; Q43
    # --js-engine; §8 integrity errors leave the page visible.
    def test_dump_runs_scripts(self):
        examples = os.path.join(ROOT, "examples")
        work = os.path.join(self.tmp, "ex")
        shutil.copytree(examples, work)
        with open(os.path.join(work, "counter.js"), "a", encoding="utf-8", newline="") as f:
            f.write('ui.setText("value", "42");\n')
        policy = os.path.join(examples, "policy.json")
        for engine in ("dukpy", "mock"):
            with self.subTest(engine=engine):
                out = run("--dump", "--js-engine", engine, "--policy", policy,
                          os.path.join(examples, "counter.h598"))
                self.assertEqual(out.returncode, 0, out.stderr)
                self.assertIn("0", [c.get("text") for c in json.loads(out.stdout)])
                out = run("--dump", "--js-engine", engine, "--policy", policy,
                          os.path.join(work, "counter.h598"))
                self.assertEqual(out.returncode, 0, out.stderr)
                self.assertIn("E_INTEGRITY", out.stderr)
                texts = [c.get("text") for c in json.loads(out.stdout)]
                self.assertIn("0", texts)
                self.assertNotIn("42", texts)

    def test_unknown_engine(self):  # Q43
        out = run("--dump", "--js-engine", "v8", self.page)
        self.assertNotEqual(out.returncode, 0)

    # §6 --policy/--bundle-root, §9 --network, Q4 --dump/--wbe-source.
    def test_help_lists_flags(self):
        out = run("--help")
        for flag in ("--policy", "--bundle-root", "--network", "--dump", "--wbe-source",
                     "--js-engine"):
            self.assertIn(flag, out.stdout)


if __name__ == "__main__":
    unittest.main()
