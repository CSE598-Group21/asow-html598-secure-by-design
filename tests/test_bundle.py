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
from tests.helpers import WINDOWS, symlink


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

    # Q178 step 5: names that Windows would treat as a device, a drive, an
    # alternate data stream, or a different file (trailing dot or space) are
    # rejected on every OS, so a bundle behaves the same everywhere.
    def test_windows_unsafe_names_rejected_on_every_os(self):
        for ref in ("CON.h598", "nul", "dir/aux.png", "com1.txt", "LPT9.h598", "COM\u00b9.png",
                    "conin$.png", "page.h598:stream", "C:page.h598", "a<b.png", 'a"b.png',
                    "a>b.png", "a|b.png", "a*b.png", "pic.png.", "pic.png ", "dir./pic.png",
                    "dir /pic.png"):
            with self.subTest(ref=ref):
                self.assertEqual(self.code(self.bundle.resolve, ref, ""), "DENY_PATH")
                self.assertEqual(self.code(self.bundle.read, ref, 100), "DENY_PATH")

    def test_similar_ordinary_names_allowed(self):  # Q178 step 5: no over-blocking
        for name in ("console.png", "nullable.png", "com10.png", "a.b.c.png", "aux-notes.png"):
            with self.subTest(name=name):
                self.write(name, b"ok")
                self.assertEqual(self.bundle.resolve(name, ""), name)
                self.assertEqual(self.bundle.read(name, 100), b"ok")

    def test_bundle_root_itself_rejected(self):  # R4-3
        self.assertEqual(self.code(self.bundle.resolve, "..", "dir"), "DENY_PATH")
        self.assertEqual(self.code(self.bundle.resolve, ".", ""), "DENY_PATH")

    # §8 "including symlinks"
    def test_symlink_escape(self):
        symlink(self, self.outside, os.path.join(self.root, "out"))
        symlink(self, os.path.join(self.outside, "secret.h598"), os.path.join(self.root, "s.h598"))
        for ref in ("out/secret.h598", "s.h598", "out/missing.png"):
            with self.subTest(ref=ref):
                self.assertEqual(self.code(self.bundle.resolve, ref, ""), "DENY_PATH")

    def test_in_bundle_symlink_resolved(self):  # Q123 legitimate in-bundle symlinks
        symlink(self, "dir", os.path.join(self.root, "alias"))
        self.assertEqual(self.bundle.resolve("alias/pic.png", ""), "dir/pic.png")

    # §9 / Q126 ".h598 extension" on the resolved path
    def test_document_extension(self):
        self.assertEqual(self.bundle.resolve_document("doc.h598", "dir"), "dir/doc.h598")
        self.assertEqual(self.code(self.bundle.resolve_document, "pic.png", "dir"),
                         "DENY_EXTENSION")
        symlink(self, "dir/pic.png", os.path.join(self.root, "fake.h598"))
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
        symlink(self, os.path.join(self.outside, "secret.h598"),
                   os.path.join(self.root, "dir", "pic.png"))
        self.assertEqual(self.code(self.bundle.read, identity, 100), "DENY_PATH")

    def test_new_directory_symlink_not_followed(self):
        identity = self.bundle.resolve("sub/deep.png", "dir")
        os.rename(os.path.join(self.root, "dir", "sub"), os.path.join(self.root, "moved"))
        symlink(self, self.outside, os.path.join(self.root, "dir", "sub"))
        with open(os.path.join(self.outside, "deep.png"), "wb") as f:
            f.write(b"evil")
        self.assertEqual(self.code(self.bundle.read, identity, 100), "DENY_PATH")

    # Q123: read regular files only.
    def test_regular_files_only(self):
        self.assertEqual(self.code(self.bundle.read, "dir", 100), "DENY_PATH")

    # Q123: a FIFO is not a regular file (Q181: Windows has no FIFOs; its
    # non-regular files are covered by the Q178 Windows tests).
    @unittest.skipIf(WINDOWS, "Windows has no FIFOs (os.mkfifo); see Q178 Windows tests")
    def test_fifo_rejected(self):
        fifo = os.path.join(self.root, "dir", "fifo.png")
        os.mkfifo(fifo)
        self.assertEqual(self.code(self.bundle.read, "dir/fifo.png", 100), "DENY_PATH")

    # Q106: the bundle directory is fixed at startup; a directory put in its
    # place later is never read. POSIX keeps reading the original directory
    # through its descriptor. Q178: on Windows the session holds the folder
    # open without delete sharing, so it cannot be moved at all.
    def test_root_fixed_at_startup(self):
        self.assertEqual(self.bundle.root, os.path.realpath(self.root))
        if WINDOWS:
            with self.assertRaises(PermissionError):
                os.rename(self.root, self.root + "-moved")
        else:
            os.rename(self.root, self.root + "-moved")
            os.makedirs(self.root)
            with open(os.path.join(self.root, "page.h598"), "wb") as f:
                f.write(b"replacement")
        self.assertEqual(self.bundle.read("page.h598", 100), b"page")

    # Q178: closing the bundle releases the folder so cleanup can run; a
    # closed bundle reads nothing.
    def test_close_releases_folder(self):
        self.bundle.close()
        self.bundle.close()                                  # closing twice is harmless
        os.rename(self.root, self.root + "-moved")
        os.rename(self.root + "-moved", self.root)
        self.assertEqual(self.code(self.bundle.read, "page.h598", 100), "DENY_PATH")


