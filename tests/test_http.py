"""Stage 5: HTTP request/response handling and the live transport.

Spec §8: "the broker connects to a checked public address" "follows no
redirects". Spec §9: "The browser enables live HTTPS to public IPv4
addresses only when the operator selects --network." Spec §10: "Network
deadline: 5 seconds per request, including connection and response reading."
Decisions Q109-Q114, Q118 (docs/DECISIONS.md).
"""
import socket
import ssl
import threading
import time
import unittest

from html598 import limits

from html598 import http
from html598.http import (Deadline, HTTPError, LiveTransport, Request,
                          build_request, is_public_ipv4, read_response)
from tests.net_helpers import CERT, FakeClock, FakeSocket, TLSServer, http_response, slow_drip


def parse(data, body_limit=None, read_body=True, chunk=None):
    return read_response(FakeSocket(data, chunk=chunk), Deadline(5), body_limit, read_body)


def err(test, data, code, **kw):
    with test.assertRaises(HTTPError) as ctx:
        parse(data, **kw)
    test.assertEqual(ctx.exception.code, code, ctx.exception)
    return ctx.exception


class RequestFormat(unittest.TestCase):
    # Q111/Q112: HTTP/1.1, Connection: close, Accept-Encoding: identity.
    def test_request_bytes(self):
        req = Request("POST", "https://comments.example:8443/comments?x=1",
                      [("Content-Type", "application/x-www-form-urlencoded")], b"a=1", "form")
        raw = build_request(req)
        head, _, body = raw.partition(b"\r\n\r\n")
        lines = head.decode().split("\r\n")
        self.assertEqual(lines[0], "POST /comments?x=1 HTTP/1.1")
        self.assertIn("Host: comments.example:8443", lines)
        self.assertIn("Connection: close", lines)
        self.assertIn("Accept-Encoding: identity", lines)
        self.assertIn("User-Agent: HTML598/1.0", lines)
        self.assertIn("Content-Length: 3", lines)
        self.assertEqual(body, b"a=1")
        get = build_request(Request("GET", "https://a.example/p?", [], b"", "image")).decode()
        self.assertTrue(get.startswith("GET /p? HTTP/1.1\r\nHost: a.example\r\n"))
        self.assertNotIn("Content-Length", get)


