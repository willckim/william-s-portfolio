"""The local test server: it reuses connections, and it closes every one it opened.

    py tests/check_harness.py

Why this exists. Run back to back, the checks once failed a few rows with
net::ERR_NO_BUFFER_SPACE and net::ERR_CONNECTION_FAILED, and passed when rerun alone.
Measured on 2026-12-07: the server spoke HTTP/1.0, so every request was its own TCP
connection (check_tour: 572 requests, 572 connections), and Windows holds each closed
connection for a while afterwards (the count of sockets in that state went from 15 to
over 1,100 across four checks). shutdown() also stopped the serving loop without
closing the listening socket or the connections still open.

What is graded, and against what:
- a browser's requests ride on a few connections, counted by the server itself as it
  accepts them. The expected ceiling is Chromium's own limit of six connections to one
  host, not a number read off this server.
- one client connection carries a page, two redirects and a compressed file in turn and
  is still usable after each. The missing page is asked for last: the server ends a
  connection after an error page, so nothing is claimed about reuse after one. In the
  same browser session the server cut no answer short.
- after shutdown() the port refuses a new connection, and a connection that was left
  open has been closed from the server's side.
- controls: a client that asks for a new connection each time is counted as one each,
  so the count is not stuck low, and before shutdown() the port does accept.

What this does NOT grade: that the buffer errors can never return. They are a limit of
the machine, and this removes the checks' own share of the load on it.
"""

from __future__ import annotations

import http.client
import socket
import sys

from playwright.sync_api import sync_playwright

from sitekit import Report, serve

PER_HOST = 6        # Chromium opens at most this many connections to one host at a time
RELOADS = 6


def accepted(server) -> int | None:
    return getattr(server, "accepted", None)


def refuses(port: int) -> bool:
    try:
        socket.create_connection(("127.0.0.1", port), timeout=2).close()
    except OSError:
        return True
    return False


def check_reuse(rep: Report) -> None:
    base, server = serve()
    try:
        if accepted(server) is None:
            rep.check("the server counts the connections it accepts", False, "no count on the server")
            return
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            requests: list[str] = []
            page.on("request", lambda r: requests.append(r.url) if r.url.startswith(base) else None)
            before = accepted(server)
            for _ in range(RELOADS):
                page.goto(base + "/", wait_until="networkidle")
            used = accepted(server) - before
            browser.close()
        rep.check(f"a browser loading Home {RELOADS} times sends its requests over at most {PER_HOST} connections",
                  len(requests) >= 8 * RELOADS and 0 < used <= PER_HOST, f"{len(requests)} requests on {used} connections")
        rep.check("in that session the server cut no answer short", getattr(server, "dropped", None) == 0,
                  f"{getattr(server, 'dropped', 'no count')} dropped")

        host, port = base.split("//")[1].split(":")
        before = accepted(server)
        conn = http.client.HTTPConnection(host, int(port), timeout=10)
        seen = []
        for path, encoding in (("/work", ""), ("/work.html", ""), ("/assets/style.css", "gzip"),
                               ("/work/", ""), ("/", ""), ("/no-such-page", "")):
            conn.request("GET", path, headers={"Accept-Encoding": encoding} if encoding else {})
            r = conn.getresponse()
            body = r.read()
            seen.append((path, r.status, r.getheader("Location") or r.getheader("Content-Encoding") or "", len(body) > 0))
        conn.close()
        want = [("/work", 200, "", True), ("/work.html", 308, "/work", False),
                ("/assets/style.css", 200, "gzip", True), ("/work/", 308, "/work", False), ("/", 200, "", True),
                ("/no-such-page", 404, "", True)]      # last: the server ends a connection after an error page
        rep.check("one connection carries a page, two redirects and a compressed file in turn, then a missing page",
                  seen == want and accepted(server) - before == 1, f"{seen} on {accepted(server) - before} connection(s)")

        before = accepted(server)
        for _ in range(5):
            one = http.client.HTTPConnection(host, int(port), timeout=10)
            one.request("GET", "/work", headers={"Connection": "close"})
            one.getresponse().read()
            one.close()
        rep.check("control: a client that asks for a new connection each time is counted as one each",
                  accepted(server) - before == 5, f"{accepted(server) - before} connections for 5 requests")
    finally:
        server.shutdown()


def check_close(rep: Report) -> None:
    base, server = serve()
    port = int(base.rsplit(":", 1)[1])
    rep.check("control: before shutdown the port accepts a connection", not refuses(port))
    held = socket.create_connection(("127.0.0.1", port), timeout=5)
    held.sendall(b"GET /work HTTP/1.1\r\nHost: 127.0.0.1\r\n\r\n")
    first = held.recv(65536)
    while b"</html>" not in first:
        more = held.recv(65536)
        if not more:
            break
        first += more
    alive = first.startswith(b"HTTP/1.1 200") and b"</html>" in first
    server.shutdown()
    rep.check("after shutdown the port refuses a new connection", refuses(port))
    try:
        held.settimeout(3)
        left = held.recv(65536)
        closed = left == b""
        detail = f"{len(left)} more bytes"
    except (ConnectionError, OSError) as e:
        closed = not isinstance(e, socket.timeout)
        detail = type(e).__name__
    finally:
        held.close()
    rep.check("after shutdown a connection that was left open has been closed by the server", alive and closed,
              f"kept alive {alive}, then {detail}")


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    rep = Report("The test server: connections reused, and closed")
    check_reuse(rep)
    check_close(rep)
    return rep.finish()


if __name__ == "__main__":
    sys.exit(main())
