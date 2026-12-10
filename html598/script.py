"""Approved scripts: integrity check, host API bridge, and engines.

Spec §8 "Script integrity": "HTML 5.98 checks the file's SHA-256 against the
installed policy and refuses to run application scripts when any approved
file is missing or changed. The page stays visible. The loader verifies the
full ordered list before execution, then uses the same in-memory contents.
Only the operator can approve updated code."
Spec §12: "The JavaScript host API exposes the three operations ... The
Python bridge checks the target's tag and element ID when it handles each
call." "Page scripts receive no network or module loading API." "The engine
adapter supports a pinned DukPy version and an explicitly selected mock with
the same digest and host API checks. The mock handles only the approved
counter fixture. The runtime catches exceptions from approved scripts and
callbacks and reports a browser-owned error. The first profile sets no
JavaScript execution time limit."
Spec §10: 16 KiB per text update; 256 KiB per script; 1 MiB per navigation.
Spec §11: "groups updates from one event into a single redraw."
Decisions Q37-Q43, Q131-Q142 (docs/DECISIONS.md).
"""
import hashlib
import json
import secrets

from .bundle import BundleError
from . import limits
from .tree import Element, Text

# Q38: listed text containers (empty or text-only at call time).
SET_TEXT_TAGS = frozenset({"p", "h1", "h2", "h3", "h4", "h5", "h6", "span", "strong", "b",
                           "em", "i", "code", "pre", "div", "section", "nav", "header",
                           "footer", "main", "article", "aside", "blockquote", "li", "td",
                           "th"})


class ScriptError(Exception):
    """Raised when an event is fired on a page whose scripts are not running."""


class EngineSetupError(Exception):
    """The adapter could not establish the tested allowlist (Stage 6 R2)."""


class HostError(Exception):
    def __init__(self, code, message):
        super().__init__(f"H598 {code}: {message}")
        self.code = code


def _count(node):
    total, stack = 0, [node]
    while stack:
        n = stack.pop()
        total += 1
        stack.extend(getattr(n, "children", []))
    return total


class Bridge:
    """The three host operations, checked in Python (§12)."""

    def __init__(self, root, value_of):
        self.root = root
        self.value_of = value_of
        self.handlers = {}            # (element, event) -> [handle, ...]
        self.next_handle = 0
        self.dirty = False
        self.undo = None              # list during startup (Q40)
        self.pending = {}             # token -> handles (Q137)
        self.generation_active = True

    def _target(self, element_id):
        if not isinstance(element_id, str):
            raise HostError("E_HOST_ARGUMENT", "the element ID must be a string")
        el = self.root.ids.get(element_id)
        if el is None:
            raise HostError("E_HOST_TARGET", f"no element with ID {element_id!r}")
        return el

    def on(self, element_id, event, is_function):
        el = self._target(element_id)
        if event not in ("click", "input"):
            raise HostError("E_HOST_ARGUMENT", "the event must be \"click\" or \"input\"")
        if not is_function:
            raise HostError("E_HOST_ARGUMENT", "the callback must be a function")
        if event == "click":
            ok = el.tag == "button" and el.attributes.get("type", "button") == "button"
        else:
            ok = (el.tag == "textarea" or
                  (el.tag == "input" and el.attributes.get("type", "text") == "text"))
        if not ok:
            raise HostError("E_HOST_TARGET", f"{event} is not supported on this element")
        handle = str(self.next_handle)
        self.next_handle += 1
        self.handlers.setdefault((el, event), []).append(handle)
        return handle

    def set_text(self, element_id, text):
        el = self._target(element_id)
        if not isinstance(text, str):
            raise HostError("E_HOST_ARGUMENT", "the text must be a string")
        if el.tag not in SET_TEXT_TAGS or el.element_children():
            raise HostError("E_HOST_TARGET", "the target is not an empty or text-only container")
        try:
            size = len(text.encode("utf-8"))
        except UnicodeEncodeError:
            raise HostError("E_HOST_ARGUMENT", "the text is not valid Unicode") from None
        if size > limits.TEXT_UPDATE_BYTES:
            raise HostError("E_LIMIT", f"a text update is limited to {limits.TEXT_UPDATE_BYTES} bytes")
        if _count(self.root) - len(el.children) + 1 > limits.NATIVE_MAX_NODES:
            raise HostError("E_LIMIT", f"the document is limited to {limits.NATIVE_MAX_NODES} nodes")
        if self.undo is not None:
            self.undo.append((el, el.children))
        el.children = [Text(text, el)]
        self.dirty = True

    def get_value(self, element_id):
        el = self._target(element_id)
        if el.tag == "input" and el.attributes.get("type") == "password":
            raise HostError("DENY_PASSWORD", "password fields cannot be read")
        if el.tag not in ("input", "textarea"):
            raise HostError("E_HOST_TARGET", "the target is not a text field")
        return self.value_of(el)

    # -- events (Q137): only a pending browser event can be consumed ------
    def pend_event(self, handles):
        token = secrets.token_hex(16)
        self.pending[token] = list(handles)
        return token

    def take_event(self, token):
        if not self.generation_active or not isinstance(token, str) or token not in self.pending:
            return {"ok": False}
        return {"ok": True, "handles": self.pending.pop(token)}

    def rollback(self):
        for el, children in reversed(self.undo or []):
            el.children = children
        self.handlers.clear()
        self.pending.clear()
        self.undo = None


