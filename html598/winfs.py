"""Windows file opening for the bundle (Decision Q178).

The Windows counterpart of the POSIX code in html598/bundle.py, which opens
each path component relative to the parent directory descriptor with
O_NOFOLLOW. Here:

- The bundle root is opened once, when the session starts, and held for
  the whole session (the counterpart of the POSIX root descriptor, Q106).
  It must be a real directory, not a reparse point (symlink, junction,
  mount point). The handle does not grant delete sharing, so the folder
  cannot be renamed, deleted or swapped while the session holds it; the
  session closes it explicitly (Session.close) so the folder is released.
- Each further component is opened with NtCreateFile relative to the parent
  directory handle, starting from the held root handle
  (OBJECT_ATTRIBUTES.RootDirectory, the counterpart of openat's dir_fd), and
  FILE_OPEN_REPARSE_POINT (the counterpart of O_NOFOLLOW): a link is opened
  as itself, never followed, and any handle that is a reparse point is
  refused. Component handles do not grant delete sharing either, so nothing
  on the path can be renamed or replaced during the walk. The same
  relative-open pattern fixed CVE-2022-21658 in Rust's
  std::fs::remove_dir_all.
- Directories are opened with FILE_DIRECTORY_FILE and the last component
  with FILE_NON_DIRECTORY_FILE, and it must be a disk file, so only regular
  files are read (Q123).
- The file is read through its handle; at most limit + 1 bytes (Q32).

Errors never carry OS text (Q138). The module imports on every OS; the
system calls are loaded only when first used on Windows.
"""
import os

FILE_ATTRIBUTE_DIRECTORY = 0x10
FILE_ATTRIBUTE_REPARSE_POINT = 0x400
_NOT_FOUND = {0xC0000034, 0xC000003A}        # OBJECT_NAME / OBJECT_PATH_NOT_FOUND
_WIN32_NOT_FOUND = {2, 3}                   # ERROR_FILE_NOT_FOUND, ERROR_PATH_NOT_FOUND


class WinFsError(Exception):
    """kind is "not_found" or "deny"."""

    def __init__(self, kind):
        super().__init__(kind)
        self.kind = kind


def status_kind(status):
    return "not_found" if (status & 0xFFFFFFFF) in _NOT_FOUND else "deny"


_api = None


def _load():
    global _api
    if _api is not None:
        return _api
    import ctypes
    from ctypes import wintypes as W

    class UNICODE_STRING(ctypes.Structure):
        _fields_ = [("Length", W.USHORT), ("MaximumLength", W.USHORT),
                    ("Buffer", ctypes.c_wchar_p)]

    class OBJECT_ATTRIBUTES(ctypes.Structure):
        _fields_ = [("Length", W.ULONG), ("RootDirectory", W.HANDLE),
                    ("ObjectName", ctypes.POINTER(UNICODE_STRING)), ("Attributes", W.ULONG),
                    ("SecurityDescriptor", ctypes.c_void_p),
                    ("SecurityQualityOfService", ctypes.c_void_p)]

    class IO_STATUS_BLOCK(ctypes.Structure):
        _fields_ = [("Status", ctypes.c_void_p), ("Information", ctypes.c_void_p)]

    class FILE_ATTRIBUTE_TAG_INFO(ctypes.Structure):
        _fields_ = [("FileAttributes", W.DWORD), ("ReparseTag", W.DWORD)]

    ntdll = ctypes.WinDLL("ntdll")
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    ntdll.NtCreateFile.restype = ctypes.c_long
    ntdll.NtCreateFile.argtypes = [ctypes.POINTER(W.HANDLE), W.DWORD,
                                   ctypes.POINTER(OBJECT_ATTRIBUTES),
                                   ctypes.POINTER(IO_STATUS_BLOCK), ctypes.c_void_p, W.ULONG,
                                   W.ULONG, W.ULONG, W.ULONG, ctypes.c_void_p, W.ULONG]
    kernel32.CreateFileW.restype = W.HANDLE
    kernel32.CreateFileW.argtypes = [W.LPCWSTR, W.DWORD, W.DWORD, ctypes.c_void_p, W.DWORD,
                                     W.DWORD, W.HANDLE]
    kernel32.CloseHandle.restype = W.BOOL
    kernel32.CloseHandle.argtypes = [W.HANDLE]
    kernel32.GetFileInformationByHandleEx.restype = W.BOOL
    kernel32.GetFileInformationByHandleEx.argtypes = [W.HANDLE, ctypes.c_int, ctypes.c_void_p,
                                                      W.DWORD]
    kernel32.GetFileType.restype = W.DWORD
    kernel32.GetFileType.argtypes = [W.HANDLE]

    class Api:
        pass
    api = Api()
    api.ctypes, api.W, api.ntdll, api.kernel32 = ctypes, W, ntdll, kernel32
    api.UNICODE_STRING, api.OBJECT_ATTRIBUTES = UNICODE_STRING, OBJECT_ATTRIBUTES
    api.IO_STATUS_BLOCK, api.TAG = IO_STATUS_BLOCK, FILE_ATTRIBUTE_TAG_INFO
    api.INVALID = W.HANDLE(-1).value
    _api = api
    return api


