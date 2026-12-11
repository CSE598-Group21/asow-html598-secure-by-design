"""Shared test helpers: in-memory images (Decision Q83) and page builders."""
import io
import os
import sys
import unittest

from PIL import Image

WINDOWS = sys.platform == "win32"


def new_session(test, **kw):
    """A Session that is closed when the test ends (Q178: on Windows the
    session holds the bundle folder open until it is closed)."""
    from html598.session import Session
    session = Session(**kw)
    test.addCleanup(session.close)
    return session


def _git_repo_onexc(func, path, exc):
    """shutil.rmtree error handler for temporary Git repositories (Q181).
    Git stores object files read-only; Windows refuses to delete them. Only
    that case is retried: a PermissionError while deleting a read-only file
    inside a .git directory. Every other error is raised."""
    import stat
    parts = os.path.normpath(path).split(os.sep)
    if (isinstance(exc, PermissionError) and func in (os.unlink, os.remove)
            and ".git" in parts[:-1] and os.path.isfile(path)
            and not os.stat(path).st_mode & stat.S_IWRITE):
        os.chmod(path, stat.S_IREAD | stat.S_IWRITE)
        func(path)
        return
    raise exc


def rmtree_git_repo(path):
    """Remove a temporary folder that holds a Git repository (Q181)."""
    import shutil
    shutil.rmtree(path, onexc=_git_repo_onexc)


def symlink(test, target, link):
    """os.symlink for tests (Q181). On Windows a directory link needs
    target_is_directory, and creating any symlink needs Developer Mode or
    administrator rights; when Windows refuses, the test is skipped with that
    reason (reported in the run). On other systems errors are not hidden."""
    base = os.path.dirname(link) if not os.path.isabs(target) else ""
    if WINDOWS:
        target = target.replace("/", "\\")
    is_dir = os.path.isdir(os.path.join(base, target))
    try:
        os.symlink(target, link, target_is_directory=is_dir)
    except OSError as e:
        if WINDOWS and getattr(e, "winerror", None) == 1314:   # ERROR_PRIVILEGE_NOT_HELD
            raise unittest.SkipTest("Windows refused to create a symlink (needs Developer "
                                    "Mode or administrator rights)") from None
        raise


def png(width, height, color=(255, 0, 0), pad_to=None):
    """PNG bytes; pad_to appends bytes after IEND to reach an exact size."""
    buf = io.BytesIO()
    Image.new("RGB", (width, height), color).save(buf, format="PNG")
    data = buf.getvalue()
    if pad_to is not None:
        assert pad_to >= len(data), (pad_to, len(data))
        data += b"\0" * (pad_to - len(data))
    return data


def encoded(width, height, fmt, **kw):
    buf = io.BytesIO()
    Image.new("RGB", (width, height), (0, 128, 0)).save(buf, format=fmt, **kw)
    return buf.getvalue()


def animated_gif():
    """Two frames: red first, blue second."""
    frames = [Image.new("RGB", (4, 4), c) for c in ((255, 0, 0), (0, 0, 255))]
    buf = io.BytesIO()
    frames[0].save(buf, format="GIF", save_all=True, append_images=frames[1:],
                   duration=100, loop=0)
    return buf.getvalue()


def doc(body, title=None):
    t = f' title="{title}"' if title else ""
    return f'<h598 version="5.98"{t}>{body}</h598>'.encode("utf-8")
