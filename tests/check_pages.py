"""Every deployed page: zero console errors, no failed requests, every external link 200.

Pages are visited in both themes at desktop and phone width. On Home the portrait and
the three tile pictures must load. External links are
collected from the HTML and fetched with a browser user agent, following redirects.
A link that returns 200 only after a redirect is reported with where it landed.

    py tests/check_pages.py            --no-links skips the external fetches
"""

from __future__ import annotations

import html.parser
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

from playwright.sync_api import sync_playwright

from sitekit import ROOT, Report, serve, site_pages

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/128.0 Safari/537.36")


def page_file(url: str):
    if url == "/":
        return ROOT / "index.html"
    p = ROOT / (url.lstrip("/") + ".html")
    return p if p.exists() else ROOT / url.lstrip("/") / "index.html"


def external_links() -> dict[str, list[str]]:
    found: dict[str, list[str]] = {}
    for url in site_pages():
        html = page_file(url).read_text(encoding="utf-8")
        # Anchors and scripts: what a visitor follows or the page loads. <link> tags
        # (canonical, preconnect) name origins and future URLs, not links.
        for href in re.findall(r'<(?:a|script)\b[^>]*?(?:href|src)="(https?://[^"]+)"', html):
            found.setdefault(href.replace("&amp;", "&"), []).append(url)
    return found


# FRED closes the connection on a browser user agent that carries no cookies, so a
# real series page times out here while opening fine in a browser. Identifying as a
# script gets an honest 200 or 404 from it, so its links are still checked. The
# token is generic: no name, email, handle or personal domain goes to any service.
SCRIPT_UA_HOSTS = ("fred.stlouisfed.org",)
SCRIPT_UA = "static-site-link-check/1.0"
PERSONAL = re.compile(r"william|willckim|williamckim|wkim|kim\b|@|\.com|github|https?:", re.I)


def fetch(url: str) -> tuple[int | str, str]:
    host = urllib.parse.urlsplit(url).hostname or ""
    agent = SCRIPT_UA if host in SCRIPT_UA_HOSTS else UA
    req = urllib.request.Request(url, headers={"User-Agent": agent, "Accept": "text/html,*/*"})
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            return r.status, r.geturl()
    except urllib.error.HTTPError as e:
        return e.code, url
    except Exception as e:  # noqa: BLE001 - reported
        return type(e).__name__, url


PAIRED = ("div", "section", "main", "header", "footer", "nav", "ul", "ol", "aside", "figure", "article")


class Nesting(html.parser.HTMLParser):
    """Follows the container tags as a stack, so a close with no open and an open with no
    close are both seen, even when a page has one of each and the counts come out equal."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.open: list[tuple[str, int]] = []
        self.faults: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag in PAIRED:
            self.open.append((tag, self.getpos()[0]))

    def handle_endtag(self, tag):
        if tag not in PAIRED:
            return
        if self.open and self.open[-1][0] == tag:
            self.open.pop()
        else:
            inside = f"inside <{self.open[-1][0]}> from line {self.open[-1][1]}" if self.open else "with nothing open"
            self.faults.append(f"line {self.getpos()[0]}: </{tag}> {inside}")


def unbalanced(markup: str) -> list[str]:
    """Container tags that do not nest. A stray closing tag is dropped by the browser
    without an error, and everything after it lands outside the page column: that happened
    to Contact when a block was cut and its closing tag stayed."""
    scan = Nesting()
    scan.feed(markup)
    scan.close()
    return scan.faults + [f"line {line}: <{tag}> never closed" for tag, line in scan.open]


def check_markup(rep: Report) -> None:
    pages = site_pages()
    bad = {url: unbalanced(page_file(url).read_text(encoding="utf-8")) for url in pages}
    bad = {url: why for url, why in bad.items() if why}
    rep.check(f"all {len(pages)} pages: every container tag that opens also closes, and none closes twice",
              len(pages) >= 11 and not bad, str(bad))
    stray = unbalanced("<main><div><p>x</p></div></div></main>")
    both = unbalanced("<main><div><p>x</p></div></div><section><div><p>y</p></section></main>")   # equal counts
    clean = unbalanced("<main><div><!-- </div> --><ul><li>x</li></ul><script>'</div>'</script></div></main>")
    rep.check("control: the scan catches a stray closing tag, and a stray one beside a missing one, and passes a clean page",
              len(stray) >= 1 and len(both) >= 2 and clean == [], f"{stray} | {both} | {clean}")


def main() -> int:
    rep = Report("Pages and links")
    check_markup(rep)
    base, server = serve()
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            for scheme, width in (("light", 1280), ("dark", 390)):
                ctx = browser.new_context(color_scheme=scheme, viewport={"width": width, "height": 900})
                for url in site_pages():
                    page = ctx.new_page()
                    errors: list[str] = []
                    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
                    page.on("pageerror", lambda e: errors.append(str(e)))
                    page.on("response", lambda r: errors.append(f"{r.status} {r.url}")
                            if r.status >= 400 else None)
                    page.goto(base + url, wait_until="networkidle")
                    if url == "/":
                        # Home's pictures: the portrait is eager, the tiles below it are lazy,
                        # so the page is scrolled to its end before they are counted.
                        page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                        page.wait_for_timeout(400)
                        page.wait_for_load_state("networkidle")
                        pics = page.eval_on_selector_all("main img", "is => is.map(i => i.complete && i.naturalWidth > 0)")
                        rep.check(f"{scheme} {width}px /: the portrait and the three tile pictures load",
                                  len(pics) == 4 and all(pics), str(pics))
                    page.wait_for_timeout(500)
                    if page.locator("main .page-head").count() and page.locator("main .ledger").count():
                        # Graded on the page as laid out, not on its tags: each section starts on
                        # the page column's left edge, where the page heading starts.
                        edges = page.evaluate("""() => { const l = e => Math.round(e.getBoundingClientRect().left);
                            return { head: l(document.querySelector('main .page-head')),
                                     sections: [...document.querySelectorAll('main .ledger')].map(l) }; }""")
                        rep.check(f"{scheme} {width}px {url}: every section starts on the page column, under the heading",
                                  edges["head"] > 0 and all(x == edges["head"] for x in edges["sections"]), str(edges))
                    rep.check(f"{scheme} {width}px {url}: zero console errors, no failed requests",
                              not errors, "; ".join(errors[:3]))
                    page.close()
                ctx.close()
            browser.close()
    finally:
        server.shutdown()

    rep.check("the link check's script user agent carries no personal information",
              bool(re.fullmatch(r"[a-z]+(-[a-z]+)*/\d+(\.\d+)*", SCRIPT_UA)) and not PERSONAL.search(SCRIPT_UA),
              SCRIPT_UA)
    if "--no-links" in sys.argv:
        rep.not_run("external links", "skipped with --no-links")
        return rep.finish()
    links = external_links()
    # LinkedIn answers 999 to every signed-out request, browsers included: its standard
    # block on automated and anonymous visits, not a broken link. It cannot pass an
    # automated 200 check, so it is excluded here and checked by hand.
    links = {u: w for u, w in links.items() if "linkedin.com" not in u}
    # A pattern that matches nothing would pass every link it never saw: it happened once.
    rep.check("the link scan found the site's external links", len(links) >= 20, f"{len(links)} found")
    for url, where in sorted(links.items()):
        status, final = fetch(url)
        moved = f" -> {final}" if final.rstrip("/") != url.rstrip("/") else ""
        rep.check(f"link {url}", status == 200, f"{status}{moved} (on {', '.join(sorted(set(where)))})")
    return rep.finish()


if __name__ == "__main__":
    sys.exit(main())
