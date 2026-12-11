"""Installed policy: loading and validation.

Spec §6: "A separately installed policy identifies the document and supplies
its ordered script list and named request grants." "Document identity comes
from the resolved local bundle and relative path, or from the exact
normalized network URL without its fragment. The browser selects the
matching policy entry and holds it fixed for that navigation." "Policy
validation rejects unknown or duplicate keys, duplicate document entries or
grant IDs, unsupported values, and cross-origin grants that request
credentials. Grants support only POST. The supported credential modes are
omit and same-origin." "The browser validates the policy before opening a
page."
Spec §8: "For local documents and assets, the browser resolves each path,
including symlinks, and rejects targets outside the selected bundle before
opening them."
Decisions Q22-Q26, Q99-Q108 (docs/DECISIONS.md).
"""
import json
import os
import re
from dataclasses import dataclass, field
from typing import Optional

from .paths import inside, path_problem
from .ids import valid_id
from . import limits
from .url import URLError, canonicalize, origin

_SHA256 = re.compile(r"[0-9a-f]{64}")
_TOP_KEYS = ("version", "documents")
_DOC_KEYS = {"bundleDocument", "documentUrl", "scripts", "formGrants"}
_SCRIPT_KEYS = ("asset", "sha256")
_GRANT_KEYS = ("id", "form", "method", "fields", "url", "credentials")


class PolicyError(Exception):
    def __init__(self, code, reason, path=None, line=None, column=None):
        where = path or (f"{line}:{column}" if line is not None else "policy")
        super().__init__(f"{code} at {where}: {reason}")
        self.code = code
        self.reason = reason
        self.path = path
        self.line = line
        self.column = column


@dataclass(frozen=True)
class Script:
    asset: str
    sha256: str
    identity: str          # resolved bundle-relative path
    path: str              # resolved absolute path (rechecked when opened)


@dataclass(frozen=True)
class Grant:
    id: str
    form: str
    method: str
    fields: tuple
    url: str               # canonical HTTPS URL (§8)
    credentials: str


@dataclass
class DocumentPolicy:
    kind: str              # "bundle" | "network"
    identity: str
    scripts: list = field(default_factory=list)
    grants: dict = field(default_factory=dict)


@dataclass
class Policy:
    bundle_root: Optional[str]
    documents: dict

    def select_bundle(self, relative_path):
        """Entry for a bundle path (resolved like policy paths), or None."""
        if self.bundle_root is None:
            return None
        try:
            identity = resolve_bundle_path(self.bundle_root, relative_path,
                                           require_h598=True)[0]
        except PolicyError:
            return None
        return self.documents.get(("bundle", identity))

    def select_url(self, url):
        try:
            return self.documents.get(("network", canonicalize(url)))
        except URLError:
            return None


class _Obj(dict):
    """JSON object that remembers duplicate keys (§6 duplicate keys)."""
    duplicates = ()


def _pairs(pairs):
    obj = _Obj()
    dups = []
    for k, v in pairs:
        if k in obj:
            dups.append(k)
        else:
            obj[k] = v
    obj.duplicates = dups
    return obj


def _reject_constant(name):
    raise ValueError(f"{name} is not allowed in strict JSON")


def _keys(obj, path, allowed, required=()):
    if obj.duplicates:
        raise PolicyError("E_POLICY_KEY", f"duplicate key {obj.duplicates[0]!r}",
                          f"{path}.{obj.duplicates[0]}")
    for k in obj:
        if k not in allowed:
            raise PolicyError("E_POLICY_KEY", f"unknown key {k!r}", f"{path}.{k}")
    for k in required:
        if k not in obj:
            raise PolicyError("E_POLICY_KEY", f"missing key {k!r}", f"{path}.{k}")


def _value(code_ok, path, reason):
    if not code_ok:
        raise PolicyError("E_POLICY_VALUE", reason, path)


def _local_path_rules(value, path, require_h598, allow_dotdot):
    _value(isinstance(value, str), path, "must be a string")
    bad = (value == "" or value.startswith("/") or "\\" in value or "?" in value
           or "#" in value or any(ord(c) < 0x20 or ord(c) == 0x7F for c in value))
    segments = value.split("/")
    if bad or "" in segments or (".." in segments and not allow_dotdot):
        raise PolicyError("E_POLICY_PATH", "must be a relative path without a leading /, "
                          "backslashes, empty segments, queries, or fragments"
                          + ("" if allow_dotdot else ", or .."), path)
    problem = path_problem(value)                 # Q178: same names on every OS
    if problem:
        raise PolicyError("E_POLICY_PATH", f"not a portable bundle path: {problem}", path)
    if require_h598 and not value.endswith(".h598"):
        raise PolicyError("E_POLICY_PATH", "a bundle document must end in .h598", path)