def _wrap(fn):
    """Exported functions return {"value"} or {"error"}: a browser-owned
    message, never Python exception text (Q138)."""
    def call(*args):
        try:
            return {"value": fn(*args)}
        except HostError as e:
            return {"error": str(e)}
        except Exception:   # never leak raw text into the page or the logs
            return {"error": "H598 E_HOST_ARGUMENT: invalid arguments"}
    return call


_PRELUDE = r"""
(function (global) {
  delete global.require;
  delete global.console;
  delete global.process;
  if (typeof Duktape === 'object') { Duktape.modSearch = undefined; }
  var cp = call_python;
  var callbacks = {};
  var lone = /[\ud800-\udbff](?![\udc00-\udfff])|(^|[^\ud800-\udbff])[\udc00-\udfff]/;
  function host(name, args) {
    var r = cp.apply(null, [name].concat(args));
    if (r && r.error) { throw new Error(r.error); }
    return r ? r.value : undefined;
  }
  var ui = {
    on: function (id, event, callback) {
      var handle = host('h598_on', [id, event, typeof callback === 'function']);
      callbacks[handle] = callback;
    },
    setText: function (id, text) {
      if (typeof text === 'string' && lone.test(text)) {
        throw new Error('H598 E_HOST_ARGUMENT: the text is not valid Unicode');
      }
      host('h598_setText', [id, text]);
    },
    getValue: function (id) { return host('h598_getValue', [id]); }
  };
  Object.defineProperty(global, 'ui', {value: Object.freeze(ui), enumerable: true,
                                       writable: false, configurable: false});
  Object.defineProperty(global, '__h598_dispatch', {value: function (token) {
    var r = cp('h598_take_event', token);
    if (!r || !r.value || !r.value.ok) { return -1; }
    var failed = 0, hs = r.value.handles;
    for (var i = 0; i < hs.length; i++) {
      try { callbacks[hs[i]](); } catch (e) { failed += 1; }
    }
    return failed;
  }, enumerable: false, writable: false, configurable: false});
})(this);
"""


class DukPyEngine:
    """DukPy adapter (§12). Q137: only these Python callables are reachable."""
    ALLOWED = ("h598_on", "h598_setText", "h598_getValue", "h598_take_event")

    @staticmethod
    def available():
        try:
            import dukpy  # noqa: F401
        except ImportError:
            return False
        return True

    def __init__(self):
        import dukpy
        self.ctx = dukpy.JSInterpreter()
        table = getattr(self.ctx, "_funcs", None)
        if not isinstance(table, dict):
            raise EngineSetupError("the DukPy function table is not available")
        table.clear()                     # drop engine defaults (module loader, logging)
        self.table = table

    def start(self, bridge):
        self.table.update({
            "h598_on": _wrap(bridge.on),
            "h598_setText": _wrap(bridge.set_text),
            "h598_getValue": _wrap(bridge.get_value),
            "h598_take_event": _wrap(bridge.take_event),
        })
        if set(self.table) != set(self.ALLOWED) or self.ctx._funcs is not self.table:
            raise EngineSetupError("the callable allowlist could not be established")
        self.ctx.evaljs(_PRELUDE)
        ok = self.ctx.evaljs("typeof require === 'undefined' && typeof console === 'undefined'"
                             " && typeof process === 'undefined' && (typeof Duktape !== 'object'"
                             " || Duktape.modSearch === undefined)")
        if ok is not True:
            raise EngineSetupError("module-loading or logging hooks are still present")

    def run(self, source):
        self.ctx.evaljs(source)          # raises on an uncaught exception

    def dispatch(self, token):
        return self.ctx.evaljs("__h598_dispatch(dukpy.token)", token=token)


class MockEngine:
    """Explicitly selected mock: only the approved counter fixture (Q42)."""
    REFERENCE_SHA256 = "1505df2ecd07edc42d437d1df0b49de8f3c5d63f2436e8da832bdbd236ba4244"

    @staticmethod
    def accepts(scripts):
        return (len(scripts) == 1 and
                hashlib.sha256(scripts[0][1]).hexdigest() == MockEngine.REFERENCE_SHA256)

    def start(self, bridge):
        self.bridge = bridge
        self.callbacks = {}

    def run(self, source):
        # The reference counter: var count = 0; ui.on("add", "click", ...)
        self.count = 0
        handle = self.bridge.on("add", "click", True)
        self.callbacks[handle] = self._add

    def _add(self):
        self.count += 1
        self.bridge.set_text("value", str(self.count))

    def dispatch(self, token):
        r = self.bridge.take_event(token)
        if not r["ok"]:
            return -1
        failed = 0
        for h in r["handles"]:
            try:
                self.callbacks[h]()
            except HostError:
                failed += 1
        return failed


