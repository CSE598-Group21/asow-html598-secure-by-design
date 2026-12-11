"""Stage 9 portability (Q179-Q182): the same files, bytes and behaviour on
Windows, Linux and macOS.

Owner requirement: native support on all three systems with the same
features and security protections.
"""
import ast
import os
import shutil
import subprocess
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCES = ["html598", "converter", "tools", "tests"]


def python_files():
    for top in SOURCES:
        for dirpath, dirnames, filenames in os.walk(os.path.join(ROOT, top)):
            dirnames[:] = [d for d in dirnames if d != "__pycache__"]
            for name in sorted(filenames):
                if name.endswith(".py"):
                    yield os.path.join(dirpath, name)


def _kw(call, name):
    return next((k.value for k in call.keywords if k.arg == name), None)


def _const(node):
    return node.value if isinstance(node, ast.Constant) else None


def text_open_without_encoding(tree):
    """open(...) calls in text mode with no encoding= (Windows defaults to
    the ANSI code page, not UTF-8)."""
    out = []
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                and node.func.id == "open"):
            continue
        mode = _const(node.args[1]) if len(node.args) > 1 else _const(_kw(node, "mode"))
        if len(node.args) > 1 and mode is None:
            continue                                   # computed mode: not checked
        if "b" in (mode or "r"):
            continue
        if _kw(node, "encoding") is None:
            out.append(node.lineno)
    return out


def text_subprocess_without_encoding(tree):
    """subprocess calls with text=True or universal_newlines=True and no
    encoding= (decoded with the ANSI code page on Windows)."""
    out = []
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and isinstance(node.func.value, ast.Name) and node.func.value.id == "subprocess"):
            continue
        text = _const(_kw(node, "text")) or _const(_kw(node, "universal_newlines"))
        if text and _kw(node, "encoding") is None:
            out.append(node.lineno)
    return out


def posix_only_strings(source):
    bad = []
    for i, line in enumerate(source.splitlines(), 1):
        if "/dev/null" in line or '["sh",' in line:
            bad.append(i)
    return bad


class SourceRules(unittest.TestCase):
    # Q181 / owner requirement: files are read and written as UTF-8 on every
    # OS, never with the platform's default code page.
    def test_text_files_opened_as_utf8(self):
        found = {}
        for path in python_files():
            with open(path, encoding="utf-8") as f:
                tree = ast.parse(f.read(), path)
            lines = text_open_without_encoding(tree) + text_subprocess_without_encoding(tree)
            if lines:
                found[os.path.relpath(path, ROOT)] = sorted(lines)
        self.assertEqual(found, {})

    # Q180, Q181: no shell or /dev/null assumptions in code or tests.
    def test_no_posix_shell_assumptions(self):
        found = {}
        for path in python_files():
            with open(path, encoding="utf-8") as f:
                lines = posix_only_strings(f.read())
            if lines and os.path.basename(path) != "test_portability.py":
                found[os.path.relpath(path, ROOT)] = lines
        self.assertEqual(found, {})

    # Q180: setup is a Python script, not a shell script.
    def test_setup_script_is_python(self):
        self.assertTrue(os.path.isfile(os.path.join(ROOT, "tools", "fetch_wbe.py")))
        self.assertFalse(os.path.exists(os.path.join(ROOT, "tools", "fetch_wbe.sh")))


class LineEndings(unittest.TestCase):
    """Q179: .gitattributes makes every checkout byte-identical, so the
    approved script digest and the byte-exact fixtures match on Windows."""

    def attrs(self, path):
        tmp = tempfile.mkdtemp()
        from tests.helpers import rmtree_git_repo
        self.addCleanup(rmtree_git_repo, tmp)              # a throwaway repository
        subprocess.run(["git", "init", "-q"], cwd=tmp, check=True)
        shutil.copy(os.path.join(ROOT, ".gitattributes"), tmp)
        out = subprocess.run(["git", "check-attr", "text", "eol", "binary", "--", path], cwd=tmp,
                             capture_output=True, text=True, encoding="utf-8", check=True).stdout
        return {line.split(": ")[1]: line.split(": ")[2] for line in out.splitlines()}

    def test_byte_exact_files_never_converted(self):
        for path in ("examples/counter.js", "examples/counter.h598", "examples/policy.json",
                     "tests/legacy/windows1252.html", "tests/legacy/bom_utf8.html",
                     "tests/pages/request_forms.h598", "tests/certs/test_example.pem"):
            with self.subTest(path=path):
                self.assertEqual(self.attrs(path)["text"], "unset")

    def test_images_binary(self):
        self.assertEqual(self.attrs("docs/figure1.png")["binary"], "set")

    def test_other_text_checked_out_with_lf(self):
        for path in ("html598/parser.py", "README.md", "docs/DESIGN.md", "tests/test_parser.py"):
            with self.subTest(path=path):
                a = self.attrs(path)
                self.assertEqual((a["eol"]), "lf")

    # Q179: the working copy of the approved script has the digest in the
    # policy (it would not if Git converted it to CRLF).
    def test_counter_digest_matches_policy(self):
        import hashlib
        import json
        with open(os.path.join(ROOT, "examples", "counter.js"), "rb") as f:
            data = f.read()
        with open(os.path.join(ROOT, "examples", "policy.json"), encoding="utf-8") as f:
            digest = json.load(f)["documents"][0]["scripts"][0]["sha256"]
        self.assertNotIn(b"\r", data)
        self.assertEqual(hashlib.sha256(data).hexdigest(), digest)


