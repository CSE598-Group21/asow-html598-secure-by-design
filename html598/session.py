"""Navigation state shared by the Tk window and headless tests.

Spec §6: "The browser selects the matching policy entry and holds it fixed
for that navigation." Spec §9: "The browser identifies network documents by
the text/h598 media type ... For local navigation, the browser requires a
.h598 extension and a resolved path inside the bundle. The browser validates
the whole document before enabling scripts or page-triggered requests."
Spec §8: "It handles same-document fragments locally."
Decisions Q61, Q123-Q129 (docs/DECISIONS.md).
"""
import itertools
import os
from dataclasses import dataclass, field
from typing import Optional

from .paths import inside
from .broker import Broker
from . import limits
from .bundle import Bundle, BundleError
from .cookies import CookieJar
from .http import HTTPError, LiveTransport
from .images import PENDING, FetchResult, ImageStore
from .layout import layout_page
from .parser import ParseError, parse
from .script import ScriptRuntime
from .url import URLError, canonicalize

ENGINES = ("dukpy", "mock")       # Q43

_generation = itertools.count(1)


@dataclass
class Document:
    kind: str                         # "bundle" | "network" | "error"
    identity: Optional[str]           # bundle-relative path or canonical URL
    root: object
    page: object
    entry: object = None              # policy DocumentPolicy, fixed (§6)
    images: object = None
    status: str = ""
    generation: int = field(default_factory=lambda: next(_generation))
    runtime: object = None

    @property
    def url(self):
        return self.identity if self.kind == "network" else None


@dataclass
class FollowResult:
    scroll_to: Optional[float] = None


def _escape(text):
    return str(text).replace("&", "&amp;").replace("<", "&lt;")


