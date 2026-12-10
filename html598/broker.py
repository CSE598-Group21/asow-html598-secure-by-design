"""Request broker.

Spec §8 "Request broker": "Before sending a request from a form, image, or
link, it checks the rule for that action. If the rule permits the request,
the browser sends it with the permitted credentials. If the rule denies it,
no request is sent."
Spec §8 "Request and credential control", "Image and navigation requests",
"Form responses and sessions"; §9 media type; §10 limits.
Decisions Q27-Q34, Q109-Q124 (docs/DECISIONS.md).
"""
import io
import queue
import sys
import threading
import urllib.parse
from collections import deque, namedtuple
from dataclasses import dataclass

from .http import Deadline, HTTPError, Request, Response, read_response
from . import limits
from .images import FetchResult
from .url import origin

IMAGE_ACCEPT = "image/png, image/gif, image/jpeg"
CONVERSION_HINT = ("This is not an HTML 5.98 page (text/h598). Convert it with: "
                   "python -m converter page.html -o page.h598")
LogEntry = namedtuple("LogEntry", "kind outcome code")


class Activation:
    """A real user click or Enter (§8). Each authorizes one submission."""

    def __init__(self):
        self.used = False


@dataclass
class Status:
    ok: bool
    code: str
    text: str


class _MemorySocket:
    def __init__(self, data):
        self.data = data
        self.pos = 0

    def settimeout(self, _):
        pass

    def recv(self, n):
        out = self.data[self.pos:self.pos + n]
        self.pos += len(out)
        return out


class RecordingTransport:
    """§14: "a recording transport that returns simulated HTTPS responses
    without opening sockets". Responses are raw HTTP bytes parsed by the same
    reader as live traffic; a value may also be an HTTPError or a callable."""

    def __init__(self, responses=None):
        self.responses = dict(responses or {})
        self.requests = []

    def send(self, req):
        self.requests.append(req)
        key = (req.method, req.url)
        if key not in self.responses:
            raise HTTPError("E_TRANSPORT", f"no simulated response for {req.method} {req.url}")
        value = self.responses[key]
        if callable(value) and not isinstance(value, (bytes, HTTPError)):
            value = value(req)
        if isinstance(value, HTTPError):
            raise value
        return read_response(_MemorySocket(value), Deadline(5), req.body_limit, req.read_body)


def _origin_text(doc):
    if doc.kind != "network":
        return "null"                                  # Q112: bundle documents
    scheme, host, port = origin(doc.url)
    return f"https://{host}" + ("" if port == 443 else f":{port}")


def _crlf(text):
    return text.replace("\r\n", "\n").replace("\r", "\n").replace("\n", "\r\n")


def _sanitize(text):
    return "".join(c if c.isprintable() else "?" for c in str(text))


def check_media_type(values):
    """§9 / Q33: text/h598 with an omitted charset or UTF-8."""
    if len(values) != 1:
        return False
    parts = values[0].split(";")
    if parts[0].strip(" \t").lower() != "text/h598":
        return False
    params = parts[1:]
    if len(params) > 1:
        return False
    for p in params:
        k, sep, v = p.strip(" \t").partition("=")
        v = v.strip(" \t")
        if len(v) >= 2 and v[0] == v[-1] == '"':
            v = v[1:-1]
        if not sep or k.strip().lower() != "charset" or v.lower() != "utf-8":
            return False
    return True


