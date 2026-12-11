"""HTTPS requests for the broker: request format, strict response parsing,
the overall deadline, and the live transport.

Spec §8: the broker "connects to a checked public address, omits cookies and
the Authorization and Referer headers, ignores Set-Cookie, and follows no
redirects" for images and links. Spec §9: "The browser enables live HTTPS to
public IPv4 addresses only when the operator selects --network." Spec §10:
"Network deadline: 5 seconds per request, including connection and response
reading."
Decisions Q109-Q114, Q118 (docs/DECISIONS.md).
"""
import ipaddress
import re
import select
import socket
import ssl
import threading
import time
from dataclasses import dataclass, field
from typing import Optional

import certifi

from . import limits

USER_AGENT = "HTML598/1.0"
_TOKEN = re.compile(r"[!#$%&'*+.^_`|~0-9A-Za-z-]+")
_STATUS = re.compile(r"HTTP/1\.[01] ([1-9][0-9]{2})(?: ([^\r\n]*))?")
_DIGITS = re.compile(r"[0-9]{1,18}")     # R9-18: below int()'s digit limit and 2**63
_HEX = re.compile(r"[0-9A-Fa-f]+")


class HTTPError(Exception):
    """A failed request. sent: whether transmission began (Q120). Reasons are
    browser-owned text; raw exception text is never included (Q138)."""

    def __init__(self, code, reason, sent=False, bytes_read=0):
        super().__init__(f"{code}: {reason}")
        self.code = code
        self.reason = reason
        self.sent = sent
        self.bytes_read = bytes_read


@dataclass
class Request:
    method: str
    url: str                      # canonical HTTPS URL (§8)
    headers: list
    body: bytes
    purpose: str                  # "form" | "image" | "navigation"
    body_limit: Optional[int] = None
    read_body: bool = True


@dataclass
class Response:
    status: int
    reason: str
    headers: list
    body: bytes = b""
    bytes_read: int = 0
    extra: dict = field(default_factory=dict)

    def header(self, name):
        name = name.lower()
        return [v for k, v in self.headers if k.lower() == name]


class Deadline:
    """One monotonic deadline for a whole request (Q113)."""

    def __init__(self, seconds, clock=time.monotonic):
        self.clock = clock
        self.end = clock() + seconds

    def remaining(self, sent=False):
        left = self.end - self.clock()
        if left <= 0:
            raise HTTPError("E_TIMEOUT", "the request deadline passed", sent=sent)
        return left


def _authority_and_target(url):
    rest = url[len("https://"):]
    slash = rest.find("/")
    return rest[:slash], rest[slash:]


def build_request(req):
    netloc, target = _authority_and_target(req.url)
    lines = [f"{req.method} {target} HTTP/1.1", f"Host: {netloc}",
             f"User-Agent: {USER_AGENT}", "Accept-Encoding: identity", "Connection: close"]
    lines += [f"{k}: {v}" for k, v in req.headers]
    if req.method == "POST" or req.body:
        lines.append(f"Content-Length: {len(req.body)}")
    return ("\r\n".join(lines) + "\r\n\r\n").encode("latin-1") + req.body


class _Reader:
    def __init__(self, sock, deadline, buf=b""):
        self.sock = sock
        self.deadline = deadline
        self.buf = buf

    def _recv(self, n):
        self.sock.settimeout(self.deadline.remaining(sent=True))
        try:
            data = self.sock.recv(n)
        except (socket.timeout, TimeoutError):
            raise HTTPError("E_TIMEOUT", "the request deadline passed", sent=True)
        except (OSError, ssl.SSLError) as e:
            raise HTTPError("E_TRANSPORT", "read failed", sent=True)
        self.deadline.remaining(sent=True)
        return data

    def line(self, cap):
        while b"\r\n" not in self.buf:
            if len(self.buf) > cap:
                raise HTTPError("E_HTTP_FRAMING", "line too long", sent=True)
            data = self._recv(4096)
            if not data:
                raise HTTPError("E_HTTP_FRAMING", "connection closed mid-line", sent=True)
            self.buf += data
        line, _, self.buf = self.buf.partition(b"\r\n")
        if len(line) > cap:                        # R9-18: a whole line read at once
            raise HTTPError("E_HTTP_FRAMING", "line too long", sent=True)
        return line

    def exact(self, n):
        while len(self.buf) < n:
            data = self._recv(min(65536, n - len(self.buf)))
            if not data:
                raise HTTPError("E_HTTP_FRAMING", "connection closed before the body ended",
                                sent=True)
            self.buf += data
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

    def some(self, n):
        if not self.buf:
            data = self._recv(min(65536, n))
            return data
        out, self.buf = self.buf[:n], self.buf[n:]
        return out