class ResponseFraming(unittest.TestCase):
    # Q111: Content-Length, chunked, or read-until-close.
    def test_content_length(self):
        r = parse(http_response(201, "Created", [("X", "y")], b"hello"), chunk=3)
        self.assertEqual((r.status, r.body, r.bytes_read), (201, b"hello", 5))
        self.assertEqual(r.header("x"), ["y"])

    def test_chunked(self):
        raw = (b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n"
               b"5\r\nhello\r\n6;ext=1\r\n world\r\n0\r\nTrailer: t\r\n\r\n")
        self.assertEqual(parse(raw, chunk=4).body, b"hello world")

    def test_read_until_close(self):
        r = parse(b"HTTP/1.1 200 OK\r\nX: 1\r\n\r\nall of it", chunk=2)
        self.assertEqual(r.body, b"all of it")

    def test_headers_only(self):
        r = parse(http_response(200, "OK", [("Set-Cookie", "a=1")], b"discard me"),
                  read_body=False)
        self.assertEqual((r.body, r.bytes_read), (b"", 0))

    # Q111 changed: reject malformed framing, including both
    # Transfer-Encoding and Content-Length.
    def test_malformed_framing(self):
        cases = [
            b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\nContent-Length: 5\r\n\r\nhello",
            b"HTTP/1.1 200 OK\r\nContent-Length: 5\r\nContent-Length: 6\r\n\r\nhello",
            b"HTTP/1.1 200 OK\r\nContent-Length: 5, 5\r\n\r\nhello",
            b"HTTP/1.1 200 OK\r\nContent-Length: -1\r\n\r\n",
            b"HTTP/1.1 200 OK\r\nContent-Length: abc\r\n\r\n",
            b"HTTP/1.1 200 OK\r\nTransfer-Encoding: gzip, chunked\r\n\r\n",
            b"HTTP/1.1 200 OK\r\nTransfer-Encoding: identity\r\n\r\n",
            b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\nzz\r\nhi\r\n0\r\n\r\n",
            b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n5\r\nhelloXX0\r\n\r\n",
            b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n5\r\nhel",
            b"HTTP/1.1 200 OK\r\nContent-Length: 10\r\n\r\nshort",
            b"HTTP/1.1 200 OK\r\n Folded: x\r\n\r\n",
            b"HTTP/1.1 200 OK\r\nBad Name: x\r\n\r\n",
            b"HTTP/1.1 200 OK\r\nNoColon\r\n\r\n",
            b"HTTP/2 200\r\n\r\n",
            b"HTTP/1.1 2000 OK\r\n\r\n",
            b"garbage\r\n\r\n",
            b"HTTP/1.1 200 OK\r\nX: 1\r\n",
            b"",
        ]
        for raw in cases:
            with self.subTest(raw=raw):
                err(self, raw, "E_HTTP_FRAMING")

    # Review finding 5 (R9-18), Q161: a chunk-size or trailer line longer
    # than 4,096 bytes is rejected even when its CRLF arrives in the same read.
    def test_chunk_line_cap_applies_to_complete_lines(self):
        head = b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n"
        cap = limits.CHUNK_LINE_BYTES
        at = b"1;" + b"x" * (cap - 2)
        self.assertEqual(len(at), cap)
        self.assertEqual(parse(head + at + b"\r\na\r\n0\r\n\r\n").body, b"a")
        for chunk in (None, 7):
            with self.subTest(chunk=chunk):
                err(self, head + at + b"x\r\na\r\n0\r\n\r\n", "E_HTTP_FRAMING", chunk=chunk)
                err(self, head + b"0\r\nT: " + b"t" * cap + b"\r\n\r\n", "E_HTTP_FRAMING",
                    chunk=chunk)

    # R9-18: a Content-Length with more digits than int() accepts is a
    # framing error, not an uncaught ValueError.
    def test_overlong_content_length(self):
        err(self, b"HTTP/1.1 200 OK\r\nContent-Length: " + b"1" * 5000 + b"\r\n\r\n",
            "E_HTTP_FRAMING")
        err(self, b"HTTP/1.1 200 OK\r\nContent-Length: " + b"1" * 20 + b"\r\n\r\nx",
            "E_HTTP_FRAMING")
        self.assertEqual(parse(http_response(200, "OK", [], b"ok")).body, b"ok")

    # Q111 changed: reject other content encodings before reading a body.
    def test_content_encoding(self):
        parse(http_response(200, "OK", [("Content-Encoding", "identity")], b"x"))
        for enc in ("gzip", "br", "deflate", "identity, gzip"):
            with self.subTest(enc=enc):
                sock = FakeSocket(http_response(200, "OK", [("Content-Encoding", enc)], b"body"))
                with self.assertRaises(HTTPError) as ctx:
                    read_response(sock, Deadline(5), None, True)
                self.assertEqual(ctx.exception.code, "E_HTTP_FRAMING")
                self.assertEqual(ctx.exception.bytes_read, 0)

    # Q114 changed: 64 KiB cap for the status line and headers combined.
    def test_header_cap(self):
        status = b"HTTP/1.1 200 OK\r\n"
        filler = 65536 - len(status) - len(b"X: \r\n") - len(b"\r\n")
        at = status + b"X: " + b"a" * filler + b"\r\n\r\n"
        self.assertEqual(len(at), 65536)
        self.assertEqual(parse(at).status, 200)
        over = status + b"X: " + b"a" * (filler + 1) + b"\r\n\r\n"
        err(self, over, "E_HTTP_FRAMING")

    # Q32/R2: bounded body reads; the extra byte read to detect oversize
    # counts; a declared over-limit length is rejected before reading.
    def test_body_limit(self):
        r = parse(http_response(200, "OK", [], b"x" * 10), body_limit=10)
        self.assertEqual(r.bytes_read, 10)
        e = err(self, http_response(200, "OK", [], b"x" * 11), "E_LIMIT", body_limit=10)
        self.assertEqual(e.bytes_read, 0)                  # declared length: not read
        e = err(self, b"HTTP/1.1 200 OK\r\n\r\n" + b"x" * 50, "E_LIMIT", body_limit=10)
        self.assertEqual(e.bytes_read, 11)                 # until-close: 1 extra byte
        chunked = (b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n"
                   b"8\r\n12345678\r\n8\r\n12345678\r\n0\r\n\r\n")
        e = err(self, chunked, "E_LIMIT", body_limit=10)
        self.assertEqual(e.bytes_read, 11)