class ScriptRuntime:
    """One navigation's approved scripts (§8, §12)."""

    def __init__(self, doc, bundle, engine_name, relayout, log=None, value_of=None):
        self.doc = doc
        self.bundle = bundle
        self.engine_name = engine_name
        self._relayout = relayout
        self.log = log or (lambda kind, outcome, code: None)
        self.value_of = value_of or self._initial_value
        self.engine = None
        self.status = ""
        self.relayouts = 0
        self.bridge = Bridge(doc.root, lambda el: self.value_of(el))

    def _initial_value(self, el):
        for state in self.doc.page.controls.values():
            if state.element is el:
                return state.initial
        return ""

    def _fail(self, code, text):
        self.status = text
        self.doc.status = text            # browser-owned status (Q138)
        self.log("script", "failed", code)

    def _read_all(self):
        """Read and verify the whole ordered list (§8, Q133, Q134)."""
        out, total = [], 0
        for s in self.doc.entry.scripts:
            try:
                data = self.bundle.read(s.identity, limits.SCRIPT_BYTES)
            except BundleError as e:
                reason = "missing" if e.code == "E_NOT_FOUND" else "not readable inside the bundle"
                raise HostError("E_INTEGRITY", f"approved script {s.asset} is {reason}")
            if len(data) > limits.SCRIPT_BYTES:
                raise HostError("E_LIMIT", f"{s.asset} exceeds {limits.SCRIPT_BYTES} bytes")
            total += len(data)
            if total > limits.SCRIPT_TOTAL_BYTES:
                raise HostError("E_LIMIT", f"approved scripts exceed {limits.SCRIPT_TOTAL_BYTES} bytes")
            if hashlib.sha256(data).hexdigest() != s.sha256:
                raise HostError("E_INTEGRITY", f"approved script {s.asset} was changed")
            out.append((s.asset, data))
        return out

    def start(self):
        entry = self.doc.entry
        if entry is None or not entry.scripts:
            return
        try:
            scripts = self._read_all()
            decoded = []
            for asset, data in scripts:
                if data.startswith(b"\xef\xbb\xbf"):
                    raise HostError("E_INTEGRITY", f"approved script {asset} starts with a BOM")
                try:
                    decoded.append((asset, data.decode("utf-8")))
                except UnicodeDecodeError:
                    raise HostError("E_INTEGRITY", f"approved script {asset} is not UTF-8") from None
        except HostError as e:
            return self._fail(e.code, f"Scripts not run ({e.code}): {str(e).split(': ', 1)[1]}")
        if self.engine_name == "mock":
            if not MockEngine.accepts(scripts):
                return self._fail("E_ENGINE_UNSUPPORTED", "Scripts not run (E_ENGINE_UNSUPPORTED): "
                                  "the mock engine runs only the approved counter")
            engine = MockEngine()
        else:
            if not DukPyEngine.available():
                return self._fail("E_ENGINE_UNAVAILABLE", "Scripts not run "
                                  "(E_ENGINE_UNAVAILABLE): DukPy is not installed")
            try:
                engine = DukPyEngine()
                engine.start(self.bridge)
            except Exception:   # Stage 6 R2: keep the page static
                self.bridge.handlers.clear()
                return self._fail("E_ENGINE_UNAVAILABLE", "Scripts not run "
                                  "(E_ENGINE_UNAVAILABLE): the JavaScript engine could not be "
                                  "restricted to the host API")
        if self.engine_name == "mock":
            engine.start(self.bridge)
        self.bridge.undo = []
        for asset, source in decoded:
            try:
                engine.run(source)
            except Exception:  # raw engine text is never shown (Q138)
                self.bridge.rollback()                     # Q40 changed
                self.bridge.dirty = False
                return self._fail("E_SCRIPT", f"Script error (E_SCRIPT) in {asset}; "
                                  "scripts stopped")
        self.bridge.undo = None
        self.engine = engine
        self.log("script", "allowed", "OK")
        self._flush()

    def _flush(self):
        if self.bridge.dirty:
            self.bridge.dirty = False
            self.relayouts += 1
            self._relayout()

    def handlers(self, element_id, event):
        el = self.doc.root.ids.get(element_id)
        return self.bridge.handlers.get((el, event), [])

    def fire(self, element_id, event):
        """Deliver one browser event (§12 "The browser supplies the events")."""
        if self.engine is None:
            raise ScriptError("scripts are not running on this page")
        handles = self.handlers(element_id, event)
        if not handles:
            return False
        failed = self.engine.dispatch(self.bridge.pend_event(handles))
        self._flush()                                      # Q139: at most once
        if failed:
            self._fail("E_CALLBACK", "Script error (E_CALLBACK) in an event handler")
        return True

    def stop(self):
        self.bridge.generation_active = False
        self.engine = None