def _head(reader, cap):
    """Read one status line and header block within cap bytes (Q114). Bytes
    already buffered after an earlier interim response are used first."""
    buf, reader.buf = reader.buf, b""
    while b"\r\n\r\n" not in buf:
        if len(buf) >= cap + 4:
            break
        data = reader._recv(min(4096, cap + 4 - len(buf)))
        if not data:
            raise HTTPError("E_HTTP_FRAMING", "connection closed before the headers ended",
                            sent=True)
        buf += data
    end = buf.find(b"\r\n\r\n")
    if end < 0 or end + 4 > cap:
        raise HTTPError("E_HTTP_FRAMING", f"status line and headers exceed {limits.RESPONSE_HEADER_BYTES} bytes",
                        sent=True)
    reader.buf = buf[end + 4:]
    return buf[:end].decode("latin-1").split("\r\n"), end + 4


def _parse_head(lines):
    m = _STATUS.fullmatch(lines[0])
    if not m:
        raise HTTPError("E_HTTP_FRAMING", "malformed status line", sent=True)
    headers = []
    for line in lines[1:]:
        if line[:1] in (" ", "\t"):
            raise HTTPError("E_HTTP_FRAMING", "folded header lines are not allowed", sent=True)
        name, sep, value = line.partition(":")
        if not sep or not _TOKEN.fullmatch(name):
            raise HTTPError("E_HTTP_FRAMING", "malformed header line", sent=True)
        headers.append((name, value.strip(" \t")))
    return int(m.group(1)), m.group(2) or "", headers


def read_response(sock, deadline, body_limit=None, read_body=True):
    reader = _Reader(sock, deadline)
    # Q177 (a), RFC 9110 §15.2: parse and skip well-formed interim 1xx
    # responses without acting on their headers. All status lines and
    # headers share one 64 KiB cap (Q114) and the request deadline (Q113).
    used = 0
    while True:
        lines, size = _head(reader, limits.RESPONSE_HEADER_BYTES - used)
        used += size
        status, reason, headers = _parse_head(lines)
        if status == 101:
            raise HTTPError("E_HTTP_STATUS", "server replied 101 Switching Protocols; "
                            "protocol upgrades are not supported", sent=True)
        if status >= 200:
            break
    resp = Response(status, reason, headers)
    # Q111: only identity content coding, checked before any body is read.
    for v in resp.header("content-encoding"):
        if any(p.strip().lower() != "identity" for p in v.split(",")):
            raise HTTPError("E_HTTP_FRAMING", f"unsupported Content-Encoding {v!r}", sent=True)
    te = resp.header("transfer-encoding")
    cl = resp.header("content-length")
    if te and cl:
        raise HTTPError("E_HTTP_FRAMING", "both Transfer-Encoding and Content-Length",
                        sent=True)
    if te:
        codings = [p.strip().lower() for v in te for p in v.split(",")]
        if codings != ["chunked"]:
            raise HTTPError("E_HTTP_FRAMING", f"unsupported Transfer-Encoding {te!r}", sent=True)
    if cl:
        if len(cl) != 1 or not _DIGITS.fullmatch(cl[0]):
            raise HTTPError("E_HTTP_FRAMING", f"invalid Content-Length {cl!r}", sent=True)
    if callable(read_body):
        read_body = read_body(status)       # e.g. images/navigation: 200 only
    if not read_body or status in (204, 304):
        return resp
    resp.body, resp.bytes_read = _body(reader, te, cl, body_limit)
    return resp


def _over(limit, consumed):
    return HTTPError("E_LIMIT", f"response body exceeds {limit} bytes", sent=True,
                     bytes_read=consumed)


def _body(reader, te, cl, limit):
    if cl:
        length = int(cl[0])
        if limit is not None and length > limit:
            raise _over(limit, 0)                     # declared: nothing read
        data = reader.exact(length)
        return data, len(data)
    if te:
        out = []
        consumed = 0
        while True:
            size_line = reader.line(limits.CHUNK_LINE_BYTES).decode("latin-1")
            size_text = size_line.split(";", 1)[0].strip()
            if not _HEX.fullmatch(size_text):
                raise HTTPError("E_HTTP_FRAMING", "malformed chunk size", sent=True)
            size = int(size_text, 16)
            if size == 0:
                while reader.line(limits.CHUNK_LINE_BYTES):      # trailers
                    pass
                return b"".join(out), consumed
            if limit is not None and consumed + size > limit:
                extra = reader.exact(limit + 1 - consumed)
                raise _over(limit, consumed + len(extra))
            out.append(reader.exact(size))
            consumed += size
            if reader.exact(2) != b"\r\n":
                raise HTTPError("E_HTTP_FRAMING", "chunk not followed by CRLF", sent=True)
    out = []
    consumed = 0
    while True:
        want = 65536 if limit is None else limit + 1 - consumed
        data = reader.some(want)
        if not data:
            return b"".join(out), consumed
        out.append(data)
        consumed += len(data)
        if limit is not None and consumed > limit:
            raise _over(limit, consumed)


