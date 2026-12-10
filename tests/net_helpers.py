"""Network test helpers: raw HTTP responses and a local TLS test server.

The TLS server uses tests/certs/test_example.pem, a self-signed test-only
certificate for the fake host test.example. Tests inject a resolver that
maps test.example to 127.0.0.1 and an address check that allows loopback;
production code allows public IPv4 only (Q110).
"""
import os
import socket
import ssl
import threading
import time

CERTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "certs")
CERT = os.path.join(CERTS, "test_example.pem")
KEY = os.path.join(CERTS, "test_example.key")


def http_response(status=200, reason="OK", headers=(), body=b"", length=True):
    lines = [f"HTTP/1.1 {status} {reason}"]
    names = {h.lower() for h, _ in headers}
    lines += [f"{h}: {v}" for h, v in headers]
    if length and "content-length" not in names and "transfer-encoding" not in names:
        lines.append(f"Content-Length: {len(body)}")
    return ("\r\n".join(lines) + "\r\n\r\n").encode("latin-1") + body


class FakeSocket:
    """In-memory socket: recv returns scripted chunks; records settimeout."""

    def __init__(self, data, chunk=None, delays=None, clock=None):
        self.data = data
        self.pos = 0
        self.chunk = chunk
        self.timeouts = []
        self.delays = delays
        self.clock = clock

    def settimeout(self, t):
        self.timeouts.append(t)

    def recv(self, n):
        if self.delays is not None and self.clock is not None:
            self.clock.advance(self.delays)
        n = min(n, self.chunk or n)
        out = self.data[self.pos:self.pos + n]
        self.pos += len(out)
        return out


class FakeClock:
    def __init__(self, t=1000.0):
        self.t = t

    def __call__(self):
        return self.t

    def advance(self, dt):
        self.t += dt


class TLSServer:
    """One-connection-at-a-time TLS server on 127.0.0.1 for tests."""

    def __init__(self, handler):
        self.handler = handler
        self.requests = []
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(CERT, KEY)
        self.ctx = ctx
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.bind(("127.0.0.1", 0))
        self.sock.listen(8)
        self.port = self.sock.getsockname()[1]
        self.stop = False
        self.thread = threading.Thread(target=self._serve, daemon=True)
        self.thread.start()

    def _serve(self):
        self.sock.settimeout(0.2)
        while not self.stop:
            try:
                raw, _ = self.sock.accept()
            except (socket.timeout, OSError):
                continue
            try:
                conn = self.ctx.wrap_socket(raw, server_side=True)
                conn.settimeout(5)
                data = b""
                while b"\r\n\r\n" not in data:
                    part = conn.recv(65536)
                    if not part:
                        break
                    data += part
                self.requests.append(data)
                self.handler(conn)
                conn.close()
            except Exception:
                try:
                    raw.close()
                except OSError:
                    pass

    def close(self):
        self.stop = True
        self.sock.close()
        self.thread.join(2)


def slow_drip(payload, every):
    def handler(conn):
        for b in payload:
            conn.sendall(bytes([b]))
            time.sleep(every)
    return handler