def resolve_bundle_path(root, relative, base_dir="", require_h598=False, path=None):
    """Resolve relative (from base_dir) inside root, following symlinks of
    existing ancestors even when the final file is missing (Q104). Returns
    (identity, absolute path)."""
    target = os.path.realpath(os.path.join(root, base_dir, relative))
    if not inside(root, target) or target == root:
        raise PolicyError("E_POLICY_PATH", f"{relative!r} resolves outside the bundle", path)
    identity = os.path.relpath(target, root).replace(os.sep, "/")
    if require_h598 and not identity.endswith(".h598"):
        raise PolicyError("E_POLICY_PATH", f"{relative!r} resolves to {identity!r}, "
                          "not a .h598 file", path)
    return identity, target


def _resolve_root(bundle_root):
    if bundle_root is None:
        return None
    root = os.path.realpath(bundle_root)        # Q106: fixed at startup
    if not os.path.isdir(root):
        raise PolicyError("E_POLICY_PATH", f"bundle root {bundle_root!r} is not a directory")
    return root


def parse_policy(data, bundle_root=None):
    """Validate policy bytes. bundle_root is resolved once and held fixed."""
    if len(data) > limits.POLICY_FILE_BYTES:
        raise PolicyError("E_POLICY_LIMIT", f"policy is {len(data)} bytes; the limit is "
                          f"{limits.POLICY_FILE_BYTES}")
    if data.startswith(b"\xef\xbb\xbf"):
        raise PolicyError("E_POLICY_JSON", "a byte order mark is not allowed")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as e:
        raise PolicyError("E_POLICY_JSON", f"policy is not valid UTF-8 (byte {e.start})")
    try:
        obj = json.loads(text, object_pairs_hook=_pairs, parse_constant=_reject_constant)
    except json.JSONDecodeError as e:
        raise PolicyError("E_POLICY_JSON", e.msg, line=e.lineno, column=e.colno)
    except RecursionError:
        raise PolicyError("E_POLICY_LIMIT", "policy JSON is nested too deeply")
    except ValueError as e:
        raise PolicyError("E_POLICY_JSON", str(e))
    root = _resolve_root(bundle_root)
    return _Validator(root).policy(obj)


def load_policy(path, bundle_root=None):
    with open(path, "rb") as f:
        data = f.read(limits.POLICY_FILE_BYTES + 1)     # Q105: limit before parsing
    return parse_policy(data, bundle_root)