# Access, share, disposition and option values (winnt.h / ntifs.h).
SYNCHRONIZE = 0x00100000
FILE_READ_DATA = FILE_LIST_DIRECTORY = 0x0001
FILE_TRAVERSE = 0x0020
FILE_READ_ATTRIBUTES = 0x0080
FILE_SHARE_READ_WRITE = 0x1 | 0x2            # no FILE_SHARE_DELETE (Q178 steps 1-2)
FILE_OPEN = 1
FILE_DIRECTORY_FILE = 0x00000001
FILE_SYNCHRONOUS_IO_NONALERT = 0x00000020
FILE_NON_DIRECTORY_FILE = 0x00000040
FILE_OPEN_REPARSE_POINT = 0x00200000
OBJ_CASE_INSENSITIVE = 0x00000040            # Win32 name semantics
OPEN_EXISTING = 3
FILE_FLAG_BACKUP_SEMANTICS = 0x02000000
FILE_FLAG_OPEN_REPARSE_POINT = 0x00200000
FILE_TYPE_DISK = 1
FileAttributeTagInfo = 9
DIR_ACCESS = SYNCHRONIZE | FILE_LIST_DIRECTORY | FILE_TRAVERSE | FILE_READ_ATTRIBUTES
FILE_ACCESS = SYNCHRONIZE | FILE_READ_DATA | FILE_READ_ATTRIBUTES


def _close(api, handle):
    api.kernel32.CloseHandle(handle)


def _attributes(api, handle):
    info = api.TAG()
    if not api.kernel32.GetFileInformationByHandleEx(handle, FileAttributeTagInfo,
                                                     api.ctypes.byref(info),
                                                     api.ctypes.sizeof(info)):
        raise WinFsError("deny")
    return info.FileAttributes


def _open_root(api, path):
    handle = api.kernel32.CreateFileW(path, DIR_ACCESS, FILE_SHARE_READ_WRITE, None, OPEN_EXISTING,
                                      FILE_FLAG_BACKUP_SEMANTICS | FILE_FLAG_OPEN_REPARSE_POINT,
                                      None)
    if handle is None or handle == api.INVALID:
        err = api.ctypes.get_last_error()
        raise WinFsError("not_found" if err in _WIN32_NOT_FOUND else "deny")
    return handle


def _open_relative(api, parent, name, directory):
    """NtCreateFile(name) relative to the parent handle, not following links."""
    ctypes = api.ctypes
    size = len(name.encode("utf-16-le"))
    if size > 0xFFFE:
        raise WinFsError("deny")
    uname = api.UNICODE_STRING(size, size, name)
    attrs = api.OBJECT_ATTRIBUTES(ctypes.sizeof(api.OBJECT_ATTRIBUTES), parent,
                                  ctypes.pointer(uname), OBJ_CASE_INSENSITIVE, None, None)
    handle = api.W.HANDLE()
    iosb = api.IO_STATUS_BLOCK()
    options = (FILE_SYNCHRONOUS_IO_NONALERT | FILE_OPEN_REPARSE_POINT
               | (FILE_DIRECTORY_FILE if directory else FILE_NON_DIRECTORY_FILE))
    status = api.ntdll.NtCreateFile(ctypes.byref(handle), DIR_ACCESS if directory else FILE_ACCESS,
                                    ctypes.byref(attrs), ctypes.byref(iosb), None, 0,
                                    FILE_SHARE_READ_WRITE, FILE_OPEN, options, None, 0)
    if status < 0:                                    # NT_ERROR / NT_WARNING
        raise WinFsError(status_kind(status))
    return handle.value


def _check_directory(api, handle):
    attrs = _attributes(api, handle)
    if attrs & FILE_ATTRIBUTE_REPARSE_POINT or not attrs & FILE_ATTRIBUTE_DIRECTORY:
        raise WinFsError("deny")


def open_root(path):
    """Open the bundle root for the session. It must be a real directory,
    not a reparse point. The caller closes it with close_root."""
    api = _load()
    handle = _open_root(api, path)
    try:
        _check_directory(api, handle)
    except BaseException:
        _close(api, handle)
        raise
    return handle


def close_root(handle):
    _close(_load(), handle)


def read(root_handle, parts, limit):
    """Read at most limit + 1 bytes of the regular file parts..., opened
    relative to the held root handle."""
    import msvcrt
    api = _load()
    handles = []
    try:
        parent = root_handle
        for name in parts[:-1]:
            parent = _open_relative(api, parent, name, directory=True)
            handles.append(parent)
            _check_directory(api, parent)
        handle = _open_relative(api, parent, parts[-1], directory=False)
        try:
            attrs = _attributes(api, handle)
            if (attrs & (FILE_ATTRIBUTE_REPARSE_POINT | FILE_ATTRIBUTE_DIRECTORY)
                    or api.kernel32.GetFileType(handle) != FILE_TYPE_DISK):
                raise WinFsError("deny")
            fd = msvcrt.open_osfhandle(handle, os.O_RDONLY | getattr(os, "O_BINARY", 0))
        except BaseException:
            _close(api, handle)
            raise
        try:                                          # fd now owns the handle
            chunks, remaining = [], limit + 1
            while remaining > 0:
                data = os.read(fd, min(remaining, 65536))
                if not data:
                    break
                chunks.append(data)
                remaining -= len(data)
            return b"".join(chunks)
        finally:
            os.close(fd)
    finally:
        for handle in reversed(handles):
            _close(api, handle)