def is_public_ipv4(address):
    """Q110: public IPv4 only."""
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        return False
    return ip.version == 4 and ip.is_global and not ip.is_multicast


def _system_resolver(host):
    infos = socket.getaddrinfo(host, None, socket.AF_INET, socket.SOCK_STREAM)
    seen = []
    for info in infos:
        if info[4][0] not in seen:
            seen.append(info[4][0])
    return seen


class LiveTransport:
    """Live HTTPS for --network (Q110, Q113, Q118)."""

    def __init__(self, resolver=None, address_ok=is_public_ipv4, ssl_context=None,
                 deadline_seconds=None, clock=time.monotonic):
        self.resolver = resolver or _system_resolver
        self.address_ok = address_ok
        if ssl_context is None:
            ssl_context = ssl.create_default_context(cafile=certifi.where())
            ssl_context.minimum_version = ssl.TLSVersion.TLSv1_2
        self.ssl_context = ssl_context
        self.deadline_seconds = deadline_seconds    # None: limits.REQUEST_DEADLINE_SECONDS
        self.clock = clock
        self.dns_slots = threading.BoundedSemaphore(limits.DNS_OUTSTANDING)

    def _resolve(self, host, deadline):
        if not self.dns_slots.acquire(blocking=False):
            raise HTTPError("E_TRANSPORT", "too many outstanding DNS lookups")
        done = threading.Event()
        box = {}

        def work():
            try:
                box["result"] = self.resolver(host)
            except Exception as e:  # reported to the caller if still waiting
                box["error"] = e
            finally:
                self.dns_slots.release()
                done.set()
        threading.Thread(target=work, daemon=True).start()
        if not done.wait(deadline.remaining()):
            raise HTTPError("E_TIMEOUT", "DNS lookup exceeded the request deadline")
        deadline.remaining()
        if "error" in box:
            raise HTTPError("E_TRANSPORT", "DNS lookup failed")
        return list(box["result"])

    def send(self, req):
        deadline = Deadline(self.deadline_seconds if self.deadline_seconds is not None
                            else limits.REQUEST_DEADLINE_SECONDS, self.clock)
        netloc, _ = _authority_and_target(req.url)
        host, _, port = netloc.partition(":")
        port = int(port or 443)
        addresses = self._resolve(host, deadline)
        if not addresses or not all(self.address_ok(a) for a in addresses):
            raise HTTPError("DENY_NOT_PUBLIC", f"{host} does not resolve only to public "
                            "IPv4 addresses")
        try:
            sock = socket.create_connection((addresses[0], port),
                                            timeout=deadline.remaining())
        except (socket.timeout, TimeoutError):
            raise HTTPError("E_TIMEOUT", "connect exceeded the request deadline")
        except OSError as e:
            raise HTTPError("E_TRANSPORT", "connection failed")
        try:
            tls = self._handshake(sock, host, deadline)
            payload = build_request(req)
            tls.settimeout(deadline.remaining())
            try:
                tls.sendall(payload)            # Q120: sending began
            except (socket.timeout, TimeoutError):
                raise HTTPError("E_TIMEOUT", "send exceeded the request deadline", sent=True)
            except OSError as e:
                raise HTTPError("E_TRANSPORT", "send failed", sent=True)
            return read_response(tls, deadline, req.body_limit, req.read_body)
        finally:
            sock.close()

    def _handshake(self, sock, host, deadline):
        tls = self.ssl_context.wrap_socket(sock, server_hostname=host,
                                           do_handshake_on_connect=False)
        tls.setblocking(False)
        try:
            while True:
                try:
                    tls.do_handshake()
                    break
                except ssl.SSLWantReadError:
                    ready = select.select([tls], [], [], deadline.remaining())[0]
                except ssl.SSLWantWriteError:
                    ready = select.select([], [tls], [], deadline.remaining())[1]
                if not ready:
                    raise HTTPError("E_TIMEOUT", "TLS handshake exceeded the request deadline")
        except ssl.SSLCertVerificationError as e:
            raise HTTPError("E_TRANSPORT", "TLS certificate verification failed")
        except (ssl.SSLError, OSError) as e:
            raise HTTPError("E_TRANSPORT", "TLS handshake failed")
        tls.setblocking(True)
        return tls
