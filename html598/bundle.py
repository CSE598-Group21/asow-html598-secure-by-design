"""Local bundle file access.

Spec §8: "For local documents and assets, the browser resolves each path,
including symlinks, and rejects targets outside the selected bundle before
opening them." Spec §9: "For local navigation, the browser requires a .h598
extension and a resolved path inside the bundle."
Decisions Q61, Q106, Q123, Q126, R4-1, R4-3: paths are relative to the
current document's folder; a leading "/", queries, fragments and backslashes
are rejected; ".." is allowed only if the target stays inside. Legitimate
in-bundle symlinks are resolved first; the resolved path is then opened
relative to the bundle directory fixed at startup, component by component
with O_NOFOLLOW, so symlinks created later are not followed. Only regular
files are read. Decision Q178: on Windows the same guarantees come from
html598/winfs.py (relative NtCreateFile opens that never follow links, from a
root handle held until close()); every OS rejects names that are not portable
(html598/paths.py).
"""
import os
import stat
import sys

from .paths import inside, path_problem

WINDOWS = sys.platform == "win32"


class BundleError(Exception):
    def __init__(self, code, reason):
        super().__init__(f"{code}: {reason}")
        self.code = code
        self.reason = reason


class Bundle:
    def __init__(self, root):
        self.root = os.path.realpath(root)
        self.fd = None                     # POSIX root descriptor
        self.handle = None                 # Windows root handle (Q178)
        if WINDOWS:
            from . import winfs
            try:
                self.handle = winfs.open_root(self.root)         # Q106: held until close()
            except winfs.WinFsError as e:
                raise (FileNotFoundError if e.kind == "not_found" else NotADirectoryError)(
                    f"bundle root {self.root!r} is not an existing directory") from None
        else:
            self.fd = os.open(self.root, os.O_RDONLY | os.O_DIRECTORY)

    def close(self):
        """Release the bundle folder (Q178). Safe to call more than once."""
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None
        if self.handle is not None:
            from . import winfs
            winfs.close_root(self.handle)
            self.handle = None

    @property
    def closed(self):
        return self.fd is None and self.handle is None

    def resolve(self, ref, base_dir=""):
        """Bundle-relative identity of ref, resolved from base_dir."""
        if (not ref or ref.startswith("/") or "?" in ref or "#" in ref or "\\" in ref
                or any(ord(c) < 0x20 or ord(c) == 0x7F for c in ref)):
            raise BundleError("DENY_PATH", f"{ref!r} is not a relative bundle path "
                              "(no leading /, query, fragment, or backslash)")
        problem = path_problem(ref)
        if problem:
            raise BundleError("DENY_PATH", f"{ref!r} is not a portable bundle path: {problem}")
        target = os.path.realpath(os.path.join(self.root, base_dir, ref))
        if target == self.root or not inside(self.root, target):
            raise BundleError("DENY_PATH", f"{ref!r} resolves outside the bundle")
        identity = os.path.relpath(target, self.root).replace(os.sep, "/")
        problem = path_problem(identity)
        if problem:
            raise BundleError("DENY_PATH", f"{ref!r} resolves to a name that is not portable: "
                              f"{problem}")
        return identity

    def resolve_document(self, ref, base_dir=""):
        identity = self.resolve(ref, base_dir)
        if not identity.endswith(".h598"):
            raise BundleError("DENY_EXTENSION", f"{ref!r} resolves to {identity!r}, "
                              "not a .h598 document")
        return identity

    def read(self, identity, limit):
        """Read at most limit + 1 bytes of a regular file (Q32/R2)."""
        if path_problem(identity) or identity in ("", ".") or ".." in identity.split("/"):
            raise BundleError("DENY_PATH", f"{identity!r} is not a portable bundle path")
        if self.closed:                    # never fall back to the working directory
            raise BundleError("DENY_PATH", "the bundle is closed")
        parts = identity.split("/")
        if WINDOWS:
            return self._read_windows(identity, parts, limit)
        fds = []
        try:
            dir_fd = self.fd
            for part in parts[:-1]:
                dir_fd = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                                 dir_fd=dir_fd)
                fds.append(dir_fd)
            fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                         dir_fd=dir_fd)
            fds.append(fd)
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                raise BundleError("DENY_PATH", f"{identity!r} is not a regular file")
            chunks = []
            remaining = limit + 1
            while remaining > 0:
                data = os.read(fd, min(remaining, 65536))
                if not data:
                    break
                chunks.append(data)
                remaining -= len(data)
            return b"".join(chunks)
        except FileNotFoundError:
            raise BundleError("E_NOT_FOUND", f"{identity!r} does not exist") from None
        except OSError as e:   # ELOOP / ENOTDIR from O_NOFOLLOW: a new symlink
            raise BundleError("DENY_PATH", f"cannot open {identity!r} without following "
                              "links") from None      # Q138: no raw OS text
        finally:
            for fd in fds:
                os.close(fd)

    def _read_windows(self, identity, parts, limit):
        from . import winfs
        try:
            return winfs.read(self.handle, parts, limit)
        except winfs.WinFsError as e:
            if e.kind == "not_found":
                raise BundleError("E_NOT_FOUND", f"{identity!r} does not exist") from None
            raise BundleError("DENY_PATH", f"cannot open {identity!r} without following "
                              "links") from None      # Q138: no raw OS text
        except OSError:
            raise BundleError("DENY_PATH", f"cannot read {identity!r}") from None
