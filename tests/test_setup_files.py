"""Stage 9: setup files. Decisions Q169 (pinned WBE fetch), Q170 (dev setup).
No network: the fetch script is exercised only against local checkouts.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

from tests.helpers import rmtree_git_repo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PIN = "6935c28b488e861292a2d48d0047b20e4df59b6a"
SCRIPT = os.path.join(ROOT, "tools", "fetch_wbe.py")


def git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True,
                          encoding="utf-8", check=True).stdout


class FetchWbe(unittest.TestCase):
    """Q169: clone at the pinned SHA; if an existing checkout has the wrong
    SHA, report the mismatch and stop before changing it."""

    def project(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(rmtree_git_repo, tmp)              # holds vendor/wbe repositories
        os.makedirs(os.path.join(tmp, "tools"))
        os.makedirs(os.path.join(tmp, "vendor"))
        shutil.copy(SCRIPT, os.path.join(tmp, "tools", "fetch_wbe.py"))
        shutil.copy(os.path.join(ROOT, "vendor", "WBE_PIN"), os.path.join(tmp, "vendor", "WBE_PIN"))
        return tmp

    def run_script(self, tmp):
        return subprocess.run([sys.executable, os.path.join(tmp, "tools", "fetch_wbe.py")],
                              cwd=tmp, capture_output=True, text=True, encoding="utf-8")

    # Q169: the pin file is the recorded SHA.
    def test_pin_file(self):
        with open(os.path.join(ROOT, "vendor", "WBE_PIN"), encoding="utf-8") as f:
            self.assertEqual(f.read().strip(), PIN)

    # Q169: an existing checkout at the pinned SHA is accepted unchanged.
    def test_existing_checkout_at_pin(self):
        tmp = self.project()
        wbe = os.path.join(tmp, "vendor", "wbe")
        git(tmp, "clone", "-q", "--shared", "--no-checkout", os.path.join(ROOT, "vendor", "wbe"), wbe)
        git(wbe, "-c", "advice.detachedHead=false", "checkout", "-q", PIN)
        r = self.run_script(tmp)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(PIN, r.stdout)

    # Q169: wrong SHA -> report the mismatch and stop before changing it.
    def test_wrong_sha_stops_without_changes(self):
        tmp = self.project()
        wbe = os.path.join(tmp, "vendor", "wbe")
        os.makedirs(wbe)
        git(wbe, "init", "-q")
        with open(os.path.join(wbe, "file.txt"), "w", encoding="utf-8", newline="") as f:
            f.write("local work\n")
        git(wbe, "add", "file.txt")
        git(wbe, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm", "x")
        before = git(wbe, "rev-parse", "HEAD").strip()
        r = self.run_script(tmp)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn(before, r.stderr)
        self.assertIn(PIN, r.stderr)
        self.assertIn("mismatch", r.stderr.lower())
        self.assertEqual(git(wbe, "rev-parse", "HEAD").strip(), before)
        with open(os.path.join(wbe, "file.txt"), encoding="utf-8") as f:
            self.assertEqual(f.read(), "local work\n")

    # Q169: a folder that is not a git checkout is left alone.
    def test_non_git_folder_left_alone(self):
        tmp = self.project()
        wbe = os.path.join(tmp, "vendor", "wbe")
        os.makedirs(wbe)
        with open(os.path.join(wbe, "keep.txt"), "w", encoding="utf-8", newline="") as f:
            f.write("keep\n")
        r = self.run_script(tmp)
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(os.listdir(wbe), ["keep.txt"])

    # Q169: vendor/wbe/ is ignored; vendor/WBE_PIN is not.
    # The rules are checked in a throwaway repository holding this .gitignore,
    # so the test works in any copy of the project (a clone or not).
    def test_ignore_rules(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(rmtree_git_repo, tmp)              # a throwaway repository
        git(tmp, "init", "-q")
        shutil.copy(os.path.join(ROOT, ".gitignore"), tmp)
        for path, ignored in (("vendor/wbe/", True), ("vendor/WBE_PIN", False),
                              ("realworld/", True), ("tools/fetch_wbe.py", False)):
            with self.subTest(path=path):
                r = subprocess.run(["git", "-c", f"core.excludesFile={os.devnull}", "check-ignore",
                                    "-q", path], cwd=tmp)
                self.assertEqual(r.returncode, 0 if ignored else 1)


class DevSetup(unittest.TestCase):
    # Q170: .python-version and requirements-dev.txt.
    def test_python_version_file(self):
        with open(os.path.join(ROOT, ".python-version"), encoding="utf-8") as f:
            self.assertEqual(f.read().strip(), "3.12.13")

    def test_requirements_dev(self):
        with open(os.path.join(ROOT, "requirements-dev.txt"), encoding="utf-8") as f:
            lines = [l.strip() for l in f if l.strip() and not l.startswith("#")]
        self.assertEqual(lines, ["-r requirements.txt", "-r requirements-converter.txt",
                                 "-r requirements-js.txt", "coverage==7.18.0"])

    def test_all_pins_exact(self):
        for name in ("requirements.txt", "requirements-converter.txt", "requirements-js.txt"):
            with open(os.path.join(ROOT, name), encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith("#"):
                        with self.subTest(line=line):
                            self.assertRegex(line, r"^[A-Za-z0-9_.-]+==[0-9][0-9A-Za-z.]*$")


def load_tool(name):
    import importlib.util
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, "tools", name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Traceability(unittest.TestCase):
    """Q172: tools/gen_traceability.py regenerates tests/TRACEABILITY.md
    from documented inputs, without /tmp files. These checks build the
    matrix with every status "NOT RUN", so they do not re-run the suite."""

    @classmethod
    def setUpClass(cls):
        cls.G = load_tool("gen_traceability")
        cls.text = cls.G.render({}, total=0, stage=9)

    # Q172: every discovered test appears in exactly one row.
    def test_every_test_mapped_once(self):
        ids = self.G.discover_ids()
        rows = self.G.row_ids(self.text)
        self.assertEqual(sorted(set(ids) - set(rows)), [])
        self.assertEqual(sorted({r for r in rows if rows.count(r) > 1}), [])

    # Q172: every generated row cites a spec section or a decision.
    def test_rows_cite_spec_or_decision(self):
        uncited = [line for line in self.text.splitlines()
                   if line.startswith("| — |") or line.startswith("|  |")]
        self.assertEqual(uncited, [])

    # Q166, Q172: the §10 limits section appears once (an earlier ad hoc
    # script appended it twice).
    def test_single_limits_section(self):
        self.assertEqual(self.text.count("\n## §10 limits"), 1)

    # Stage 9 step 6 (Q172): the owner's final acceptance checklist maps each item
    # to its evidence; the true clean-clone run is never marked PASS here.
    def test_acceptance_checklist(self):
        section = self.text.split("\n## Final acceptance checklist", 1)[1].split("\n## ", 1)[0]
        rows = [l for l in section.splitlines() if l.startswith("| ") and "---" not in l
                and not l.startswith("| Item")]
        self.assertEqual(len(rows), len(self.G.CHECKLIST))
        clean = [r for r in rows if "clean clone" in r]
        self.assertEqual(len(clean), 1)
        self.assertTrue(clean[0].endswith("| NOT VERIFIED |"))
        self.assertTrue(any("Sharing preference" in r
                            and r.endswith(f"| {self.G._sharing_status()} |") for r in rows))
        self.assertNotEqual(self.G._sharing_status(), "FAIL")

    # Q181: only the platform skips documented in docs/PLATFORMS.md are
    # accepted; any other skip fails the acceptance checklist.
    def test_only_documented_platform_skips(self):
        ok = {"a.B.test_x": "Windows has no FIFOs (os.mkfifo); see Q178 Windows tests",
              "a.B.test_y": "Windows junctions and handle sharing rules exist only on Windows (Q178)"}
        self.assertEqual(self.G.unexpected_skips(ok), [])
        self.assertEqual(self.G.unexpected_skips(dict(ok, **{"a.B.test_z": "DukPy missing"})),
                         ["a.B.test_z"])

    # Q172: manual checks keep their recorded status (never PASS by default).
    def test_manual_checks_not_verified(self):
        manual = self.text.split("\n## Manual checks", 1)[1]
        self.assertIn("Trackpad scrolling", manual)
        self.assertEqual([l for l in manual.splitlines() if l.startswith("| ")
                          and not l.endswith("| NOT VERIFIED |") and "---" not in l
                          and not l.startswith("| Spec")], [])


class Benchmark(unittest.TestCase):
    """Q52: tools/benchmark.py measures parsing, hashing, authorization,
    rendering and transport separately, records sizes and run count, and
    labels the RecordingTransport timings as simulated."""

    # Q52, §14 "Performance validation": a one-run smoke check of the tool.
    def test_benchmark_report(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        out = os.path.join(tmp, "BENCHMARK.md")
        r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "benchmark.py"),
                            "--runs", "1", "--no-snapshot", "--out", out],
                           cwd=ROOT, capture_output=True, text=True, timeout=300, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)
        with open(out, encoding="utf-8") as f:
            text = f.read()
        for phase in ("parsing", "hashing", "authorization", "rendering",
                      "transport (simulated)"):
            self.assertIn(f"| {phase} |", text)
        self.assertIn("Runs per measurement: 1", text)
        self.assertIn("ordinary_article.html", text)
        self.assertIn("long article", text)
        self.assertIn("RecordingTransport", text)
        self.assertIn("Input bytes", text)


if __name__ == "__main__":
    unittest.main()