def junction(target, link):
    import _winapi
    _winapi.CreateJunction(target, link)


@unittest.skipUnless(WINDOWS, "Windows junctions and handle sharing rules exist only on Windows (Q178)")
class WindowsLinks(Base):
    """Q178 on Windows: junctions (no special rights needed) and swaps
    between resolution and opening never lead outside the bundle."""

    # §8 "including symlinks": a junction that points outside is rejected.
    def test_junction_escape_rejected(self):
        junction(self.outside, os.path.join(self.root, "jout"))
        self.assertEqual(self.code(self.bundle.resolve, "jout/secret.h598", ""), "DENY_PATH")

    # Q123: a legitimate in-bundle junction resolves to its target.
    def test_in_bundle_junction_resolved(self):
        junction(os.path.join(self.root, "dir"), os.path.join(self.root, "jalias"))
        identity = self.bundle.resolve("jalias/pic.png", "")
        self.assertEqual(identity, "dir/pic.png")
        self.assertEqual(self.bundle.read(identity, 100), b"png-bytes")

    # Q123, Q178 step 2: a directory swapped for a junction after resolution
    # is not followed.
    def test_swapped_junction_not_followed(self):
        identity = self.bundle.resolve("dir/pic.png", "")
        with open(os.path.join(self.outside, "pic.png"), "wb") as f:
            f.write(b"outside-bytes")
        os.rename(os.path.join(self.root, "dir"), os.path.join(self.root, "dir-old"))
        junction(self.outside, os.path.join(self.root, "dir"))
        self.assertEqual(self.code(self.bundle.read, identity, 100), "DENY_PATH")

    # Q178 step 2: a junction swapped in for the bundle root's child at the
    # last component is refused too.
    def test_swapped_junction_as_last_component(self):
        identity = self.bundle.resolve("dir/sub", "")
        os.rename(os.path.join(self.root, "dir", "sub"), os.path.join(self.root, "dir", "sub-old"))
        junction(self.outside, os.path.join(self.root, "dir", "sub"))
        self.assertEqual(self.code(self.bundle.read, identity, 100), "DENY_PATH")

    # Q123: a directory with a document name is not a regular file.
    def test_directory_named_like_a_document(self):
        os.makedirs(os.path.join(self.root, "folder.h598"))
        self.assertEqual(self.code(self.bundle.read, "folder.h598", 100), "DENY_PATH")

    # Q178 step 1: the bundle folder cannot be replaced while it is held, so
    # it cannot be swapped for a junction either.
    def test_root_cannot_be_replaced_while_open(self):
        with self.assertRaises(PermissionError):
            os.rename(self.root, self.root + "-moved")
        with self.assertRaises(OSError):
            os.rmdir(self.root)
        self.assertEqual(self.bundle.read("page.h598", 100), b"page")


class WinFsPure(unittest.TestCase):
    """Q178: the Windows module imports on every OS; its NTSTATUS mapping is
    checked everywhere (the system calls run only on Windows)."""

    def test_status_mapping(self):
        from html598 import winfs
        self.assertEqual(winfs.status_kind(0xC0000034), "not_found")   # OBJECT_NAME_NOT_FOUND
        self.assertEqual(winfs.status_kind(0xC000003A), "not_found")   # OBJECT_PATH_NOT_FOUND
        self.assertEqual(winfs.status_kind(-1073741772), "not_found")  # signed 0xC0000034
        for status in (0xC0000022, 0xC00000BA, 0xC0000103, 0xC000050B):
            with self.subTest(status=hex(status)):
                self.assertEqual(winfs.status_kind(status), "deny")


if __name__ == "__main__":
    unittest.main()