class CliOutput(unittest.TestCase):
    """Q181, owner requirement (same behaviour on every OS): the CLIs write UTF-8
    even when the platform's stream encoding is a legacy code page, as for a
    redirected stream on Windows. PYTHONIOENCODING=cp1252 simulates that."""

    def run_cli(self, *args):
        import sys
        env = dict(os.environ, PYTHONIOENCODING="cp1252")
        return subprocess.run([sys.executable, "-m", *args], cwd=ROOT, env=env,
                              capture_output=True)

    def test_browser_error_message_is_utf8(self):
        r = self.run_cli("html598", "--dump", "missing-日本-é.h598")
        self.assertEqual(r.returncode, 1, r.stderr)
        text = r.stderr.decode("utf-8")
        self.assertIn("missing-日本-é.h598", text)
        self.assertNotIn("Traceback", text)

    def test_converter_error_message_is_utf8(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        r = self.run_cli("converter", os.path.join(tmp, "missing-日本.html"),
                         "-o", os.path.join(tmp, "out.h598"))
        self.assertNotEqual(r.returncode, 0)
        text = r.stderr.decode("utf-8")
        self.assertIn("missing-日本.html", text)
        self.assertNotIn("Traceback", text)


class DemoSetup(unittest.TestCase):
    # Q180: the README security demos are prepared by one Python command on
    # every OS (no rm/cp/printf/shasum).
    def test_demo_setup(self):
        import hashlib
        import json
        import sys
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        out = os.path.join(tmp, "demo-out")
        for _ in range(2):                                  # rerunnable
            r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "demo_setup.py"),
                                "--out", out], cwd=ROOT, capture_output=True, text=True,
                               encoding="utf-8")
            self.assertEqual(r.returncode, 0, r.stderr)
        with open(os.path.join(ROOT, "examples", "counter.js"), "rb") as f:
            original = f.read()
        with open(os.path.join(out, "tampered", "counter.js"), "rb") as f:
            self.assertEqual(f.read(), original + b"// changed\n")
        self.assertTrue(os.path.isfile(os.path.join(out, "tampered", "counter.h598")))
        with open(os.path.join(out, "bad-policy.json"), encoding="utf-8") as f:
            self.assertEqual(json.load(f), {"version": 2, "documents": []})
        self.assertIn(hashlib.sha256(original).hexdigest(), r.stdout)


class GitRepoCleanup(unittest.TestCase):
    """Q181: temporary Git repositories are removed on every OS. Git marks
    its object files read-only, which Windows refuses to delete; the cleanup
    makes only those files writable and retries. Any other cleanup error is
    raised."""

    def setUp(self):
        from tests.helpers import _git_repo_onexc
        self.onexc = _git_repo_onexc
        self.tmp = tempfile.mkdtemp()
        from tests.helpers import rmtree_git_repo
        self.addCleanup(rmtree_git_repo, self.tmp)

    def readonly(self, *parts):
        import stat
        path = os.path.join(self.tmp, *parts)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(b"x")
        os.chmod(path, stat.S_IREAD)
        return path

    def test_read_only_git_object_retried(self):
        path = self.readonly("repo", ".git", "objects", "5d", "0cfc")
        self.onexc(os.unlink, path, PermissionError(13, "Access is denied", path))
        self.assertFalse(os.path.exists(path))

    def test_other_read_only_file_raises(self):
        path = self.readonly("repo", "notes.txt")
        with self.assertRaises(PermissionError):
            self.onexc(os.unlink, path, PermissionError(13, "Access is denied", path))
        self.assertTrue(os.path.exists(path))
        import stat
        os.chmod(path, stat.S_IREAD | stat.S_IWRITE)      # so this test's cleanup can run

    def test_other_errors_raise(self):
        path = os.path.join(self.tmp, "repo", ".git", "objects")
        os.makedirs(path)
        with self.assertRaises(OSError):
            self.onexc(os.rmdir, path, OSError(32, "in use", path))     # not read-only
        with self.assertRaises(FileNotFoundError):
            self.onexc(os.unlink, path + "/gone", FileNotFoundError(2, "missing"))

    def test_whole_repository_removed(self):
        from tests.helpers import rmtree_git_repo
        repo = os.path.join(self.tmp, "repo")
        os.makedirs(repo)
        subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
        with open(os.path.join(repo, "f.txt"), "wb") as f:
            f.write(b"x")
        subprocess.run(["git", "add", "f.txt"], cwd=repo, check=True)
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                        "commit", "-qm", "x"], cwd=repo, check=True)
        rmtree_git_repo(repo)
        self.assertFalse(os.path.exists(repo))


class ReadmeExamples(unittest.TestCase):
    # Review finding (R9-20): every README code block that uses demo-out/
    # creates it first with tools/demo_setup.py, so each example works on
    # its own in a fresh checkout.
    def test_demo_out_blocks_are_self_contained(self):
        import re
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            text = f.read()
        blocks = re.findall(r"```(?:sh|powershell)?\n(.*?)```", text, re.S)
        using = [b for b in blocks if "demo-out/" in b]
        self.assertTrue(using)
        for block in using:
            with self.subTest(block=block.splitlines()[0]):
                first = [line for line in block.splitlines() if line.strip()][0]
                self.assertTrue(first.startswith("python tools/demo_setup.py"), block)


class TkSmoke(unittest.TestCase):
    # Q182: tools/tk_smoke.py opens the counter page in the real Tk window,
    # clicks "Add one" and sees the count change, on every OS.
    def test_tk_smoke_tool(self):
        import sys
        r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "tk_smoke.py")],
                           cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                           timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("Tk smoke test: PASS", r.stdout)
        self.assertIn("Tk: ", r.stdout)


if __name__ == "__main__":
    unittest.main()
