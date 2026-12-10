"""Stage 5: local bundle files. Spec §8: "For local documents and assets, the
browser resolves each path, including symlinks, and rejects targets outside
the selected bundle before opening them." Spec §9: "For local navigation, the
browser requires a .h598 extension and a resolved path inside the bundle."
Decisions Q61, Q123, Q126, R4-1, R4-3.
"""
import os
import tempfile
import unittest

from html598.bundle import Bundle, BundleError


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = os.path.join(self.tmp.name, "bundle")
        os.makedirs(os.path.join(self.root, "dir", "sub"))
        self.write("page.h598", b"page")
        self.write("dir/doc.h598", b"doc")
        self.write("dir/pic.png", b"png-bytes")
        self.write("dir/sub/deep.png", b"deep")
        self.outside = os.path.join(self.tmp.name, "outside")
        os.makedirs(self.outside)
        with open(os.path.join(self.outside, "secret.h598"), "wb") as f:
            f.write(b"secret")
        self.bundle = Bundle(self.root)

    def tearDown(self):
        self.bundle.close()
        self.tmp.cleanup()

    def write(self, rel, data):
        with open(os.path.join(self.root, rel), "wb") as f:
            f.write(data)

    def code(self, fn, *a, **kw):
        with self.assertRaises(BundleError) as ctx:
            fn(*a, **kw)
        return ctx.exception.code


class Resolve(Base):
    # Q61: relative to the current document; Q123/Q126: reject leading /,
    # ?query, #fragment (images); ".." allowed inside the bundle.
    def test_relative_to_document_folder(self):
        self.assertEqual(self.bundle.resolve("pic.png", "dir"), "dir/pic.png")
        self.assertEqual(self.bundle.resolve("sub/deep.png", "dir"), "dir/sub/deep.png")
        self.assertEqual(self.bundle.resolve("../page.h598", "dir"), "page.h598")
        self.assertEqual(self.bundle.resolve("./doc.h598", "dir"), "dir/doc.h598")

    def test_rejected_forms(self):
        for ref in ("/page.h598", "page.h598?x=1", "pic.png#frag", "a\\b.png", "", "x\x00.png"):
            with self.subTest(ref=ref):
                self.assertEqual(self.code(self.bundle.resolve, ref, "dir"), "DENY_PATH")

    def test_escaping_root(self):
        for ref in ("../../outside/secret.h598", "../" * 5 + "etc/passwd", ".."):
            with self.subTest(ref=ref):
                self.assertEqual(self.code(self.bundle.resolve, ref, "dir"), "DENY_PATH")

    def test_bundle_root_itself_rejected(self):  # R4-3
        self.assertEqual(self.code(self.bundle.resolve, "..", "dir"), "DENY_PATH")
        self.assertEqual(self.code(self.bundle.resolve, ".", ""), "DENY_PATH")

    # §8 "including symlinks"
    def test_symlink_escape(self):
        os.symlink(self.outside, os.path.join(self.root, "out"))
        os.symlink(os.path.join(self.outside, "secret.h598"), os.path.join(self.root, "s.h598"))
        for ref in ("out/secret.h598", "s.h598", "out/missing.png"):
            with self.subTest(ref=ref):
                self.assertEqual(self.code(self.bundle.resolve, ref, ""), "DENY_PATH")

    def test_in_bundle_symlink_resolved(self):  # Q123 legitimate in-bundle symlinks
        os.symlink("dir", os.path.join(self.root, "alias"))
        self.assertEqual(self.bundle.resolve("alias/pic.png", ""), "dir/pic.png")

    # §9 / Q126 ".h598 extension" on the resolved path
    def test_document_extension(self):
        self.assertEqual(self.bundle.resolve_document("doc.h598", "dir"), "dir/doc.h598")
        self.assertEqual(self.code(self.bundle.resolve_document, "pic.png", "dir"),
                         "DENY_EXTENSION")
        os.symlink("dir/pic.png", os.path.join(self.root, "fake.h598"))
        self.assertEqual(self.code(self.bundle.resolve_document, "fake.h598", ""),
                         "DENY_EXTENSION")


class Open(Base):
    # §8 local assets are opened only after resolution inside the bundle (Q123).
    def test_read(self):
        self.assertEqual(self.bundle.read("dir/pic.png", 100), b"png-bytes")

    def test_read_bounded(self):  # R2 / Q32: limit + 1 bytes at most
        self.write("big.png", b"x" * 50)
        self.assertEqual(len(self.bundle.read("big.png", 10)), 11)

    def test_missing_file(self):  # Q126 missing file -> browser error
        self.assertEqual(self.code(self.bundle.read, "dir/nope.png", 10), "E_NOT_FOUND")

    # Q123: open the resolved path relative to the fixed bundle directory
    # without following new symlinks.
    def test_new_symlink_not_followed(self):
        identity = self.bundle.resolve("pic.png", "dir")
        os.remove(os.path.join(self.root, "dir", "pic.png"))
        os.symlink(os.path.join(self.outside, "secret.h598"),
                   os.path.join(self.root, "dir", "pic.png"))
        self.assertEqual(self.code(self.bundle.read, identity, 100), "DENY_PATH")

    def test_new_directory_symlink_not_followed(self):
        identity = self.bundle.resolve("sub/deep.png", "dir")
        os.rename(os.path.join(self.root, "dir", "sub"), os.path.join(self.root, "moved"))
        os.symlink(self.outside, os.path.join(self.root, "dir", "sub"))
        with open(os.path.join(self.outside, "deep.png"), "wb") as f:
            f.write(b"evil")
        self.assertEqual(self.code(self.bundle.read, identity, 100), "DENY_PATH")

    # Q123: read regular files only.
    def test_regular_files_only(self):
        self.assertEqual(self.code(self.bundle.read, "dir", 100), "DENY_PATH")
        fifo = os.path.join(self.root, "dir", "fifo.png")
        os.mkfifo(fifo)
        self.assertEqual(self.code(self.bundle.read, "dir/fifo.png", 100), "DENY_PATH")

    # Q106: the bundle directory is fixed at startup.
    def test_root_fixed_at_startup(self):
        self.assertEqual(self.bundle.root, os.path.realpath(self.root))
        os.rename(self.root, self.root + "-moved")
        os.makedirs(self.root)
        with open(os.path.join(self.root, "page.h598"), "wb") as f:
            f.write(b"replacement")
        self.assertEqual(self.bundle.read("page.h598", 100), b"page")


if __name__ == "__main__":
    unittest.main()