class Broker:
    def __init__(self, transport, jar, network, stderr=None):
        self.transport = transport
        self.jar = jar
        self.network = network
        self.stderr = stderr if stderr is not None else sys.stderr
        self.log = deque(maxlen=limits.BROKER_LOG_ENTRIES)
        self.in_flight = False
        self.lock = threading.Lock()

    def _log(self, kind, outcome, code):
        entry = LogEntry(kind, outcome, code)
        with self.lock:
            self.log.append(entry)
        print(f"[broker] {_sanitize(kind)} {_sanitize(outcome)} {_sanitize(code)}",
              file=self.stderr)

    # -- forms ---------------------------------------------------------
    def submit_form(self, doc, form, values, activation):
        name = form.attributes.get("id") or form.attributes.get("cap") or "form"
        label = f'Form "{name}"'

        def deny(code, reason):
            self._log("form", "denied", code)
            return Status(False, code, f"{label}: not sent ({code}: {reason})")

        if self.in_flight:                                         # Q28
            self._log("form", "ignored", "IGNORED_IN_FLIGHT")
            return Status(False, "IGNORED_IN_FLIGHT",
                          f"{label}: ignored (IGNORED_IN_FLIGHT: a submission is in progress)")
        if activation is None or activation.used:
            return deny("DENY_ACTIVATION", "a real click or Enter authorizes one submission")
        activation.used = True
        entry, cap = doc.entry, form.attributes.get("cap")
        if entry is None or cap is None or cap not in entry.grants:
            return deny("DENY_NO_GRANT", "no installed grant for this form")
        grant = entry.grants[cap]
        if grant.form != form.attributes.get("id"):
            return deny("DENY_FORM_BINDING", f"grant {cap!r} is bound to another form")
        fields = {}
        for control in _controls(form):
            field_name = control.attributes.get("name")
            if field_name is None:
                return deny("DENY_FIELDS", "unnamed field")
            if field_name in fields:
                return deny("DENY_FIELDS", f"duplicated field {field_name!r}")
            if field_name not in grant.fields:
                return deny("DENY_FIELDS", f"unlisted field {field_name!r}")
            value = values.get(control, values.get(control.attributes.get("id"), ""))
            fields[field_name] = _crlf(value) if control.tag == "textarea" else value
        missing = [f for f in grant.fields if f not in fields]
        if missing:
            return deny("DENY_FIELDS", f"missing field {missing[0]!r}")
        if not self.network:
            return deny("DENY_NETWORK_DISABLED", "the browser was started without --network")
        same_origin = grant.credentials == "same-origin"
        if same_origin and (doc.kind != "network" or origin(doc.url) != origin(grant.url)):
            return deny("DENY_CREDENTIALS", "credentials require the same HTTPS origin")
        body = urllib.parse.urlencode([(f, fields[f]) for f in grant.fields],
                                      encoding="utf-8").encode("ascii")
        headers = [("Content-Type", "application/x-www-form-urlencoded"),
                   ("Origin", _origin_text(doc))]
        if same_origin:
            cookie = self.jar.header(origin(grant.url))
            if cookie:
                headers.append(("Cookie", cookie))
        req = Request("POST", grant.url, headers, body, "form", read_body=False)
        self.in_flight = True
        try:
            resp = self.transport.send(req)
        except HTTPError as e:
            if e.sent:
                self._log("form", "unconfirmed", e.code)
                return Status(False, e.code, f"{label}: delivery unconfirmed ({e.code}: "
                              f"{e.reason})")
            self._log("form", "failed", e.code)
            return Status(False, e.code, f"{label}: not sent ({e.code}: {e.reason})")
        finally:
            self.in_flight = False
        if 200 <= resp.status <= 299:
            if same_origin:                                         # Q122
                self.jar.store(origin(grant.url), resp.header("set-cookie"))
            self._log("form", "allowed", "OK")
            return Status(True, "OK", f"{label}: sent — server replied {resp.status}")
        code = "DENY_REDIRECT" if 300 <= resp.status <= 399 else "E_HTTP_STATUS"
        why = "redirect not followed" if code == "DENY_REDIRECT" else "failed"
        self._log("form", "failed", code)
        return Status(False, code, f"{label}: sent — server replied {resp.status}; {why} "
                      f"({code})")

    # -- images (§8, Q32) ----------------------------------------------
    def fetch_image(self, url, limit):
        if not self.network:
            self._log("image", "denied", "DENY_NETWORK_DISABLED")
            return FetchResult(None, 0, "DENY_NETWORK_DISABLED")
        req = Request("GET", url, [("Accept", IMAGE_ACCEPT)], b"", "image",
                      body_limit=limit, read_body=lambda status: status == 200)
        try:
            resp = self.transport.send(req)
        except HTTPError as e:
            self._log("image", "failed", e.code)
            return FetchResult(None, e.bytes_read, e.code)
        if resp.status != 200:
            code = "DENY_REDIRECT" if 300 <= resp.status <= 399 else "E_HTTP_STATUS"
            self._log("image", "failed", code)
            return FetchResult(None, resp.bytes_read, code)
        self._log("image", "allowed", "OK")             # Set-Cookie ignored (§8)
        return FetchResult(resp.body, resp.bytes_read)

    # -- navigation (§8, §9, Q33) --------------------------------------
    def fetch_document(self, url):
        """Return document bytes or raise HTTPError with a browser code."""
        if not self.network:
            self._log("navigation", "denied", "DENY_NETWORK_DISABLED")
            raise HTTPError("DENY_NETWORK_DISABLED", "the browser was started without --network")
        req = Request("GET", url, [("Accept", "text/h598")], b"", "navigation",
                      body_limit=limits.NATIVE_DOCUMENT_BYTES, read_body=lambda status: status == 200)
        try:
            resp = self.transport.send(req)
        except HTTPError as e:
            self._log("navigation", "failed", e.code)
            raise
        if 300 <= resp.status <= 399:
            self._log("navigation", "failed", "DENY_REDIRECT")
            raise HTTPError("DENY_REDIRECT", f"server replied {resp.status}; redirects are "
                            "not followed", sent=True)
        if resp.status != 200:
            self._log("navigation", "failed", "E_HTTP_STATUS")
            raise HTTPError("E_HTTP_STATUS", f"server replied {resp.status}", sent=True)
        if not check_media_type(resp.header("content-type")):
            self._log("navigation", "failed", "E_MEDIA_TYPE")
            got = ", ".join(resp.header("content-type")) or "none"
            raise HTTPError("E_MEDIA_TYPE", f"media type {got!r}. {CONVERSION_HINT}", sent=True)
        self._log("navigation", "allowed", "OK")         # Set-Cookie ignored (§8)
        return resp.body


def _controls(form):
    out = []
    stack = list(reversed(form.children))
    while stack:
        n = stack.pop()
        if getattr(n, "tag", None) in ("input", "textarea"):
            out.append(n)
        stack.extend(reversed(getattr(n, "children", [])))
    return out


class ImageWorker:
    """Q124: one bounded background worker for network images."""
    def __init__(self, broker):
        self.broker = broker
        self.jobs = queue.Queue(maxsize=limits.IMAGE_WORKER_QUEUE)
        self.results = queue.Queue()
        self.busy = threading.Event()
        self.idle = threading.Condition()
        self.pending = 0
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def submit(self, generation, key, limit):
        try:
            self.jobs.put_nowait((generation, key, limit))
        except queue.Full:
            return False
        with self.idle:
            self.pending += 1
        return True

    def _run(self):
        while True:
            job = self.jobs.get()
            if job is None:
                return
            generation, key, limit = job
            result = self.broker.fetch_image(key, limit)
            self.results.put((generation, key, result))
            with self.idle:
                self.pending -= 1
                self.idle.notify_all()

    def wait_idle(self, timeout):
        with self.idle:
            return self.idle.wait_for(lambda: self.pending == 0, timeout)

    def drain(self):
        out = []
        while True:
            try:
                out.append(self.results.get_nowait())
            except queue.Empty:
                return out

    def stop(self):
        self.jobs.put(None)
        self.thread.join(2)