class _Validator:
    def __init__(self, root):
        self.root = root
        self.documents = {}
        self.grant_ids = set()

    def policy(self, obj):
        _value(isinstance(obj, _Obj), "$", "the policy must be a JSON object")
        _keys(obj, "$", _TOP_KEYS, _TOP_KEYS)
        v = obj["version"]
        _value(type(v) is int and v == 1, "$.version", "version must be the integer 1")
        docs = obj["documents"]
        _value(isinstance(docs, list), "$.documents", "documents must be an array")
        for i, d in enumerate(docs):
            self.document(d, f"$.documents[{i}]")
        return Policy(self.root, self.documents)

    def document(self, d, path):
        _value(isinstance(d, _Obj), path, "a document entry must be an object")
        _keys(d, path, _DOC_KEYS)
        kinds = [k for k in ("bundleDocument", "documentUrl") if k in d]
        if len(kinds) != 1:
            raise PolicyError("E_POLICY_KEY", "a document entry needs exactly one of "
                              "bundleDocument and documentUrl", path)
        key = kinds[0]
        kpath = f"{path}.{key}"
        if key == "documentUrl":
            if "scripts" in d:     # Q26
                raise PolicyError("E_POLICY_KEY", "scripts are allowed only on "
                                  "bundleDocument entries", f"{path}.scripts")
            _value(isinstance(d[key], str), kpath, "must be a string")
            try:
                identity = canonicalize(d[key])            # Q25: fragment stripped
            except URLError as e:
                raise PolicyError("E_POLICY_VALUE", f"invalid HTTPS URL: {e}", kpath)
            doc = DocumentPolicy("network", identity)
        else:
            _local_path_rules(d[key], kpath, require_h598=True, allow_dotdot=False)
            if self.root is None:
                raise PolicyError("E_POLICY_PATH", "a bundle document needs a bundle root", kpath)
            identity, _ = resolve_bundle_path(self.root, d[key], require_h598=True, path=kpath)
            doc = DocumentPolicy("bundle", identity)
        if (doc.kind, identity) in self.documents:
            raise PolicyError("E_POLICY_DUPLICATE", f"duplicate document entry {identity!r}", kpath)
        self.documents[(doc.kind, identity)] = doc
        if "scripts" in d:
            self.scripts(d["scripts"], doc, f"{path}.scripts")
        if "formGrants" in d:
            self.grants(d["formGrants"], doc, f"{path}.formGrants")

    def scripts(self, scripts, doc, path):
        _value(isinstance(scripts, list), path, "scripts must be an array")
        base_dir = os.path.dirname(doc.identity)
        for i, s in enumerate(scripts):
            spath = f"{path}[{i}]"
            _value(isinstance(s, _Obj), spath, "a script must be an object")
            _keys(s, spath, _SCRIPT_KEYS, _SCRIPT_KEYS)
            apath = f"{spath}.asset"
            _local_path_rules(s["asset"], apath, require_h598=False, allow_dotdot=True)
            identity, target = resolve_bundle_path(self.root, s["asset"], base_dir, path=apath)
            sha = s["sha256"]
            _value(isinstance(sha, str) and _SHA256.fullmatch(sha), f"{spath}.sha256",
                   "sha256 must be 64 lowercase hexadecimal characters")
            doc.scripts.append(Script(s["asset"], sha, identity, target))

    def grants(self, grants, doc, path):
        _value(isinstance(grants, list), path, "formGrants must be an array")
        forms = set()
        for i, g in enumerate(grants):
            gpath = f"{path}[{i}]"
            _value(isinstance(g, _Obj), gpath, "a grant must be an object")
            _keys(g, gpath, _GRANT_KEYS, _GRANT_KEYS)
            for k in ("id", "form"):
                _value(isinstance(g[k], str) and valid_id(g[k]), f"{gpath}.{k}",
                       f"{k} must match [A-Za-z][A-Za-z0-9_-]* (at most 64)")
            _value(g["method"] == "POST" and isinstance(g["method"], str),
                   f"{gpath}.method", "grants support only POST")
            fields = g["fields"]
            _value(isinstance(fields, list) and fields
                   and all(isinstance(f, str) and valid_id(f) for f in fields)
                   and len(set(fields)) == len(fields), f"{gpath}.fields",
                   "fields must be a non-empty list of distinct field names")
            _value(isinstance(g["url"], str), f"{gpath}.url", "must be a string")
            try:
                url = canonicalize(g["url"])
            except URLError as e:
                raise PolicyError("E_POLICY_VALUE", f"invalid HTTPS URL: {e}", f"{gpath}.url")
            cred = g["credentials"]
            _value(cred in ("omit", "same-origin") and isinstance(cred, str),
                   f"{gpath}.credentials", "credentials must be omit or same-origin")
            if cred == "same-origin":
                if doc.kind == "bundle":                     # Q24
                    raise PolicyError("E_POLICY_CREDENTIALS", "a bundle document cannot "
                                      "request credentials", f"{gpath}.credentials")
                if origin(url) != origin(doc.identity):      # §6, Q102
                    raise PolicyError("E_POLICY_CREDENTIALS", "a cross-origin grant cannot "
                                      "request credentials", f"{gpath}.credentials")
            if g["id"] in self.grant_ids:                    # Q23
                raise PolicyError("E_POLICY_DUPLICATE", f"duplicate grant id {g['id']!r}",
                                  f"{gpath}.id")
            if g["form"] in forms:                           # Q101
                raise PolicyError("E_POLICY_DUPLICATE", f"form {g['form']!r} already has a "
                                  "grant in this document", f"{gpath}.form")
            self.grant_ids.add(g["id"])
            forms.add(g["form"])
            doc.grants[g["id"]] = Grant(g["id"], g["form"], "POST", tuple(fields), url, cred)
