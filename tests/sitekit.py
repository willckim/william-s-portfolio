"""Shared helpers for the site checks: a local server that behaves like vercel.json.

vercel.json sets cleanUrls: true and trailingSlash: false, so /work serves work.html,
/work/concur serves work/concur.html, and /work.html redirects to /work. The server
here does the same, so a check that passes locally is testing the URLs that deploy.

The server keeps connections alive, as the host does, so a browser sends a whole check's
requests over a handful of connections. It used to open one per request, and Windows
holds each closed connection for a while: run back to back, the checks piled up enough
of them that a few rows failed with net::ERR_NO_BUFFER_SPACE. shutdown() closes the
listening socket and every connection still open. tests/check_harness.py grades both.

Every check prints PASS, FAIL or NOT RUN per line and exits non-zero on any FAIL.
A check that cannot see its subject reports NOT RUN, never PASS.
"""

from __future__ import annotations

import functools
import gzip
import io
import os
import http.server
import socket
import socketserver
import sys
import threading
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(os.environ.get("SITE_ROOT") or Path(__file__).resolve().parent.parent).resolve()
EXCLUDED_DIRS = {"_archive", "tests", "tools", "demos", ".git", ".claude", "node_modules"}


def site_pages() -> list[str]:
    """Every deployed HTML page, as the clean URL a visitor would type."""
    urls = []
    for path in sorted(ROOT.rglob("*.html")):
        rel = path.relative_to(ROOT)
        if rel.parts[0] in EXCLUDED_DIRS:
            continue
        stem = rel.with_suffix("").as_posix()
        if stem == "index":
            urls.append("/")
        elif stem.endswith("/index"):
            urls.append("/" + stem[: -len("/index")])
        else:
            urls.append("/" + stem)
    return urls


class CleanUrlHandler(http.server.SimpleHTTPRequestHandler):
    protocol_version = "HTTP/1.1"   # connections are kept alive, so every answer states its length
    timeout = 30                    # seconds an idle connection is kept before the server drops it
    # Headers and body go out as two writes. With Nagle's algorithm the second can wait on the
    # client's delayed acknowledgement. Measured here on 2026-12-07 it made no difference (0.7 ms
    # a request with, 0.6 without), so this is for machines where it does.
    disable_nagle_algorithm = True

    def log_message(self, *args):  # quiet
        pass

    def redirect(self, location: str) -> None:
        self.send_response(308)
        self.send_header("Location", location)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def send_head(self):
        path = urlsplit(self.path).path
        if path.endswith(".html"):
            target = path[: -len(".html")]
            if target.endswith("/index"):
                target = target[: -len("index")]
            self.redirect(target or "/")
            return None
        if path != "/" and path.endswith("/"):
            self.redirect(path.rstrip("/"))
            return None
        disk = (ROOT / path.lstrip("/")).resolve()
        # /work serves work.html even though a work/ folder exists beside it. A path that
        # leaves the site's folder is not looked up at all: the stock handler answers it.
        if path != "/" and disk.is_relative_to(ROOT) and (not disk.exists() or disk.is_dir()):
            html = disk.parent / (disk.name + ".html")
            if html.exists():
                query = urlsplit(self.path).query
                self.path = path + ".html" + ("?" + query if query else "")
            elif (disk / "index.html").exists():
                self.path = path + "/index.html"
        return self._maybe_gzip() or super().send_head()

    def _maybe_gzip(self):
        """Text files gzipped when the browser asks, as Vercel does, so Lighthouse
        measures the transfer sizes production has rather than raw bytes."""
        if "gzip" not in self.headers.get("Accept-Encoding", ""):
            return None
        fs = self.translate_path(self.path)
        if not os.path.isfile(fs) or not fs.endswith((".html", ".css", ".js", ".json", ".svg")):
            return None
        body = gzip.compress(Path(fs).read_bytes())
        self.send_response(200)
        self.send_header("Content-Type", self.guess_type(fs))
        self.send_header("Content-Encoding", "gzip")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        return io.BytesIO(body)


class _Server(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, *args, **kwargs):
        self.accepted = 0                           # connections accepted so far
        self.dropped = 0                            # answers cut short by a dropped or stalled connection
        self._open: set[socket.socket] = set()      # and those not yet closed
        self._lock = threading.Lock()
        super().__init__(*args, **kwargs)

    def get_request(self):
        request, address = super().get_request()
        with self._lock:
            self.accepted += 1
            self._open.add(request)
        return request, address

    def shutdown_request(self, request):
        with self._lock:
            self._open.discard(request)
        super().shutdown_request(request)

    def handle_error(self, request, client_address):
        """A browser that drops a connection mid-answer is not worth a traceback, since a browser
        does that whenever a page is left while it loads. It is counted, so a check can see it."""
        if isinstance(sys.exc_info()[1], (ConnectionError, TimeoutError)):
            with self._lock:
                self.dropped += 1
        else:
            super().handle_error(request, client_address)

    def shutdown(self):
        """Stop serving, close the listening socket, and end every connection still open.
        Each one is shut down, not closed, so the thread reading it sees the end of the
        stream and closes it in the ordinary way."""
        super().shutdown()
        self.server_close()
        with self._lock:
            left = list(self._open)
        for request in left:
            try:
                request.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass        # the client closed it first


def serve(handler_class: type[CleanUrlHandler] = None) -> tuple[str, _Server]:
    handler = functools.partial(handler_class or CleanUrlHandler, directory=str(ROOT))
    server = _Server(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{server.server_address[1]}", server


class Report:
    def __init__(self, title: str):
        self.title = title
        self.rows: list[tuple[str, str, str]] = []

    def check(self, name: str, ok: bool, detail: str = "") -> bool:
        self.rows.append(("PASS" if ok else "FAIL", name, detail))
        return ok

    def not_run(self, name: str, reason: str) -> None:
        self.rows.append(("NOT RUN", name, reason))

    def finish(self) -> int:
        print(f"\n== {self.title} ==")
        for label, name, detail in self.rows:
            print(f"  [{label}] {name}" + (f"  ({detail})" if detail else ""))
        ran = [r for r in self.rows if r[0] != "NOT RUN"]
        passed = sum(r[0] == "PASS" for r in ran)
        skipped = len(self.rows) - len(ran)
        print(f"  {passed}/{len(ran)} passed" + (f", {skipped} NOT RUN" if skipped else ""))
        failed = passed != len(ran) or not ran
        return 1 if failed else 0


if __name__ == "__main__":
    base, _ = serve()
    print(base, *site_pages(), sep="\n")
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        sys.exit(0)
