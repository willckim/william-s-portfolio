"""Checks for the three homepage prototypes at /_proto/a, /_proto/b and /_proto/c.

    py tests/check_proto.py

They are drafts for a pick, not site pages: noindex, absent from the sitemap, the nav and
the palette, and left out of the site-wide checks (the control for that is here too). Being
left out means nothing else grades them, so this file also runs axe on them in both themes,
tabs through every control, and looks for clipped type on a 320 px phone.

Where the expected values come from: the routes, noindex, the 1.5 MB film limit and "each
stat appears once" are from the brief of 2026-12-06. The stat patterns were written by hand
from Home's proof strip as it stood before the redesign, so this file grades how often each
appears, not whether the numbers are true (check_home and check_case_studies own that).
"About half of Home's copy" is graded at 0.6 of index.html's word count. For B that count
includes all three builds, of which a visitor sees one at a time.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_copy import RULES, TextOf, hits, page_file  # noqa: E402
from sitekit import ROOT, Report, serve, site_pages  # noqa: E402

PROTOS = ("a", "b", "c")
AXE = Path(__file__).resolve().parent / "node_modules" / "axe-core" / "axe.min.js"
# each headline stat exactly once on every prototype, whichever way it is written
ONCE = {
    "expense review, 12 hours": re.compile(r"12\s?h(?:ours)?\b", re.I),
    "the 95 to 97% match": re.compile(r"95\s?[–-]\s?97\s?%"),
    "royalty check, about 30 minutes": re.compile(r"~\s?30\s?m", re.I),
}
FILM_LIMIT = 1_500_000
VIEWS = (("desktop", 1440, 900), ("phone", 390, 844), ("small phone", 320, 640))

# Text that runs past its own box or the screen. overflow:hidden hides this from scrollWidth,
# so the text's own extent is measured.
CLIPPED = """() => {
  const out = [];
  for (const el of document.querySelectorAll('h1, h2, h3, .big, .n, .cut b, .picks span, .layer .f, .btn, .showing a')) {
    if (!el.getClientRects().length || getComputedStyle(el).visibility === 'hidden') continue;
    if (el.closest('.fix') && getComputedStyle(el.closest('.fix')).display === 'none') continue;
    const range = document.createRange();
    range.selectNodeContents(el);
    const text = range.getBoundingClientRect(), box = el.getBoundingClientRect();
    const flat = !el.closest('.tower');          // the tower is drawn in perspective: only its own box counts
    if (flat && (text.right > innerWidth + 1 || text.left < -1)) out.push('off screen: ' + el.textContent.trim().slice(0, 24));
    else if (getComputedStyle(el).display !== 'inline' && (el.scrollWidth > el.clientWidth + 1 ||
             (el.matches('.layer .f') && el.scrollHeight > el.clientHeight + 1)))     // height only where the box is a fixed size
      out.push('past its box: ' + el.textContent.trim().slice(0, 24));
  }
  return out;
}"""

# The ring is on the focused element, or where the page moves it: the tile around a stretched
# link, or the visible bar beside a hidden radio button.
RING = """() => {
  const a = document.activeElement;
  if (!a || a === document.body) return null;
  const on = e => !!e && getComputedStyle(e).outlineStyle !== 'none' && parseFloat(getComputedStyle(e).outlineWidth) >= 2;
  const name = a.tagName + ' ' + (a.textContent.trim() || a.id || a.getAttribute('aria-label') || '').slice(0, 28);
  return { name, ring: on(a) || on(a.closest('li')) || on(a.nextElementSibling) };
}"""

SMALL_CAPS = """() => [...document.querySelectorAll('body *')].filter(e =>
  [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim()) && e.getClientRects().length &&
  getComputedStyle(e).textTransform === 'uppercase' && parseFloat(getComputedStyle(e).fontSize) < 16)
  .map(e => e.textContent.trim().slice(0, 24))"""


def words(path: Path) -> tuple[str, int]:
    parser = TextOf()
    parser.feed(path.read_text(encoding="utf-8"))
    text = re.sub(r"\s+", " ", " ".join(parser.parts))
    return text, len(re.findall(r"[A-Za-z0-9][\w'’%~–-]*", text))


def static(rep: Report) -> list[str]:
    _, home_words = words(ROOT / "index.html")
    listed = [u for u in site_pages() if "_proto" in u]
    rep.check("site-wide checks do not sweep the prototypes", not listed, ", ".join(listed))
    rep.check("control: site-wide checks still see Home and Work", {"/", "/work"} <= set(site_pages()))
    sitemap = (ROOT / "sitemap.xml").read_text(encoding="utf-8")
    palette = (ROOT / "assets" / "palette.js").read_text(encoding="utf-8")
    rep.check("control: the sitemap lists /work", "/work</loc>" in sitemap)
    rep.check("no prototype in the sitemap", "_proto" not in sitemap)
    rep.check("no prototype in the palette", "_proto" not in palette)
    linking = [u for u in site_pages() if "_proto" in page_file(u).read_text(encoding="utf-8")]
    rep.check("no site page links a prototype", not linking, ", ".join(linking))
    present = []
    for key in PROTOS:
        path = ROOT / "_proto" / f"{key}.html"
        if not rep.check(f"/_proto/{key}: the file exists", path.exists(), str(path.relative_to(ROOT))):
            continue
        present.append(key)
        html = path.read_text(encoding="utf-8")
        text, count = words(path)
        robots = re.search(r'<meta name="robots" content="([^"]*)"', html)
        rep.check(f"/_proto/{key}: noindex", bool(robots) and "noindex" in robots.group(1), robots.group(1) if robots else "no robots tag")
        rep.check(f"/_proto/{key}: has a design plan (palette, type, layout)",
                  all(w in html for w in ("DESIGN PLAN", "Palette", "Type", "Layout")))
        for name, rule in RULES:
            found = hits(rule, text)
            rep.check(f"/_proto/{key}: {name}", not found, "; ".join(repr(h) for h in found[:3]))
        rep.check(f"/_proto/{key}: 0.6 of Home's copy or less", count <= 0.6 * home_words, f"{count} of {home_words} words")
        for name, rx in ONCE.items():
            n = len(rx.findall(text))
            rep.check(f"/_proto/{key}: {name}, exactly once", n == 1, f"{n} times")
        rep.check(f"/_proto/{key}: no private repo link", not re.search(r"github\.com/willckim/[\w-]", html))
        rep.check(f"/_proto/{key}: links Work, Demos, Lab, About, Contact and /quick",
                  all(f'href="{h}"' in html for h in ("/work", "/demos", "/lab", "/about", "/contact", "/quick")))
    return present


def films(rep: Report) -> None:
    for cut in ("quote", "apartment", "forecast"):
        for ext in ("webm", "mp4"):
            path = ROOT / "assets" / "reel" / f"{cut}.{ext}"
            if not path.exists():
                rep.check(f"reel: {cut}.{ext} exists", False, "run py tools/reel.py")
                continue
            rep.check(f"reel: {cut}.{ext} is {FILM_LIMIT} bytes or less", 0 < path.stat().st_size <= FILM_LIMIT, f"{path.stat().st_size} bytes")
        still = ROOT / "assets" / "reel" / f"{cut}-still-1280.webp"
        rep.check(f"reel: {cut} has a still", still.exists() and still.stat().st_size > 5_000)


def every_view(rep: Report, chrome, base: str, key: str) -> None:
    for view, w, h in VIEWS:
        for scheme in ("light", "dark"):
            page = chrome.new_page(viewport={"width": w, "height": h}, color_scheme=scheme, reduced_motion="reduce")
            errors, failed = [], []
            page.on("console", lambda m, e=errors: e.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda x, e=errors: e.append(str(x)))
            page.on("response", lambda r, f=failed: f.append(f"{r.status} {r.url}") if r.status >= 400 else None)
            page.goto(f"{base}/_proto/{key}", wait_until="networkidle")
            page.evaluate("() => document.fonts.ready")
            label = f"/_proto/{key} {view} {scheme}"
            states = [("", None)] if key != "b" else [("", None), (", royalty picked", "p-royalty"), (", concur picked", "p-concur")]
            for state, pick in states:
                if pick:
                    page.locator(f"label:has(#{pick})").click()
                clipped = page.evaluate(CLIPPED)
                rep.check(f"{label}{state}: no type is clipped or off screen", not clipped, "; ".join(clipped[:3]))
            over = page.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
            rep.check(f"{label}: no sideways scroll", over <= 1, f"{over} px over")
            small = page.evaluate(SMALL_CAPS)
            rep.check(f"{label}: no small all-caps labels", not small, "; ".join(small[:3]))
            rep.check(f"{label}: follows the system theme",
                      page.evaluate("() => document.documentElement.getAttribute('data-theme-resolved')") == scheme)
            if view != "small phone":
                if AXE.exists():
                    page.add_script_tag(path=str(AXE))
                    res = page.evaluate("""() => axe.run(document, { runOnly: { type: 'tag',
                        values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'] } }).then(r =>
                        r.violations.map(v => v.id + ': ' + v.nodes.length + ' (' + v.nodes[0].target.join(' ') + ')'))""")
                    rep.check(f"{label}: axe WCAG 2.1 AA", not res, "; ".join(res[:3])[:300])
                else:
                    rep.not_run(f"{label}: axe WCAG 2.1 AA", "run: npm --prefix tests install")
            page.evaluate("() => window.scrollTo(0, document.body.scrollHeight)")
            page.wait_for_timeout(300)
            rep.check(f"{label}: no console errors, no failed requests", not errors and not failed, "; ".join((errors + failed)[:3])[:300])
            page.close()


def keyboard(rep: Report, chrome, base: str, key: str) -> None:
    page = chrome.new_page(viewport={"width": 1440, "height": 900}, color_scheme="light")
    page.goto(f"{base}/_proto/{key}", wait_until="networkidle")
    seen, bare = [], []                 # walked on a fresh page: a click would move where Tab starts from
    for _ in range(60):
        page.keyboard.press("Tab")
        at = page.evaluate(RING)
        if at is None or (seen and at["name"] == seen[0]):
            break
        seen.append(at["name"])
        if not at["ring"]:
            bare.append(at["name"])
    rep.check(f"/_proto/{key}: Tab reaches the controls (10 or more)", len(seen) >= 10, f"{len(seen)} stops")
    rep.check(f"/_proto/{key}: every stop shows a focus ring", bool(seen) and not bare, "; ".join(bare[:4]))
    must = {"a": "BUTTON 3D Quote Engine", "b": "INPUT p-", "c": "A See the work"}[key]
    rep.check(f"/_proto/{key}: the walk includes its main control ({must})", any(n.startswith(must) for n in seen), "; ".join(seen)[:300])
    page.click("[data-theme-toggle]")
    rep.check(f"/_proto/{key}: the theme toggle switches to dark",
              page.evaluate("() => document.documentElement.getAttribute('data-theme-resolved')") == "dark")
    first = page.evaluate("() => { const s = document.querySelector('.skip'); s.focus(); s.click(); "
                          "const t = document.querySelector(s.getAttribute('href')); "
                          "return !!t && !t.querySelector('nav') && t.getBoundingClientRect().top < innerHeight; }")
    rep.check(f"/_proto/{key}: the skip link lands past the menu", bool(first))
    page.close()


def reel(rep: Report, chrome, base: str) -> None:
    playing = "() => [...document.querySelectorAll('.screen video')].filter(v => !v.paused && v.currentTime > 0).length"
    page = chrome.new_page(viewport={"width": 1440, "height": 900}, reduced_motion="reduce")
    asked = []
    page.on("request", lambda r: asked.append(r.url))
    page.goto(f"{base}/_proto/a", wait_until="load")
    page.wait_for_timeout(1500)
    film = [u for u in asked if re.search(r"\.(webm|mp4)", u)]
    rep.check("/_proto/a reduced motion: the still is requested and no film is",
              any("quote-still" in u for u in asked) and not film, f"{len(film)} film requests")
    rep.check("/_proto/a reduced motion: no pause button is offered for stills", not page.locator("[data-hold]").is_visible())
    page.click("[data-go=forecast]")
    rep.check("/_proto/a reduced motion: the reel index still switches stills",
              page.evaluate("() => document.querySelector('.screen.on').dataset.cut") == "forecast")
    page.emulate_media(reduced_motion="no-preference")
    try:
        page.wait_for_function(f"() => ({playing})() === 1", timeout=8000)
        woke = True
    except Exception:  # noqa: BLE001  a timeout is the failure being tested for
        woke = False
    rep.check("/_proto/a: film starts when reduced motion is turned off after load", woke)
    page.close()

    page = chrome.new_page(viewport={"width": 1440, "height": 900}, reduced_motion="no-preference")
    fetched = set()
    page.on("request", lambda r: fetched.add(r.url.split("/")[-1].split(".")[0]) if re.search(r"[.](webm|mp4)", r.url) else None)
    page.goto(f"{base}/_proto/a", wait_until="load")
    try:
        page.wait_for_function(f"() => ({playing})() === 1", timeout=8000)
    except Exception:  # noqa: BLE001
        pass
    timing = page.evaluate("""() => { const nav = performance.getEntriesByType('navigation')[0];
        const res = performance.getEntriesByType('resource');
        const film = res.filter(r => /\\.(webm|mp4)/.test(r.name)).map(r => r.startTime);
        const still = res.filter(r => /quote-still/.test(r.name)).map(r => r.startTime);
        return { load: nav.loadEventStart, film: Math.min(...film), still: Math.min(...still), films: film.length }; }""")
    rep.check("/_proto/a: the poster is requested before the page's load event and film only after it",
              timing["films"] >= 1 and timing["still"] < timing["load"] <= timing["film"], str(timing))
    page.wait_for_timeout(800)
    rep.check("/_proto/a: only the cut on screen has been fetched", fetched == {"quote"}, str(sorted(fetched)))
    rep.check("/_proto/a: one film plays, muted", page.evaluate(f"() => ({playing})()") == 1 and page.evaluate(
        "() => [...document.querySelectorAll('.screen video')].every(v => v.muted)"))
    page.click("[data-hold]")
    rep.check("/_proto/a: the pause button stops the film and says so",
              page.evaluate(f"() => ({playing})()") == 0 and page.get_attribute("[data-hold]", "aria-pressed") == "true")
    page.click("[data-hold]")
    page.wait_for_timeout(600)
    rep.check("/_proto/a: pressing it again resumes", page.evaluate(f"() => ({playing})()") == 1)
    page.click("[data-go=apartment]")
    try:
        page.wait_for_function("() => { const v = document.querySelector('[data-cut=apartment] video'); return !v.paused && v.currentTime > 0; }", timeout=8000)
        jumped = page.evaluate(f"() => ({playing})()") == 1 and page.get_attribute("[data-open]", "href") == "/work/apartment-studio"
    except Exception:  # noqa: BLE001
        jumped = False
    rep.check("/_proto/a: a cut button jumps the reel, and the open link follows it", jumped)
    page.evaluate("() => window.scrollTo(0, document.body.scrollHeight)")
    page.wait_for_timeout(700)
    rep.check("/_proto/a: the film pauses when the reel is offscreen", page.evaluate(f"() => ({playing})()") == 0)
    page.evaluate("() => window.scrollTo(0, 0)")
    page.wait_for_timeout(900)
    rep.check("/_proto/a: and resumes when it is back on screen", page.evaluate(f"() => ({playing})()") == 1)
    page.close()

    page = chrome.new_page(viewport={"width": 1440, "height": 900}, reduced_motion="no-preference")
    page.route(re.compile(r"\.(webm|mp4)"), lambda route: route.abort())
    page.goto(f"{base}/_proto/a", wait_until="load")
    page.wait_for_timeout(2500)
    rep.check("/_proto/a: when no film can load, the reel falls back to stills and drops the pause button",
              not page.locator("[data-hold]").is_visible() and page.locator(".screen.on img").is_visible())
    page.close()


def build(rep: Report, chrome, base: str) -> None:
    for motion in ("reduce", "no-preference"):
        page = chrome.new_page(viewport={"width": 1440, "height": 900}, reduced_motion=motion)
        page.goto(f"{base}/_proto/b", wait_until="networkidle")
        if motion == "reduce":
            rep.check("/_proto/b: nothing is built before a problem is picked",
                      page.locator(".fix:visible").count() == 0 and page.locator(".idle").is_visible())
            for pick, fix in (("p-concur", "fix-concur"), ("p-royalty", "fix-royalty"), ("p-close", "fix-close")):
                page.locator(f"label:has(#{pick})").click()
                shown = page.eval_on_selector_all(".fix", "fs => fs.filter(f => getComputedStyle(f).display !== 'none').map(f => f.id)")
                layers = page.locator(f"#{fix} .layer").count()
                result = page.locator(f"#{fix} .result .big").inner_text().strip()
                rep.check(f"/_proto/b: picking {pick} builds {fix} and ends on its result",
                          shown == [fix] and layers == 5 and bool(result), f"shown {shown}, {layers} layers, result {result!r}")
            page.keyboard.press("ArrowUp")
            rep.check("/_proto/b: the picker works from the keyboard",
                      page.evaluate("() => document.querySelector('.picks input:checked').id") == "p-royalty")
        else:
            page.locator("label:has(#p-concur)").click()
        name = page.evaluate("() => getComputedStyle(document.querySelector('#fix-concur .layer, .fix .layer')).animationName")
        want = "none" if motion == "reduce" else "drop"
        rep.check(f"/_proto/b, motion {motion}: the blocks' animation is {want}", name == want, name)
        if motion == "no-preference":
            page.wait_for_timeout(2400)             # until the last block has landed
        sides = page.evaluate("""() => { const show = [...document.querySelectorAll('.fix')].find(f => getComputedStyle(f).display !== 'none');
            const r = show.querySelector('.layer .r').getBoundingClientRect(); return r.width > 20 ? 'side drawn' : 'side ' + r.width.toFixed(1) + ' px wide'; }""")
        rep.check(f"/_proto/b, motion {motion}: the blocks are solid, their side faces are drawn", sides == "side drawn", sides)
        page.close()
    # a browser without :has(): the same pick, driven by the script's data-pick attribute
    page = chrome.new_page(viewport={"width": 1440, "height": 900}, reduced_motion="reduce")
    page.goto(f"{base}/_proto/b", wait_until="networkidle")
    page.locator("label:has(#p-close)").click()
    rep.check("/_proto/b: the pick is also set as data-pick, for browsers without :has()",
              page.get_attribute(".broken", "data-pick") == "close" and "[data-pick=\"close\"] #fix-close" in
              (ROOT / "_proto" / "b.html").read_text(encoding="utf-8"), str(page.get_attribute(".broken", "data-pick")))
    page.close()


def tiles(rep: Report, chrome, base: str, key: str) -> None:
    page = chrome.new_page(viewport={"width": 1440, "height": 900}, reduced_motion="reduce")
    page.goto(f"{base}/_proto/{key}", wait_until="networkidle")
    img = page.locator("main li img").first
    img.scroll_into_view_if_needed()
    box = img.bounding_box()
    hit = page.evaluate("([x, y]) => { const e = document.elementFromPoint(x, y); return e ? (e.closest('a') || {}).href || e.tagName : 'nothing'; }",
                        [box["x"] + box["width"] * 0.7, box["y"] + box["height"] * 0.25])
    rep.check(f"/_proto/{key}: a click on a demo's image opens the demo", isinstance(hit, str) and "/work/quote-engine" in hit, str(hit))
    page.close()


def browser(rep: Report, present: list[str]) -> None:
    from playwright.sync_api import sync_playwright
    base, server = serve()
    try:
        with sync_playwright() as p:
            chrome = p.chromium.launch()
            for key in present:
                every_view(rep, chrome, base, key)
                keyboard(rep, chrome, base, key)
            if "a" in present:
                reel(rep, chrome, base)
            if "b" in present:
                build(rep, chrome, base)
            for key in ("b", "c"):
                if key in present:
                    tiles(rep, chrome, base, key)
            chrome.close()
    finally:
        server.shutdown()


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")        # the results carry an arrow, which a cp1252 console refuses
    rep = Report("Homepage prototypes")
    present = static(rep)
    films(rep)
    if present:
        browser(rep, present)
    else:
        rep.not_run("browser checks", "no prototype file exists yet")
    return rep.finish()


if __name__ == "__main__":
    sys.exit(main())