class InterimResponses(unittest.TestCase):
    """Q177 (a), RFC 9110 §15.2 "A client MUST be able to parse one or more
    1xx responses received prior to a final response ... A user agent MAY
    ignore unexpected 1xx responses." Q119 status rules apply to the final
    response."""

    CONTINUE = b"HTTP/1.1 100 Continue\r\n\r\n"

    # Q177: well-formed interim responses are parsed and skipped.
    def test_interim_responses_then_200(self):
        raw = (self.CONTINUE + b"HTTP/1.1 102 Processing\r\n\r\n"
               b"HTTP/1.1 103 Early Hints\r\nLink: </a.css>; rel=preload\r\n\r\n"
               + http_response(200, "OK", [("X", "final")], b"hello"))
        for chunk in (None, 1, 7):
            with self.subTest(chunk=chunk):
                r = parse(raw, chunk=chunk)
                self.assertEqual((r.status, r.body), (200, b"hello"))
                self.assertEqual(r.headers, [("X", "final"), ("Content-Length", "5")])

    # Q177 "without acting on their headers": framing, coding and cookie
    # headers in an interim response have no effect on the final response.
    def test_interim_headers_not_acted_on(self):
        raw = (b"HTTP/1.1 100 Continue\r\nContent-Encoding: gzip\r\n"
               b"Transfer-Encoding: chunked\r\nContent-Length: 999\r\nSet-Cookie: sid=1\r\n\r\n"
               + http_response(200, "OK", [], b"body"))
        r = parse(raw)
        self.assertEqual((r.status, r.body), (200, b"body"))
        self.assertEqual(r.header("set-cookie"), [])
        self.assertEqual(r.header("content-encoding"), [])

    # Q177 "well-formed": a malformed interim response is a framing error.
    def test_malformed_interim_rejected(self):
        final = http_response(200, "OK", [], b"x")
        for interim in (b"HTTP/1.1 100 Continue\r\n Folded: x\r\n\r\n",
                        b"HTTP/1.1 100 Continue\r\nNoColon\r\n\r\n",
                        b"HTTP/1.1 1000 Continue\r\n\r\n",
                        b"HTTP/1.1 100 Continue\r\n"):
            with self.subTest(interim=interim):
                err(self, interim + final if interim.endswith(b"\r\n\r\n") else interim,
                    "E_HTTP_FRAMING")

    # Q177: 101 Switching Protocols is rejected with E_HTTP_STATUS; no
    # later bytes are read as a response.
    def test_101_rejected(self):
        for raw in (b"HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\n"
                    b"Connection: upgrade\r\n\r\n" + http_response(200, "OK", [], b"x"),
                    self.CONTINUE + b"HTTP/1.1 101 Switching Protocols\r\n\r\n"):
            with self.subTest(raw=raw[:40]):
                e = err(self, raw, "E_HTTP_STATUS")
                self.assertTrue(e.sent)
                self.assertIn("101", e.reason)

    # Q114, Q177: one 64 KiB cap for all interim and final status lines and
    # headers together.
    def test_cumulative_header_cap(self):
        interim = b"HTTP/1.1 103 Early Hints\r\nLink: " + b"a" * 30000 + b"\r\n\r\n"
        status = b"HTTP/1.1 200 OK\r\n"
        used = 2 * len(interim) + len(status) + len(b"X: \r\n") + len(b"\r\n")
        filler = limits.RESPONSE_HEADER_BYTES - used
        self.assertGreater(filler, 0)
        at = 2 * interim + status + b"X: " + b"a" * filler + b"\r\n\r\n"
        self.assertEqual(len(at), limits.RESPONSE_HEADER_BYTES)
        self.assertEqual(parse(at, read_body=False).status, 200)
        over = 2 * interim + status + b"X: " + b"a" * (filler + 1) + b"\r\n\r\n"
        err(self, over, "E_HTTP_FRAMING")
        many = self.CONTINUE * (limits.RESPONSE_HEADER_BYTES // len(self.CONTINUE) + 1)
        err(self, many + http_response(200, "OK", [], b"x"), "E_HTTP_FRAMING")

    # §10 "5 seconds per request, including connection and response
    # reading"; Q177: the same deadline covers interim responses.
    def test_one_deadline_across_interim_responses(self):
        clock = FakeClock()
        raw = self.CONTINUE * 40 + http_response(200, "OK", [], b"x")
        sock = FakeSocket(raw, chunk=len(self.CONTINUE), delays=0.2, clock=clock)
        with self.assertRaises(HTTPError) as ctx:
            read_response(sock, Deadline(5, clock=clock), None, True)
        self.assertEqual(ctx.exception.code, "E_TIMEOUT")
        self.assertTrue(ctx.exception.sent)
        self.assertLess(sock.pos, len(raw))


class Deadlines(unittest.TestCase):
    # Q113 changed: one monotonic 5-second deadline across all reads; a
    # per-operation socket timeout alone does not enforce it.
    def test_deadline_across_reads(self):
        clock = FakeClock()
        d = Deadline(5, clock)
        sock = FakeSocket(http_response(200, "OK", [], b"x" * 100), chunk=1,
                          delays=0.1, clock=clock)
        with self.assertRaises(HTTPError) as ctx:
            read_response(sock, d, None, True)
        self.assertEqual(ctx.exception.code, "E_TIMEOUT")
        self.assertLessEqual(clock() - 1000.0, 5.1)
        self.assertTrue(all(t <= 5 for t in sock.timeouts))
        self.assertEqual(sorted(sock.timeouts, reverse=True), sock.timeouts)

    def test_deadline_constant(self):
        self.assertEqual(limits.REQUEST_DEADLINE_SECONDS, 5)


class PublicAddresses(unittest.TestCase):
    # §9 "public IPv4 addresses only"; Q110.
    def test_public_check(self):
        for a in ("93.184.215.14", "8.8.8.8", "1.1.1.1"):
            with self.subTest(a=a):
                self.assertTrue(is_public_ipv4(a))
        for a in ("127.0.0.1", "10.0.0.1", "172.16.0.1", "192.168.1.1", "169.254.1.1",
                  "100.64.0.1", "0.0.0.0", "224.0.0.1", "255.255.255.255", "192.0.2.1",
                  "198.18.0.1", "::1", "2001:4860:4860::8888", "not-an-ip"):
            with self.subTest(a=a):
                self.assertFalse(is_public_ipv4(a))


class LiveTransportChecks(unittest.TestCase):
    """LiveTransport against a local TLS server (test-only resolver and
    address check; the certificate is a test-only self-signed one)."""

    def setUp(self):
        self.servers = []

    def tearDown(self):
        for s in self.servers:
            s.close()

    def server(self, handler):
        s = TLSServer(handler)
        self.servers.append(s)
        return s

    def transport(self, resolver=None, allow=lambda a: True, seconds=5):
        ctx = ssl.create_default_context(cafile=CERT)
        return LiveTransport(resolver=resolver or (lambda host: ["127.0.0.1"]),
                             address_ok=allow, ssl_context=ctx, deadline_seconds=seconds)

    # §8 "connects to a checked public address"; Q110/Q118: TLS with SNI and certificate plus hostname verification.
    def test_tls_request_with_hostname_verification(self):
        s = self.server(lambda c: c.sendall(http_response(200, "OK", [], b"hi")))
        r = self.transport().send(Request("GET", f"https://test.example:{s.port}/p", [], b"",
                                          "navigation"))
        self.assertEqual((r.status, r.body), (200, b"hi"))
        self.assertTrue(s.requests[0].startswith(b"GET /p HTTP/1.1\r\n"))
        self.assertIn(f"Host: test.example:{s.port}".encode(), s.requests[0])

    # Q118: hostname verification enabled; a certificate for another host fails before sending.
    def test_hostname_mismatch_rejected(self):
        s = self.server(lambda c: c.sendall(http_response(200, "OK", [], b"hi")))
        with self.assertRaises(HTTPError) as ctx:
            self.transport().send(Request("GET", f"https://other.example:{s.port}/", [], b"",
                                          "image"))
        self.assertEqual(ctx.exception.code, "E_TRANSPORT")
        self.assertFalse(ctx.exception.sent)
        self.assertIn("certificate", ctx.exception.reason.lower())

    def test_default_context_verifies(self):  # Q118
        t = LiveTransport()
        self.assertEqual(t.ssl_context.verify_mode, ssl.CERT_REQUIRED)
        self.assertTrue(t.ssl_context.check_hostname)

    # Q110: every resolved address must be public; no request is sent.
    def test_non_public_address_denied(self):
        s = self.server(lambda c: c.sendall(http_response(200, "OK", [], b"hi")))
        t = self.transport(resolver=lambda host: ["93.184.215.14", "127.0.0.1"],
                           allow=is_public_ipv4)
        with self.assertRaises(HTTPError) as ctx:
            t.send(Request("GET", f"https://test.example:{s.port}/", [], b"", "image"))
        self.assertEqual(ctx.exception.code, "DENY_NOT_PUBLIC")
        self.assertFalse(ctx.exception.sent)
        time.sleep(0.3)
        self.assertEqual(s.requests, [])

    # Q113: the overall deadline holds against a slow-drip server whose
    # individual reads each finish quickly.
    def test_slow_drip_hits_overall_deadline(self):
        s = self.server(slow_drip(http_response(200, "OK", [], b"x" * 200), 0.05))
        start = time.monotonic()
        with self.assertRaises(HTTPError) as ctx:
            self.transport(seconds=0.6).send(
                Request("GET", f"https://test.example:{s.port}/", [], b"", "image"))
        self.assertEqual(ctx.exception.code, "E_TIMEOUT")
        self.assertTrue(ctx.exception.sent)
        self.assertLess(time.monotonic() - start, 1.5)

    # Q113 changed: DNS work is bounded and late results are discarded.
    def test_slow_dns_times_out_and_is_discarded(self):
        release = threading.Event()
        calls = []

        def resolver(host):
            calls.append(host)
            release.wait(5)
            return ["127.0.0.1"]
        t = self.transport(resolver=resolver, seconds=0.3)
        start = time.monotonic()
        with self.assertRaises(HTTPError) as ctx:
            t.send(Request("GET", "https://test.example/", [], b"", "image"))
        self.assertEqual(ctx.exception.code, "E_TIMEOUT")
        self.assertLess(time.monotonic() - start, 1.0)
        release.set()

    def test_outstanding_dns_is_bounded(self):
        release = threading.Event()
        started = []

        def resolver(host):
            started.append(host)
            release.wait(5)
            return ["127.0.0.1"]
        t = self.transport(resolver=resolver, seconds=0.2)
        for _ in range(limits.DNS_OUTSTANDING + 3):
            with self.assertRaises(HTTPError):
                t.send(Request("GET", "https://test.example/", [], b"", "image"))
        self.assertEqual(len(started), limits.DNS_OUTSTANDING)
        release.set()
        time.sleep(0.2)

    # Q138: browser-owned messages; raw exception text stays out of the
    # status bar and logs.
    def test_transport_reasons_are_browser_owned(self):
        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        sock.close()
        with self.assertRaises(HTTPError) as ctx:
            self.transport().send(Request("GET", f"https://test.example:{port}/", [], b"", "image"))
        self.assertEqual(ctx.exception.reason, "connection failed")
        s = self.server(lambda c: c.sendall(http_response(200, "OK", [], b"hi")))
        with self.assertRaises(HTTPError) as ctx:
            self.transport().send(Request("GET", f"https://other.example:{s.port}/", [], b"",
                                          "image"))
        self.assertEqual(ctx.exception.reason, "TLS certificate verification failed")
        with self.assertRaises(HTTPError) as ctx:
            self.transport(resolver=lambda h: (_ for _ in ()).throw(OSError("RAW-DNS"))).send(
                Request("GET", "https://test.example/", [], b"", "image"))
        self.assertEqual(ctx.exception.reason, "DNS lookup failed")

    # Q177: a 101 response is rejected and the connection is closed; the
    # server sees end-of-stream instead of an upgraded protocol.
    def test_101_closes_connection(self):
        seen = []

        def handler(conn):
            conn.sendall(b"HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\n"
                         b"Connection: upgrade\r\n\r\n")
            try:
                seen.append(conn.recv(1))
            except (OSError, ssl.SSLError) as e:
                seen.append(type(e).__name__)
        s = self.server(handler)
        with self.assertRaises(HTTPError) as ctx:
            self.transport().send(Request("GET", f"https://test.example:{s.port}/", [], b"",
                                          "navigation"))
        self.assertEqual(ctx.exception.code, "E_HTTP_STATUS")
        for _ in range(50):
            if seen:
                break
            time.sleep(0.05)
        self.assertEqual(len(seen), 1)
        self.assertIn(seen[0], (b"", "ConnectionResetError", "SSLEOFError", "SSLZeroReturnError"))

    def test_connection_refused_is_transport_error(self):
        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        sock.close()
        with self.assertRaises(HTTPError) as ctx:
            self.transport().send(Request("GET", f"https://test.example:{port}/", [], b"",
                                          "image"))
        self.assertEqual(ctx.exception.code, "E_TRANSPORT")
        self.assertFalse(ctx.exception.sent)


if __name__ == "__main__":
    unittest.main()