class Session:
    def __init__(self, policy=None, transport=None, network=False, jar=None, stderr=None,
                 bundle_root=None, image_worker=None, js_engine="dukpy"):
        if js_engine not in ENGINES:
            raise ValueError(f"unknown JavaScript engine {js_engine!r}")
        self.js_engine = js_engine
        self.policy = policy
        self.network = network
        self.jar = jar or CookieJar()
        self.transport = transport or LiveTransport()
        self.broker = Broker(self.transport, self.jar, network, stderr)
        self.bundle_root = bundle_root
        self.bundle = None
        self.image_worker = image_worker
        self.current = None

    # -- loading ---------------------------------------------------------
    def close(self):
        """Release the bundle folder (Q178: on Windows the session holds it
        open). Called when the window, the CLI run or a test ends."""
        if self.bundle is not None:
            self.bundle.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
        return False

    def _bundle(self, default_root):
        if self.bundle is None:     # Q106: fixed once
            self.bundle = Bundle(self.bundle_root or default_root)
        return self.bundle

    def open(self, target):
        """Open the start document: a local path or an https:// URL (Q129)."""
        if target[:6].lower() == "https:":
            try:
                return self._load_network(canonicalize(target))
            except URLError as e:
                return self._error("E_URL", str(e))
        bundle = self._bundle(os.path.dirname(os.path.abspath(target)))
        real = os.path.realpath(target)
        if not inside(bundle.root, real) or real == bundle.root:
            return self._error("DENY_PATH", f"{target!r} is outside the bundle root")
        rel = os.path.relpath(real, bundle.root).replace(os.sep, "/")
        return self._load_bundle(rel, "")

    def _load_bundle(self, ref, base_dir, fragment=None):
        try:
            identity = self.bundle.resolve_document(ref, base_dir)
            source = self.bundle.read(identity, limits.NATIVE_DOCUMENT_BYTES)
        except BundleError as e:
            return self._error(e.code, e.reason)
        entry = self.policy.documents.get(("bundle", identity)) if self.policy else None
        return self._show("bundle", identity, source, entry, fragment)

    def _load_network(self, url, fragment=None):
        try:
            source = self.broker.fetch_document(url)
        except HTTPError as e:
            return self._error(e.code, e.reason)
        entry = self.policy.documents.get(("network", url)) if self.policy else None
        return self._show("network", url, source, entry, fragment)

    def _show(self, kind, identity, source, entry, fragment):
        try:
            root = parse(source)       # §9: validate the whole document first
        except ParseError as e:
            return self._error(e.code, f"line {e.line}, column {e.column}: {e.reason}")
        doc = Document(kind, identity, root, None, entry)
        doc.images = ImageStore(self._fetcher(doc), key_for=self._image_key(doc))
        doc.page = layout_page(root, images=doc.images)
        self._replace(doc)
        result = FollowResult()
        if fragment:
            if fragment in doc.page.positions:
                result.scroll_to = doc.page.positions[fragment]
            else:
                doc.status = f"fragment #{fragment} not found"      # Q127
        # §9: scripts only after the whole document validated; Q40 after the
        # first layout; approved scripts exist only on bundle documents (Q132).
        doc.runtime.start()
        return result

    def _replace(self, doc):
        if self.current is not None and self.current.runtime is not None:
            self.current.runtime.stop()                            # Q136
        doc.runtime = ScriptRuntime(doc, self.bundle, self.js_engine,
                                    relayout=lambda d=doc: self._relayout(d),
                                    log=self.broker._log)
        self.current = doc

    def _relayout(self, doc):
        doc.page = layout_page(doc.root, images=doc.images)

    def _error(self, code, reason):
        """Q128: browser-owned error page; no page content is used."""
        source = (f'<h598 version="5.98" title="Browser error"><h1>Cannot open page</h1>'
                  f"<p>{_escape(code)}: {_escape(reason)}</p></h598>").encode("utf-8")
        root = parse(source)
        doc = Document("error", None, root, layout_page(root), status=f"{code}: {reason}")
        self._replace(doc)
        return FollowResult()

    def relayout(self):
        self._relayout(self.current)

    # -- images (Q123, Q124, Q32) ----------------------------------------
    def _image_key(self, doc):
        def key_for(src):
            if doc.kind == "network":
                return canonicalize(src, doc.url)
            if src[:6].lower() == "https:":
                return canonicalize(src)
            return "bundle:" + self.bundle.resolve(src, os.path.dirname(doc.identity))
        return key_for

    def _fetcher(self, doc):
        def fetch(key, limit):
            if key.startswith("bundle:"):
                try:
                    data = self.bundle.read(key[len("bundle:"):], limit)
                except BundleError as e:
                    return FetchResult(None, 0, e.code)
                return FetchResult(data, len(data))
            if self.image_worker is not None and self.network:
                if self.image_worker.submit(doc.generation, key, limit):
                    return PENDING
                return FetchResult(None, 0, "E_LIMIT")
            return self.broker.fetch_image(key, limit)
        return fetch

    def apply_image_results(self):
        """Apply background image results on the UI thread (Q124). Results
        from an earlier navigation are discarded. Returns True on relayout."""
        if self.image_worker is None:
            return False
        applied = False
        for generation, key, result in self.image_worker.drain():
            if self.current is not None and generation == self.current.generation:
                if self.current.images.complete(key, result) is not None:
                    applied = True
        if applied:
            self.relayout()
        return applied

    # -- navigation (Q125, Q126, Q34) ------------------------------------
    def follow(self, href):
        doc = self.current
        if href.startswith("#"):
            return FollowResult(doc.page.positions.get(href[1:]))
        path, _, fragment = href.partition("#")
        if doc.kind == "network":
            try:
                return self._load_network(canonicalize(href, doc.url), fragment or None)
            except URLError as e:
                return self._error("E_URL", str(e))
        if doc.kind == "bundle":
            if href[:6].lower() == "https:":
                try:
                    return self._load_network(canonicalize(href), fragment or None)
                except URLError as e:
                    return self._error("E_URL", str(e))
            return self._load_bundle(path, os.path.dirname(doc.identity), fragment or None)
        return FollowResult()

    # -- forms (Q28, Q115-Q122) -------------------------------------------
    def submit_button(self, button_id, values, activation):
        button = self.current.root.ids.get(button_id)
        if button is None or button.tag != "button" or \
                button.attributes.get("type", "button") != "submit":
            return None
        return self._submit_from(button, values, activation)

    def _submit_from(self, element, values, activation):
        return self.submit_element(element, values, activation)

    def submit_element(self, element, values, activation):
        """Submit the form containing element (a submit button, or a text or
        password input for Enter, Q28). Any other element is refused (R9-4)."""
        if element.tag == "button":
            if element.attributes.get("type", "button") != "submit":
                return None
        elif element.tag == "input":
            if element.attributes.get("type", "text") not in ("text", "password"):
                return None
        else:
            return None                     # Q28: Enter in a textarea inserts a newline
        form = element.parent
        while form is not None and form.tag != "form":
            form = form.parent
        if form is None:
            return None                     # Q15: inert outside a form
        return self.broker.submit_form(self.current, form, values, activation)
